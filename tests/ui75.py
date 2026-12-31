# V92: browser tab title: "<first name>'s portfolio" for an account, "mindOfSIP admin" for the admin, "Mind of SIP" elsewhere.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
env = dict(os.environ, SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="s" * 40, SIP_SIGNUP="open", SIP_DATA_DIR=d, SIP_PASSWORD="admin-long-password-1", ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
B = "http://127.0.0.1:8765/"; PW = "first long password!"
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(); pg.goto(B); pg.wait_for_selector("#au_email")
        ok(pg.title() == "Mind of SIP", "sign-in screen: " + pg.title())
        pg.click("#au_toggle"); pg.fill("#au_first", "Gee"); pg.fill("#au_last", "Dee"); pg.fill("#au_user", "gdg"); pg.fill("#au_email", "g@example.com"); pg.fill("#au_pw", PW); pg.fill("#au_pw2", PW); pg.click("#au_go")
        pg.wait_for_selector("#au_note"); pg.fill("#au_pw", PW); pg.click("#au_go"); pg.wait_for_selector("#f_name")
        ok(pg.title() == "Gee's portfolio", "account: " + pg.title())
        pg.click("#settingsBtn"); pg.click("#accountBtn"); pg.wait_for_selector("#ac_email")
        b.close()
        b = p.chromium.launch(); pg = b.new_page(); pg.goto(B); pg.wait_for_selector("#au_email")
        pg.evaluate("fetch('/api/auth/shared',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:'admin-long-password-1'})})"); time.sleep(.5); pg.goto(B); pg.wait_for_selector("#f_name")
        ok(pg.title() == "mindOfSIP admin", "admin: " + pg.title())
        b.close()
finally: srv.terminate()
print("FAILS:", bad)
