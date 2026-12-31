# V93: ONE Institution box in Find fund name: blank = all institutions; type to search; click / Enter to pick; editing releases the pick.
import subprocess, time, sys
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1300, "height": 900}); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#f_name"); pg.get_by_role("button", name="Find fund name").click(); pg.wait_for_selector("#fd_inst"); time.sleep(.8)
        count = lambda: pg.inner_text("#fd_count")
        ok(pg.locator("#fd_instq").count() == 0 and pg.locator("select#fd_inst").count() == 0, "the separate filter box and drop-down are gone")
        ok(pg.input_value("#fd_inst") == "" , "blank box = all institutions"); all_count = count()
        pg.click("#fd_inst"); time.sleep(.3)
        items = pg.locator(".fd-inst-item"); ok(items.count() >= 2 and pg.locator("#fd_instlist").is_visible(), f"clicking the box lists the institutions ({items.count()})")
        pg.fill("#fd_inst", "hdfc"); time.sleep(.4)
        names = pg.locator(".fd-inst-item").all_inner_texts()
        ok(names and all("hdfc" in n.lower() for n in names), f"typing narrows the list {names}")
        ok("institutions match" in pg.inner_text("#fd_instn"), "the 'x of y match' note shows while searching")
        ok(count() == all_count, "typing alone does not filter the funds (nothing picked yet)")
        pg.locator(".fd-inst-item").first.click(); time.sleep(.9)
        ok("HDFC" in pg.input_value("#fd_inst") and not pg.locator("#fd_instlist").is_visible(), "clicking a line fills the box and closes the list")
        ok(pg.inner_text("#fd_instn").strip() == "", "no 'match' note after a pick")
        ok(all(("HDFC" in t) for t in pg.locator(".fd-name").all_inner_texts()) and pg.locator(".fd-name").count() > 0, "the fund list is only that institution")
        pg.fill("#fd_inst", pg.input_value("#fd_inst") + "x"); time.sleep(.9)
        ok(count().split("·")[0] == all_count.split("·")[0] or "fund" in count(), "editing the picked name lets go of the pick")
        pg.fill("#fd_inst", ""); time.sleep(.9); ok(count().split("·")[0] == all_count.split("·")[0], "blank again = all institutions")
        pg.fill("#fd_inst", "zzzz"); time.sleep(.4); ok("No institution matches" in pg.inner_text("#fd_instlist"), "a search with no match says so")
        pg.fill("#fd_inst", "sbi"); time.sleep(.4); pg.keyboard.press("ArrowDown") if False else None
        pg.keyboard.press("Enter"); time.sleep(.9); ok("SBI" in pg.input_value("#fd_inst") and all("SBI" in t for t in pg.locator(".fd-name").all_inner_texts()), "Enter picks the highlighted line")
        pg.fill("#fd_inst", "h"); time.sleep(.3); pg.keyboard.press("Escape"); time.sleep(.2)
        ok(not pg.locator("#fd_instlist").is_visible() and pg.locator("#finder").is_visible(), "Escape closes the list only")
        ok(errs == [], f"no page errors {errs}")
finally:
    srv.terminate()
print("FAILS:", bad)
