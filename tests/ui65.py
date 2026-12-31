# V93: pop-up windows keep clear of a phone browser's floating top / bottom bars (Edge), and still use the screen on a computer.
import subprocess, time, sys
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h, label in ((390, 800, "phone"), (360, 640, "small phone"), (1300, 900, "desktop")):
            pg = b.new_context(viewport={"width": w, "height": h}).new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#f_name"); time.sleep(.5)
            gap = 76 if w <= 700 else 0
            for btn, mid in (("Projection", "projmodal"), ("Market Holidays", "holmodal"), ("Guide", "guidemodal")):
                pg.get_by_role("button", name=btn, exact=True).first.click(); pg.wait_for_selector("#" + mid); time.sleep(.6)
                bx = pg.locator(f"#{mid} .modalcard").bounding_box()
                ok(bx["y"] >= gap - 1 and bx["y"] + bx["height"] <= h - gap + 1, f"{label}: {btn} window is between the bars (top {bx['y']:.0f}, bottom {bx['y']+bx['height']:.0f} of {h}, gap {gap})")
                ok(pg.locator(f"#{mid} button.xclose").bounding_box()["y"] >= gap - 1, f"{label}: {btn} Close button is below the top bar")
                if w == 390 and btn == "Projection": pg.screenshot(path="/tmp/proj390.png")
                pg.keyboard.press("Escape"); time.sleep(.3)
            ok(errs == [], label + f": no page errors {errs}")
finally:
    srv.terminate()
print("FAILS:", bad)
