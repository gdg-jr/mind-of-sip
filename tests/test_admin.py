import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
"""V78 backend tests: 'Login as admin' (the shared password), the /api/admin/ calls, lock / unlock / delete, sign-up no longer signs in."""
import os, sys, tempfile
d = tempfile.mkdtemp(prefix="sipadm")
os.environ.update(SIP_ACCOUNTS="1", SIP_PASSWORD="shared pass 12345", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="x" * 40, SIP_DATA_DIR=d, SIP_SIGNUP="open")
sys.path.insert(0, _ROOT); sys.path.insert(0, _HERE)
import mockdata; mockdata.install()
from fastapi.testclient import TestClient
import jwt as pyjwt
from app import accounts, auth, db
from app.main import app
bad = 0
def chk(n, c, x=""):
    global bad; bad += (not c); print(("ok   " if c else "FAIL ") + n + ((" :: " + str(x)) if (x and not c) else ""))
def cl(): return TestClient(app, base_url="http://testserver")
PW = "correct horse battery"
def person(n): return {"first_name": "P" + n, "last_name": "Q", "username": "user" + n, "email": f"u{n}@example.com", "password": PW}
def join(n):
    c = cl(); r = c.post("/api/auth/signup", json=person(n)); assert r.status_code == 200, r.text
    chk(f"sign-up {n} does not sign in", c.get("/api/auth/me").status_code == 401)
    r = c.post("/api/auth/login", json={"login": f"user{n}", "password": PW}); assert r.status_code == 200, r.text
    return c
chk("config: admin login available", cl().get("/api/config").json().get("shared") is True)
# --- admin login
A = cl()
chk("wrong admin password 401", A.post("/api/auth/shared", json={"password": "nope"}).status_code == 401)
chk("right admin password 200", A.post("/api/auth/shared", json={"password": "shared pass 12345"}).status_code == 200)
chk("me = admin", A.get("/api/auth/me").json().get("admin") is True and A.get("/api/auth/me").json()["email"] is None)
chk("admin has no list / profile / password change", all(A.request(m, u, json={}).status_code == 403 for m, u in (("GET", "/api/list"), ("PUT", "/api/list"), ("POST", "/api/auth/profile"), ("POST", "/api/auth/password"))))
chk("admin can calculate", A.post("/api/calculate", json=[]).status_code != 401)
# --- who may use /api/admin
U1, U2, U3 = join("1"), join("2"), join("3")
chk("signed-out: 401 on /api/admin", cl().get("/api/admin/users").status_code == 401)
chk("normal account: 403 on /api/admin", U1.get("/api/admin/users").status_code == 403 and U1.post("/api/admin/users/2/lock", json={"locked": True}).status_code == 403 and U1.delete("/api/admin/users/2").status_code == 403)
r = A.get("/api/admin/users"); us = r.json()["users"]
chk("admin sees the 3 accounts", r.status_code == 200 and [u["username"] for u in us] == ["user1", "user2", "user3"], us)
chk("no hashes in the list", "pw_hash" not in r.text and "scrypt" not in r.text)
chk("fields present", set(us[0]) >= {"id", "username", "first_name", "last_name", "email", "is_locked", "created_at", "last_login", "lines"} and us[0]["is_locked"] is False)
uid2 = [u["id"] for u in us if u["username"] == "user2"][0]
# --- lock / unlock
chk("lock user2", A.post(f"/api/admin/users/{uid2}/lock", json={"locked": True}).status_code == 200)
chk("locked: its open browser is signed out at once", U2.get("/api/auth/me").status_code == 401)
r = cl().post("/api/auth/login", json={"login": "user2", "password": PW}); chk("locked: right password -> 403 'locked'", r.status_code == 403 and "locked" in r.json()["detail"], r.text)
r = cl().post("/api/auth/login", json={"login": "user2", "password": "wrong-wrong-wrong"}); chk("locked: wrong password -> plain 401 (does not reveal the lock)", r.status_code == 401, r.text)
chk("admin list shows it locked", [u["is_locked"] for u in A.get("/api/admin/users").json()["users"]] == [False, True, False])
chk("others unaffected", U1.get("/api/auth/me").status_code == 200 and U3.get("/api/auth/me").status_code == 200)
chk("unlock user2", A.post(f"/api/admin/users/{uid2}/lock", json={"locked": False}).status_code == 200)
chk("unlocked: can sign in again", cl().post("/api/auth/login", json={"login": "user2", "password": PW}).status_code == 200)
chk("lock of an unknown account -> 404", A.post("/api/admin/users/9999/lock", json={"locked": True}).status_code == 404)
chk("bad lock body -> 422", A.post(f"/api/admin/users/{uid2}/lock", json={}).status_code == 422)
# --- V85: reset password (admin only)
uid1 = [u["id"] for u in A.get("/api/admin/users").json()["users"] if u["username"] == "user1"][0]
chk("reset: normal account gets 403", U1.post(f"/api/admin/users/{uid1}/password", json={"new": "another long password"}).status_code == 403)
chk("reset: too short -> 400", A.post(f"/api/admin/users/{uid1}/password", json={"new": "abc"}).status_code == 400)
chk("reset: unknown account -> 404", A.post("/api/admin/users/9999/password", json={"new": "another long password"}).status_code == 404)
chk("reset: ok", A.post(f"/api/admin/users/{uid1}/password", json={"new": "another long password"}).status_code == 200)
chk("reset: the user's open session is ended", U1.get("/api/auth/me").status_code == 401)
chk("reset: old password refused", cl().post("/api/auth/login", json={"login": "user1", "password": PW}).status_code == 401)
U1 = cl()
chk("reset: new password signs in", U1.post("/api/auth/login", json={"login": "user1", "password": "another long password"}).status_code == 200)
chk("V98: reset to a 4-character password", A.post(f"/api/admin/users/{uid1}/password", json={"new": "73a1"}).status_code == 200)
U1 = cl(); chk("V98: it signs in", U1.post("/api/auth/login", json={"login": "user1", "password": "73a1"}).status_code == 200)
# --- delete
uid3 = [u["id"] for u in A.get("/api/admin/users").json()["users"] if u["username"] == "user3"][0]
U3.put("/api/list", json={"version": 0, "entries": [{"id": "z1", "kind": "sip", "fund_name": "X", "start_year": 2021, "start_month": 1, "day_of_month": 5, "amount": 1000}]})
chk("delete user3", A.delete(f"/api/admin/users/{uid3}").status_code == 200)
chk("deleted: gone from the list, cannot sign in, session ended", [u["username"] for u in A.get("/api/admin/users").json()["users"]] == ["user1", "user2"]
    and cl().post("/api/auth/login", json={"login": "user3", "password": PW}).status_code == 401 and U3.get("/api/auth/me").status_code == 401)
with db.session() as s:
    from sqlalchemy import select, func
    chk("its list rows are gone too", s.scalar(select(func.count()).select_from(db.SipRow).where(db.SipRow.user_id == uid3)) == 0)
chk("delete of an unknown account -> 404", A.delete("/api/admin/users/9999").status_code == 404)
chk("the old self-service delete is gone", U1.post("/api/auth/delete-account", json={"password": PW}).status_code in (404, 405))
# --- admin session safety
tok = A.cookies.get("sip_session")
forged = pyjwt.encode({"sub": "0", "g": 1, "gv": "", "exp": 9999999999}, "wrong" * 10, algorithm="HS256")
F = cl(); F.cookies.set("sip_session", forged); chk("forged admin token refused", F.get("/api/admin/users").status_code == 401)
auth._save("brand new shared password")
chk("admin session ends when the shared password changes", A.get("/api/admin/users").status_code == 401)
chk("account holders still signed in", U1.get("/api/auth/me").status_code == 200)
chk("old admin password refused, new one works", cl().post("/api/auth/shared", json={"password": "shared pass 12345"}).status_code == 401 and cl().post("/api/auth/shared", json={"password": "brand new shared password"}).status_code == 200)
D = cl(); codes = [D.post("/api/auth/shared", json={"password": "bad%d" % i}).status_code for i in range(22)]
chk("admin login limited after 20 wrong tries", codes[-1] == 429 and codes[0] == 401, codes[-3:])
print("FAILURES:", bad); sys.exit(1 if bad else 0)
