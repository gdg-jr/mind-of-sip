import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__))   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V96: the "Last updated" line names AMFI only when days were filled in from there.
import json, subprocess, sys, time
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
srv = subprocess.Popen([sys.executable, _os.path.join(_HERE, "serve_mock.py")], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT); time.sleep(3)
E1 = {"id": "a1", "kind": "sip", "fund_name": "HDFC Flexi Cap Fund Direct Growth", "start_year": 2024, "start_month": 1, "day_of_month": 10, "amount": 5000, "end_date": None, "redemptions": [], "pauses": [], "switched_from": None}
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for filled in (0, 1):
            pg = b.new_context(viewport={"width": 1300, "height": 900}).new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            def answer(route):   # the mock AMFI has nothing newer, so the count is put into the real answer here
                r = route.fetch(); j = r.json(); j["source"]["amfi_funds"] = filled; route.fulfill(response=r, body=json.dumps(j))
            pg.route("**/api/calculate", answer)
            pg.goto("http://127.0.0.1:8765/"); pg.wait_for_selector("#f_name")
            pg.evaluate("l => { localStorage.setItem('sip-entries', JSON.stringify(l)); localStorage.removeItem('sip-calc'); }", [E1]); pg.reload(); pg.wait_for_selector("#f_name"); time.sleep(.4)
            pg.get_by_role("button", name="Calculate", exact=True).click(); pg.wait_for_selector("#results .card")
            t = " ".join(pg.locator("#results span.muted", has_text="Last updated").first.inner_text().split())
            want = "Source: MFApi.in, newest days from AMFI" if filled else "Source: MFApi.in"
            ok(t.endswith(want) and not errs, f"filled={filled}: {t} {errs}")
finally:
    srv.terminate()
print("FAILURES:", bad); sys.exit(1 if bad else 0)
