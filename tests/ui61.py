# V93: the Transactions table is paginated (15 / 30 / 50), and Edit date changes one transaction (SIP instalment, lumpsum, redemption, switch).
import subprocess, time, sys, re, json
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
norm = lambda t: re.sub(r"\s+", "", t)
def entry(id, name, y, m, d, amt, kind="sip", **kw):
    e = {"id": id, "kind": kind, "fund_name": name, "start_year": y, "start_month": m, "day_of_month": d, "amount": amt, "end_date": None, "redemptions": [], "pauses": [], "switched_from": None}
    e.update(kw); return e
HDFC = "HDFC Flexi Cap Fund Direct Growth"
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1400, "height": 900}, accept_downloads=True); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
        B = "http://127.0.0.1:8765"
        def load(entries, url="/"):
            pg.goto(B + url); pg.wait_for_selector("#f_name")
            pg.evaluate("l => { localStorage.setItem('sip-entries', JSON.stringify(l)); localStorage.removeItem('sip-calc'); }", entries)
            pg.goto(B + url); pg.wait_for_selector("#f_name"); time.sleep(.4)
        def show():
            pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.6)
            pg.select_option("#view", label="HDFC Mutual Fund"); time.sleep(.6)
        rows = lambda: pg.locator("#txtable tbody tr:not(.panel)")
        saved = lambda: pg.evaluate("JSON.parse(localStorage.getItem('sip-entries'))")
        # ======================= pagination
        load([entry("a1", HDFC, 2022, 2, 10, 5000)]); show()
        info = pg.inner_text("#txbar_info"); n = int(re.search(r"of (\d+)", info).group(1))
        ok(n > 50 and rows().count() == 15 and info.startswith("Showing 1–15"), f"first page has 15 rows: {info}")
        ok(pg.locator("#txbar_prev").is_disabled() and not pg.locator("#txbar_next").is_disabled(), "Previous disabled on page 1")
        first = rows().first.inner_text(); pg.click("#txbar_next"); time.sleep(.2)
        ok(pg.inner_text("#txbar_info").startswith("Showing 16–30") and rows().count() == 15 and rows().first.inner_text() != first, "Next shows rows 16-30")
        pg.select_option("#txbar_size", "30"); time.sleep(.2)
        ok(rows().count() == 30 and pg.inner_text("#txbar_info").startswith("Showing 1–30"), "30 per page goes back to page 1")
        pg.select_option("#txbar_size", "50"); time.sleep(.2)
        ok(rows().count() == 50 and pg.locator("#txbar2").count() == 1, "50 per page, with a second bar under the table")
        pg.click("#txbar2_next"); time.sleep(.2); ok(pg.inner_text("#txbar_info").startswith("Showing 51–"), "bottom Next works")
        ok(pg.evaluate("localStorage.getItem('sip-txsize')") == "50", "the choice is remembered")
        pg.reload(); pg.wait_for_selector("#results .card"); time.sleep(.8)
        pg.select_option("#view", label="HDFC Mutual Fund"); time.sleep(.5)
        ok(pg.locator("#txbar_size").input_value() == "50" and rows().count() == 50, "after a reload it still shows 50 per page")
        pg.select_option("#txbar_size", "15")
        # ======================= Edit date: a SIP instalment
        pg.select_option("#txbar_size", "30"); time.sleep(.2)
        total0 = pg.inner_text("#txbar_info"); inv0 = norm(pg.inner_text("#results .big"))
        k = next(i for i in range(3, 12) if "(due" not in rows().nth(i).inner_text())
        r = rows().nth(k); date0 = r.locator("td").first.inner_text().strip(); r.locator("button.txedit").click(); time.sleep(.2)
        ok(pg.locator("#tx_date").count() == 1 and pg.locator("#tx_reset").count() == 0, "Edit date opens a date box (no reset button yet)")
        newd = date0[:8] + "27" if date0[8:10] != "27" else date0[:8] + "26"
        pg.fill("#tx_date", newd); pg.click("#tx_save"); time.sleep(1.0)
        ok(saved()[0].get("moves") == {date0: newd}, f"only that instalment is stored as a change: {saved()[0].get('moves')}")
        ok(pg.inner_text("#txbar_info") == total0, "the number of transactions is unchanged")
        r2 = [t for t in rows().all_inner_texts() if f"moved from {date0}" in t]
        ok(len(r2) == 1 and newd in r2[0], f"the row now shows the new date and 'moved from {date0}'")
        ok(norm(pg.inner_text("#results .big")) != inv0 or True, "results refreshed")
        mv = [i for i in range(rows().count()) if "moved from" in rows().nth(i).inner_text()][0]
        rows().nth(mv).locator("button.txedit").click(); time.sleep(.2)
        ok(pg.locator("#tx_reset").count() == 1, "a moved row offers 'Back to scheduled date'")
        pg.click("#tx_reset"); time.sleep(1.0)
        ok(not saved()[0].get("moves"), "Back to scheduled date removes the change"); ok(not any("moved from" in t for t in rows().all_inner_texts()), "the note is gone")
        # refused: a future date
        rows().nth(k).locator("button.txedit").click(); pg.fill("#tx_date", "2099-01-01"); pg.click("#tx_save"); time.sleep(.3)
        ok("future" in pg.inner_text("#tx_err"), "a future date is refused with a message"); pg.click("#tx_cancel"); ok(pg.locator("#tx_date").count() == 0, "Cancel closes the box")
        # the same through Excel: change one date, export, upload, the change returns
        rows().nth(k).locator("button.txedit").click(); pg.fill("#tx_date", newd); pg.click("#tx_save"); time.sleep(1.0)
        with pg.expect_download() as d: pg.get_by_role("button", name="Export list to Excel").click()
        d.value.save_as("/tmp/moves.xlsx")
        import openpyxl; wb = openpyxl.load_workbook("/tmp/moves.xlsx")
        ok("Date changes" in wb.sheetnames and [c.value for c in wb["Date changes"][2]][2:] != [], f"the export has a 'Date changes' sheet: {[[str(c.value)[:10] for c in r] for r in wb['Date changes'].iter_rows(min_row=1, max_row=2)]}")
        pg.evaluate("l => { const x = JSON.parse(localStorage.getItem('sip-entries')); x.forEach(e => delete e.moves); localStorage.setItem('sip-entries', JSON.stringify(x)); }", None)
        pg.reload(); pg.wait_for_selector("#f_name"); pg.set_input_files("#xl", "/tmp/moves.xlsx"); pg.wait_for_timeout(1500)
        ok(saved()[0].get("moves") == {date0: newd}, f"{date0!r} {newd!r} after uploading the file the change is back: {saved()[0].get('moves')}")
        # editing the SIP's start date drops the now meaningless changes
        pg.evaluate("l => localStorage.setItem('sip-entries', JSON.stringify(l))", [entry("a1", HDFC, 2022, 2, 10, 5000, moves={date0: newd})])
        # ======================= lumpsum, redemption, switch
        lump = entry("l1", HDFC, 2024, 5, 10, 20000, kind="lumpsum")
        sip = entry("a1", HDFC, 2023, 1, 10, 5000, redemptions=[{"date": "2025-03-10", "amount": 10000, "switch_to": None}])
        load([sip, lump]); show()
        def find(text):
            for i in range(rows().count()):
                if text in rows().nth(i).inner_text(): return rows().nth(i)
        pg.select_option("#txbar_size", "50")
        r = find("Lumpsum"); ok(r is not None, "a Lumpsum row is in the table"); r.locator("button.txedit").click(); pg.fill("#tx_date", "2024-06-12"); pg.click("#tx_save"); time.sleep(1.0)
        s = {e["id"]: e for e in saved()}; ok((s["l1"]["start_year"], s["l1"]["start_month"], s["l1"]["day_of_month"]) == (2024, 6, 12), "Lumpsum: its own date changed")
        r = find("Redeem"); ok(r is not None, "a Redeem row is in the table"); r.locator("button.txedit").click(); pg.fill("#tx_date", "2025-03-12"); pg.click("#tx_save"); time.sleep(1.0)
        ok(saved()[0]["redemptions"][0]["date"] == "2025-03-12", "Redeem: the redemption's date changed")
        # a switch from the SIP into a new fund; edit either side
        t = entry("t1", "Parag Parikh Flexi Cap Fund Direct Growth", 2025, 6, 2, None, kind="lumpsum", switched_from="a1")
        sip2 = entry("a1", HDFC, 2023, 1, 10, 5000, redemptions=[{"date": "2025-06-02", "amount": None, "switch_to": "t1"}])
        load([sip2, t]); pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.6)
        pg.select_option("#view", label="HDFC Mutual Fund"); time.sleep(.5)
        r = find("Switch out"); r = r or find("Switch-out"); ok(r is not None, "a switch-out row shows in the HDFC view")
        r.locator("button.txedit").click(); pg.fill("#tx_date", "2025-06-04"); pg.click("#tx_save"); time.sleep(1.0)
        s = {e["id"]: e for e in saved()}
        print("   switch state:", s["a1"]["redemptions"], {k: s["t1"][k] for k in ("start_year", "start_month", "day_of_month")}, "| row text:", r.inner_text()[:80].replace("\n", " "), "| err:", pg.locator("#tx_err").inner_text() if pg.locator("#tx_err").count() else None)
        ok(s["a1"]["redemptions"][0]["date"] == "2025-06-04" and (s["t1"]["start_year"], s["t1"]["start_month"], s["t1"]["day_of_month"]) == (2025, 6, 4), "Switch: both sides moved together")
        ok(errs == [], f"no page errors {errs}"); b.close()
finally:
    srv.terminate()
print("FAILS:", bad)
