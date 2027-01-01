# V93: the save / log-out notices are pop-ups over the whole screen (fixed, inside the visible area, page dimmed), and a click on the dark layer does not close them.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
env = dict(os.environ, SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="s" * 40, SIP_SIGNUP="open", SIP_DATA_DIR=d, ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_context(viewport={"width": 1200, "height": 700}).new_page()
        pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#au_email"); pg.click("#au_toggle")
        for k, v in dict(first="Gee", last="Dee", user="gdg", email="g@example.com", pw="first long password!", pw2="first long password!").items(): pg.fill("#au_" + k, v)
        pg.click("#au_go"); pg.wait_for_selector("#au_note")
        pg.fill("#au_email", "gdg"); pg.fill("#au_pw", "first long password!"); pg.click("#au_go"); pg.wait_for_selector("#f_name")
        pg.fill("#f_name", "HDFC Flexi Cap Fund Direct Growth"); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(.3)
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.click("#updateDb"); pg.wait_for_selector("#savedmodal")
        pos = pg.eval_on_selector("#savedmodal", "e => getComputedStyle(e).position")
        bb = pg.eval_on_selector("#savedmodal .modalcard", "e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, innerHeight]; }")
        ok(pos == "fixed" and bb[0] >= 0 and bb[1] <= bb[2], "Updated notice is a fixed pop-up inside the visible screen: " + str((pos, bb)))
        pg.mouse.click(5, 5); time.sleep(.2)
        ok(pg.locator("#savedmodal").count() == 1, "a click on the dark layer does not close the notice")
        pg.click("#saved_ok"); time.sleep(.2)
        ok(pg.locator("#savedmodal").count() == 0, "OK closes it")
        pg.fill("#f_name", "SBI Bluechip Fund Direct Growth"); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(.3)
        pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        pg.click("#settingsBtn"); pg.click("#logoutBtn"); pg.wait_for_selector("#logoutmodal")
        bb = pg.eval_on_selector("#logoutmodal .modalcard", "e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom, innerHeight]; }")
        ok(bb[0] >= 0 and bb[1] <= bb[2], "Unsaved-changes notice is inside the visible screen: " + str(bb))
        pg.mouse.click(5, 5); time.sleep(.2)
        ok(pg.locator("#logoutmodal").count() == 1, "a click on the dark layer does not dismiss it")
        pg.click("#logout_cancel"); time.sleep(.2)
        ok(pg.locator("#logoutmodal").count() == 0, "Cancel closes it")
finally:
    srv.terminate()
print("FAILS:", bad); sys.exit(1 if bad else 0)
