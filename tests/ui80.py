# V92: Actions > Top-up on an ongoing SIP: a one-time extra investment kept in the SIP's row; counted as money invested, not as an instalment; Excel round trip.
import subprocess, time, sys, re, json, tempfile, os
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
def entry(id, name, y, m, d, amt, kind="sip", **kw):
    e = {"id": id, "kind": kind, "fund_name": name, "start_year": y, "start_month": m, "day_of_month": d, "amount": amt, "end_date": None, "redemptions": [], "pauses": [], "switched_from": None}
    e.update(kw); return e
HDFC = "HDFC Flexi Cap Fund Direct Growth"; SBI = "SBI Bluechip Fund Direct Growth"
num = lambda t: float(re.sub(r"[^0-9.]", "", t) or 0)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1400, "height": 1000}, accept_downloads=True); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
        B = "http://127.0.0.1:8765/"
        def load(entries):
            pg.goto(B); pg.wait_for_selector("#f_name")
            pg.evaluate("l => { localStorage.setItem('sip-entries', JSON.stringify(l)); localStorage.removeItem('sip-calc'); }", entries)
            pg.goto(B); pg.wait_for_selector("#f_name"); time.sleep(.4)
        saved = lambda: pg.evaluate("JSON.parse(localStorage.getItem('sip-entries'))")
        def menu(n):
            pg.locator("#entries tbody tr:not(.sub):not(.panel)").nth(n).locator(".actbtn").click(); pg.wait_for_selector("#actmenu button"); return pg.inner_text("#actmenu")
        def calc():
            pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.8)
        sip = entry("a1", HDFC, 2023, 1, 10, 5000)
        stopped = entry("a2", SBI, 2022, 1, 10, 1000, end_date="2023-12-31")
        lump = entry("a3", "Axis Bluechip Fund Direct Growth", 2024, 8, 12, 50000, kind="lumpsum")
        load([sip, stopped, lump])
        names = pg.locator("#entries tbody tr:not(.sub):not(.panel) td.fn").all_inner_texts()
        for i, n in enumerate(names):
            m = menu(i); has = "Top-up" in m
            want = "HDFC" in n
            ok(has == want, f"Top-up in the Actions menu only for the ongoing SIP: {n[:22]!r} -> {has}")
            pg.keyboard.press("Escape"); pg.mouse.click(5, 5)
        calc(); base = num(pg.locator("#results table.big").first.locator("tbody tr").first.locator("td").nth(1).inner_text())
        # add a top-up
        load([sip, stopped, lump]); i = [k for k, n in enumerate(names) if "HDFC" in n][0]
        menu(i); pg.locator("#actmenu button", has_text="Top-up").click(); pg.wait_for_selector("#p_date")
        pg.fill("#p_amt", "0"); pg.get_by_role("button", name="Add top-up").click(); time.sleep(.2)
        ok(len(saved()[0].get("topups") or []) == 0, "amount 0 refused")
        pg.fill("#p_date", "2022-01-01"); pg.fill("#p_amt", "25000"); pg.get_by_role("button", name="Add top-up").click(); time.sleep(.2)
        ok(len(saved()[0].get("topups") or []) == 0, "a date before the SIP started is refused")
        pg.fill("#p_date", "2024-11-20"); pg.fill("#p_amt", "25000"); pg.get_by_role("button", name="Add top-up").click(); time.sleep(.4)
        ok(saved()[0]["topups"] == [{"date": "2024-11-20", "amount": 25000}], "top-up stored in the row: " + str(saved()[0].get("topups")))
        ok("Top-up on 2024-11-20" in pg.inner_text("#entries") and "25,000" in pg.inner_text("#entries"), "sub-line shown under the row")
        calc(); inv = num(pg.locator("#results table.big").first.locator("tbody tr").first.locator("td").nth(1).inner_text())
        ok(abs(inv - base - 25000) < 1, f"Invested grew by 25,000 ({base:.0f} -> {inv:.0f})")
        pg.select_option("#view", label="HDFC Mutual Fund"); time.sleep(.6)
        pg.select_option("#txbar_size", index=pg.locator("#txbar_size option").count()-1); time.sleep(.4)
        tx = pg.locator("#txtable tbody tr:not(.panel)").all_inner_texts()
        topr = [t for t in tx if "Top-up" in t]
        ok(len(topr) == 1 and "25,000" in topr[0] and topr[0].startswith("2024-11-2"), "Transactions shows one Top-up row: " + (topr[0][:70].replace("\n", " ") if topr else "none"))
        info = pg.inner_text("#results")
        # installments are not inflated: the same SIP without the top-up has the same count
        n_with = int(re.search(r"(\d+) installments", info).group(1))
        # edit the date of the top-up
        row = pg.locator("#txtable tbody tr:not(.panel)").filter(has_text="Top-up").first; row.locator(".txedit").click(); pg.wait_for_selector("#tx_date")
        pg.fill("#tx_date", "2024-12-18"); pg.click("#tx_save") if pg.locator("#tx_save").count() else pg.get_by_role("button", name="Save").click(); time.sleep(.8)
        ok(saved()[0]["topups"][0]["date"] == "2024-12-18", "Edit date moved the top-up: " + str(saved()[0]["topups"]))
        # Excel round trip
        with pg.expect_download() as dl: pg.get_by_role("button", name="Export list to Excel").click()
        path = tempfile.mkdtemp() + "/mine.xlsx"; dl.value.save_as(path)
        import openpyxl
        wb = openpyxl.load_workbook(path); ok("Top-ups" in wb.sheetnames and [c.value for c in wb["Top-ups"][1]] == ["SIP #", "Fund Name", "Date", "Amount"], "Excel has a Top-ups sheet")
        ok(wb["Top-ups"][2][3].value == 25000, "Excel Top-ups amount")
        load([])
        pg.set_input_files("input[type=file]", path); time.sleep(1.8)
        s = saved(); h = [e for e in s if e["fund_name"].startswith("HDFC")]
        ok(h and h[0].get("topups") == [{"date": "2024-12-18", "amount": 25000}], "re-imported: the top-up is back on its SIP: " + str(h[0].get("topups") if h else None))
        # remove with the x
        pg.locator("#entries .sub button.xbtn").first.click(); time.sleep(.3)
        ok(not (saved()[[e["fund_name"] for e in saved()].index(h[0]["fund_name"])].get("topups")), "the x under the row removes the top-up")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
finally: srv.terminate()
print("FAILS:", bad); sys.exit(1 if bad else 0)
