"""Database layer (V76): user accounts and each user's saved SIP list.

Only used when accounts are switched on (SIP_ACCOUNTS=1, see accounts.py). On your own PC without that switch the app never imports a database.

Which database:  SIP_DB_URL, a SQLAlchemy address. Examples
    mysql+pymysql://sip:PASSWORD@127.0.0.1/sip        (the server; deploy/setup-db.sh writes this into /etc/sip.env)
    mysql+pymysql://sip_test:PASSWORD@127.0.0.1:1515/sip_test   (MySQL on your PC, for testing)
    sqlite:////tmp/sip.db                              (a plain file: used by the automatic tests and as the default)
If SIP_DB_URL is not set a file called sip.db in SIP_DATA_DIR is used, so accounts also work without installing MySQL.

Tables (created automatically at start-up if they are missing; nothing is ever dropped):
    users     one row per account: email, password hash, a password counter (changing the password signs every other browser out),
              and a list counter (see save_list: it stops one browser from silently overwriting what another one saved).
    sip_rows  one row per line of a user's SIP list: its place in the list and the line itself as JSON text.
"""
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, create_engine, delete, func, select
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


# ---- tables ----
class Base(DeclarativeBase):
    pass


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)      # stored as plain UTC times


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # 254 characters is the longest legal email address; stored in lower case so the same address cannot register twice.
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    # "scrypt$n$r$p$salt$hash" (see accounts.hash_password). Never the password itself.
    pw_hash: Mapped[str] = mapped_column(String(300), nullable=False)
    # Goes up by one on every password change; every login cookie carries the number it was issued with, so old cookies stop working.
    pw_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Goes up by one on every save of the list. A browser must say which number it started from; a different number means someone else saved in between.
    list_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SipRow(Base):
    __tablename__ = "sip_rows"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    # One list line as JSON text. MEDIUMTEXT (16 MB) on MySQL, because plain TEXT stops at 64 KB and a line with many redemptions can be long.
    data: Mapped[str] = mapped_column(Text().with_variant(mysql.MEDIUMTEXT(), "mysql"), nullable=False)
    __table_args__ = (Index("ix_sip_rows_user_pos", "user_id", "position"),)


class Conflict(Exception):
    """The list was saved by someone else (another browser or device) after this browser loaded it."""

    def __init__(self, current_version: int):
        super().__init__("list changed elsewhere")
        self.current_version = current_version


# ---- engine ----
_engine = None
_Session = None


def init(url: str | None = None) -> None:
    """Open the database and create the tables if they are missing. Safe to call again (tests do)."""
    global _engine, _Session
    url = url or os.environ.get("SIP_DB_URL") or "sqlite:///" + os.path.join(os.environ.get("SIP_DATA_DIR", "/var/lib/sip"), "sip.db")
    kw: dict = {"pool_pre_ping": True}           # test a connection before using it, so a database restart does not cause an error page
    if url.startswith("sqlite"):
        kw["connect_args"] = {"check_same_thread": False}     # FastAPI runs the endpoints in a pool of threads
        path = url.split("///", 1)[-1]
        if path and not path.startswith(":memory:"):
            os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    else:
        # A small server has little memory: a handful of connections is plenty for this app. Recycle them before MySQL's own time-out (8 h) can cut them.
        kw.update(pool_size=3, max_overflow=2, pool_recycle=1800)
        if url.startswith("mysql"):
            kw["connect_args"] = {"charset": "utf8mb4"}
    if _engine is not None:
        _engine.dispose()
    _engine = create_engine(url, **kw)
    _Session = sessionmaker(_engine, expire_on_commit=False)
    Base.metadata.create_all(_engine)


@contextmanager
def session():
    """One unit of work: everything inside commits together, or nothing does if an error happens."""
    if _Session is None:
        init()
    with _Session.begin() as s:
        yield s


# ---- users ----
def count_users() -> int:
    with session() as s:
        return s.scalar(select(func.count()).select_from(User)) or 0


def get_by_email(email: str):
    with session() as s:
        return s.scalar(select(User).where(User.email == email))


def get_by_id(uid: int):
    with session() as s:
        return s.get(User, uid)


def create_user(email: str, pw_hash: str):
    """Add an account; returns it, or None when that email is already registered (checked by the database's unique index, so two sign-ups at once cannot both win)."""
    from sqlalchemy.exc import IntegrityError
    try:
        with session() as s:
            u = User(email=email, pw_hash=pw_hash)
            s.add(u)
            s.flush()
            return u
    except IntegrityError:
        return None


def touch_login(uid: int) -> None:
    with session() as s:
        u = s.get(User, uid)
        if u:
            u.last_login = _now()


def set_password(uid: int, pw_hash: str):
    """New password hash; pw_version goes up, which invalidates every login cookie issued before. Returns the new version."""
    with session() as s:
        u = s.get(User, uid)
        if not u:
            return None
        u.pw_hash = pw_hash
        u.pw_version += 1
        return u.pw_version


def delete_user(uid: int) -> None:
    """Remove the account and every row of its list. Done by hand (not only by the foreign key) so it also works on SQLite, which ignores foreign keys by default."""
    with session() as s:
        s.execute(delete(SipRow).where(SipRow.user_id == uid))
        s.execute(delete(User).where(User.id == uid))


def all_users():
    with session() as s:
        rows = s.execute(select(User.id, User.email, User.created_at, User.last_login, User.list_version).order_by(User.id)).all()
        counts = dict(s.execute(select(SipRow.user_id, func.count()).group_by(SipRow.user_id)).all())
        return [(r.id, r.email, r.created_at, r.last_login, counts.get(r.id, 0)) for r in rows]


# ---- the SIP list ----
def load_list(uid: int):
    """Returns (version, [entry dicts in order])."""
    with session() as s:
        u = s.get(User, uid)
        if not u:
            return 0, []
        rows = s.scalars(select(SipRow.data).where(SipRow.user_id == uid).order_by(SipRow.position)).all()
        return u.list_version, [json.loads(d) for d in rows]


def save_list(uid: int, base_version: int, entries: list[dict]) -> int:
    """Replace the user's whole list. base_version is the list_version the browser loaded (or last saved); if it is no longer current,
    someone else saved in between and Conflict is raised instead of overwriting their work. The user row is locked for the update, so two saves
    at the same moment are handled one after the other. Returns the new version."""
    with session() as s:
        u = s.scalar(select(User).where(User.id == uid).with_for_update())      # FOR UPDATE on MySQL; ignored by SQLite
        if not u:
            raise Conflict(0)
        if u.list_version != base_version:
            raise Conflict(u.list_version)
        s.execute(delete(SipRow).where(SipRow.user_id == uid))
        for i, e in enumerate(entries):
            s.add(SipRow(user_id=uid, position=i, data=json.dumps(e, separators=(",", ":"))))
        u.list_version += 1
        return u.list_version
