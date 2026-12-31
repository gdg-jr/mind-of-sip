import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V84: the full fund list has no repeats, also when MFApi repeats a fund inside one page (or as text vs number).
import sys; sys.path.insert(0, _ROOT)
from app import calc
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
class R:
    def __init__(s, d): s.d = d
    def raise_for_status(s): pass
    def json(s): return s.d
class C:
    def __init__(s, pages): s.p = list(pages)
    def get(s, url, params=None): return R(s.p.pop(0) if s.p else [])
A = {"schemeCode": 119721, "schemeName": "SBI LARGE & MIDCAP FUND - Direct Plan - Growth"}
B = {"schemeCode": 119598, "schemeName": "SBI Large Cap Fund - Direct Plan - Growth"}
out = calc._fetch_all_schemes(C([[A, A, B, dict(B, schemeCode="119598")], [A, B], []]))
ok([o["schemeCode"] for o in out] == [119721, 119598], f"each fund once: {[o['schemeCode'] for o in out]}")
out = calc._fetch_all_schemes(C([{"data": [A, B, A]}]))
ok(len(out) == 2, "dict answer: repeats inside one page removed")
out = calc._fetch_all_schemes(C([[A, {"schemeCode": 5, "schemeName": ""}, B]]))
ok(len(out) == 2, "empty names still skipped")
calc._fundlist.update(at=__import__("time").time(), items=calc._fetch_all_schemes(C([[A, A, B, B]])))
j = calc.fund_page(q="large", direct=True)
ok(j["total"] == 2 and len({i["schemeCode"] for i in j["items"]}) == 2, f"Find fund name page: {j['total']} funds, no repeats")
print("FAILURES:", bad); sys.exit(1 if bad else 0)
