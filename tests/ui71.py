# V93: Find fund name: old rows cleared at once, typed words highlighted, a typed COMPLETE institution name filters.
import subprocess, time, sys
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#f_name"); pg.get_by_role("button", name="Find fund name").click(); pg.wait_for_selector("#fd_inst"); pg.wait_for_timeout(900)
        # a typed COMPLETE institution name filters at once (no click needed)
        pg.fill("#fd_inst", "SBI Mutual Fund"); pg.wait_for_timeout(900)
        t = pg.locator(".fd-name").all_inner_texts()
        ok(t and all("SBI" in x for x in t), f"typing a full institution name filters ({len(t)} rows)")
        # highlight of the words
        pg.fill("#fd_inst", ""); pg.wait_for_timeout(700); pg.fill("#fd_q", "flexi"); pg.wait_for_timeout(1000)
        marks = pg.locator("#fd_list mark.fd-hl").all_inner_texts()
        ok(marks and all(m.lower() == "flexi" for m in marks) and len(marks) == pg.locator(".fd-name").count(), f"the typed word is highlighted in every row {marks[:3]}")
        ok(pg.locator("#fd_list mark.fd-hl").first.evaluate("e=>getComputedStyle(e).backgroundColor") != "rgba(0, 0, 0, 0)", "highlight is visible (coloured)")
        # old rows are cleared while a slow answer is on its way
        def slow(route): time.sleep(1.5); route.continue_()
        pg.route("**/api/fundlist*", slow)
        pg.fill("#fd_q", "bluechip")
        pg.wait_for_timeout(800)   # 300 ms debounce + request started, answer still pending
        ok(pg.locator(".fd-name").count() == 0 and pg.inner_text("#fd_count").startswith("Loading"), "rows cleared and 'Loading…' shown while the answer is pending")
        pg.wait_for_timeout(2500)
        t = pg.locator(".fd-name").all_inner_texts()
        ok(all("bluechip" in x.lower() for x in t), f"then only matching rows ({len(t)}) | {pg.inner_text('#fd_count')[:30]}")
        ok(pg.inner_text("#fd_count").split(" ")[0] == str(len(t)) or len(t) == 20, "count line agrees with the rows")
        ok(errs == [], f"no page errors {errs}")
finally:
    srv.terminate()
print("FAILS:", bad)
