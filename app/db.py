"""Database layer (V76, tables for later added in V77): user accounts and each user's saved SIP list.

Only used when accounts are switched on (SIP_ACCOUNTS=1, see accounts.py). On your own PC without that switch the app never imports a database.

Which database:  SIP_DB_URL, a SQLAlchemy address. Examples
    mysql+pymysql://sip:PASSWORD@127.0.0.1/sip        (the server; deploy/setup-db.sh writes this into /etc/sip.env)
    mysql+pymysql://sip_test:PASSWORD@127.0.0.1:1515/sip_test   (MySQL on your PC, for testing)
    sqlite:////tmp/sip.db                              (a plain file: used by the automatic tests and as the default)
If SIP_DB_URL is not set a file called sip.db in SIP_DATA_DIR is used, so accounts also work without installing MySQL.

Tables (created automatically at start-up if they are missing; nothing is ever dropped):
    users     one row per account: email, password hash, a password counter (changing the password signs every other browser out),
              and a list counter (see save_list: it stops one browser from silently overwriting what another one saved).
    sip_rows  one row per line of a user's SIP list: its place in the list and the line itself as JSON text.  <- THE ONLY LIST TABLE IN USE (V76 and V77)

V77 adds the tables of the 'Database Design v1' document, plus the pause / redemption / date-move tables of a SIP line. They are created EMPTY and NOTHING
READS OR WRITES THEM YET: the app still saves and loads each list through sip_rows exactly as in V76. They are there so the structure can be looked at in
MySQL Workbench and the logic built on top of it in a later version:
    funds, fund_name_history          the fund list (to be filled from MFApi.in) and fund renames
    sip_entries                       one row per SIP / lump sum of a user (real columns instead of one JSON text)
    sip_pauses, sip_redemptions, sip_moves    the pauses, redemptions / switches and hand-moved instalment dates of one sip_entries row
    monthly_investment_records        one row per instalment (date, amount, NAV, units, paused, closed), to be filled after a calculation
V77 also adds users.username, users.first_name and users.last_name: asked at sign-up, and sign-in accepts the username OR the email (see accounts.py).
"""
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Index, Integer, Numeric, String, Text, create_engine, delete, func, inspect, select, text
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
    # V77: a short name to sign in with (username OR email + password). Stored in lower case, so 'Gdg' and 'gdg' are the same name.
    # Empty (NULL) for accounts made before V77; the unique index (below) allows many NULLs but never the same username twice.
    username: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # V77: asked at sign-up; the header greets the person by first name. Empty for accounts made before V77 (they can add them in the Account window).
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # V78: set by the admin ('Lock account'). A locked account cannot sign in and any browser already signed in to it is signed out at its next call.
    # Nothing is deleted: the list stays, and unlocking brings the account back as it was.
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("0"))
    # "scrypt$n$r$p$salt$hash" (see accounts.hash_password). Never the password itself.
    pw_hash: Mapped[str] = mapped_column(String(300), nullable=False)
    # Goes up by one on every password change; every login cookie carries the number it was issued with, so old cookies stop working.
    pw_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Goes up by one on every save of the list. A browser must say which number it started from; a different number means someone else saved in between.
    list_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    __table_args__ = (Index("ux_users_username", "username", unique=True),)


class SipRow(Base):
    __tablename__ = "sip_rows"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    # One list line as JSON text. MEDIUMTEXT (16 MB) on MySQL, because plain TEXT stops at 64 KB and a line with many redemptions can be long.
    data: Mapped[str] = mapped_column(Text().with_variant(mysql.MEDIUMTEXT(), "mysql"), nullable=False)
    __table_args__ = (Index("ix_sip_rows_user_pos", "user_id", "position"),)


# ---- V77: tables for later (created empty, NOT used by any code yet; see the header of this file) ----
class Fund(Base):
    """One mutual fund. To be filled and refreshed from MFApi.in by a job built in a later version."""
    __tablename__ = "funds"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    current_name: Mapped[str] = mapped_column(String(255), nullable=False)       # the name shown today
    amc_name: Mapped[str | None] = mapped_column(String(150), nullable=True)     # fund house
    category: Mapped[str | None] = mapped_column(String(50), nullable=True)      # Equity / Debt / Hybrid
    mfapi_scheme_code: Mapped[str | None] = mapped_column(String(20), nullable=True)   # MFApi.in's id of the fund
    __table_args__ = (Index("ux_funds_scheme_code", "mfapi_scheme_code", unique=True),)


class FundNameHistory(Base):
    """Earlier names of a fund, so old records stay correct while the page always shows the current name."""
    __tablename__ = "fund_name_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fund_id: Mapped[int] = mapped_column(Integer, ForeignKey("funds.id", ondelete="CASCADE"), nullable=False, index=True)
    old_name: Mapped[str] = mapped_column(String(255), nullable=False)
    effective_from_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)   # the day the old name stopped being used


class SipEntry(Base):
    """One line of a user's list: a monthly SIP, or a one-time (lump sum / switch-in) investment. Mirrors the 'Entry' of main.py with real columns."""
    __tablename__ = "sip_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    # Empty until the funds table is filled; then it points at the fund. fund_name (below) is kept as typed, like the page has it today.
    fund_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("funds.id", ondelete="SET NULL"), nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)                 # place in the user's list
    entry_uid: Mapped[str] = mapped_column(String(64), nullable=False)             # the page's own id of the line (a switch refers to it)
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="sip")   # 'sip' or 'lumpsum'
    fund_name: Mapped[str] = mapped_column(String(255), nullable=False)
    start_year: Mapped[int] = mapped_column(Integer, nullable=False)
    start_month: Mapped[int] = mapped_column(Integer, nullable=False)
    day_of_month: Mapped[int] = mapped_column(Integer, nullable=False)
    amount: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)    # 4 decimals: no amount is ever rounded
    end_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)         # NULL = still running
    switched_from: Mapped[str | None] = mapped_column(String(64), nullable=True)   # entry_uid of the line this one was switched from
    status: Mapped[str] = mapped_column(Enum("active", "stopped", name="sip_status"), nullable=False, default="active")
    # Any other field the page may add later, as JSON text, so a line can always be saved without loss.
    extra: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=_now)
    __table_args__ = (Index("ix_sip_entries_user_pos", "user_id", "position"), Index("ux_sip_entries_user_uid", "user_id", "entry_uid", unique=True))


class SipPause(Base):
    """A period with no instalments: from paused_from until resume_on (NULL = until the user resumes it)."""
    __tablename__ = "sip_pauses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sip_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("sip_entries.id", ondelete="CASCADE"), nullable=False, index=True)
    paused_from: Mapped[datetime] = mapped_column(Date, nullable=False)
    resume_on: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    months: Mapped[int | None] = mapped_column(Integer, nullable=True)             # how long it was set to last (display only)


class SipRedemption(Base):
    """A redemption, or a switch to another line when switch_to is set. amount NULL = the whole holding."""
    __tablename__ = "sip_redemptions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sip_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("sip_entries.id", ondelete="CASCADE"), nullable=False, index=True)
    date: Mapped[datetime] = mapped_column(Date, nullable=False)
    amount: Mapped[float | None] = mapped_column(Numeric(18, 4), nullable=True)
    switch_to: Mapped[str | None] = mapped_column(String(64), nullable=True)       # entry_uid of the receiving line


class SipMove(Base):
    """One instalment whose date was changed by hand: the date the schedule gave -> the date the user chose."""
    __tablename__ = "sip_moves"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sip_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("sip_entries.id", ondelete="CASCADE"), nullable=False, index=True)
    scheduled_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    new_date: Mapped[datetime] = mapped_column(Date, nullable=False)


class MonthlyInvestmentRecord(Base):
    """One instalment of a line: what was invested, at which NAV, for how many units. To be filled from a calculation (a copy that can be rebuilt)."""
    __tablename__ = "monthly_investment_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sip_entry_id: Mapped[int] = mapped_column(Integer, ForeignKey("sip_entries.id", ondelete="CASCADE"), nullable=False)
    investment_date: Mapped[datetime] = mapped_column(Date, nullable=False)        # the day the units were bought (after any weekend / holiday shift)
    scheduled_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)   # the day the schedule asked for
    amount_invested: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    nav: Mapped[float | None] = mapped_column(Numeric(18, 6), nullable=True)
    units_purchased: Mapped[float | None] = mapped_column(Numeric(18, 6), nullable=True)   # amount_invested / nav
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)   # this month was paused (can be resumed)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)   # closed for good (cannot be resumed); meaning still to be decided
    __table_args__ = (Index("ix_mir_entry_date", "sip_entry_id", "investment_date"),)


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
    Base.metadata.create_all(_engine)       # creates only what is missing: the V77 tables appear on the first start after the update
    _upgrade(_engine)


def _upgrade(engine) -> None:
    """Changes to tables that already exist (create_all never alters a table). Each step first checks whether it is already done, so this is safe on every start.
    V77: users.username, users.first_name, users.last_name, and the unique index on username.  V78: users.is_locked."""
    cols = {c["name"] for c in inspect(engine).get_columns("users")}
    with engine.begin() as conn:
        for name, ddl in (("username", "VARCHAR(50)"), ("first_name", "VARCHAR(100)"), ("last_name", "VARCHAR(100)")):
            if name not in cols:
                conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {ddl} NULL"))
        if "is_locked" not in cols:       # existing accounts all start unlocked
            conn.execute(text("ALTER TABLE users ADD COLUMN is_locked BOOLEAN NOT NULL DEFAULT 0"))
    if "ux_users_username" not in {i["name"] for i in inspect(engine).get_indexes("users")}:
        with engine.begin() as conn:
            conn.execute(text("CREATE UNIQUE INDEX ux_users_username ON users (username)"))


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


def get_by_username(username: str):
    with session() as s:
        return s.scalar(select(User).where(User.username == username))


def create_user(email: str, pw_hash: str, first_name: str | None = None, last_name: str | None = None, username: str | None = None):
    """Add an account; returns it, or None when the email or the username is already taken (checked by the database's unique indexes, so two sign-ups at once cannot both win).
    The caller finds out which of the two it was with get_by_email / get_by_username."""
    from sqlalchemy.exc import IntegrityError
    try:
        with session() as s:
            u = User(email=email, pw_hash=pw_hash, first_name=first_name, last_name=last_name, username=username)
            s.add(u)
            s.flush()
            return u
    except IntegrityError:
        return None


def update_profile(uid: int, first_name: str, last_name: str, username: str):
    """Change the names and the username of an account. Returns 'ok', 'taken' (the username belongs to someone else) or 'missing' (no such account)."""
    from sqlalchemy.exc import IntegrityError
    try:
        with session() as s:
            u = s.get(User, uid)
            if not u:
                return "missing"
            u.first_name, u.last_name, u.username = first_name, last_name, username
            s.flush()
        return "ok"
    except IntegrityError:
        return "taken"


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


# ---- admin (V78): look at the accounts, lock / unlock one, delete one ----
def admin_list():
    """Every account for the admin window: no password hashes and no list contents, only who they are and whether they are locked."""
    with session() as s:
        rows = s.execute(select(User).order_by(User.id)).scalars().all()
        counts = dict(s.execute(select(SipRow.user_id, func.count()).group_by(SipRow.user_id)).all())
        return [{"id": u.id, "username": u.username, "first_name": u.first_name, "last_name": u.last_name, "email": u.email, "is_locked": bool(u.is_locked),
                 "created_at": u.created_at.strftime("%Y-%m-%d") if u.created_at else None,
                 "last_login": u.last_login.strftime("%Y-%m-%d %H:%M") if u.last_login else None, "lines": counts.get(u.id, 0)} for u in rows]


def set_locked(uid: int, locked: bool) -> bool:
    """Lock or unlock an account. False when there is no such account."""
    with session() as s:
        u = s.get(User, uid)
        if not u:
            return False
        u.is_locked = bool(locked)
        return True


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
