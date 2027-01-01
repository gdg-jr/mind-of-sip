# V93: one settings (gear) button holds Account and Log out; the Actions button is the same gear; admin keeps its buttons and gets Reset password.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
env = dict(os.environ, SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="s" * 40, SIP_SIGNUP="open", SIP_DATA_DIR=d, SIP_PASSWORD="admin-long-password-1", ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
B = "http://127.0.0.1:8765/"; PW, PW2 = "first long password!", "reset by the admin 99"
def signin(pg, who, pw):
    pg.fill("#au_email", who); pg.fill("#au_pw", pw); pg.click("#au_go")
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        pg = b.new_context(viewport={"width": 1400, "height": 1000}).new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(B); pg.wait_for_selector("#au_email"); pg.click("#au_toggle")
        pg.fill("#au_first", "Gee"); pg.fill("#au_last", "Dee"); pg.fill("#au_user", "gdg"); pg.fill("#au_email", "g@example.com"); pg.fill("#au_pw", PW); pg.fill("#au_pw2", PW); pg.click("#au_go")
        pg.wait_for_selector("#au_note"); signin(pg, "gdg", PW); pg.wait_for_selector("#f_name")
        ok(pg.locator("#settingsBtn").count() == 1 and pg.locator("#settingsBtn svg").count() == 1 and pg.inner_text("#settingsBtn").strip() == "", "one gear button (symbol only) in the header")
        ok(pg.locator("#accountBtn").count() == 0 and pg.locator("#logoutBtn").count() == 0 and pg.locator("#setmenu").count() == 0, "Account and Log out are hidden until the gear is clicked")
        pg.click("#settingsBtn"); pg.wait_for_selector("#setmenu")
        ok(pg.locator("#setmenu #accountBtn").count() == 1 and pg.locator("#setmenu #logoutBtn").count() == 1, "the menu holds Account and Log out")
        pg.keyboard.press("Escape"); time.sleep(.2); ok(pg.locator("#setmenu").count() == 0, "Escape closes the menu")
        pg.click("#settingsBtn"); pg.click("h1"); time.sleep(.2); ok(pg.locator("#setmenu").count() == 0, "a click elsewhere closes it")
        pg.click("#settingsBtn"); pg.click("#accountBtn"); pg.wait_for_selector("#ac_email"); ok(pg.locator("#setmenu").count() == 0, "Account opens its window and the menu closes"); pg.keyboard.press("Escape")
        # the Actions button is the same gear
        pg.fill("#f_name", "HDFC Flexi Cap Fund Direct Growth"); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(.4)
        ab = pg.locator("#entries .actbtn").first
        ok(ab.locator("svg").count() == 1 and ab.inner_text().strip() == "" and ab.get_attribute("aria-label") == "Actions", "Actions button is the gear symbol")
        ab.click(); pg.wait_for_selector("#actmenu button"); ok("Edit" in pg.inner_text("#actmenu"), "it still opens the Actions menu")
        pg.keyboard.press("Escape")
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#logoutmodal"); pg.click("#logout_no"); pg.wait_for_selector("#au_email", timeout=15000)
        ok(True, "Log out from the menu works (asks about the unsaved line first)")
        # ---- admin ----
        pa = b.new_context().new_page(); pa.on("pageerror", lambda e: errs.append(str(e))); pa.goto(B); pa.wait_for_selector("#au_email")
        pa.evaluate("fetch('/api/auth/shared',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:'admin-long-password-1'})})"); time.sleep(.5); pa.goto(B); pa.wait_for_selector("#f_name")
        ok(pa.locator("#adminBtn").count() == 1 and pa.locator("#logoutBtn").count() == 1 and pa.locator("#settingsBtn").count() == 0, "admin header unchanged: Admin and Log out")
        pa.click("#adminBtn"); pa.wait_for_selector(".adm-row")
        row = pa.locator(".adm-row").first
        ok(row.locator(".ad-lock").count() == 1 and row.locator(".ad-reset").count() == 1 and row.locator(".ad-del").count() == 1, "row has Lock, Reset password and Delete")
        row.locator(".ad-reset").click(); pa.wait_for_selector(".ad-resetbox")
        row.locator(".ad-new").fill(PW2); row.locator(".ad-new2").fill(PW2 + "x"); row.locator(".ad-resetgo").click(); pa.wait_for_selector("#ad_msg")
        ok("do not match" in pa.inner_text("#ad_msg"), "mismatch refused: " + pa.inner_text("#ad_msg"))
        row.locator(".ad-new").fill("short"); row.locator(".ad-new2").fill("short"); row.locator(".ad-resetgo").click(); time.sleep(.6)
        ok("at least 12" in pa.inner_text("#ad_msg"), "too short refused by the server: " + pa.inner_text("#ad_msg"))
        row.locator(".ad-new").fill(PW2); row.locator(".ad-new2").fill(PW2); row.locator(".ad-resetgo").click(); time.sleep(.8)
        ok("was reset" in pa.inner_text("#ad_msg") and pa.locator(".ad-resetbox").count() == 0, "reset done, form closed: " + pa.inner_text("#ad_msg"))
        ok(PW2 not in pa.inner_text("body"), "the new password is not shown anywhere on the page")
        # the user: old password fails, new works
        signin(pg, "gdg", PW); pg.wait_for_selector("#au_err"); ok("Wrong username" in pg.inner_text("#au_err"), "old password no longer works")
        signin(pg, "gdg", PW2); pg.wait_for_selector("#f_name", timeout=15000); ok(True, "the new password works")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
finally: srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
