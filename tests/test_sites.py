import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
import sys; sys.path.insert(0, _ROOT)
from fastapi.testclient import TestClient
from app.main import app
from app import calc
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
c = TestClient(app)
j = c.get("/api/amc-sites").json()["sites"]
ok(len(j) >= 48 and all(v.startswith("https://") for v in j.values()), f"{len(j)} keys, all https")
ok(calc.amc_site("HDFC Mutual Fund") == "https://www.hdfcfund.com", "HDFC")
ok(calc.amc_site("PPFAS Mutual Fund") == calc.amc_site("Parag Parikh Mutual Fund") != None, "PPFAS alias = Parag Parikh")
ok(calc.amc_site("Kotak Mahindra Mutual Fund") == calc.amc_site("Kotak Mutual Fund"), "Kotak Mahindra alias")
ok(calc.amc_site("Nobody Mutual Fund") is None and calc.amc_site("") is None, "unknown / empty = None")
import json, os
raw = json.load(open(_ROOT + "/app/amc_sites.json"))
ok(all(k.startswith("_") or v["url"].startswith("https://") for k, v in raw.items()), "file: every url is https")
print("FAILURES", bad)
