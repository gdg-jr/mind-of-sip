import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V97: app/holidays.json is edited by hand once a year, so its shape is checked here; 2027 is official, 2028 tentative.
import sys; sys.path.insert(0, _ROOT)
from datetime import date
from app import calc
from app.main import market_holidays
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)

D = date.fromisoformat
years = calc.holiday_data()
for y, info in years.items():
    ds = [h["date"] for h in info["holidays"]]; stars = [h["name"] for h in info["holidays"] if "*" in h["name"]]
    ok(ds == sorted(set(ds)) and all(D(d).year == int(y) for d in ds), f"{y}: dates are valid, in order, not repeated, in the right year")
    ok(info["status"] == ("official" if info["official"] else "tentative") and bool(info["source"]), f"{y}: status and official flag agree, source given")
    ok(not (info["official"] and stars), f"{y}: an official list has no * marks {stars}")
    ok(all(f"{y}-{f}" in ds for f in ("01-26", "04-14", "05-01", "08-15", "10-02", "12-25")), f"{y}: the fixed-date holidays are there")

# NSE/CMTR/78111: the 10 weekday closures and the 9 holidays on a weekend
a = market_holidays(2027)
ok(a["official"] and "NSE/CMTR/78111" in a["source"], "2027 is official and names the circular")
ok([h["date"][5:] for h in a["holidays"] if not h["weekend"]] == ["01-26", "03-10", "03-22", "03-26", "04-14", "04-15", "04-19", "05-17", "06-16", "10-29"], "2027 weekday closures are those of the circular")
ok([h["date"][5:] for h in a["holidays"] if h["weekend"]] == ["03-06", "05-01", "08-15", "09-04", "10-02", "10-09", "10-30", "11-14", "12-25"], "2027 weekend holidays are those of the circular")
b = market_holidays(2028)
ok(b["published"] and (b["weekday_count"], b["weekend_count"]) == (14, 4), f"2028: {b['weekday_count']} weekday closures, {b['weekend_count']} on a weekend")
# a purchase moves over the 2028 holidays as well
ok(calc.next_trading_day(D("2028-04-14"))[0] == D("2028-04-17"), "Good Friday 2028 moves to Monday")
ok(calc.next_trading_day(D("2028-10-17"))[0] == D("2028-10-19"), "Diwali 2028 skips both days")
print("FAILURES:", bad); sys.exit(1 if bad else 0)
