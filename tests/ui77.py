# V93: phone (portrait): the row number is shown on every card (blinks green when unsaved), the gear sits top right, nothing is wider than the screen.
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
        b = p.chromium.launch()
        for w in (360, 390, 430):
            pg = b.new_context(viewport={"width": w, "height": 800}, is_mobile=True, has_touch=True).new_page()
            pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#au_email")
            if w == 360:
                pg.click("#au_toggle")
                for k, v in dict(first="Gee", last="Dee", user="gdg", email="g@example.com", pw="first long password!", pw2="first long password!").items(): pg.fill("#au_" + k, v)
                pg.click("#au_go"); pg.wait_for_selector("#au_note")
            pg.fill("#au_email", "gdg"); pg.fill("#au_pw", "first long password!"); pg.click("#au_go"); pg.wait_for_selector("#f_name")
            if w == 360:
                for n in ["HDFC Flexi Cap Fund Direct Growth", "SBI Bluechip Fund Direct Growth"]:
                    pg.fill("#f_name", n); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(.2)
                pg.click("#updateDb"); pg.wait_for_selector("#savedmodal"); pg.click("#saved_ok")
                pg.fill("#f_name", "Axis Bluechip Fund Direct Growth"); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(.3)
                pg.reload(); pg.wait_for_selector("#f_name")
            nums = pg.locator("#entries td.num")
            ok(nums.count() >= 1 and all(nums.nth(i).is_visible() for i in range(nums.count())), f"{w}px: row numbers visible ({nums.count()})")
            ok(pg.evaluate("document.documentElement.scrollWidth") <= w, f"{w}px: no sideways scroll")
            r = pg.evaluate("(() => { const b = document.querySelector('#settingsBtn').getBoundingClientRect(); return b.right })()")
            ok(r <= w, f"{w}px: gear inside the screen ({r:.0f})")
            g = pg.locator("#entries tbody tr").first
            ok(g.locator("td.act button").bounding_box()["y"] < g.locator("td.f").first.bounding_box()["y"], f"{w}px: gear on the top row of the card")
            if w == 360:
                pg.fill("#f_name", "Kotak Flexicap Fund Direct Growth"); pg.fill("#f_amt", "5000"); pg.get_by_role("button", name="Add SIP", exact=True).click(); time.sleep(.3)
                ok(pg.locator("#entries td.num .live").count() == 1 and pg.locator("#entries td.num .live").is_visible(), "an unsaved line's number blinks on the phone card")
        b.close()
finally: srv.terminate()
print("FAILS:", bad); sys.exit(1 if bad else 0)
