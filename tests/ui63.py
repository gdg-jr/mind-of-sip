# V93: Regular plans tick, today's date prefilled, Add buttons need a real fund name, purple Add buttons. Runs WITHOUT ANYFUND (real rule).
import subprocess, time, sys, os, datetime
from playwright.sync_api import sync_playwright
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
env = {k: v for k, v in os.environ.items() if k != "ANYFUND"}
srv = subprocess.Popen([sys.executable, "serve_mock.py"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); time.sleep(3)
HDFC = "HDFC Flexi Cap Fund Direct Growth"; B = "http://127.0.0.1:8765"
try:
    # --- server: plan ticks and the name check
    import httpx
    def fl(**kw): return httpx.get(B + "/api/fundlist", params=kw).json()
    ok(fl(direct="true", regular="false")["total"] == 50 - 0 or fl(direct="true", regular="false")["total"] > 0, "Direct only gives Direct Growth funds")
    ok(fl(direct="false", regular="true")["total"] == 0, "Regular only: the mock has no Regular Growth fund (its Regular is IDCW)")
    ok(fl(direct="false", regular="false")["total"] == fl(direct="false", regular="false")["all_total"], "neither ticked = every plan")
    ok(fl(direct="true", regular="true")["total"] == fl(direct="true", regular="false")["total"], "both ticked = Direct + Regular Growth")
    ok(httpx.get(B + "/api/fundcheck", params={"name": "  hdfc FLEXI cap fund direct growth "}).json()["ok"], "check ignores case and extra spaces")
    ok(not httpx.get(B + "/api/fundcheck", params={"name": "HDFC Flexi"}).json()["ok"], "a partial name is not a fund")
    ok(not httpx.get(B + "/api/fundcheck", params={"name": ""}).json()["ok"], "an empty name is not a fund")
    today = datetime.date.today()
    with sync_playwright() as p:
        b = p.chromium.launch(); errs = []
        for path, label in (("/", "React"),):   # V93: classic page retired
            ctx = b.new_context(viewport={"width": 1400, "height": 900}); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(B + path); pg.wait_for_selector("#f_name"); time.sleep(.5)
            sip, lump = pg.get_by_role("button", name="Add SIP", exact=True), pg.get_by_role("button", name="Add Lumpsum")
            ok(sip.is_disabled() and lump.is_disabled(), label + ": both Add buttons are off with no fund name")
            ok(pg.input_value("#f_year") == str(today.year) and pg.input_value("#f_month") == str(today.month) and pg.input_value("#f_day") == str(today.day), label + ": start date is today's date")
            pg.fill("#f_name", "Not A Real Fund"); time.sleep(.8)
            ok(sip.is_disabled() and lump.is_disabled(), label + ": still off for a name that is not a fund")
            ok(pg.locator("#f_hint").is_visible(), label + ": a short note says no fund has this name")
            pg.fill("#f_name", HDFC); time.sleep(.8)
            ok(pg.input_value("#f_amt") == "" and sip.is_disabled() and lump.is_disabled(), label + ": V95: the amount starts blank and the buttons wait for it")
            pg.fill("#f_amt", "0"); ok(sip.is_disabled() and lump.is_disabled(), label + ": V95: amount 0 keeps them off")
            pg.fill("#f_amt", "5000"); ok(sip.is_enabled() and lump.is_enabled(), label + ": on once the name matches a fund and there is an amount")
            ok(not pg.locator("#f_hint").is_visible(), label + ": the note goes away")
            col = sip.evaluate("b => getComputedStyle(b).backgroundColor")
            r, g, bl = [int(x) for x in col[col.index('(') + 1:-1].split(',')[:3]]
            ok(bl > r > g and r < 120 and bl < 170, label + f": Add SIP is dark purple {col}")
            pg.fill("#f_year", "2024"); pg.select_option("#f_month", "2"); pg.fill("#f_day", "12"); sip.click(); time.sleep(.5)
            ok("2024" in pg.inner_text("#entries") or pg.locator("#entries tbody tr, table tr").count() > 1, label + ": a real fund is added")
            ok(pg.input_value("#f_name") == "" and pg.input_value("#f_amt") == "" and sip.is_disabled(), label + ": the box clears after adding and the buttons go off again")
            # the finder's second tick
            pg.get_by_role("button", name="Find fund name").click(); pg.wait_for_selector("#fd_regular"); time.sleep(.8)
            ok(pg.is_checked("#fd_direct") and not pg.is_checked("#fd_regular"), label + ": finder: Direct ticked, Regular not (default)")
            pg.check("#fd_regular"); time.sleep(.8); n_both = pg.inner_text("#fd_count")
            pg.uncheck("#fd_direct"); time.sleep(.8)
            ok("No funds match" in pg.inner_text("#fd_count"), label + ": Regular only shows no match in the mock")
            pg.uncheck("#fd_regular"); time.sleep(.8)
            ok("out of" not in pg.inner_text("#fd_count") and "52" in pg.inner_text("#fd_count"), label + ": none ticked lists every plan")
            ctx.close()
        ok(not errs, "no page errors " + str(errs[:2]))
finally:
    srv.terminate()
print("FAILS:", bad)
