import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
"""V76 backend tests: accounts, sessions, saved list, limits. Uses a throw-away SQLite file; run: python3 test_accounts.py"""
import os, sys, tempfile, time, subprocess, json
d = tempfile.mkdtemp(prefix="sipacc")
os.environ.update(SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="x" * 40, SIP_DATA_DIR=d, SIP_SIGNUP="closed")
sys.path.insert(0, _ROOT); sys.path.insert(0, _HERE)
import mockdata; mockdata.install()
from fastapi.testclient import TestClient
import jwt as pyjwt
from app import accounts, db
from app.main import app

bad = 0
def chk(name, cond, extra=""):
    global bad
    if not cond: bad += 1
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(extra)) if (extra and not cond) else ""))

# V77: sign-up now needs first name, last name and username as well; the username is made from the part of the email before the '@'
def su(email, pw):
    local = "".join(ch for ch in email.split("@")[0].lower() if ch.isalnum()) or "x"
    return {"first_name": "Test", "last_name": "User", "username": local + "user", "email": email, "password": pw}
def client(): return TestClient(app, base_url="http://testserver")
A, B = client(), client()
PW = "correct horse battery"
E1 = {"id": "a1", "kind": "sip", "fund_name": "HDFC Flexi Cap Direct Growth", "start_year": 2021, "start_month": 1, "day_of_month": 5, "amount": 1000}
E2 = dict(E1, id="a2", fund_name="SBI Bluechip", amount=2500)

# --- config and the gate
c = A.get("/api/config").json()
chk("config says accounts", c["accounts"] is True and c["hosted"] is True and c["signup"] is False, c)
chk("page itself is public", A.get("/").status_code in (200, 503))
chk("calculate needs login", A.post("/api/calculate", json=[E1]).status_code == 401)
chk("list needs login", A.get("/api/list").status_code == 401)
chk("me is 401 when signed out", A.get("/api/auth/me").status_code == 401)
chk("old /login goes to /", A.get("/login", follow_redirects=False).headers.get("location") == "/")
chk("security headers", A.get("/api/config").headers.get("x-frame-options") == "DENY")

# --- sign-up
r = A.post("/api/auth/signup", json=su("g@example.com", PW))
chk("signup closed refused", r.status_code == 403, r.text)
os.environ["SIP_SIGNUP"] = "open"
chk("config shows signup open", A.get("/api/config").json()["signup"] is True)
for em, pw, code in [("notanemail", PW, 400), ("a@b", PW, 400), ("g@example.com", "abc", 400), ("g@example.com", "x" * 201, 400)]:
    chk(f"bad signup {em!r}/{len(pw)}", A.post("/api/auth/signup", json=su(em, pw)).status_code == code)
r = A.post("/api/auth/signup", json=su("  G@Example.com ", PW))
chk("signup works, email lower-cased", r.status_code == 200 and r.json()["email"] == "g@example.com", r.text)
chk("V78: sign-up does NOT sign in", "set-cookie" not in r.headers and A.get("/api/auth/me").status_code == 401)
r = A.post("/api/auth/login", json={"login": "g@example.com", "password": PW})
sc = r.headers.get("set-cookie", "").lower()
chk("cookie is HttpOnly + SameSite=lax", "httponly" in sc and "samesite=lax" in sc, sc)
chk("me works now", A.get("/api/auth/me").json()["email"] == "g@example.com")
chk("calculate no longer 401", A.post("/api/calculate", json=[E1]).status_code != 401)
r = client().post("/api/auth/signup", json=su("G@example.com", PW))
chk("duplicate email 409", r.status_code == 409, r.text)
chk("password stored hashed", db.get_by_email("g@example.com").pw_hash.startswith("scrypt$") and PW not in db.get_by_email("g@example.com").pw_hash)

# --- the saved list
j = A.get("/api/list").json()
chk("new list is empty, version 0", j == {"version": 0, "entries": []}, j)
r = A.put("/api/list", json={"version": 0, "entries": [E1, E2]})
chk("save list", r.status_code == 200 and r.json()["version"] == 1, r.text)
j = A.get("/api/list").json()
chk("list comes back in order", j["version"] == 1 and [e["id"] for e in j["entries"]] == ["a1", "a2"] and j["entries"][1]["amount"] == 2500, j)
r = A.put("/api/list", json={"version": 0, "entries": [E1]})
chk("stale version -> 409 with current version", r.status_code == 409 and r.json()["version"] == 1, r.text)
chk("list unchanged after the conflict", len(A.get("/api/list").json()["entries"]) == 2)
r = A.put("/api/list", json={"version": 1, "entries": [E1, {"id": "z"}]})
chk("invalid line -> 422, nothing saved", r.status_code == 422 and A.get("/api/list").json()["version"] == 1, r.text)
os.environ["SIP_MAX_ENTRIES"] = "2"
r = A.put("/api/list", json={"version": 1, "entries": [E1, E2, dict(E1, id="a3")]})
chk("too many lines -> 400", r.status_code == 400, r.text)
del os.environ["SIP_MAX_ENTRIES"]
r = A.put("/api/list", json={"version": 1, "entries": [E2]})
chk("replace list (removes the old rows)", r.status_code == 200 and [e["id"] for e in A.get("/api/list").json()["entries"]] == ["a2"])
chk("save empty list", A.put("/api/list", json={"version": 2, "entries": []}).status_code == 200 and A.get("/api/list").json()["entries"] == [])
chk("bad body -> 422", A.put("/api/list", json={"entries": []}).status_code == 422)
A.put("/api/list", json={"version": 3, "entries": [E1, E2]})

# --- a second account sees only its own list
r = B.post("/api/auth/signup", json=su("b@example.com", PW + "2")); B.post("/api/auth/login", json={"login": "b@example.com", "password": PW + "2"})
chk("second account created", r.status_code == 200)
chk("second account has an empty list", B.get("/api/list").json()["entries"] == [])
B.put("/api/list", json={"version": 0, "entries": [dict(E1, id="b1")]})
chk("lists are separate", [e["id"] for e in A.get("/api/list").json()["entries"]] == ["a1", "a2"] and [e["id"] for e in B.get("/api/list").json()["entries"]] == ["b1"])

# --- logout / login / wrong passwords
A.post("/api/auth/logout")
chk("logout ends the session", A.get("/api/auth/me").status_code == 401)
accounts.LIMIT.hits.clear()
chk("wrong password 401", A.post("/api/auth/login", json={"email": "g@example.com", "password": "nope-nope-nope-1"}).status_code == 401)
chk("unknown email 401, same message", A.post("/api/auth/login", json={"email": "x@example.com", "password": PW}).json()["detail"] == "Wrong username, email or password.")
r = A.post("/api/auth/login", json={"email": "G@example.com", "password": PW})
chk("login works", r.status_code == 200 and A.get("/api/auth/me").status_code == 200, r.text)
chk("list is still there after login", len(A.get("/api/list").json()["entries"]) == 2)
accounts.LIMIT.hits.clear()
codes = [client().post("/api/auth/login", json={"email": "g@example.com", "password": "wrongwrongwrong"}).status_code for _ in range(6)]
chk("5 wrong tries then 429", codes == [401] * 5 + [429], codes)
chk("right password also waits while locked", client().post("/api/auth/login", json={"email": "g@example.com", "password": PW}).status_code == 429)
accounts.LIMIT.hits.clear()

# --- tokens
uid = db.get_by_email("g@example.com").id
def tok(**kw):
    p = {"sub": str(uid), "pv": 1, "exp": int(time.time()) + 600}; p.update(kw); return p
def with_cookie(t):
    cl = client(); cl.cookies.set(accounts.COOKIE, t); return cl.get("/api/auth/me").status_code
chk("valid token accepted", with_cookie(pyjwt.encode(tok(), accounts.SECRET, algorithm="HS256")) == 200)
chk("expired token rejected", with_cookie(pyjwt.encode(tok(exp=int(time.time()) - 5), accounts.SECRET, algorithm="HS256")) == 401)
chk("wrong key rejected", with_cookie(pyjwt.encode(tok(), "other-key" * 5, algorithm="HS256")) == 401)
chk("alg none rejected", with_cookie(pyjwt.encode(tok(), None, algorithm="none")) == 401)
chk("old password counter rejected", with_cookie(pyjwt.encode(tok(pv=99), accounts.SECRET, algorithm="HS256")) == 401)
chk("garbage cookie rejected", with_cookie("a.b.c") == 401 and with_cookie("123.abc") == 401)

# --- change password signs the other browsers out
C = client(); C.post("/api/auth/login", json={"email": "g@example.com", "password": PW})
chk("second browser signed in", C.get("/api/auth/me").status_code == 200)
r = A.post("/api/auth/password", json={"current": "wrong-wrong-wrong", "new": "brand new passphrase"})
chk("change: wrong current refused", r.status_code == 400)
chk("change: short new refused", A.post("/api/auth/password", json={"current": PW, "new": "abc"}).status_code == 400)
chk("change: same password refused", A.post("/api/auth/password", json={"current": PW, "new": PW}).status_code == 400)
r = A.post("/api/auth/password", json={"current": PW, "new": "brand new passphrase"})
chk("change works", r.status_code == 200, r.text)
chk("this browser stays signed in", A.get("/api/auth/me").status_code == 200)
chk("other browser signed out", C.get("/api/auth/me").status_code == 401)
chk("old password no longer works", client().post("/api/auth/login", json={"email": "g@example.com", "password": PW}).status_code == 401)
chk("new password works", client().post("/api/auth/login", json={"email": "g@example.com", "password": "brand new passphrase"}).status_code == 200)

# --- sign-up limits
accounts.LIMIT.hits.clear()
os.environ["SIP_MAX_USERS"] = "2"
r = client().post("/api/auth/signup", json=su("c@example.com", PW))
chk("account cap reached -> 403", r.status_code == 403, r.text)
del os.environ["SIP_MAX_USERS"]
accounts.LIMIT.hits.clear()
codes = [client().post("/api/auth/signup", json=su(f"u{i}@example.com", PW)).status_code for i in range(7)]
chk("sign-ups per address limited (5 then 429)", codes == [200] * 5 + [429, 429], codes)
accounts.LIMIT.hits.clear()

# --- V98: 4 characters is the shortest password (3 is refused above), and the wrong-password limit still holds for such an account
chk("V98: sign-up with 4 characters", client().post("/api/auth/signup", json=su("pin@example.com", "73a1")).status_code == 200)
P = client(); chk("V98: sign-in with 4 characters", P.post("/api/auth/login", json={"login": "pin@example.com", "password": "73a1"}).status_code == 200)
chk("V98: change to another 4-character password", P.post("/api/auth/password", json={"current": "73a1", "new": "82b2"}).status_code == 200)
codes = [client().post("/api/auth/login", json={"login": "pin@example.com", "password": f"000{i}"}).status_code for i in range(6)]
chk("V98: short password: 5 wrong tries, then wait", codes == [401] * 5 + [429], codes)
chk("V98: and the right one waits too", client().post("/api/auth/login", json={"login": "pin@example.com", "password": "82b2"}).status_code == 429)
accounts.LIMIT.hits.clear()

# --- account deletion is the admin's job now (V78): the old self-service call is gone
chk("no self-service delete-account any more", B.post("/api/auth/delete-account", json={"password": PW + "2"}).status_code in (404, 405))
bid = db.get_by_email("b@example.com").id
db.delete_user(bid)
chk("deleted account can not sign in", client().post("/api/auth/login", json={"email": "b@example.com", "password": PW + "2"}).status_code == 401)
chk("its rows are gone", all(row[1] != "b@example.com" for row in db.all_users()))
with db.session() as s:
    from sqlalchemy import select, func
    chk("no orphan list rows", s.scalar(select(func.count()).select_from(db.SipRow).where(db.SipRow.data.like('%"b1"%'))) == 0)

# --- too-large request
r = A.post("/api/calculate", content=b"x", headers={"content-length": str(accounts.MAX_BODY + 1), "content-type": "application/json"})
chk("huge body refused", r.status_code == 413, r.status_code)

# --- accounts mode OFF: nothing changes (separate process, no env)
env = {k: v for k, v in os.environ.items() if not k.startswith("SIP_")}
code = ("import sys;sys.path.insert(0," + repr(_HERE) + ");sys.path.insert(0," + repr(_ROOT) + ");import mockdata;mockdata.install();"
        "from fastapi.testclient import TestClient;from app.main import app;import sys as s;c=TestClient(app);j=c.get('/api/config').json();"
        "print(j['accounts'],j['hosted'],c.get('/api/list').status_code,c.post('/api/auth/login',json={}).status_code,'app.accounts' in s.modules,'sqlalchemy' in s.modules)")
out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env).stdout.strip()
chk("accounts off: no accounts, no db modules loaded, no list routes", out == "False False 404 404 False False", out)

print("FAILURES:", bad)
sys.exit(1 if bad else 0)
