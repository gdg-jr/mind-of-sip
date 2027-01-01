import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V96: days missing at MFApi.in are filled in from AMFI; MFApi stays the main source and a slow or broken AMFI never stops a calculation. Made-up NAVs.
import sys, time; sys.path.insert(0, _ROOT)
from datetime import date, datetime, timedelta
import httpx
from app import calc
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)

today = datetime.now(calc.IST).date()
def workdays(n):   # the last n working days before today, oldest first
    out, d = [], today - timedelta(days=1)
    while len(out) < n:
        if calc.next_trading_day(d)[0] == d: out.append(d)
        d -= timedelta(days=1)
    return out[::-1]
DAYS = workdays(300)
NAV = {d: round(100 + i * 0.1, 4) for i, d in enumerate(DAYS)}
LAST = DAYS[-4]                       # MFApi stops here: three working days are missing
state = {"mode": "good", "amfi": 0, "upto": LAST}

def amfi_answer(req):
    frm = date.fromisoformat(req.url.params["from_date"])
    recs = [{"date": d.isoformat(), "nav": n} for d, n in NAV.items() if d >= frm]
    m = state["mode"]
    if m == "other": recs = [dict(r, nav=r["nav"] * 2) for r in recs]
    if m == "nooverlap": recs = [r for r in recs if r["date"] != frm.isoformat()]
    if m == "weekend": recs.append({"date": next(LAST + timedelta(days=i) for i in range(1, 9) if (LAST + timedelta(days=i)).weekday() == 5).isoformat(), "nav": 999})
    if m == "zero": recs[-1]["nav"] = 0
    groups = [{"nav_name": "X", "historical_records": recs}]
    return httpx.Response(200, json={"data": {"nav_groups": groups * (2 if m == "twogroups" else 1)}})

def handler(req):
    if "amfiindia" in req.url.host:
        state["amfi"] += 1
        m = state["mode"]
        if m == "down": raise httpx.ConnectError("down")
        if m == "500": return httpx.Response(500)
        if m == "html": return httpx.Response(200, text="<html>changed</html>")
        if m == "none": return httpx.Response(200, json={"message": "No records to display"})
        if m == "slow": time.sleep(1.5)
        return amfi_answer(req)
    if req.url.path.endswith("/search"):
        return httpx.Response(200, json=[{"schemeCode": 900, "schemeName": "Test Fund Direct Growth"}])
    return httpx.Response(200, json={"meta": {"fund_house": "Test Mutual Fund"}, "data": [{"date": d.strftime("%d-%m-%Y"), "nav": str(n)} for d, n in NAV.items() if d <= state["upto"]]})
real = httpx.Client
calc.httpx.Client = lambda **kw: real(transport=httpx.MockTransport(handler))
client = calc.httpx.Client()
def fresh(mode, upto=LAST):
    calc._amfi.clear(); calc._amfi_state["off_until"] = 0; state.update(mode=mode, amfi=0, upto=upto)
def load(codes=(900,)):
    r, f = calc.load_navs_many(client, codes); return r[codes[0]][0], f

fresh("good"); navs, filled = load()
ok(navs == sorted(NAV.items()) and filled == {900}, "the three missing days come from AMFI, in order, no day twice")
load(); ok(state["amfi"] == 1, "the answer is reused, AMFI is not asked again at once")
state["upto"] = DAYS[-2]; navs, filled = load()
ok(len(navs) == 300 and state["amfi"] == 1, "MFApi catches up partly: still no day twice")
fresh("good", DAYS[-1]); navs, filled = load()
ok(state["amfi"] == 0 and not filled, "MFApi up to date: AMFI is not asked")
fresh("good"); load((900, 901, 902)); ok(state["amfi"] == 3, "one request per fund")
for m, why in [("other", "NAV of the common day differs"), ("nooverlap", "common day missing"), ("twogroups", "two funds in the answer"), ("none", "AMFI has nothing newer")]:
    fresh(m); navs, filled = load(); ok(navs[-1][0] == LAST and not filled, "not used: " + why)
fresh("weekend"); navs, _ = load(); ok(all(d.weekday() < 5 for d, _ in navs), "weekend NAVs left out")
fresh("zero"); navs, _ = load(); ok(navs[-1][0] == DAYS[-2], "a NAV of 0 is left out")
for m in ("down", "500", "html"):
    fresh(m); navs, filled = load(); load()
    ok(navs[-1][0] == LAST and not filled and state["amfi"] == 1, f"AMFI {m}: MFApi's NAVs are used, and AMFI is left alone for a while")
calc.AMFI_WAIT = 0.3; fresh("slow"); t = time.time(); navs, _ = load(); took = time.time() - t
ok(took < 1 and navs[-1][0] == LAST, f"slow AMFI: the calculation goes on without it ({took:.1f}s)")
time.sleep(1.8); navs, _ = load(); ok(len(navs) == 300 and state["amfi"] == 1, "slow AMFI: the late answer is used by the next calculation"); calc.AMFI_WAIT = 8
calc.AMFI_ON = False; fresh("good"); load(); ok(state["amfi"] == 0, "SIP_AMFI=0: AMFI is not asked"); calc.AMFI_ON = True

at = lambda *a: datetime(*a, tzinfo=calc.IST)
ok(not calc._nav_is_late(date(2026, 12, 4), at(2026, 12, 7, 12)), "Friday's NAV on Monday noon is not late")
ok(calc._nav_is_late(date(2026, 12, 4), at(2026, 12, 7, 21)) and calc._nav_is_late(date(2026, 12, 4), at(2026, 12, 8, 8)), "it is from Monday 9 pm")
ok(not calc._nav_is_late(date(2024, 1, 5), at(2026, 12, 8, 8)), "a fund closed years ago is not asked")

E1 = [{"id": "a", "kind": "sip", "fund_name": "Test Fund Direct Growth", "start_year": DAYS[0].year, "start_month": DAYS[0].month, "day_of_month": DAYS[-2].day, "amount": 1000}]
fresh("good"); o = calc.run([dict(e) for e in E1], client)
ok(o["latest_nav_date"] == DAYS[-1].isoformat() and o["source"]["amfi_funds"] == 1 and "AMFI" in o["source"]["name"], "calculation: latest NAV date and source show the AMFI days")
ok(any(r["date"] == DAYS[-2].isoformat() and r["nav"] == NAV[DAYS[-2]] for r in o["sips"][0]["records"]), "an instalment on a filled-in day is bought at that day's NAV")
fresh("down"); o = calc.run([dict(e) for e in E1], client)
ok(o["latest_nav_date"] == LAST.isoformat() and o["source"] == {"name": "MFApi.in", "url": "https://www.mfapi.in/", "amfi_funds": 0}, "AMFI down: same result as before V96")
from fastapi.testclient import TestClient
from app import main
fresh("good"); r = TestClient(main.app).post("/api/tax", json={"entries": E1})
ok(r.status_code == 200 and state["amfi"] == 1, f"tax tab works and shares the answer ({r.status_code})")
print("FAILURES:", bad); sys.exit(1 if bad else 0)
