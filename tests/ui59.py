# V93 (1): pausing / resuming a SIP far down the list must not scroll the page back up (React page; the classic page is the reference).
import subprocess, time, sys, re
from datetime import date
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
today = date.today().isoformat()
def mbtn(pg, loc):
    bb = loc.bounding_box(); pg.mouse.click(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2)
def mclick(pg, name):
    time.sleep(.3); bb = pg.get_by_role("menuitem", name=name, exact=True).bounding_box(); pg.mouse.click(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for label, url in (("React", "/"),):   # V93: classic page retired
            pg = b.new_context(viewport={"width": 1300, "height": 700}).new_page(); pg.on("dialog", lambda d: d.accept())
            pg.goto("http://127.0.0.1:8765" + url); pg.wait_for_selector("#f_name")
            # a tall page: many SIP lines with results shown
            for i in range(14):
                pg.fill("#f_name", "HDFC Flexi Cap Fund Direct Growth" if i % 2 == 0 else "Parag Parikh Flexi Cap Fund Direct Growth"); pg.fill("#f_year", str(2020 + i % 4)); pg.fill("#f_day", str(1 + i)); pg.fill("#f_amt", "5000")
                pg.get_by_role("button", name="Add SIP", exact=True).click()
            pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.8)
            rows = pg.locator("#entries tbody tr"); n = rows.count(); last = rows.nth(n - 1)
            last.scroll_into_view_if_needed(); pg.evaluate("window.scrollTo(0, 400)"); time.sleep(.3)
            btn = pg.locator("#entries .actbtn").nth(10); btn.scroll_into_view_if_needed(); time.sleep(.3)
            y0 = pg.evaluate("scrollY"); ok(y0 > 300, f"{label}: page is scrolled down ({y0})")
            mbtn(pg, btn); mclick(pg, "Pause"); time.sleep(.3)
            y1 = pg.evaluate("scrollY")
            pg.fill("#p_date", today); pg.get_by_role("button", name="Pause SIP").last.click(); time.sleep(1.5)
            y2 = pg.evaluate("scrollY"); ok(abs(y2 - y0) < 80, f"{label}: after Pause the page stayed where it was ({y0} -> {y1} -> {y2})")
            prow = pg.locator("#entries tbody tr", has_text="Paused").first   # a paused line moves in the list, so find it by its status
            mbtn(pg, prow.locator(".actbtn")); mclick(pg, "Resume"); time.sleep(.3)
            y3 = pg.evaluate("scrollY")
            pg.fill("#p_date", "2099-01-01") if False else None
            from datetime import timedelta
            pg.fill("#p_date", (date.today() + timedelta(days=20)).isoformat()); pg.get_by_role("button", name="Resume SIP").click(); time.sleep(1.5)
            y4 = pg.evaluate("scrollY"); ok(abs(y4 - y0) < 80, f"{label}: after Resume the page stayed where it was ({y0} -> {y3} -> {y4})")
        b.close()
finally:
    srv.terminate()
print("FAILS:", bad)
