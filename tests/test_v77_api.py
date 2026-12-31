import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
"""V77: sign-up with names and username, sign-in by username or email, profile changes."""
import os, sys, tempfile
d = tempfile.mkdtemp(prefix="sipv77a")
os.environ.update(SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="x" * 40, SIP_DATA_DIR=d, SIP_SIGNUP="open")
sys.path.insert(0, _ROOT); sys.path.insert(0, _HERE)
import mockdata; mockdata.install()
from fastapi.testclient import TestClient
from app.main import app
bad = 0
def chk(n, c, x=""):
    global bad; bad += (not c); print(("ok   " if c else "FAIL ") + n + ((" :: " + str(x)) if (x and not c) else ""))
def cl(): return TestClient(app, base_url="http://testserver")
PW = "correct horse battery"
G = {"first_name": "  Gee  ", "last_name": "Dee", "username": "GDG", "email": "g@example.com", "password": PW}
A = cl()
# --- sign-up needs everything
for k in ("first_name", "last_name", "username", "email"):
    r = cl().post("/api/auth/signup", json={**G, k: ""}); chk(f"missing {k} refused", r.status_code in (400, 422), r.text)
for bad_u in ("ab", "a b c", "has@at", "-start", "x" * 31, "naïve"):
    r = cl().post("/api/auth/signup", json={**G, "username": bad_u}); chk(f"bad username {bad_u!r} refused", r.status_code == 400, r.text)
chk("name with a control character refused", cl().post("/api/auth/signup", json={**G, "first_name": "a\x00b"}).status_code == 400)
chk("name too long refused", cl().post("/api/auth/signup", json={**G, "last_name": "x" * 101}).status_code == 400)
r = A.post("/api/auth/signup", json=G); chk("sign-up works", r.status_code == 200, r.text)
chk("V78: sign-up does not sign in", A.get("/api/auth/me").status_code == 401)
A.post("/api/auth/login", json={"login": "gdg", "password": PW})
me = A.get("/api/auth/me").json()
chk("me has names and a lower-case username, names trimmed", me == {"email": "g@example.com", "username": "gdg", "first_name": "Gee", "last_name": "Dee"}, me)
r = cl().post("/api/auth/signup", json={**G, "email": "other@example.com", "username": "Gdg"}); chk("username taken (any case) -> 409 says username", r.status_code == 409 and "username" in r.json()["detail"], r.text)
r = cl().post("/api/auth/signup", json={**G, "username": "someoneelse"}); chk("email taken -> 409 says email", r.status_code == 409 and "email" in r.json()["detail"], r.text)
# --- sign-in by username or by email
for name, ident in (("username", "gdg"), ("username in capitals", "GDG"), ("email", "g@example.com"), ("email in capitals", "G@Example.com"), (" with spaces", "  gdg ")):
    r = cl().post("/api/auth/login", json={"login": ident, "password": PW}); chk(f"sign in with {name}", r.status_code == 200 and r.json()["email"] == "g@example.com", r.text)
chk("old 'email' field still accepted", cl().post("/api/auth/login", json={"email": "gdg", "password": PW}).status_code == 200)
chk("wrong password 401", cl().post("/api/auth/login", json={"login": "gdg", "password": "nope-nope-nope"}).status_code == 401)
chk("unknown username 401, same message", cl().post("/api/auth/login", json={"login": "nobody", "password": PW}).json()["detail"] == "Wrong username, email or password.")
chk("an email is never taken for a username", cl().post("/api/auth/login", json={"login": "gdg@example.com", "password": PW}).status_code == 401)
# --- profile
chk("profile needs sign-in", cl().post("/api/auth/profile", json={"first_name": "a", "last_name": "b", "username": "abc"}).status_code == 401)
r = A.post("/api/auth/profile", json={"first_name": "Gita", "last_name": "Rao", "username": "G.Rao"}); chk("profile change works", r.status_code == 200 and r.json()["username"] == "g.rao", r.text)
chk("me shows it", A.get("/api/auth/me").json()["first_name"] == "Gita")
chk("sign in with the new username", cl().post("/api/auth/login", json={"login": "g.rao", "password": PW}).status_code == 200)
chk("the old username no longer signs in", cl().post("/api/auth/login", json={"login": "gdg", "password": PW}).status_code == 401)
B = cl(); B.post("/api/auth/signup", json={**G, "email": "b@example.com", "username": "bob"}); B.post("/api/auth/login", json={"login": "bob", "password": PW})
r = B.post("/api/auth/profile", json={"first_name": "B", "last_name": "B", "username": "G.RAO"}); chk("profile: username of another account -> 409", r.status_code == 409, r.text)
r = B.post("/api/auth/profile", json={"first_name": "B", "last_name": "B", "username": "bob"}); chk("profile: keeping your own username is fine", r.status_code == 200, r.text)
chk("profile: bad username 400", B.post("/api/auth/profile", json={"first_name": "B", "last_name": "B", "username": "x"}).status_code == 400)
# --- an account made before V77 (no names / username) still works
from app import db
old = db.create_user("old@example.com", __import__("app.accounts", fromlist=["x"]).hash_password(PW))
O = cl(); chk("pre-V77 account signs in by email", O.post("/api/auth/login", json={"login": "old@example.com", "password": PW}).status_code == 200)
mo = O.get("/api/auth/me").json(); chk("its names are empty", mo["first_name"] is None and mo["username"] is None, mo)
chk("it can fill them in", O.post("/api/auth/profile", json={"first_name": "Old", "last_name": "Timer", "username": "oldtimer"}).status_code == 200)
# --- guest session has no profile
S = cl()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
