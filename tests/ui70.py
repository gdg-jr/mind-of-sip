import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V77: sign-up asks first name, last name, username, email, password; sign-in takes username OR email; header says 'Hi, <first name>';
# an account made before V77 (no names) fills them in from the Account window.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
url = "sqlite:///" + d + "/t.db"
os.environ.update(SIP_ACCOUNTS="1", SIP_DB_URL=url, SIP_SECRET="s" * 40, SIP_DATA_DIR=d)
sys.path.insert(0, _ROOT)
from app import db, accounts
db.init(url); PW = "first long password!"
db.create_user("old@example.com", accounts.hash_password(PW))          # an account from before V77
env = dict(os.environ, SIP_SIGNUP="open", ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
B = "http://127.0.0.1:8765/"
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        pg = b.new_context(viewport={"width": 1400, "height": 1000}).new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B); pg.wait_for_selector("#au_email")
        ok(pg.locator("label:has-text('Username or email')").count() == 1 and pg.get_attribute("#au_email", "type") == "text", "sign-in has ONE field 'Username or email'")
        pg.click("#au_toggle")
        ok(all(pg.locator(i).count() == 1 for i in ("#au_first", "#au_last", "#au_user", "#au_email", "#au_pw", "#au_pw2")), "sign-up asks first name, last name, username, email, password (twice)")
        pg.screenshot(path="/tmp/signup_v77.png")
        pg.fill("#au_first", "Gee"); pg.fill("#au_last", "Dee"); pg.fill("#au_user", "a b"); pg.fill("#au_email", "g@example.com"); pg.fill("#au_pw", PW); pg.fill("#au_pw2", PW); pg.click("#au_go")
        ok("username needs 3 to 30" in pg.inner_text("#au_err"), "bad username refused on the page")
        pg.fill("#au_user", "Gdg"); pg.click("#au_go"); pg.wait_for_selector("#au_note", timeout=15000)
        pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name", timeout=15000)
        ok(pg.inner_text("#saveState") == "Hi, Gee", "after sign-up the header says 'Hi, Gee' instead of 'Saved'")
        pg.click("#settingsBtn"); pg.click("#accountBtn"); pg.wait_for_selector("#ac_email"); pg.click("summary:has-text('Your name and username')"); pg.wait_for_selector("#ac_first")
        ok(pg.input_value("#ac_first") == "Gee" and pg.input_value("#ac_user") == "gdg", "Account window shows the name and the lower-case username")
        pg.fill("#ac_first", "Gita"); pg.click("#ac_pfgo"); pg.wait_for_selector("#ac_pfmsg")
        ok(pg.inner_text("#ac_pfmsg") == "Saved.", "name changed in the Account window")
        pg.keyboard.press("Escape"); time.sleep(.3)
        ok(pg.inner_text("#saveState") == "Hi, Gita", "header follows the change without a reload")
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#au_email")
        for ident, label in (("gdg", "username"), ("GDG", "username in capitals"), ("g@example.com", "email")):
            pg.fill("#au_email", ident); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name", timeout=15000)
            ok(pg.inner_text("#saveState") == "Hi, Gita", f"sign in with {label}")
            pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#au_email")
        pg.fill("#au_email", "gdg"); pg.fill("#au_pw", "wrong wrong wrong"); pg.click("#au_go"); pg.wait_for_selector("#au_err")
        ok("Wrong username, email or password" in pg.inner_text("#au_err"), "wrong password message")
        # duplicate username at sign-up
        pg.click("#au_toggle"); pg.fill("#au_first", "X"); pg.fill("#au_last", "Y"); pg.fill("#au_user", "GDG"); pg.fill("#au_email", "x@example.com"); pg.fill("#au_pw", PW); pg.fill("#au_pw2", PW); pg.click("#au_go"); pg.wait_for_selector("#au_err")
        ok("username is already taken" in pg.inner_text("#au_err"), "taken username refused: " + pg.inner_text("#au_err"))
        # an account from before V77
        pg.click("#au_signin"); pg.fill("#au_email", "old@example.com"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name", timeout=15000)
        ok(pg.inner_text("#saveState") == "Hi, there", "account without a name: 'Hi, there'")
        pg.click("#settingsBtn"); pg.click("#accountBtn"); pg.wait_for_selector("#ac_missing"); pg.click("summary:has-text('Your name and username')"); pg.wait_for_selector("#ac_first")
        ok("add your name and a username" in pg.inner_text("#acctmodal").lower(), "Account window asks to add the name and username")
        pg.fill("#ac_first", "Old"); pg.fill("#ac_last", "Timer"); pg.fill("#ac_user", "oldtimer"); pg.click("#ac_pfgo"); pg.wait_for_selector("#ac_pfmsg")
        pg.keyboard.press("Escape"); time.sleep(.3)
        ok(pg.inner_text("#saveState") == "Hi, Old", "after filling it in: 'Hi, Old'")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
finally: srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
