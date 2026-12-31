# V92: the Recalc button above the Edit date column opens a window that shows what the date changes did.
import subprocess, time, sys, re
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
HDFC = "HDFC Flexi Cap Fund Direct Growth"
def entry(id, name, y, m, d, amt, **kw):
    e = {"id": id, "kind": "sip", "fund_name": name, "start_year": y, "start_month": m, "day_of_month": d, "amount": amt, "end_date": None, "redemptions": [], "pauses": [], "switched_from": None}; e.update(kw); return e
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_context(viewport={"width": 1400, "height": 900}).new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); B = "http://127.0.0.1:8765/"
        def load(entries):
            pg.goto(B); pg.evaluate("l => { localStorage.setItem('sip-entries', JSON.stringify(l)); localStorage.removeItem('sip-calc'); }", entries); pg.goto(B); pg.wait_for_selector("#f_name")
            pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.6)
            pg.select_option("#view", label="HDFC Mutual Fund"); time.sleep(.5)
        # --- a long list: the button sits at the right end of the paging bar, above the Edit date column
        load([entry("a1", HDFC, 2022, 2, 10, 5000)])
        rc, edit, tbl = pg.locator("#txrecalc").bounding_box(), pg.locator("button.txedit").first.bounding_box(), pg.locator("#txtable").bounding_box()
        ok(pg.locator("#txrecalc").count() == 1 and pg.locator("#txrecalc").inner_text() == "Recalc", "a Recalc button is in the Transactions bar")
        ok(abs((rc["x"] + rc["width"]) - (tbl["x"] + tbl["width"])) < 24 and rc["y"] < tbl["y"] and rc["x"] > pg.locator("#txbar_next").bounding_box()["x"], f"on the right end, above the table (button right edge {rc['x'] + rc['width']:.0f}, table right edge {tbl['x'] + tbl['width']:.0f}, edit button x {edit['x']:.0f})")
        # --- nothing moved yet
        pg.click("#txrecalc"); pg.wait_for_selector("#rc_none"); ok("Edit date" in pg.inner_text("#rc_none"), "with no date changes the window says so")
        pg.keyboard.press("Escape"); time.sleep(.2); ok(pg.locator("#recalcmodal").count() == 0, "Escape closes the window")
        # --- move one instalment (2022-05-10 -> 2022-05-27) through the table, then Recalc
        r = [i for i in range(pg.locator("#txtable tbody tr:not(.panel)").count()) if pg.locator("#txtable tbody tr:not(.panel)").nth(i).locator("td").first.inner_text().strip().startswith("2022-05-10")][0]
        pg.locator("#txtable tbody tr:not(.panel)").nth(r).locator("button.txedit").click(); pg.fill("#tx_date", "2022-05-27"); pg.click("#tx_save"); time.sleep(1.0)
        now_row = [t for t in pg.locator("#txtable tbody tr:not(.panel)").all_inner_texts() if "moved from 2022-05-10" in t][0].split("\t")
        nav_now, units_now = float(now_row[-3]), float(now_row[-2])
        pg.click("#txrecalc"); pg.wait_for_selector("#recalcmodal table", timeout=8000); time.sleep(.3)
        t = pg.inner_text("#recalcmodal"); rows = pg.locator("#recalcmodal table").first.locator("tbody tr").all_inner_texts()
        ok(len(rows) == 1 and "2022-05-10" in rows[0] and "2022-05-27" in rows[0], f"one moved instalment listed: {rows[0].split(chr(9)) if rows else rows}")
        cells = rows[0].split("\t"); navs = re.findall(r"[\d.]+", cells[3]); units = re.findall(r"[\d.]+", cells[4])
        ok(float(navs[1]) == nav_now and float(units[1]) == units_now, "the 'after' NAV and units are the ones in the table")
        ok(abs(float(units[0]) - round(5000 / float(navs[0]), 4)) < 1e-4 and float(navs[0]) != float(navs[1]), f"the 'before' units are 5000 / the NAV of the scheduled day ({navs[0]} -> {units[0]} units)")
        tot = pg.locator("#recalcmodal table").nth(1); trs = {r.split("\t")[0]: r.split("\t") for r in tot.locator("tbody tr").all_inner_texts()}
        ok(trs["Invested"][3] == "–", "Invested does not change (the amount stays)")
        du = float(units[1]) - float(units[0]); ok(abs(float(trs["Units"][2]) - float(trs["Units"][1]) - du) < 1e-3 and trs["Units"][3] != "–", f"Units line: {trs['Units']}")
        ok(trs["Gain / loss"][3] != "–" and trs["Current value"][3] != "–", f"gain and current value show a difference: {trs['Gain / loss']}")
        ok("Recalculated just now" in t, "says it was recalculated just now")
        ok(pg.evaluate("JSON.parse(localStorage.getItem('sip-entries'))[0].moves") == {"2022-05-10": "2022-05-27"}, "opening the window did not change your list")
        pg.click("#recalcmodal button.xclose"); time.sleep(.2); ok(pg.locator("#recalcmodal").count() == 0, "Close button works")
        # --- a short list (15 rows or fewer): the button is still there
        load([entry("s1", HDFC, 2026, 3, 10, 5000, moves={"2026-04-10": "2026-04-20"})])
        ok(pg.locator("#txbar").count() == 0 and pg.locator("#txrecalc").count() == 1, "a short table has no paging bar but still has Recalc")
        pg.click("#txrecalc"); pg.wait_for_selector("#recalcmodal table", timeout=8000); ok("2026-04-20" in pg.inner_text("#recalcmodal"), "and it works there too")
        ok(errs == [], f"no page errors {errs}"); b.close()
finally:
    srv.terminate()
print("FAILS:", bad)
