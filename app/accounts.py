"""Accounts mode (V76): sign-up and sign-in with an email and password, and a SIP list saved on the server for each account.

Switched on only when the environment variable SIP_ACCOUNTS=1 is set. Without it nothing here runs and the app behaves exactly as before
(no accounts on your own PC; the single shared password of auth.py on the hosted site). So going back is just removing that one line from
/etc/sip.env and restarting the service.

Settings (environment variables; on the server they live in /etc/sip.env):
  SIP_ACCOUNTS       1 = accounts mode on
  SIP_DB_URL         where the accounts and lists are stored (see db.py). Default: a sip.db file in SIP_DATA_DIR
  SIP_SIGNUP         open = anyone can create an account;  closed (the default) = only existing accounts can sign in.
                     Change it with:  sudo bash deploy/user-admin.sh signup open|closed
  SIP_MAX_USERS      most accounts allowed (default 50): protects the small server from being filled up
  SIP_MAX_ENTRIES    most lines in one account's SIP list (default 300)
  SIP_SECRET         long random text that signs the login cookie (the setup script makes one)
  SIP_COOKIE_SECURE  1 when the site is served over HTTPS (the setup script sets it)

Admin (V78; the shared password of before accounts): when SIP_PASSWORD is also set (it normally is on the hosted site) the sign-in screen has a
'Login as admin' link that asks for that password only. It opens an ADMIN session: it belongs to no account (the SIP list stays in that browser, nothing of it
is saved on the server) and it may use the /api/admin/ calls: see the accounts, lock / unlock one, delete one. Its token carries "g": 1 and the id 0.
Changing the shared password (deploy/change-password.sh) ends all admin sessions. Normal accounts get 403 on /api/admin/.

How a login works: the browser gets a cookie holding a signed token (a JWT) with the account number, an expiry (30 days) and the account's
password counter. The cookie is HttpOnly (page scripts cannot read it) and SameSite=Lax (other websites cannot make it travel with their requests).
Every call re-checks the counter in the database, so changing the password, or deleting the account, ends every other login at once.
Passwords are stored only as salted scrypt hashes.
"""
import hashlib
import hmac
import os
import re
import secrets
import time
from collections import defaultdict, deque

import jwt
from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, ValidationError

from . import auth, db

ENABLED = os.environ.get("SIP_ACCOUNTS", "") == "1"
# Signing key of the login tokens. If none is configured a random one is made at every start (everyone has to sign in again after a restart).
SECRET = os.environ.get("SIP_SECRET") or secrets.token_hex(32)
SECURE = os.environ.get("SIP_COOKIE_SECURE", "") == "1"
COOKIE = "sip_session"          # same cookie name as the old shared-password login; an old cookie simply fails the check and is ignored
DAYS = 30
# Allowed password length. V98: the minimum went from 12 to 4 (G's choice). It is checked only when a password is SET (sign-up, change, admin reset,
# deploy/user-admin.sh), never at sign-in, so older passwords keep working. A short password is easy to guess: what holds guessing back is the
# wrong-password limit (LIMIT / FAIL_WINDOW below), so do not loosen that. The screens show the same number from frontend/src/passwordRule.js.
# The admin (shared) password is separate: its page in auth.py keeps 12.
MIN_LEN, MAX_LEN = 4, 200
MAX_BODY = 8 * 1024 * 1024      # biggest request body accepted (the Excel upload is far smaller)
MAX_ROW_BYTES = 100_000         # biggest single list line


# Settings read at the moment they are needed (not once at import), so the automatic tests can change them and the server picks up edits after a restart.
def signup_open() -> bool:
    return os.environ.get("SIP_SIGNUP", "closed").strip().lower() == "open"


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


def max_users() -> int:
    return _int_env("SIP_MAX_USERS", 50)


def max_entries() -> int:
    return _int_env("SIP_MAX_ENTRIES", 300)


# ---- passwords ----
# scrypt: a deliberately slow, salted one-way hash (16 MB of memory per check), so stolen rows do not reveal passwords.
def hash_password(pw: str) -> str:
    n, r, p = 2 ** 14, 8, 1
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${h.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(got.hex(), h)
    except (ValueError, TypeError):
        return False


# A hash of a random password, used to spend the same time on 'no such email' as on 'wrong password', so response time does not reveal which emails exist.
_DUMMY = hash_password(secrets.token_hex(8))

_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


def clean_email(v: str) -> str:
    return (v or "").strip().lower()


# V77: username = 3 to 30 characters: letters, digits, dot, underscore, hyphen; it starts with a letter or digit. No '@', so that the one sign-in field
# can tell an email from a username (an '@' means email). Stored in lower case: 'Gdg' and 'gdg' are the same name.
_USERNAME = re.compile(r"^[a-z0-9][a-z0-9._-]{2,29}$")


def clean_username(v: str) -> str:
    return (v or "").strip().lower()


def clean_name(v: str) -> str:
    """A first or last name: trimmed, inner runs of spaces made single. Control characters make it invalid (returns '')."""
    v = " ".join((v or "").split())
    return "" if any(ord(ch) < 32 for ch in v) else v


def check_profile(first: str, last: str, username: str):
    """(first, last, username, error): the cleaned values, or an error message for the first thing that is wrong."""
    first, last, username = clean_name(first), clean_name(last), clean_username(username)
    if not first or len(first) > 100:
        return first, last, username, "Please enter your first name (up to 100 characters)."
    if not last or len(last) > 100:
        return first, last, username, "Please enter your last name (up to 100 characters)."
    if not _USERNAME.match(username):
        return first, last, username, "The username needs 3 to 30 characters: letters, digits, dot, underscore or hyphen, starting with a letter or digit."
    return first, last, username, ""


# ---- login tokens (JWT in an HttpOnly cookie) ----
def make_token(uid: int, pw_version: int) -> str:
    now = int(time.time())
    return jwt.encode({"sub": str(uid), "pv": pw_version, "iat": now, "exp": now + DAYS * 86400}, SECRET, algorithm="HS256")


def read_token(tok: str | None):
    """(account number, password counter) from a valid, unexpired token; None for anything else. Only HS256 is accepted (no 'alg: none' tricks)."""
    if not tok:
        return None
    try:
        d = jwt.decode(tok, SECRET, algorithms=["HS256"])
        return int(d["sub"]), int(d["pv"])
    except Exception:
        return None


# ---- admin (shared password) tokens: no account behind them, so uid 0. (Called 'guest' in V76/V77 and still named so in the code.) ----
def _guest_gen() -> str:
    """Marker of the current shared password (auth.py changes it whenever the password is changed), so a changed password ends every guest session."""
    return auth._stored["gen"] if auth._stored else ""


def make_guest_token() -> str:
    now = int(time.time())
    return jwt.encode({"sub": "0", "g": 1, "gv": _guest_gen(), "iat": now, "exp": now + DAYS * 86400}, SECRET, algorithm="HS256")


def is_guest_token(tok: str | None) -> bool:
    if not tok or not auth.ENABLED:
        return False
    try:
        d = jwt.decode(tok, SECRET, algorithms=["HS256"])
        return d.get("g") == 1 and d.get("gv") == _guest_gen()
    except Exception:
        return False


def _set_cookie(resp, uid: int, pv: int):
    resp.set_cookie(COOKIE, make_token(uid, pv), max_age=DAYS * 86400, httponly=True, samesite="lax", secure=SECURE, path="/")


def _current_uid(tok: str | None):
    """The account behind this cookie, or None (0 = the admin, who used the shared password and has no account). Also fails when the password was changed or the account deleted since the cookie was issued."""
    if is_guest_token(tok):
        return 0
    t = read_token(tok)
    if not t:
        return None
    u = db.get_by_id(t[0])
    return u.id if u and u.pw_version == t[1] and not u.is_locked else None      # a locked account is signed out at once


# ---- slowing down guessing and sign-up floods (in memory: one server process, which is how this app runs) ----
class _Limiter:
    def __init__(self):
        self.hits: dict[str, deque] = defaultdict(deque)

    def count(self, key: str, window: int) -> int:
        q, now = self.hits[key], time.time()
        while q and now - q[0] > window:
            q.popleft()
        return len(q)

    def add(self, key: str) -> None:
        self.hits[key].append(time.time())
        if len(self.hits) > 5000:                       # forget old keys so the table cannot grow without limit
            for k in [k for k, q in self.hits.items() if not q or time.time() - q[-1] > 3600]:
                self.hits.pop(k, None)


LIMIT = _Limiter()
FAIL_WINDOW = 600           # wrong passwords: 5 per account and 20 per address in 10 minutes, then wait
SIGNUP_WINDOW = 3600        # sign-ups: 5 per address and 30 in total per hour


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def _err(code: int, msg: str, **extra):
    return JSONResponse({"detail": msg, **extra}, status_code=code)


# ---- request shapes ----
class Cred(BaseModel):
    # Sign-in: 'login' is the username OR the email (one field on the page). 'email' is the older name of the same field and still works.
    # Sign-up also sends first_name, last_name, username and email.
    email: str = ""
    login: str = ""
    password: str
    first_name: str = ""
    last_name: str = ""
    username: str = ""


class LockIn(BaseModel):
    locked: bool


class ProfileIn(BaseModel):
    first_name: str
    last_name: str
    username: str


class PwReset(BaseModel):
    new: str                       # V85: the admin's reset of someone else's password (no 'current' password needed)


class PwChange(BaseModel):
    current: str
    new: str


class PwOnly(BaseModel):
    password: str


class ListIn(BaseModel):
    version: int
    entries: list[dict]


# Called once from main.py. 'entry_cls' is main.py's Entry model, used to check every list line before it is stored.
def install(app, entry_cls=None):
    if not ENABLED:
        return
    db.init()

    @app.middleware("http")
    # Runs before every request. Public: the page itself, static files and the sign-in/sign-up calls. Every other /api/ call needs a valid login (401 otherwise).
    async def gate(request: Request, call_next):
        path = request.url.path
        try:
            if int(request.headers.get("content-length") or 0) > MAX_BODY:
                return _err(413, "That request is too large.")
        except ValueError:
            return _err(400, "Bad request.")
        request.state.uid = None
        if path.startswith("/api/"):
            request.state.uid = await run_in_threadpool(_current_uid, request.cookies.get(COOKIE))
            if request.state.uid is None and path not in PUBLIC_API:
                return _err(401, "Please sign in.")
            if request.state.uid == 0 and path in ACCOUNT_ONLY:
                return _err(403, "This needs an account. You are signed in as admin, so your list stays in this browser.")
            if path.startswith("/api/admin/") and request.state.uid != 0:
                return _err(403, "Only the admin can do this.")
        resp = await call_next(request)
        # Basic hardening for a site anyone can reach: no content-type guessing, no framing by other sites, no referrer leaks.
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if path.startswith("/api/auth/") or path == "/api/list":
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # Old bookmarks of the shared-password pages go to the main page, which shows the new sign-in screen.
    @app.get("/login")
    @app.get("/change-password")
    def old_pages():
        return RedirectResponse("/", status_code=303)

    @app.post("/api/auth/signup")
    def signup(request: Request, c: Cred):
        ip = _ip(request)
        if not signup_open():
            return _err(403, "Creating new accounts is switched off on this site.")
        if LIMIT.count("signup:" + ip, SIGNUP_WINDOW) >= 5 or LIMIT.count("signup:all", SIGNUP_WINDOW) >= 30:
            return _err(429, "Too many sign-ups just now. Please try again later.")
        first, last, uname, perr = check_profile(c.first_name, c.last_name, c.username)
        if perr:
            return _err(400, perr)
        email = clean_email(c.email)
        if len(email) > 254 or not _EMAIL.match(email):
            return _err(400, "Please enter a valid email address.")
        if len(c.password) < MIN_LEN:
            return _err(400, f"The password needs at least {MIN_LEN} characters.")
        if len(c.password) > MAX_LEN:
            return _err(400, f"The password can have at most {MAX_LEN} characters.")
        # Only well-formed attempts count towards the limit (a typo in the form must not lock anyone out); the costly part (hashing, database) comes after.
        LIMIT.add("signup:" + ip); LIMIT.add("signup:all")
        if db.count_users() >= max_users():
            return _err(403, "This site has reached its limit of accounts for now.")
        u = db.create_user(email, hash_password(c.password), first, last, uname)
        if u is None:       # the database refused a duplicate: say which one it was
            if db.get_by_username(uname):
                return _err(409, "That username is already taken. Please choose another.")
            return _err(409, "That email is already registered. Please sign in instead.")
        # V78: the new account is NOT signed in: the page goes back to the sign-in screen and the person signs in with the new details.
        return JSONResponse({"email": u.email, "username": u.username})

    @app.post("/api/auth/login")
    def login(request: Request, c: Cred):
        # One field: an '@' in it means an email, anything else is a username (usernames cannot contain '@').
        ip, ident = _ip(request), clean_email(c.login or c.email)
        if LIMIT.count("fail:" + ip, FAIL_WINDOW) >= 20 or LIMIT.count("fail:" + ident, FAIL_WINDOW) >= 5:
            return _err(429, "Too many wrong attempts. Please wait a few minutes.")
        u = None
        if len(ident) <= 254:
            u = db.get_by_email(ident) if "@" in ident else db.get_by_username(ident)
        ok = verify_password(c.password, u.pw_hash if u else _DUMMY)       # same work whether or not the account exists
        if not (u and ok):
            LIMIT.add("fail:" + ip); LIMIT.add("fail:" + ident)
            return _err(401, "Wrong username, email or password.")
        if u.is_locked:         # only said once the password was right, so it does not reveal which accounts exist
            return _err(403, "This account is locked. Please contact the site owner.")
        db.touch_login(u.id)
        resp = JSONResponse({"email": u.email})
        _set_cookie(resp, u.id, u.pw_version)
        return resp

    # 'Login as admin': the shared password only (see the header). Same wrong-password limits as the email sign-in.
    @app.post("/api/auth/shared")
    def shared_login(request: Request, c: PwOnly):
        if not auth.ENABLED:
            return _err(404, "Admin login is not switched on for this site.")
        ip = _ip(request)
        if LIMIT.count("fail:" + ip, FAIL_WINDOW) >= 20:
            return _err(429, "Too many wrong attempts. Please wait a few minutes.")
        if not auth.check_password(c.password):
            LIMIT.add("fail:" + ip)
            return _err(401, "Wrong password.")
        resp = JSONResponse({"admin": True, "guest": True})
        resp.set_cookie(COOKIE, make_guest_token(), max_age=DAYS * 86400, httponly=True, samesite="lax", secure=SECURE, path="/")
        return resp

    @app.post("/api/auth/logout")
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE, path="/")
        return resp

    # Who am I? The page calls this first: 401 shows the sign-in screen.
    @app.get("/api/auth/me")
    def me(request: Request):
        if request.state.uid is None:
            return _err(401, "Please sign in.")
        if request.state.uid == 0:
            return {"email": None, "admin": True, "guest": True}
        u = db.get_by_id(request.state.uid)
        return {"email": u.email, "username": u.username, "first_name": u.first_name, "last_name": u.last_name}

    # Change the first name, last name and username of the signed-in account (accounts made before V77 fill them in here).
    @app.post("/api/auth/profile")
    def profile(request: Request, p: ProfileIn):
        first, last, uname, perr = check_profile(p.first_name, p.last_name, p.username)
        if perr:
            return _err(400, perr)
        r = db.update_profile(request.state.uid, first, last, uname)
        if r == "taken":
            return _err(409, "That username is already taken. Please choose another.")
        if r != "ok":
            return _err(404, "Account not found.")
        return {"first_name": first, "last_name": last, "username": uname}

    @app.post("/api/auth/password")
    def change_password(request: Request, c: PwChange):
        u = db.get_by_id(request.state.uid)
        ip = _ip(request)
        if LIMIT.count("fail:" + ip, FAIL_WINDOW) >= 20 or LIMIT.count("fail:" + u.email, FAIL_WINDOW) >= 5:
            return _err(429, "Too many wrong attempts. Please wait a few minutes.")
        if not verify_password(c.current, u.pw_hash):
            LIMIT.add("fail:" + ip); LIMIT.add("fail:" + u.email)
            return _err(400, "The current password is wrong.")
        if len(c.new) < MIN_LEN:
            return _err(400, f"The new password needs at least {MIN_LEN} characters.")
        if len(c.new) > MAX_LEN:
            return _err(400, f"The new password can have at most {MAX_LEN} characters.")
        if c.new == c.current:
            return _err(400, "Choose a password that is different from the current one.")
        pv = db.set_password(u.id, hash_password(c.new))      # every other browser is signed out by the new counter
        resp = JSONResponse({"ok": True})
        _set_cookie(resp, u.id, pv)                           # this browser stays signed in
        return resp

    # Delete my account and all my saved lines for good.
    # ---- admin (V78): only a 'Login as admin' session gets through the gate to these (see the gate above) ----
    @app.get("/api/admin/users")
    def admin_users():
        return {"users": db.admin_list()}

    @app.post("/api/admin/users/{uid}/lock")
    def admin_lock(uid: int, body: LockIn):
        if not db.set_locked(uid, body.locked):
            return _err(404, "No such account.")
        return {"id": uid, "is_locked": body.locked}

    # V85: 'Reset password'. The admin types a new password for the account; it is checked like any new password (length), stored as a hash, and
    # pw_version goes up so every browser that user was signed in on is signed out at its next call. The old password is never shown or needed,
    # and nothing about the list or the lock state changes. The password itself is typed into the Admin window only, never into a chat or a log.
    @app.post("/api/admin/users/{uid}/password")
    def admin_reset_password(uid: int, body: PwReset):
        if not db.get_by_id(uid):
            return _err(404, "No such account.")
        if len(body.new) < MIN_LEN:
            return _err(400, f"The new password needs at least {MIN_LEN} characters.")
        if len(body.new) > MAX_LEN:
            return _err(400, f"The new password can have at most {MAX_LEN} characters.")
        db.set_password(uid, hash_password(body.new))
        return {"id": uid, "reset": True}

    @app.delete("/api/admin/users/{uid}")
    def admin_delete(uid: int):
        if not db.get_by_id(uid):
            return _err(404, "No such account.")
        db.delete_user(uid)
        return {"deleted": uid}

    # ---- the saved SIP list ----
    @app.get("/api/list")
    def get_list(request: Request):
        version, entries = db.load_list(request.state.uid)
        return {"version": version, "entries": entries}

    @app.put("/api/list")
    def put_list(request: Request, body: ListIn):
        if len(body.entries) > max_entries():
            return _err(400, f"A list can have at most {max_entries()} lines.")
        for i, row in enumerate(body.entries):
            if entry_cls is not None:
                try:
                    entry_cls.model_validate(row)         # the same checks as the calculation uses
                except ValidationError:
                    return _err(422, f"Line {i + 1} of the list is not valid, so nothing was saved.")
            if len(str(row)) > MAX_ROW_BYTES:
                return _err(413, f"Line {i + 1} of the list is too large.")
        try:
            v = db.save_list(request.state.uid, body.version, body.entries)
        except db.Conflict as e:
            return _err(409, "This list was changed in another window or device.", version=e.current_version)
        return {"version": v}


# Paths that work without a login (the gate above lets them through).
PUBLIC_API = {"/api/config", "/api/health", "/api/auth/signup", "/api/auth/login", "/api/auth/shared", "/api/auth/logout", "/api/auth/me"}
# Calls that only make sense with an account (a shared-password guest has none).
ACCOUNT_ONLY = {"/api/list", "/api/auth/password", "/api/auth/profile"}
