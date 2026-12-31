# V93: Results tables show Withdrawn | Switch in | Switch out instead of one "Redeemed" column; the Combined line has ONE Switch column; the Charts tab says Withdrawn / Switch in / Switch out.
import subprocess, time, sys, re
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, "serve_mock.py"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
def entry(id, name, y, m, d, amt, kind="sip", **kw):
    e = {"id": id, "kind": kind, "fund_name": name, "start_year": y, "start_month": m, "day_of_month": d, "amount": amt, "end_date": None, "redemptions": [], "pauses": [], "switched_from": None}
    e.update(kw); return e
HDFC = "HDFC Flexi Cap Fund Direct Growth"; SBI = "SBI Bluechip Fund Direct Growth"
HEAD = ["Invested", "Withdrawn", "Switch in", "Switch out", "Current value", "Gain / loss", "XIRR"]
num = lambda t: float(re.sub(r"[^0-9.]", "", t) or 0)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_context(viewport={"width": 1500, "height": 900}).new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
        B = "http://127.0.0.1:8765/"
        a = entry("a1", HDFC, 2023, 1, 10, 5000, redemptions=[{"date": "2025-03-10", "amount": 10000, "switch_to": None}, {"date": "2025-06-02", "amount": 20000, "switch_to": "t1"}])
        t = entry("t1", SBI, 2025, 6, 2, 0, kind="lumpsum", switched_from="a1")
        pg.goto(B); pg.wait_for_selector("#f_name")
        pg.evaluate("l => { localStorage.setItem('sip-entries', JSON.stringify(l)); localStorage.removeItem('sip-calc'); }", [a, t, entry("h2", "HDFC Small Cap Fund Direct Growth", 2024, 1, 5, 2000)]); pg.goto(B); pg.wait_for_selector("#f_name"); time.sleep(.4)
        pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.8)
        heads = lambda: [h.strip() for h in pg.locator("#results table:visible thead tr").first.locator("th").all_inner_texts()]
        res = pg.inner_text("#results")
        ok("Redeemed" not in res.split("Every SIP row")[0], "combined view: no 'Redeemed' column")
        th = [h for h in pg.locator("#results table th").all_inner_texts()]
        ok(all(h in th for h in HEAD) and "Redeemed" not in th, f"column names: {HEAD}")
        # Rows of the institution view: values
        pg.select_option("#view", label="HDFC Mutual Fund"); time.sleep(.8)
        th = pg.locator("#results table th").all_inner_texts()
        ok("Redeemed" not in th and "Withdrawn" in th and "Switch in" in th and "Switch out" in th, "institution view: headers")
        def row_vals(sel):
            cells = pg.locator(sel).first.locator("td").all_inner_texts(); return cells
        rt = pg.locator("table.rows.res tbody tr:not(.panel)").filter(has_text="Flexi").first.locator("td").all_inner_texts()
        # layout: # | Fund | Type | Active | Invested | Withdrawn | Switch in | Switch out | ...
        ok(num(rt[5]) == 10000 and num(rt[7]) == 20000 and rt[6].strip() == "–", f"HDFC row: Withdrawn 10,000 (cash only), Switch out 20,000: {rt[4:8]}")
        ft = pg.locator("xpath=//h3[normalize-space()='Funds']/following-sibling::div[1]//tbody/tr[contains(.,'Flexi')]/td").all_inner_texts()
        ok(num(ft[2]) == 10000 and num(ft[4]) == 20000, f"Funds table: Withdrawn / Switch out: {ft[1:5]}")
        pg.select_option("#view", label="SBI Mutual Fund"); time.sleep(.8)
        rt = pg.locator("table.rows.res tbody tr:not(.panel)").first.locator("td").all_inner_texts()
        ok(num(rt[6]) == 20000 and rt[5].strip() == "–", f"SBI row: Switch in 20,000, nothing withdrawn: {rt[4:8]}")
        # combined: cash only, switches counted separately
        pg.select_option("#view", value="all"); time.sleep(.8)
        big = pg.locator("#results table.big").first.locator("tbody tr").first.locator("td").all_inner_texts()
        ok(num(big[2]) == 10000 and num(big[3]) == 20000 and len(big) == 7, f"combined: Withdrawn 10,000, one Switch 20,000: {big}")
        bh = [h.strip() for h in pg.locator("#results table.big").first.locator("th").all_inner_texts()]
        ok(bh == ["", "Invested", "Withdrawn", "Switch", "Current value", "Gain / loss", "XIRR"], f"combined headers: {bh}")
        rh = [h.strip() for h in pg.locator("table.rows.res th").all_inner_texts()]
        ok(rh == ["#", "Fund", "Type / status", "Active SIP"] + HEAD, f"Every SIP row keeps all its columns: {rh}")
        # the two sides differ (made-up answer from the server): both are shown, nothing is hidden
        def uneven(route):
            r = route.fetch(); j = r.json(); j["combined"]["switched_in"] = 5000; route.fulfill(response=r, json=j)
        pg.route("**/api/calculate*", uneven); pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_timeout(2000)   # not time.sleep: the route handler only runs while Playwright is waiting
        cell = pg.locator("#results table.big").first.locator("tbody td").nth(3).inner_text()
        ok("5,000 in" in cell and "20,000 out" in cell, f"uneven switch totals: both shown: {cell!r}")
        pg.unroute("**/api/calculate*")
        # Charts tab
        pg.click("#tab_charts"); time.sleep(1)
        th = pg.locator("#charts table th, table th").all_inner_texts()
        ok("Withdrawn" in th and "Switch in" in th and "Switch out" in th and "Redeemed" not in th and "Switched in" not in th, "Charts tab table headers")
        ok("Redeemed" not in pg.inner_text("body") and "redeemed" not in pg.inner_text("body"), "Charts tab: no 'Redeemed' word left")
        ok(not errs, "no page errors " + str(errs[:2]))
        b.close()
finally: srv.terminate()
print("FAILS:", bad); sys.exit(1 if bad else 0)
