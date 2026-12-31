# V93: Projection window on a phone: all four columns visible, nothing wider than the screen.
import subprocess, time, sys
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h, label in ((360, 740, "phone 360"), (390, 800, "phone 390"), (1300, 900, "desktop")):
            pg = b.new_context(viewport={"width": w, "height": h}).new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#f_name"); time.sleep(.5)
            pg.get_by_role("button", name="Projection", exact=True).click(); pg.wait_for_selector("#pj_sip"); time.sleep(.5)
            pg.fill("#pj_sip", "10000"); pg.fill("#pj_years", "15"); pg.fill("#pj_ret", "12"); time.sleep(.6)
            t = pg.locator("table.pjtab"); ok(t.count() == 1, label + ": year table is there")
            box = t.bounding_box(); tw = pg.locator(".tw:has(table.pjtab)")
            ok(tw.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), label + ": no sideways scrolling (Put in, Value and Gain all visible)")
            ok(box["x"] >= 0 and box["x"] + box["width"] <= w, label + f": table inside the screen ({box['x']:.0f}..{box['x']+box['width']:.0f} of {w})")
            ok(pg.locator("table.pjtab th").count() == 4 and pg.locator("table.pjtab tbody tr").count() == 15, label + ": 4 columns, 15 years")
            tw.evaluate("e => e.scrollTo(0, e.scrollHeight)"); pg.locator("#projmodal .card").evaluate("e => e.scrollTo(0, e.scrollHeight)"); time.sleep(.3)
            last = pg.locator("table.pjtab tbody tr").last.bounding_box()
            ok(last["y"] + last["height"] <= h, label + ": last row can be scrolled into view")
            if w == 360: pg.screenshot(path="/tmp/pj360.png")
            ok(errs == [], label + f": no page errors {errs}")
finally:
    srv.terminate()
print("FAILS:", bad)
