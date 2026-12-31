import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
"""V77: the empty tables and users.username. Upgrading a V76-shaped database must keep every account and list; nothing may use the new tables yet."""
import os, sys, tempfile, sqlite3
d = tempfile.mkdtemp(prefix="sipv77")
path = d + "/old.db"
# A database exactly as V76 made it: users WITHOUT username, and sip_rows with data.
c = sqlite3.connect(path)
c.executescript("""
CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email VARCHAR(254) NOT NULL UNIQUE, pw_hash VARCHAR(300) NOT NULL, pw_version INTEGER NOT NULL, list_version INTEGER NOT NULL, created_at DATETIME NOT NULL, last_login DATETIME);
CREATE TABLE sip_rows (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, position INTEGER NOT NULL, data TEXT NOT NULL);
CREATE INDEX ix_sip_rows_user_pos ON sip_rows (user_id, position);
INSERT INTO users (email, pw_hash, pw_version, list_version, created_at) VALUES ('g@example.com', 'scrypt$x', 1, 3, '2026-12-26 10:00:00');
INSERT INTO sip_rows (user_id, position, data) VALUES (1, 0, '{"id": "a1", "fund_name": "HDFC"}');
""")
c.commit(); c.close()
os.environ.update(SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + path, SIP_SECRET="x" * 40, SIP_DATA_DIR=d)
sys.path.insert(0, _ROOT)
from app import db
bad = 0
def chk(n, ok, x=""):
    global bad; bad += (not ok); print(("ok   " if ok else "FAIL ") + n + ((" :: " + str(x)) if (x and not ok) else ""))
from sqlalchemy import inspect
db.init()
insp = inspect(db._engine)
tabs = set(insp.get_table_names())
want = {"users", "sip_rows", "funds", "fund_name_history", "sip_entries", "sip_pauses", "sip_redemptions", "sip_moves", "monthly_investment_records"}
chk("all tables exist", want <= tabs, want - tabs)
chk("users.username added", {"username", "first_name", "last_name"} <= {c["name"] for c in insp.get_columns("users")})
chk("username index is unique", any(i["name"] == "ux_users_username" and i["unique"] for i in insp.get_indexes("users")), insp.get_indexes("users"))
u = db.get_by_email("g@example.com")
chk("existing account intact, unlocked", u is not None and u.list_version == 3 and u.username is None and u.first_name is None and u.is_locked is False)
chk("V78: users.is_locked added", "is_locked" in {c["name"] for c in insp.get_columns("users")})
v, rows = db.load_list(u.id)
chk("existing list intact", v == 3 and rows == [{"id": "a1", "fund_name": "HDFC"}], rows)
from sqlalchemy import text
with db.session() as s:
    for t in ["funds", "fund_name_history", "sip_entries", "sip_pauses", "sip_redemptions", "sip_moves", "monthly_investment_records"]:
        n = s.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
        chk(f"{t} is empty", n == 0, n)
# starting again changes nothing and raises nothing
db.init(); chk("second start is harmless", db.get_by_email("g@example.com").list_version == 3)
# many NULL usernames are fine, a repeated real one is not
u2 = db.create_user("h@example.com", "scrypt$y"); chk("second account without username", u2 is not None)
from sqlalchemy.exc import IntegrityError
with db.session() as s:
    s.execute(text("UPDATE users SET username='gdg' WHERE email='g@example.com'"))
try:
    with db.session() as s:
        s.execute(text("UPDATE users SET username='gdg' WHERE email='h@example.com'"))
    chk("duplicate username refused", False)
except IntegrityError:
    chk("duplicate username refused", True)
# save / load / delete still work as in V76
v2 = db.save_list(u.id, 3, [{"id": "b1"}]); chk("save and load as before", db.load_list(u.id) == (v2, [{"id": "b1"}]))
db.delete_user(u.id); chk("delete account as before", db.get_by_email("g@example.com") is None)
# a brand-new database gets everything in one go
db.init("sqlite:///" + d + "/new.db"); i2 = inspect(db._engine)
chk("fresh database has all tables and username", want <= set(i2.get_table_names()) and "username" in {c["name"] for c in i2.get_columns("users")})
print("FAILURES:", bad); sys.exit(1 if bad else 0)
