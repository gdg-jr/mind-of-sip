import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V73: the tax engine (app/tax.py) against cases worked out by hand. No browser, no server.
import sys; sys.path.insert(0, _ROOT)
from datetime import date
from app import tax, calc
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
def near(a, b): return abs(a - b) < 0.02
D = date
def ev(d, units, amount): return {"date": d, "units": units, "amount": amount}
def pieces_for(events, cls="equity", slab=.3, navs=None):
    p, lots = tax.match_fifo(events); return tax.make_pieces(p, cls, slab, navs), lots
def fy(pieces, slab=.3, cess=True, **kw):
    y = {}; [y.setdefault(tax.fy_start(p["sale_date"]), []).append(p) for p in pieces]
    return tax.chain(y, slab, cess, **kw)

# 1. classification
ok(tax.classify("Equity Scheme - Flexi Cap Fund") == "equity", "classify: equity scheme")
ok(tax.classify("Debt Scheme - Liquid Fund") == "specified", "classify: debt scheme")
ok(tax.classify("Hybrid Scheme - Arbitrage Fund") == "equity" and tax.classify("Hybrid Scheme - Conservative Hybrid Fund") == "specified", "classify: hybrids")
ok(tax.classify("Other Scheme - Index Funds") == "equity" and tax.classify("Other Scheme - FoF Overseas") == "other" and tax.classify("") == "other", "classify: index = equity, overseas FoF / unknown = other")
ok(tax.classify("Other Scheme - Gold ETF") == "other", "classify: gold ETF = other")
ok(tax.fy_start(D(2026, 3, 31)) == 2025 and tax.fy_start(D(2026, 4, 1)) == 2026, "financial year boundaries (1 April)")

# 2. FIFO split: 100 units bought 2024-01-01 for 10000, 100 units 2025-02-01 for 20000, 150 units sold 2025-03-01 for 30000
ps, lots = pieces_for([ev(D(2024, 1, 1), 100, 10000), ev(D(2025, 2, 1), 100, 20000), ev(D(2025, 3, 1), -150, 30000)])
ok(len(ps) == 2 and ps[0]["units"] == 100 and near(ps[0]["cost"], 10000) and near(ps[0]["proceeds"], 20000) and ps[0]["bucket"] == "eq_lt", "FIFO: oldest 100 units first, long-term, cost 10000 -> 20000")
ok(ps[1]["units"] == 50 and near(ps[1]["cost"], 10000) and near(ps[1]["proceeds"], 10000) and ps[1]["bucket"] == "eq_st" and near(ps[1]["gain"], 0), "FIFO: next 50 units from the second lot, short-term, no gain")
ok(len(lots) == 1 and near(lots[0]["units"], 50), "FIFO: 50 units left")

# 3. equity short-term, after 23 Jul 2024: gain 2000 -> 20% = 400, cess 16
r = fy(pieces_for([ev(D(2025, 1, 10), 100, 10000), ev(D(2025, 6, 10), -100, 12000)])[0])[2025]
ok(near(r["tax"], 400) and near(r["cess"], 16) and near(r["total_tax"], 416), "equity short-term: 20% of 2000 + 4% cess = 416")
# 4. equity long-term inside the exemption
r = fy(pieces_for([ev(D(2023, 1, 10), 100, 10000), ev(D(2025, 3, 10), -100, 15000)])[0])[2024]
ok(near(r["total_tax"], 0) and near(r["exemption_used"], 5000), "equity long-term gain of 5000: inside the 1.25 lakh exemption, tax 0")
# 5. above the exemption: gain 300000 -> (300000-125000) * 12.5% = 21875, cess 875
r = fy(pieces_for([ev(D(2023, 1, 10), 1000, 100000), ev(D(2025, 3, 10), -1000, 400000)])[0])[2024]
ok(near(r["tax"], 21875) and near(r["total_tax"], 22750) and near(r["exemption_left"], 0), "equity long-term gain 3 lakh: 12.5% on 1.75 lakh = 21875 (+cess 22750)")
# 6. the exemption is shared by all funds: 80000 + 80000 gains in one year
a = pieces_for([ev(D(2023, 1, 10), 100, 10000), ev(D(2025, 3, 10), -100, 90000)])[0]
b = pieces_for([ev(D(2023, 1, 10), 100, 10000), ev(D(2025, 3, 11), -100, 90000)])[0]
r = fy(a + b, cess=False)[2024]
ok(near(r["taxable"]["eq_lt"], 35000) and near(r["tax"], 4375), "two funds, 80000 + 80000 long-term: one exemption, 35000 taxable -> 4375")
# 7. short-term loss absorbs a long-term gain; long-term loss cannot absorb a short-term gain
st_loss = pieces_for([ev(D(2025, 1, 10), 100, 30000), ev(D(2025, 2, 10), -100, 10000)])[0]          # -20000 short-term
lt_gain = pieces_for([ev(D(2023, 1, 10), 100, 10000), ev(D(2025, 3, 10), -100, 160000)])[0]          # +150000 long-term
r = fy(st_loss + lt_gain, cess=False)[2024]
ok(near(r["taxable"]["eq_lt"], 5000) and near(r["tax"], 625), "short-term loss 20000 against long-term gain 150000: 130000 - 125000 = 5000 -> 625")
lt_loss = pieces_for([ev(D(2023, 1, 10), 100, 30000), ev(D(2025, 2, 10), -100, 10000)])[0]           # -20000 long-term
st_gain = pieces_for([ev(D(2025, 1, 10), 100, 10000), ev(D(2025, 3, 1), -100, 40000)])[0]            # +30000 short-term
r = fy(lt_loss + st_gain, cess=False)[2024]
ok(near(r["tax"], 6000) and near(r["carry_lt"], 20000), "long-term loss does NOT reduce a short-term gain: tax 6000, loss 20000 carried on")
# 8. carry forward of a short-term loss to the next year
y1 = pieces_for([ev(D(2024, 8, 10), 100, 20000), ev(D(2024, 9, 10), -100, 10000)])[0]                # FY2024-25: -10000
y2 = pieces_for([ev(D(2025, 5, 10), 100, 10000), ev(D(2025, 8, 10), -100, 40000)])[0]                # FY2025-26: +30000
c = fy(y1 + y2, cess=False)
ok(near(c[2024]["carry_st"], 10000) and near(c[2025]["taxable"]["eq_st"], 20000) and near(c[2025]["tax"], 4000), "loss of 10000 carried to next year: 30000 - 10000 = 20000 -> 4000")
# 9. specified debt fund bought after 1 Apr 2023 is always slab: 10000 gain, 30% slab = 3000 (+cess 120)
r = fy(pieces_for([ev(D(2024, 1, 1), 100, 10000), ev(D(2026, 1, 1), -100, 20000)], cls="specified")[0])[2025]
ok(near(r["tax"], 3000) and near(r["cess"], 120) and near(r["taxable"]["slab_st"], 10000), "debt fund bought after 1 Apr 2023: slab rate even after 2 years")
# 10. non-equity bought before April 2023, held more than 24 months: 12.5%
r = fy(pieces_for([ev(D(2022, 1, 1), 100, 10000), ev(D(2025, 1, 2), -100, 20000)], cls="specified")[0], cess=False)[2024]
ok(near(r["tax"], 1250) and near(r["taxable"]["oth_lt"], 10000), "debt fund bought before April 2023, held over 24 months: 12.5%")
r = fy(pieces_for([ev(D(2022, 1, 1), 100, 10000), ev(D(2023, 12, 1), -100, 20000)], cls="other")[0], cess=False)[2023]
ok(near(r["taxable"]["slab_st"], 10000) and near(r["tax"], 3000), "non-equity held under 24 months: slab")
# 11. old rates before 23 Jul 2024: ST 15%, exemption 1 lakh
r = fy(pieces_for([ev(D(2024, 1, 10), 100, 10000), ev(D(2024, 3, 1), -100, 20000)])[0], cess=False)[2023]
ok(near(r["tax"], 1500), "equity short-term sold before 23 Jul 2024: 15%")
r = fy(pieces_for([ev(D(2021, 1, 10), 1000, 100000), ev(D(2024, 3, 1), -1000, 300000)])[0], cess=False)[2023]
ok(near(r["exemption_limit"], 100000) and near(r["tax"], 10000), "equity long-term FY 2023-24: 1 lakh exemption, 10% on 1 lakh = 10000")
# 12. grandfathering
navs = [(D(2018, 1, 30), 140.0), (D(2018, 1, 31), 150.0), (D(2018, 2, 1), 155.0)]
p = pieces_for([ev(D(2017, 6, 1), 100, 10000), ev(D(2025, 1, 1), -100, 20000)], navs=navs)[0][0]
ok(near(p["cost_used"], 15000) and near(p["gain"], 5000) and p["grandfathered"], "grandfathering: cost lifted to the 31 Jan 2018 value (15000), gain 5000")
p = pieces_for([ev(D(2017, 6, 1), 100, 10000), ev(D(2025, 1, 1), -100, 12000)], navs=navs)[0][0]
ok(near(p["cost_used"], 12000) and near(p["gain"], 0), "grandfathering: never above the sale value (no artificial loss)")
p = pieces_for([ev(D(2017, 6, 1), 100, 20000), ev(D(2025, 1, 1), -100, 30000)], navs=navs)[0][0]
ok(near(p["cost_used"], 20000) and not p["grandfathered"], "grandfathering: actual cost kept when it is higher")
# 13. loss inside a bucket across the 23 Jul 2024 date offsets
pr = pieces_for([ev(D(2024, 5, 1), 100, 10000), ev(D(2024, 6, 1), -100, 20000), ev(D(2024, 8, 1), 100, 20000), ev(D(2024, 9, 1), -100, 15000)])[0]
r = fy(pr, cess=False)[2024]   # +10000 before, -5000 after -> net 5000 at the old 15%
ok(near(r["gross"]["eq_st"], 5000) and near(r["tax"], 750), "gain before and loss after 23 Jul 2024 net off: 5000 at 15% = 750")

# 14. compute(): realised + 'if sold today'
calc.CATEGORY["900"] = "Equity Scheme - Large Cap Fund"
fund = {"scheme_code": "900", "fund": "Test Large Cap Direct Growth", "latest_nav": 200.0, "latest_nav_date": "2026-12-01",
        "records": [{"date": "2025-01-10", "units": 100.0, "amount": 10000.0}, {"date": "2025-03-10", "units": 100.0, "amount": 15000.0},
                    {"date": "2025-06-10", "units": -50.0, "amount": 10000.0}]}
out = tax.compute([fund], lambda c: [], slab=30, cess_on=True, today=D(2026, 12, 5))
y = {r["fy"]: r for r in out["years"]}
ok(list(y) == ["2025-26"] and near(y["2025-26"]["gross"]["eq_st"], 5000) and near(y["2025-26"]["total_tax"], 1040), "compute: sale of 50 units (cost 5000, got 10000) -> short-term 5000, tax 1000 + cess = 1040")
t = out["today"]
# open: 50 units from 2025-01-10 (cost 5000, long-term by 2026-12-01 -> value 10000, gain 5000) + 100 units from 2025-03-10 (cost 15000 -> 20000, gain 5000, long-term)
ok(near(t["gain"], 10000) and near(t["totals"]["eq_lt"], 10000) and near(t["totals"]["eq_st"], 0), "if sold today: 10000 gain, all long-term by now")
ok(t["fy"] == "2026-27", "today is in financial year 2026-27")
ok(near(t["extra_tax"], 0) and near(t["exemption_left_after"], 115000), "if sold today: inside the exemption, extra tax 0, exemption left 1,15,000")
ok(out["funds"][0]["class"] == "equity" and not out["funds"][0]["overridden"], "fund class taken from its category")
out2 = tax.compute([fund], lambda c: [], slab=30, cess_on=False, overrides={"900": "specified"}, today=D(2026, 12, 5))
ok(out2["funds"][0]["overridden"] and out2["funds"][0]["class"] == "specified" and out2["years"][0]["gross"]["slab_st"] > 0, "overriding the class to debt moves the gains to the slab bucket")
print("FAILS:", bad)
