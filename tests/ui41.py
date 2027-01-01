import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
import subprocess, time, sys, os
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
from playwright.sync_api import sync_playwright
env = dict(os.environ, SIP_PASSWORD="testpw-123", SIP_DATA_DIR="/tmp/sipdata41")
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8791"], cwd=_ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1200, "height": 800}); pg.goto("http://127.0.0.1:8791/login")
        v = pg.locator(".ver"); ok(v.inner_text() == "V95", "login page shows V95: " + v.inner_text())
        bb = v.bounding_box(); print(bb); ok(bb["x"] < 30 and bb["y"] > 700, "bottom-left corner")
        pg.screenshot(path="/tmp/login.png")
        m = b.new_page(viewport={"width": 390, "height": 700}); m.goto("http://127.0.0.1:8791/login"); ok(m.locator(".ver").is_visible() and m.evaluate("document.documentElement.scrollWidth") <= 390, "phone ok")
        pg.fill("input[type=password]", "testpw-123"); pg.keyboard.press("Enter"); pg.wait_for_selector("h1"); ok(pg.inner_text("#verLabel") == "V95", "main page V94")
finally: srv.kill()
