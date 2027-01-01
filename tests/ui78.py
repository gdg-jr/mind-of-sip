# V93: the version sits fixed at the bottom left of the login screen in every mode (sign in, create account, admin login), outside the form.
import subprocess, time, sys, os, tempfile
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
d = tempfile.mkdtemp(prefix="sipui")
env = dict(os.environ, SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="s" * 40, SIP_SIGNUP="open", SIP_DATA_DIR=d, SIP_PASSWORD="admin-long-password-1", ANYFUND="1")
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); time.sleep(3.5)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1300, 800), (390, 844)):
            pg = b.new_context(viewport={"width": w, "height": h}).new_page(); pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#au_email")
            for mode in ("in", "up", "shared"):
                pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#au_email")
                if mode == "up": pg.click("#au_toggle")
                if mode == "shared": pg.click("#au_shared")
                pg.wait_for_selector("#au_ver"); v = pg.inner_text("#au_ver"); bb = pg.locator("#au_ver").bounding_box()
                ok(v.startswith("V97"), f"{w}px {mode}: version shown ({v})")
                ok(bb["x"] < 30 and bb["y"] + bb["height"] > h - 30, f"{w}px {mode}: bottom left ({bb['x']:.0f},{bb['y']:.0f})")
                ok(pg.locator("form").filter(has_text=v).count() == 0, f"{w}px {mode}: not inside the form")
            if w == 1300: pg.screenshot(path="/tmp/auth_ver.png")
        b.close()
finally: srv.terminate()
print("FAILS:", bad); sys.exit(1 if bad else 0)
