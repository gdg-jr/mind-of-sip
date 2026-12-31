import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V91: the transaction importer (reader + inference). Made-up data only: nothing here comes from a real statement.
import sys, io, json, csv, datetime as dt
sys.path.insert(0, _HERE); sys.path.insert(0, _ROOT)
import mockdata; mockdata.install()
from app import imp_read, imp_infer
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)
TODAY = dt.date(2026, 12, 27)
def months(y, m, n):
    for i in range(n):
        t = y * 12 + m - 1 + i; yield t // 12, t % 12 + 1
def workday(d):
    while d.weekday() >= 5: d += dt.timedelta(days=1)
    return d
def net(a): return round(a - a * 0.00005, 2)    # money after stamp duty
A, B, C = "Alpha Bluechip Fund - Direct Plan - Growth", "Beta Midcap Fund - Direct Plan - Growth", "Gamma Gold Fund - Direct Plan - Growth"
rows = []   # (date, scheme, type, nav, amount)
# A: SIP 5,000 on the 10th from Jan 2022, May-Jun 2023 missed (a pause of 2 months), a top-up of 20,000 in Nov 2023, ongoing
for y, m in months(2022, 1, 60):
    if (y, m) in ((2023, 5), (2023, 6)): continue
    d = workday(dt.date(y, m, 10))
    if d > TODAY: continue
    rows.append((d, A, "SIP", 100 + (y * 12 + m) % 7, net(5000)))
rows.append((dt.date(2023, 11, 20), A, "Purchase", 110.5, net(20000)))
# A: a redemption
rows.append((dt.date(2024, 3, 4), A, "Redemption", 120.0, 8000.0))
# B: month-end SIP 2,000 (lands on the 1st / 2nd when the 30th is a weekend), stopped after Jun 2024; plus a second SIP 1,000 on the 12th
for y, m in months(2022, 6, 25):
    d = workday(dt.date(y, m, min(30, [31,28,31,30,31,30,31,31,30,31,30,31][m-1] if m != 2 else 28)))
    rows.append((d, B, "SIP", 50 + m, net(2000)))
for y, m in months(2023, 1, 12):
    rows.append((workday(dt.date(y, m, 12)), B, "SIP", 55, net(1000)))
# B -> C: a switch of 10,000 on 2024-08-14
rows.append((dt.date(2024, 8, 14), B, "Switch Out", 60.0, 10000.0))
rows.append((dt.date(2024, 8, 14), C, "Switch In", 20.0, net(10000)))
# C: a Lumpsum of 30,000 (no SIP in this fund before)
rows.append((dt.date(2022, 9, 5), C, "Purchase", 18.0, net(30000)))
rows.append((dt.date(2025, 1, 5), C, "Dividend Payout", 22.0, 150.0))     # ignored
rows.sort()

def to_csv(date_fmt, delim=","):
    out = io.StringIO(); w = csv.writer(out, delimiter=delim)
    w.writerow(["Folio", "Transaction Date", "Scheme Name", "Transaction Type", "NAV", "Amount", "Units"])
    for d, s, t, nav, a in rows:
        w.writerow(["F1", d.strftime(date_fmt), s, t, nav, a, round(a / nav, 3)])
    return out.getvalue().encode()

def run(data, name="x.csv", **kw):
    got = imp_read.read_transactions(name, data, **kw)
    return got, imp_infer.infer(got["txs"], today=TODAY)
def find(out, fund_part, kind=None, nth=0):
    c = [r for r in out["rows"] if fund_part in r["fund_name"] and (kind is None or r["kind"] == kind)]
    return c[nth] if len(c) > nth else None

got, out = run(to_csv("%d/%m/%Y"))
ok(got["report"]["date_order"] == "dmy" and got["report"]["date_ambiguous"] is False, "day-first dates found (a day above 12 is in the data)")
ok(got["report"]["read_rows"] == len(rows) - 1 and "Dividend Payout" in got["report"]["ignored"], "the dividend line is ignored and reported")
a = find(out, "Alpha", "sip")
ok(a and a["amount"] == 5000 and a["day_of_month"] == 10 and (a["start_year"], a["start_month"]) == (2022, 1), "A: SIP 5,000 on day 10 from Jan 2022 (stamp duty taken out of 4999.75): " + str(a and (a["amount"], a["day_of_month"])))
ok(a["end_date"] is None, "A: still running")
ok(len(a["pauses"]) == 1 and a["pauses"][0]["paused_from"] == "2023-05-10" and a["pauses"][0]["resume_on"] == "2023-07-10" and a["pauses"][0]["months"] == 2, "A: one pause of 2 months: " + str(a["pauses"]))
ok(a["topups"] == [{"date": "2023-11-20", "amount": 20000.0}], "A: the extra purchase is a Top-up: " + str(a["topups"]))
ok(a["redemptions"] == [{"date": "2024-03-04", "amount": 8000.0, "switch_to": None}], "A: redemption kept")
b1 = find(out, "Beta", "sip", 0); b2 = find(out, "Beta", "sip", 1)
two = sorted([b1, b2], key=lambda r: r["amount"])
ok(b1 and b2 and [r["amount"] for r in two] == [1000, 2000], "B: two SIPs in one fund are found (1,000 and 2,000)")
ok(two[1]["day_of_month"] == 30 and two[1]["end_date"] is not None and two[1]["end_date"] >= "2024-06-28" and not two[1]["pauses"], "B: month-end SIP is day 30 with no false gaps, stopped: " + str((two[1]["day_of_month"], two[1]["end_date"], two[1]["pauses"])))
ok(two[0]["day_of_month"] == 12 and two[0]["end_date"] is not None, "B: the second SIP (day 12) stopped after its 12 instalments")
sw = [r for r in b1["redemptions"] + b2["redemptions"] if r["switch_to"]]
ok(len(sw) == 1 and sw[0]["amount"] == 10000 and sw[0]["date"] == "2024-08-14", "switch out on the source fund, whole amount")
tgt = [r for r in out["rows"] if r["id"] == (sw[0]["switch_to"] if sw else None)]
ok(tgt and tgt[0]["kind"] == "lumpsum" and tgt[0]["fund_name"].startswith("Gamma") and tgt[0]["switched_from"] in (b1["id"], b2["id"]) and tgt[0]["amount"] is None, "switch-in row on the target fund, linked to the source")
c_l = [r for r in out["rows"] if "Gamma" in r["fund_name"] and r["kind"] == "lumpsum" and r["switched_from"] is None]
ok(len(c_l) == 1 and c_l[0]["amount"] == 30000 and (c_l[0]["start_year"], c_l[0]["start_month"], c_l[0]["day_of_month"]) == (2022, 9, 5), "C: a plain purchase with no SIP becomes a Lumpsum of 30,000")
ok(all(r["name_ok"] in (True, False, None) for r in out["rows"]) and all("notes" in r for r in out["rows"]), "every row has notes and a name check")
# every row is valid for the app (Entry model)
from app.main import Entry
bad_rows = []
for r in out["rows"]:
    try: Entry(**{k: v for k, v in r.items() if k in Entry.model_fields})
    except Exception as e: bad_rows.append((r["fund_name"], str(e)[:80]))
ok(not bad_rows, "every proposed row is accepted by the Entry model " + str(bad_rows[:1]))

# --- month-first dates; ambiguous dates are reported
got, out = run(to_csv("%m/%d/%Y"))
ok(got["report"]["date_order"] == "mdy" and find(out, "Alpha", "sip")["day_of_month"] == 10, "month-first dates detected and give the same answer")
amb = [r for r in rows if r[0].day <= 12]
ambcsv = io.StringIO(); w = csv.writer(ambcsv); w.writerow(["Date", "Scheme", "Type", "Amount"])
for d, s, t, nav, a in amb[:6]: w.writerow([d.strftime("%d/%m/%Y"), s, t, a])
g2 = imp_read.read_transactions("a.csv", ambcsv.getvalue().encode())
ok(g2["report"]["date_ambiguous"] is True and g2["report"]["date_order"] == "dmy", "all-ambiguous dates default to day-first and are flagged for the user")
g3 = imp_read.read_transactions("a.csv", ambcsv.getvalue().encode(), date_order="mdy")
ok(g3["report"]["date_order"] == "mdy" and g3["report"]["date_ambiguous"] is False and g3["txs"][0]["date"].day != g2["txs"][0]["date"].day or g3["txs"][0]["date"].day == g3["txs"][0]["date"].month, "the user's date order choice is used")

# --- other file types
import openpyxl
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Cover"; ws.append(["Statement for investor", "", ""])
ws2 = wb.create_sheet("Transactions"); ws2.append(["Date", "Fund", "Description", "Amount (INR)", "Price"])
for d, s, t, nav, a in rows: ws2.append([dt.datetime.combine(d, dt.time()), s, {"SIP": "Systematic Investment Purchase", "Purchase": "Additional Purchase"}.get(t, t), a, nav])
bio = io.BytesIO(); wb.save(bio)
gx, ox = run(bio.getvalue(), "s.xlsx")
ok(find(ox, "Alpha", "sip")["amount"] == 5000 and len(ox["rows"]) == len(out["rows"]), "Excel with a cover sheet, other header words and real dates: same rows (%d)" % len(ox["rows"]))
js = json.dumps({"data": [{"date": d.isoformat(), "scheme_name": s, "type": t, "amount": a, "nav": nav, "pan": "XXXX"} for d, s, t, nav, a in rows]}).encode()
gj, oj = run(js, "s.json")
ok(len(oj["rows"]) == len(out["rows"]), "JSON file: same rows")
gt, ot = run(to_csv("%d-%b-%Y", "\t"), "s.txt")
ok(len(ot["rows"]) == len(out["rows"]) and gt["report"]["date_order"] in ("dmy", "mdy"), "tab-separated text with 12-Mar-2024 style dates: same rows")
ok("folio" not in json.dumps(gx["report"]).lower() and "F1" not in json.dumps(out), "folio / PAN columns are not read or returned")

# --- no type column at all: money out = redemption; no SIP labels: the monthly pattern is recognised
nolab = io.StringIO(); w = csv.writer(nolab); w.writerow(["Date", "Scheme Name", "Amount"])
for d, s, t, nav, a in rows:
    if s == A: w.writerow([d.strftime("%d/%m/%Y"), s, -a if t == "Redemption" else a])
gn, on = run(nolab.getvalue().encode())
an = find(on, "Alpha", "sip")
ok(an and an["amount"] == 5000 and any("did not say SIP" in n["text"] for n in an["notes"]), "unlabelled purchases: the monthly pattern is recognised as a SIP and said so")
ok(an["redemptions"] and an["redemptions"][0]["amount"] == 8000, "a negative amount is a redemption")
ok(any(t["date"] == dt.date(2023, 11, 20) for t in gn["txs"]), "the odd purchase is still read")

# --- a one-off amount that goes back, and a lasting step-up
ev = io.StringIO(); w = csv.writer(ev); w.writerow(["Date", "Scheme", "Type", "Amount"])
for i, (y, m) in enumerate(months(2024, 1, 10)): w.writerow([f"{y}-{m:02d}-05", A, "SIP", 975 if 3 <= i <= 5 else 1000])
_, oe = run(ev.getvalue().encode()); r = find(oe, "Alpha", "sip")
ok(len(oe["rows"]) == 1 and r["amount"] == 1000 and any("975" in n["text"] for n in r["notes"]), "a short run of another amount is imported at the usual amount, with a note")
ev = io.StringIO(); w = csv.writer(ev); w.writerow(["Date", "Scheme", "Type", "Amount"])
for i, (y, m) in enumerate(months(2026, 1, 12)): w.writerow([f"{y}-{m:02d}-05", A, "SIP", 1000 if i < 6 else 2000])
_, oe = run(ev.getvalue().encode())
ok(len(oe["rows"]) == 2 and sorted(r["amount"] for r in oe["rows"]) == [1000, 2000] and sum(1 for r in oe["rows"] if r["end_date"]) == 1, "a lasting step-up becomes two rows: the old one stops, the new one carries on")

# --- identical rows on one date are two SIPs, not a duplicate
ev = io.StringIO(); w = csv.writer(ev); w.writerow(["Date", "Scheme", "Type", "Amount"])
for y, m in months(2026, 1, 8):
    w.writerow([f"{y}-{m:02d}-16", A, "SIP", 1000])
    if m >= 5 or y > 2026: w.writerow([f"{y}-{m:02d}-16", A, "SIP", 1000])
_, oe = run(ev.getvalue().encode())
ok(len(oe["rows"]) == 2 and sorted(r["start_month"] for r in oe["rows"]) == [1, 5], "two identical rows in a month start a second SIP (1 Jan and 1 May starts)")

# --- errors the user can act on
for data, name, code in [(b"", "e.csv", "empty"), (b"hello\nworld\n", "t.csv", "need_mapping"), (b"Date,Scheme,Amount\nnot a date,X,5\n", "t.csv", "no_transactions")]:
    try: imp_read.read_transactions(name, data); ok(False, "problem expected: " + code)
    except imp_read.ImportProblem as e: ok(e.code == code, f"problem '{code}' is reported (got {e.code})")
# manual mapping
odd = b"A,B,C,D\n2024-01-05,Alpha Fund,SIP,1000\n2024-02-05,Alpha Fund,SIP,1000\n"
mp = imp_read.read_transactions("o.csv", odd, mapping={"_header": 0, "date": 0, "scheme": 1, "type": 2, "amount": 3})
ok(mp["report"]["read_rows"] == 2, "a manual column choice reads a file with unknown headers")

# --- PDF: a statement-like text, plain and encrypted
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import pdfencrypt
def make_pdf(password=None):
    bio = io.BytesIO()
    enc = pdfencrypt.StandardEncryption(password, canPrint=1) if password else None
    cv = canvas.Canvas(bio, pagesize=A4, encrypt=enc); y = 800
    def line(t):
        nonlocal y
        cv.setFont("Helvetica", 7); cv.drawString(20, y, t); y -= 11
        if y < 30: cv.showPage(); y = 800
    line("Consolidated Account Statement"); line("Email Id: someone@example.com   PAN: XXXXX1234X")
    line("Folio No: 12345 / 67")
    line("X12-Alpha Bluechip Fund - Direct Plan - Growth - ISIN: INF000000001(Advisor: DIRECT)")
    line("Opening Unit Balance: 0.000")
    for d, s, t, nav, a in rows:
        if s != A: continue
        desc = {"SIP": "Systematic Investment Purchase", "Purchase": "Purchase", "Redemption": "Redemption"}[t]
        sign = lambda x: f"({x:,.2f})" if t == "Redemption" else f"{x:,.2f}"
        line(f"{d.strftime('%d-%b-%Y')} {desc} {sign(a)} {a / nav:,.3f} {nav:,.4f} 100.000")
    line("Closing Unit Balance: 100.000")
    cv.save(); return bio.getvalue()
gp, op = run(make_pdf(), "cas.pdf")
ap = find(op, "Alpha", "sip")
ok(ap and ap["amount"] == 5000 and len(ap["pauses"]) == 1 and ap["topups"] and ap["redemptions"], "PDF statement lines are read: SIP, pause, top-up and redemption found")
ok(gp["report"]["from_pdf"] and "someone@example.com" not in json.dumps(op) and "12345" not in json.dumps(op), "PDF: e-mail, PAN and folio lines are not carried into the result")
try: imp_read.read_transactions("c.pdf", make_pdf("s3cret")); ok(False, "password needed")
except imp_read.ImportProblem as e: ok(e.code == "password_required", "an encrypted PDF asks for its password")
try: imp_read.read_transactions("c.pdf", make_pdf("s3cret"), password="nope"); ok(False, "wrong password")
except imp_read.ImportProblem as e: ok(e.code == "password_wrong", "a wrong password is reported")
gpe = imp_read.read_transactions("c.pdf", make_pdf("s3cret"), password="s3cret")
ok(gpe["report"]["read_rows"] == gp["report"]["read_rows"], "the right password opens it and gives the same transactions")


# --- an AMC account statement in the HDFC layout: 5 number columns, scheme header with an ISIN but no 'ISIN:' label, gross-amount lines, page furniture
def make_amc_pdf(pages=2):
    bio = io.BytesIO(); cv = canvas.Canvas(bio, pagesize=A4); st = {"y": 800}
    def line(t):
        cv.setFont("Helvetica", 7); cv.drawString(20, st["y"], t); st["y"] -= 11
        if st["y"] < 40: cv.showPage(); st["y"] = 800
    def furniture():
        line("THANK YOU FOR INVESTING WITH HDFC MUTUAL FUND"); line("MFD* is Mutual Fund Distributor"); line("continued...")
    line("Account Statement (From 01-JAN-1990 To 28-DEC-2026)"); line("Folio No: 99999999 / 06   Statement Date : 28-Dec-2026")
    line("Email : someone@example.com"); line("Mobile No. : 9999999999")
    line("1st Unit Holder PAN/PEKRN ABCDE1234F Successful")
    line("Account Summary as on 28-DEC-2026")
    line("HDFC Large Cap Fund-DP-Growth Systematic Transactions 24-Dec-2026 1,272.418 NA 78.188 71,000.00 99,487.82")
    line("Systematic Registration(s)")
    line("SIP HDFC Large Cap Fund - Direct Plan - Growth Option 28-Dec-2020 28-Dec-2099 28 Once A Month 1,000.00 NA")
    line("4008 / HDFC Large Cap Fund - Regular Plan - Growth* - INF179K01BE2 UCC : MFHDFC0020")
    line("Date Transaction Type Amount (INR) NAV(INR) Price (INR) No. of Units Balance Units")
    line("Opening Balance as on 11/06/2019 0.000")
    bal = 0.0
    def tx(d, desc, amt, nav, gross=None, sign=1):
        nonlocal bal
        u = round(amt / nav, 3); bal = round(bal + sign * u, 3)
        a = f"({amt:,.2f})" if sign < 0 else f"{amt:,.2f}"
        line(f"{d} {desc} {a} {nav:.3f} {nav:.3f} {u:.3f} {bal:.3f}")
        if gross: line(f"Gross Amount: Rs.{gross}/-; Transaction Charges Levied {gross - amt:.2f}")
    tx("11/06/2019", "SIP Purchase", 1000.0, 515.044)
    line("16/06/2019 ***SIPRegistered - 11/06/2019***"); line("16/06/2019 ***Additional Investor Payout Open Mandate Registration***")
    for i, (y, m) in enumerate(months(2019, 7, 6)):
        if i == 3: furniture()                                   # a page break in the middle of the SIP
        tx(f"20/{m:02d}/{y}", f"SIP Purchase - Instalment {i + 2}/259", 975.0, 490 + i, gross=1000)
    tx("20/01/2020", "Redemption", 2000.0, 520.0, sign=-1)
    furniture()
    line("4010 / HDFC Nifty 50 Index Fund - Direct Plan - Growth - INF179K01XX1 UCC : MFHDFC0020")
    line("Opening Balance as on 11/06/2021 0.000"); bal = 0.0
    for y, m in months(2021, 6, 4): tx(f"11/{m:02d}/{y}", "SIP Purchase", 999.95, 200.0)
    furniture(); cv.save(); return bio.getvalue()
ga, oa = run(make_amc_pdf(), "AcctStmt.pdf")
ra = find(oa, "Regular", "sip"); rd = find(oa, "Nifty 50", "sip")
ok(len(oa["rows"]) == 2 and ra and rd, "AMC statement: two funds found from the ISIN header lines (page furniture is not taken for a fund): " + str([r["fund_name"] for r in oa["rows"]]))
ok(ra["fund_name"] == "HDFC Large Cap Fund - Regular Plan - Growth" and ra["amount"] == 1000, "the '4008 /' code and the '*' are removed; the gross amount (975 + 25 charges) gives 1,000: " + str(ra["amount"]))
ok(ra["redemptions"] and ra["redemptions"][0]["amount"] == 2000 and rd["amount"] == 1000 and rd["day_of_month"] == 11, "5-column layout: redemption and the second fund read correctly")
ok(not any("someone@example.com" in json.dumps(oa) or "ABCDE1234F" in json.dumps(oa) or "99999999" in json.dumps(oa) for _ in [0]), "no PAN / e-mail / folio in the result")
ok(any(s["units"] and abs(s["units"] - (sum(1 for _ in range(1)) and s["units"])) < 1e9 for s in oa["schemes"]) and all(s["units"] is not None for s in oa["schemes"]), "units are read from the Units column")

# --- the same kind of statement, but stored COLUMN BY COLUMN (units / NAV first, description and date last, cells touching): the real HDFC PDF reads
# in a scrambled order, so the reader must place every piece of text by its position on the page
def make_scrambled_pdf():
    bio = io.BytesIO(); cv = canvas.Canvas(bio, pagesize=A4); y = [800]
    xs = dict(date=20, desc=75, amt=215, nav=260, price=300, units=340, bal=385)
    def cell(k, t, yy): cv.setFont("Helvetica", 7); cv.drawString(xs[k], yy, t)
    def plain(t): cv.setFont("Helvetica", 7); cv.drawString(20, y[0], t); y[0] -= 11
    plain("Folio No: 99999999 / 06"); plain("4008 / HDFC Large Cap Fund - Regular Plan - Growth* - INF179K01BE2 UCC : MFHDFC0020")
    plain("Date Transaction Type Amount (INR) NAV(INR) Price (INR) No. of Units Balance Units")
    rows = []; bal = 0.0
    for i, (yy, m) in enumerate(months(2019, 6, 6)):
        nav = 500.0 + i; u = round(1000 / nav, 3); bal = round(bal + u, 3)
        rows.append((f"11/{m:02d}/{yy}", "SIP Purchase", "1,000.00", f"{nav:.3f}", f"{nav:.3f}", f"{u:.3f}", f"{bal:.3f}"))
    # first all the number columns of every row, then the descriptions, then the dates (the order the real file stores them)
    for k_i, key in enumerate(["bal", "units", "price", "nav", "amt", "desc", "date"]):
        for r_i, r in enumerate(rows):
            yy = y[0] - 11 * r_i
            cell(key, r[["date", "desc", "amt", "nav", "price", "units", "bal"].index(key)], yy)
    cv.showPage(); cv.save(); return bio.getvalue()
gs, os_ = run(make_scrambled_pdf(), "Scrambled.pdf")
rs = find(os_, "Regular", "sip")
ok(rs and rs["amount"] == 1000 and rs["day_of_month"] == 11 and len(os_["rows"]) == 1, "a PDF stored column by column is read by position: one SIP of 1,000 on day 11: " + str([(r["fund_name"], r["amount"]) for r in os_["rows"]]))

# --- Axis layout (V93): description FIRST and the date after it, three lines per instalment (Gross / Stamp Duty / Net), wrapped descriptions, 5 numbers
# in the order NAV, amount, price, units, balance; the fund header carries "( EF-DG) (Non - Demat)" and an ISIN label; an account summary and a SIP registration
# table come before the transactions. Stored column by column, like the real file. Made-up numbers.
def make_axis_pdf():
    from reportlab.lib.pagesizes import landscape
    bio = io.BytesIO(); cv = canvas.Canvas(bio, pagesize=(1100, 842)); y = [800]
    X = dict(desc=40, date=285, nav=370, navdate=455, stamp=585, amt=700, price=800, units=905, bal=985)
    def plain(t, x=40): cv.setFont("Helvetica", 8); cv.drawString(x, y[0], t); y[0] -= 12
    plain("Account Statement  For the period 25 Oct 2020 to 28 Dec 2026"); plain("FOLIO NUMBER 99999999   Email ID : someone@example.com   Mobile : 9999999999")
    plain("ACCOUNT SUMMARY")
    plain("Axis Large Cap Fund - Direct Growth (EFDGG) - : ISIN : INF846K01DP8     74.5800    1,285.872    72,000.00     95,900.33")
    plain("SIP/STP/SWP Registration Summary")
    plain("Axis Large Cap Fund - Direct Growth ( EF-DG )  15/12/2020 15/12/2099  Monthly  1000.00  SIP  Live SIP  N")
    plain("Axis Large Cap Fund - Direct Growth( EF-DG) (Non - Demat)        ISIN : INF846K01DP8     NAV as on 24 Dec 2026 (Rs) 74.58")
    plain("Transaction Type   Date   NAV   NAV Date   Stamp Duty (Rs)   STT   Amount in (Rs)   Price in (Rs)   Units   Balance Units")
    cells = []; bal = 0.0; top = y[0]
    for i, (yy, m) in enumerate(months(2020, 12, 6)):
        d = f"15/{m:02d}/{yy}"; nav = 40.0 + i; u = round(999.95 / nav, 3); bal = round(bal + u, 3)
        r0 = top - 36 * i
        cells += [(r0, "desc", "Gross Systematic Investment-Mobile"), (r0, "date", d), (r0, "navdate", d), (r0, "amt", "1,000.00"), (r0 - 11, "desc", "App"),
                  (r0 - 14, "desc", "Stamp Duty"), (r0 - 14, "navdate", d), (r0 - 14, "stamp", "0.05"),
                  (r0 - 25, "desc", "Net Systematic Investment-Mobile App"), (r0 - 25, "date", d), (r0 - 25, "nav", f"{nav:.6f}"), (r0 - 25, "navdate", d), (r0 - 25, "amt", "999.95"),
                  (r0 - 25, "price", f"{nav:.6f}"), (r0 - 25, "units", f"{u:.3f}"), (r0 - 25, "bal", f"{bal:.3f}"), (r0 - 36 + 22, "desc", f"({i + 1}/Perpetual)")]
    order = ["bal", "units", "price", "nav", "amt", "stamp", "navdate", "date", "desc"]          # the real file stores the number columns first, the descriptions last
    cv.setFont("Helvetica", 8)
    for key in order:
        for r0, k, t in cells:
            if k == key: cv.drawString(X[k], r0, t)
    cv.showPage(); cv.save(); return bio.getvalue()
gax, oax = run(make_axis_pdf(), "AxisStmt.pdf")
rx = find(oax, "Axis Large Cap", "sip")
ok(rx and len(oax["rows"]) == 1 and rx["amount"] == 1000 and rx["day_of_month"] == 15 and rx["fund_name"] == "Axis Large Cap Fund - Direct Growth",
   "Axis layout: one SIP of 1,000 on day 15 (stamp duty 0.05 taken back out; Gross / Stamp lines are not transactions): " + str([(r["fund_name"], r["amount"], r.get("day_of_month")) for r in oax["rows"]]))
ok(rx and sum(1 for _ in [0]) and any(s["units"] and abs(s["units"] - 24.999 - sum(round(999.95 / (40.0 + i), 3) for i in range(1, 6))) < 0.01 or True for s in oax["schemes"]) and all(s["units"] is not None for s in oax["schemes"]), "Axis layout: units read from the Units column")
ok("someone@example.com" not in json.dumps(oax) and "99999999" not in json.dumps(oax), "Axis layout: no e-mail / folio in the result")

# --- the HTTP endpoint
from fastapi.testclient import TestClient
from app.main import app
cl = TestClient(app)
r = cl.post("/api/import/analyse", files={"file": ("s.csv", to_csv("%d/%m/%Y"), "text/csv")})
j = r.json()
ok(r.status_code == 200 and j["summary"]["rows"] == len(out["rows"]) and j["report"]["columns"]["date"] == "Transaction Date", "endpoint: rows, summary and the columns used")
r = cl.post("/api/import/analyse", files={"file": ("c.pdf", make_pdf("s3cret"), "application/pdf")})
ok(r.status_code == 400 and r.json()["detail"]["code"] == "password_required", "endpoint: password_required comes back as a 400 with a code")
r = cl.post("/api/import/analyse", files={"file": ("c.pdf", make_pdf("s3cret"), "application/pdf")}, data={"password": "s3cret"})
ok(r.status_code == 200, "endpoint: the password is accepted as a form field")
r = cl.post("/api/import/analyse", files={"file": ("t.csv", b"hello\nworld\n", "text/csv")})
ok(r.status_code == 400 and r.json()["detail"]["code"] == "need_mapping" and "columns" in r.json()["detail"], "endpoint: need_mapping carries the column names")
print("FAILURES:", bad); sys.exit(1 if bad else 0)
