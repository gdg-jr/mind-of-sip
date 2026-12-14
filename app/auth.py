"""Optional password protection for when the app is hosted on the internet.

Switched on only when the environment variable SIP_PASSWORD is set; on your own computer nothing changes.
  SIP_PASSWORD       the password set up on the server (used until it is changed from the login page)
  SIP_SECRET         a long random text used to sign the login cookie (the setup script makes one)
  SIP_COOKIE_SECURE  1 when the site is served over HTTPS (the setup script sets it)
  SIP_DATA_DIR       where a password changed from the login page is kept (default /var/lib/sip)

A password changed from the login page is stored only as a salted scrypt hash, in SIP_DATA_DIR/password.json.
While that file exists it takes the place of SIP_PASSWORD. Deleting it (deploy/change-password.sh does) goes back
to SIP_PASSWORD. Changing the password signs every other browser out.
"""
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import time
from html import escape

from fastapi import Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

PASSWORD = os.environ.get("SIP_PASSWORD", "")
SECRET = (os.environ.get("SIP_SECRET") or hashlib.sha256(("sip" + PASSWORD).encode()).hexdigest()).encode()
SECURE = os.environ.get("SIP_COOKIE_SECURE", "") == "1"
ENABLED = bool(PASSWORD)
DATA_DIR = os.environ.get("SIP_DATA_DIR", "/var/lib/sip")
STORE = os.path.join(DATA_DIR, "password.json")
COOKIE = "sip_session"
DAYS = 30
MIN_LEN, MAX_LEN = 12, 200
MAX_FAILS, WINDOW = 5, 600           # 5 wrong passwords per 10 minutes per address, then wait
_fails: dict[str, list[float]] = {}
_stored: dict | None = None          # {"salt", "hash", "gen"} once the password was changed from the login page


def _load() -> None:
    global _stored
    try:
        with open(STORE, encoding="utf-8") as f:
            d = json.load(f)
        _stored = d if isinstance(d, dict) and all(isinstance(d.get(k), str) and d[k] for k in ("salt", "hash", "gen")) else None
    except (OSError, ValueError):
        _stored = None


if ENABLED:
    _load()


def _hash(pw: str, salt: str) -> str:
    return hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32).hex()


def check_password(pw: str) -> bool:
    if _stored:
        return hmac.compare_digest(_hash(pw, _stored["salt"]), _stored["hash"])
    return hmac.compare_digest(pw.encode(), PASSWORD.encode())


def _save(pw: str) -> None:
    """Keep the new password (as a hash). 'gen' changes, which invalidates every login cookie handed out before."""
    global _stored
    salt = secrets.token_hex(16)
    rec = {"salt": salt, "hash": _hash(pw, salt), "gen": secrets.token_hex(8)}
    os.makedirs(DATA_DIR, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=DATA_DIR)          # created readable by this user only
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rec, f)
        os.replace(tmp, STORE)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    _stored = rec


def _sign(exp: str) -> str:
    key = SECRET + (_stored["gen"].encode() if _stored else b"")
    return hmac.new(key, exp.encode(), hashlib.sha256).hexdigest()


def make_token() -> str:
    exp = str(int(time.time()) + DAYS * 86400)
    return f"{exp}.{_sign(exp)}"


def valid_token(tok: str | None) -> bool:
    if not tok or "." not in tok:
        return False
    exp, sig = tok.split(".", 1)
    return exp.isdigit() and int(exp) > time.time() and hmac.compare_digest(sig, _sign(exp))


_STYLE = """<style>
body{font-family:system-ui,sans-serif;display:grid;align-content:center;justify-items:center;gap:18px;min-height:100vh;margin:0;background:#f5f5f5;color:#191919}
form{background:#fff;padding:28px 32px;border-radius:12px;box-shadow:0 2px 12px rgba(0,0,0,.12);width:min(320px,86vw)}
input,button{width:100%;box-sizing:border-box;padding:10px;font-size:16px;margin-top:10px;border-radius:8px}
input{border:1px solid #ccc} button{border:0;background:#185FA5;color:#fff;cursor:pointer}
body::before{content:'';position:fixed;inset:0;z-index:-1;background:url(/static/logo.png) center/cover no-repeat;opacity:.07;pointer-events:none}
.ver{position:fixed;left:14px;bottom:10px;font-size:12px;color:#777}
.disc{position:fixed;left:0;right:0;bottom:10px;text-align:center;font-size:11px;color:#c0392b;padding:0 90px}
@media(max-width:600px){.disc{position:static;padding:14px 18px 40px}}
a{color:#185FA5;font-size:14px} .logo{width:min(340px,80vw);height:auto;border-radius:16px;box-shadow:0 2px 12px rgba(0,0,0,.18)} .sub{text-align:center;margin:16px 0 0}</style>"""


VERSION = ""      # set by main.py


def _shell(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SIP Calculator - {title}</title>{_STYLE}</head><body><img class="logo" src="/static/logo.png" alt="Mind of SIP by gdg">{body}<div class="disc">'Mind of SIP by gdg' is for information and tracking only, not investment advice. Figures are estimates from public NAV data and can differ from fund statements.</div><div class="ver">{escape(VERSION)}</div></body></html>""", headers={"Cache-Control": "no-store"})


def _note(msg: str, good: bool = False) -> str:
    return f'<p style="color:{"#1a7f37" if good else "#c0272a"}">{escape(msg)}</p>' if msg else ""


def _page(msg: str = "", good: bool = False) -> HTMLResponse:
    return _shell("sign in", f"""<form method="post" action="/login"><h2 style="margin:0 0 4px">SIP Calculator</h2><span style="color:#666">Please sign in</span>{_note(msg, good)}
<input type="password" name="password" placeholder="Password" autofocus required><button>Sign in</button>
<p class="sub"><a href="/change-password">Change password</a></p></form>""")


def _change_page(msg: str = "") -> HTMLResponse:
    return _shell("change password", f"""<form method="post" action="/change-password"><h2 style="margin:0 0 4px">Change password</h2><span style="color:#666">At least {MIN_LEN} characters</span>{_note(msg)}
<input type="password" name="current" placeholder="Current password" autofocus required autocomplete="current-password">
<input type="password" name="new" placeholder="New password" required minlength="{MIN_LEN}" autocomplete="new-password">
<input type="password" name="confirm" placeholder="New password again" required minlength="{MIN_LEN}" autocomplete="new-password"><button>Change password</button>
<p class="sub"><a href="/login">Back to sign in</a></p></form>""")


def _locked(ip: str, now: float) -> tuple[bool, list[float]]:
    recent = [t for t in _fails.get(ip, []) if now - t < WINDOW]
    return len(recent) >= MAX_FAILS, recent


def install(app):
    if not ENABLED:
        return

    @app.middleware("http")
    async def gate(request: Request, call_next):
        path = request.url.path
        if path in ("/login", "/change-password", "/api/health", "/static/logo.png") or valid_token(request.cookies.get(COOKIE)):
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse({"detail": "Please sign in."}, status_code=401)
        return RedirectResponse("/login", status_code=303)

    @app.get("/login")
    def login_page(changed: str = ""):
        return _page("Password changed. Please sign in with the new one.", good=True) if changed == "1" else _page()

    @app.post("/login")
    def login(request: Request, password: str = Form("")):
        ip = request.client.host if request.client else "?"
        now = time.time()
        locked, recent = _locked(ip, now)
        if locked:
            return _page("Too many wrong attempts. Please wait a few minutes.")
        if not check_password(password):
            _fails[ip] = recent + [now]
            return _page("Wrong password.")
        _fails.pop(ip, None)
        resp = RedirectResponse("/?fresh=1", status_code=303)   # the page starts with an empty list after a sign-in
        resp.set_cookie(COOKIE, make_token(), max_age=DAYS * 86400, httponly=True, samesite="lax", secure=SECURE)
        return resp

    @app.get("/change-password")
    def change_page():
        return _change_page()

    @app.post("/change-password")
    def change(request: Request, current: str = Form(""), new: str = Form(""), confirm: str = Form("")):
        ip = request.client.host if request.client else "?"
        now = time.time()
        locked, recent = _locked(ip, now)               # the same wrong-password limit as the sign-in page
        if locked:
            return _change_page("Too many wrong attempts. Please wait a few minutes.")
        if not check_password(current):
            _fails[ip] = recent + [now]
            return _change_page("The current password is wrong.")
        if len(new) < MIN_LEN:
            return _change_page(f"The new password needs at least {MIN_LEN} characters.")
        if len(new) > MAX_LEN:
            return _change_page(f"The new password can have at most {MAX_LEN} characters.")
        if new != confirm:
            return _change_page("The two new passwords do not match.")
        if new == current:
            return _change_page("Choose a password that is different from the current one.")
        try:
            _save(new)
        except OSError:
            return _change_page("The new password could not be saved on the server, so nothing was changed.")
        _fails.pop(ip, None)
        resp = RedirectResponse("/login?changed=1", status_code=303)
        resp.delete_cookie(COOKIE)
        return resp

    @app.post("/logout")
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(COOKIE)
        return resp
