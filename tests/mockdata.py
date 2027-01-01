import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
import sys
from datetime import date, timedelta
sys.path.insert(0, _ROOT)
import httpx
from app import calc

def history(start, growth, drop_from=None):
    d, i, data = date(2021, 1, 1), 0, []
    while d <= date(2026, 12, 4):
        if d.weekday() < 5:
            nav = start + i * growth
            if drop_from and d >= drop_from:   # simulate a falling fund
                nav = start + i * growth - (d - drop_from).days * 0.08
            data.append({"date": d.strftime("%d-%m-%Y"), "nav": f"{nav:.4f}"}); i += 1
        d += timedelta(days=1)
    data.reverse()
    return data

FUNDS = {
  1: ("HDFC Flexi Cap Fund Direct Growth", "HDFC Mutual Fund", history(100, 0.05)),
  2: ("Parag Parikh Flexi Cap Fund Direct Growth", "PPFAS Mutual Fund", history(80, 0.07)),
  3: ("SBI Bluechip Fund Direct Growth", "SBI Mutual Fund", history(120, 0.01, drop_from=date(2023, 6, 1))),
  4: ("HDFC Small Cap Fund Direct Growth", "HDFC Mutual Fund", history(90, 0.03)),
}
CATEGORY = {1: "Equity Scheme - Flexi Cap Fund", 2: "Equity Scheme - Flexi Cap Fund", 3: "Equity Scheme - Large Cap Fund", 4: "Equity Scheme - Small Cap Fund"}   # V73: the tax class comes from this
EXTRA = [(1000 + i, f"ICICI Prudential Test Fund {i:02d} Direct Plan Growth") for i in range(45)] + \
        [(2000, "Axis Bluechip Fund Regular Plan IDCW"), (2001, "Axis Bluechip Fund Direct Plan Growth"), (2002, "Aaa Unknown House Fund Direct Growth")]
def handler(req):
    if "amfiindia" in req.url.host:   # V96: AMFI has nothing newer, so every other test keeps its numbers (test_amfi.py has its own answers)
        return httpx.Response(200, json={"message": "No records to display"})
    if req.url.path.rstrip("/").endswith("/mf") and "search" not in req.url.path:
        lim, off = int(req.url.params.get("limit", 100000)), int(req.url.params.get("offset", 0))
        allr = [{"schemeCode": k, "schemeName": v[0]} for k, v in FUNDS.items()] + [{"schemeCode": c, "schemeName": n} for c, n in EXTRA]
        return httpx.Response(200, json=allr[off:off + lim])
    if req.url.path.endswith("/search"):
        q = req.url.params["q"].lower()
        res = [{"schemeCode": k, "schemeName": v[0]} for k, v in FUNDS.items()]
        res.sort(key=lambda r: -sum(w in r["schemeName"].lower() for w in q.split()))
        return httpx.Response(200, json=res)
    code = int(req.url.path.rstrip("/").split("/")[-1])
    name, house, data = FUNDS[code]
    return httpx.Response(200, json={"meta": {"fund_house": house, "scheme_name": name, "scheme_category": CATEGORY.get(code, "Equity Scheme - Flexi Cap Fund")}, "data": data})

def install():
    real = httpx.Client
    calc.httpx.Client = lambda **kw: real(transport=httpx.MockTransport(handler))
