import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
import subprocess, time, sys, os
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
from playwright.sync_api import sync_playwright
env = dict(os.environ, SIP_PASSWORD="testpw-123", SIP_DATA_DIR="/tmp/sipdata43")
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8792"], cwd=_ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 800}); pg.goto("http://127.0.0.1:8792/login"); time.sleep(.5)
        ok(pg.evaluate("getComputedStyle(document.body,'::before').opacity") == "0.07", "watermark opacity 0.07")
        pg.screenshot(path="/tmp/login2.png")
        ok(pg.locator(".ver").inner_text() == "V96", "version still shown")
        m = b.new_page(viewport={"width": 390, "height": 760}); m.goto("http://127.0.0.1:8792/login"); time.sleep(.4); m.screenshot(path="/tmp/login2m.png"); ok(m.evaluate("document.documentElement.scrollWidth") <= 390, "phone fits")
        pg.fill("input[type=password]", "testpw-123"); pg.keyboard.press("Enter"); pg.wait_for_selector("h1"); ok(True, "login still works")
finally: srv.kill()
