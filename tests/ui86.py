import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__))   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V97: Market Holidays window: 2027 is shown as official, 2028 with the red "Tentative" line.
import subprocess, sys, time
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, _os.path.join(_HERE, "serve_mock.py")], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_context(viewport={"width": 1100, "height": 1150}).new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8765/"); pg.get_by_role("button", name="Market Holidays", exact=True).click()
        for y, first, rows in (("2027", "26 Jan 2027", 19), ("2028", "26 Jan 2028", 18)):
            pg.wait_for_selector("#hol_year"); pg.select_option("#hol_year", y)
            pg.locator("#hol_body td", has_text=first).wait_for()
            t = pg.inner_text("#hol_body"); n = pg.locator("#hol_body tbody tr").count(); tent = pg.locator("#hol_body p.neg").count()
            ok(n == rows, f"{y}: {n} holidays")
            if y == "2027": ok(tent == 0 and "*" not in t and "NSE/CMTR/78111" in t, "2027: no Tentative line, no * marks, circular named")
            else: ok(tent == 1 and "NSE has not published its 2028 list yet" in t and "late December 2027" in t and "Bakri Id *" in t, "2028: Tentative line and * marks")
            if len(sys.argv) > 1: pg.locator("#holmodal .modalcard").screenshot(path=f"{sys.argv[1]}/hol{y}.png")
        ok(errs == [], f"no page errors {errs}")
finally:
    srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
