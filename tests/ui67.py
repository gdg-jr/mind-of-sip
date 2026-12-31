# V93: the Tax tab (new tab next to Results / Charts / SIP Info).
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
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1400, "height": 1000}); pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e))); B = "http://127.0.0.1:8765/"
        def load(entries):
            pg.goto(B); pg.evaluate("l => { localStorage.setItem('sip-entries', JSON.stringify(l)); localStorage.removeItem('sip-calc'); localStorage.removeItem('sip-tax'); }", entries); pg.goto(B); pg.wait_for_selector("#f_name")
            pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card"); time.sleep(.6)
        # no sales yet
        load([entry("a1", HDFC, 2022, 1, 5, 5000)])
        ok(pg.locator("#tab_tax").inner_text() == "Tax", "a Tax tab sits next to the others")
        ok(not pg.locator("#taxtab").is_visible(), "not showing until chosen")
        pg.click("#tab_tax"); pg.wait_for_selector("#tx_today", timeout=15000); time.sleep(.5)
        ok(pg.locator("#tx_none").count() == 1, "no sale yet: says nothing has been realised")
        ok(pg.locator("#tx_today tbody tr").count() == 1 and "HDFC Flexi" in pg.inner_text("#tx_today"), "if-sold-today table lists the fund")
        ok(re.search(r"₹[\d,]+", pg.inner_text("#tx_extra")) is not None, "extra tax is a rupee amount: " + pg.inner_text("#tx_extra"))
        ok(pg.locator("#tx_slab").input_value() == "30" and pg.locator("#tx_cess").is_checked(), "defaults: slab 30, cess on")
        # with a redemption
        load([entry("a1", HDFC, 2022, 1, 5, 5000, redemptions=[{"date": "2025-06-10", "amount": 50000}])])
        pg.click("#tab_tax"); pg.wait_for_selector("#tx_years", timeout=15000); time.sleep(.5)
        ok(pg.locator("#tx_years tbody tr").count() == 1 and "2025-26" in pg.inner_text("#tx_years"), "one financial year with a realised gain: 2025-26")
        pg.click("button.tx_sales"); time.sleep(.3)
        ok("Equity long-term" in pg.inner_text("#tx_years") and pg.locator("#tx_years tr.panel tbody tr").count() >= 1, "Sales list opens with the pieces")
        ok(pg.locator("select.tx_class").first.input_value() == "equity", "fund class from its category: equity")
        pg.screenshot(path="/tmp/tax1.png", full_page=True)
        # override the class: gains move to the slab column
        pg.select_option("select.tx_class", "specified"); time.sleep(1.2)
        ok("changed by you" in pg.inner_text("#tx_funds"), "override is marked")
        cells = [c.strip() for c in pg.locator("#tx_years tbody tr").first.locator("td").all_inner_texts()]
        ok(cells[2] in ("+₹0", "−₹0") and cells[4] not in ("+₹0", "−₹0"), f"units bought in 2022 held over 24 months as a debt fund: gain moves from Equity long-term to Other long-term {cells[1:5]}")
        # settings survive a reload
        pg.fill("#tx_slab", "20"); time.sleep(1.0)
        pg.reload(); pg.wait_for_selector("#tab_tax"); time.sleep(1); pg.click("#tab_tax"); pg.wait_for_selector("#tx_years", timeout=15000)
        ok(pg.locator("#tx_slab").input_value() == "20" and pg.locator("select.tx_class").first.input_value() == "specified", "slab and class override are remembered after a reload")
        ok(errs == [], f"no page errors {errs}")
finally:
    srv.terminate()
print("FAILS:", bad)
