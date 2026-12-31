import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V93: sign-in screen defaults to username/email; 'Login as admin' is a link; the admin's Admin button opens the account list with Lock / Delete;
# a locked account cannot sign in; the pop-up windows close with a red cross.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
url = "sqlite:///" + d + "/t.db"
os.environ.update(SIP_ACCOUNTS="1", SIP_DB_URL=url, SIP_SECRET="s" * 40, SIP_DATA_DIR=d, SIP_PASSWORD="old shared password 1")
sys.path.insert(0, _ROOT)
from app import db, accounts
db.init(url); PW = "first long password!"
for n in ("alice", "bob"):
    db.create_user(f"{n}@example.com", accounts.hash_password(PW), n.title(), "Test", n)
env = dict(os.environ, SIP_SIGNUP="open", ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
B = "http://127.0.0.1:8765/"
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        pg = b.new_context(viewport={"width": 1400, "height": 1000}).new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B); pg.wait_for_selector("#au_email")
        ok(pg.locator("#au_title").inner_text() == "Sign in" and pg.locator("label:has-text('Username or email')").count() == 1, "default view: Sign in with username or email")
        ok(pg.locator(".authbg").count() == 1, "faded logo background present")
        ok(pg.locator("#au_shared").inner_text() == "Login as admin" and pg.locator("#au_toggle").count() == 1, "links: 'Login as admin' and 'Create a new account'")
        pg.click("#au_shared")
        ok(pg.locator("#au_email").count() == 0 and pg.locator("#au_title").inner_text() == "Admin login" and pg.locator("#au_go").inner_text() == "Login as admin", "admin view: password only, button 'Login as admin'")
        pg.screenshot(path="/tmp/admin_login.png")
        pg.fill("#au_pw", "wrong wrong wrong"); pg.click("#au_go"); pg.wait_for_selector("#au_err")
        ok("Wrong password" in pg.inner_text("#au_err"), "wrong admin password refused")
        pg.click("#au_signin"); ok(pg.locator("#au_email").count() == 1, "back to the normal sign-in")
        pg.click("#au_shared"); pg.fill("#au_pw", "old shared password 1"); pg.click("#au_go"); pg.wait_for_selector("#f_name", timeout=15000)
        ok(pg.locator("#adminBtn").count() == 1 and pg.locator("#logoutBtn").count() == 1 and pg.locator("#accountBtn").count() == 0 and pg.locator("#saveState").count() == 0, "admin header: Admin and Log out buttons, no Account / Hi")
        order = pg.evaluate("[...document.querySelectorAll('#adminBtn, #logoutBtn')].map(e => e.id)"); ok(order == ["adminBtn", "logoutBtn"], "Admin button sits beside Log out: " + str(order))
        pg.click("#adminBtn"); pg.wait_for_selector("#adminmodal .adm-row")
        ok(pg.locator(".adm-row").count() == 2 and pg.locator("button.ad-lock").count() == 2 and pg.locator("button.ad-del").count() == 2, "Admin window: 2 accounts, each with Lock account and Delete account")
        ok(pg.locator("button.xclose").count() == 1 and pg.inner_text("button.xclose") == "✕" and pg.get_attribute("button.xclose", "aria-label") == "Close", "red cross close button")
        ok(pg.evaluate("getComputedStyle(document.querySelector('button.xclose')).color") == "rgb(217, 48, 37)", "the cross is red")
        pg.screenshot(path="/tmp/admin_window.png")
        row = pg.locator(".adm-row[data-user='bob']"); row.locator("button.ad-lock").click(); pg.wait_for_selector(".adm-row[data-user='bob']:has-text('LOCKED')")
        ok(row.locator("button.ad-lock").inner_text() == "Unlock account", "Bob is locked; the button now says Unlock account")
        # a locked account cannot sign in (second browser)
        p2 = b.new_context().new_page(); p2.goto(B); p2.wait_for_selector("#au_email"); p2.fill("#au_email", "bob"); p2.fill("#au_pw", PW); p2.click("#au_go"); p2.wait_for_selector("#au_err")
        ok("locked" in p2.inner_text("#au_err"), "locked account: " + p2.inner_text("#au_err"))
        row.locator("button.ad-lock").click(); pg.wait_for_selector(".adm-row[data-user='bob']:not(:has-text('LOCKED'))")
        p2.click("#au_go"); p2.wait_for_selector("#f_name", timeout=15000); ok(True, "after Unlock account Bob can sign in")
        # delete
        pg.once("dialog", lambda dlg: dlg.dismiss()); pg.locator(".adm-row[data-user='alice'] button.ad-del").click(); time.sleep(.5)
        ok(pg.locator(".adm-row").count() == 2, "Delete account asks first; Cancel keeps the account")
        pg.once("dialog", lambda dlg: dlg.accept()); pg.locator(".adm-row[data-user='alice'] button.ad-del").click(); pg.wait_for_function("document.querySelectorAll('.adm-row').length === 1")
        ok(pg.locator(".adm-row[data-user='alice']").count() == 0, "Alice deleted")
        pg.click("button.xclose"); time.sleep(.3); ok(pg.locator("#adminmodal").count() == 0, "the red cross closes the window")
        # the other pop-ups use the same cross
        pg.click("text=Guide"); pg.wait_for_selector("#guidemodal"); ok(pg.locator("#guidemodal button.xclose").count() == 1 and pg.locator("#guidemodal button:has-text('Close')").count() == 0, "Guide window: red cross instead of the Close word")
        pg.click("#guidemodal button.xclose")
        pg.click("#logoutBtn"); pg.wait_for_selector("#au_email", timeout=15000); ok(True, "admin logs out")
        # ordinary account: no admin button, 403 on /api/admin
        pg.fill("#au_email", "alice"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#au_err")
        ok("Wrong username" in pg.inner_text("#au_err"), "deleted account cannot sign in")
        ok(p2.locator("#adminBtn").count() == 0 and p2.evaluate("fetch('/api/admin/users').then(r => r.status)") == 403, "a normal account has no Admin button and gets 403 from /api/admin")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
finally: srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
