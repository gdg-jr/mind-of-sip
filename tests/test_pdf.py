import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V94: the PDF reader that does not know fund houses (app/imp_pdf.py). Made-up data only: nothing here comes from a real statement.
import sys, io, json, datetime as dt
sys.path.insert(0, _HERE); sys.path.insert(0, _ROOT)
import mockdata; mockdata.install()
from app import imp_read, imp_infer, imp_pdf
import pdf_layouts
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
bad = 0
def ok(c, m):
    global bad; print(("PASS " if c else "FAIL ") + m); bad += (not c)

class Page:
    """Text at a given place: l = left, r = right aligned, y from the top."""
    def __init__(self, w=595, h=842): self.b, self.w, self.h = io.BytesIO(), w, h; self.c = canvas.Canvas(self.b, pagesize=(w, h)); self.y = 40
    def l(self, x, t, dy=0, f="Times-Roman", s=7): self.c.setFont(f, s); self.c.drawString(x, self.h - self.y - dy, t)
    def r(self, x, t, dy=0, f="Times-Roman", s=7): self.l(x - stringWidth(t, f, s), t, dy, f, s)
    def new(self): self.c.showPage(); self.y = 40
    def done(self): self.c.showPage(); self.c.save(); return self.b.getvalue()

# --- 1. The kind of statement that made V94 necessary: the date and the unit balance are printed lower than the rest of the row, descriptions wrap and carry application
# and agent numbers, notices between ***, "Gross Amount" lines, the fund heading "code / ISIN / name (erstwhile ...)", tables that go on over pages, and a first page
# full of other dates and amounts.
def centred_rows():
    p = Page(); B = "Times-Bold"
    p.l(30, "Statement Date : 30-Dec-2026", f=B); p.l(230, "Statement Period : From 01-Jan-2016 To 30-Dec-2026", f=B); p.y += 14; p.l(30, "Folio No. : 99999999 / 99", f=B); p.y += 30
    p.l(30, "Mobile No. : XXXXXX0000"); p.y += 12; p.l(30, "E-mail ID : someone@example.com"); p.y += 40
    p.l(200, "ACCOUNT SUMMARY AS ON 30-DEC-2026", f=B); p.y += 16
    for x, a, b in ((330, "Cost of Investment *", "(INR)"), (400, "IDCW", "Reinvested (INR)"), (460, "IDCW", "Paid ** (INR)"), (550, "Current", "Value (INR)")): p.r(x, a, -4, B); p.r(x, b, 4, B)
    p.l(30, "Scheme Code / Name", f=B); p.r(180, "NAV", f=B); p.l(185, "NAV Date", f=B); p.r(265, "Unit Balance", f=B); p.y += 18
    for code, nm in (("8001", "Direct Plan Growth"), ("1101", "Growth")):
        p.l(30, f"{code} Large Cap Fund (erstwhile Old", -4); p.l(30, f"Fund) - {nm}", 4); p.r(180, "123.77"); p.l(185, "29-Dec-2026"); p.r(265, "1,600.000"); p.r(330, "152,000.00"); p.r(400, "0.00"); p.r(460, "0.00"); p.r(550, "198,032.00"); p.y += 18
    p.y += 20; p.l(230, "Systematic Registrations", f=B); p.y += 14
    for x, a, b in ((30, "Registration", "Type"), (75, "Scheme", ""), (190, "From Date", "To Date"), (300, "Cycle", "Day"), (340, "Installment", "Amount (INR)")): p.l(x, a, -4, B); p.l(x, b, 4, B)
    p.l(250, "Frequency", f=B); p.y += 16
    p.l(30, "SIP Plus"); p.l(75, "Omega Large"); p.l(190, "25-Dec-2020"); p.l(250, "Once A"); p.l(300, "25"); p.r(390, "1,000.00")
    p.l(75, "Cap Fund (erstwhile", 8); p.l(190, "25-Dec-2099", 8); p.l(250, "Month", 8); p.l(75, "Old Fund) - Direct", 16); p.l(75, "Plan - Growth", 24)
    p.new(); truth = []
    def top(first):
        p.l(30, "Statement Date : 30-Dec-2026", f=B); p.y += 14; p.l(30, "Folio No. : 99999999 / 99", f=B); p.r(560, "Page 2 of 10", f=B); p.y += 14
        for s in range(1): pass
        heads()
    def fund(h): p.l(30, h, f=B); p.y += 14
    def heads():
        for x, t in ((30, "Date"), (75, "Transaction Type")): p.l(x, t, f=B)
        for x, t in ((310, "Amount (INR)"), (365, "NAV(INR)"), (425, "Price (INR)"), (500, "No. of Units"), (570, "Balance Units")): p.r(x, t, f=B)
        p.y += 13
    def section(h, start, n, nav0):
        fund(h); heads(); p.l(30, "Opening Balance as on " + start.strftime("%d/%m/%Y"), f=B); p.r(570, "0.000", f=B); p.y += 12; bal = 0.0
        for i in range(n):
            t = start.year * 12 + start.month - 1 + i; d = dt.date(t // 12, t % 12 + 1, start.day + (i % 3)); nav = round(nav0 + (i * 7 % 5) - i * 0.03, 2)
            amt, sub = (975.0, 25.0) if 1 <= i <= 3 else (999.95, 0.05) if d >= dt.date(2020, 7, 1) else (1000.0, None); u = round(amt / nav, 3); bal = round(bal + u, 3)
            if p.y > 780: p.r(560, "... continued on next page"); p.new(); top(False)
            desc = f"SIP PLUS - Instalment {i + 1}/120 Appln : 11122233 - ARN-" if i else "SIP PLUS Appln : 11122233 - ARN-99999/E000000"
            p.l(75, desc); p.r(310, f"{amt:,.2f}"); p.r(365, f"{nav:.2f}"); p.r(425, f"{nav:.2f}"); p.r(500, f"{u:.3f}"); p.l(30, d.strftime("%d/%m/%Y"), 4); p.r(570, f"{bal:,.3f}", 4)
            if i: p.l(75, "99999/E000000", 8)
            p.y += 18
            if sub:
                p.l(75, f"Gross Amount: Rs.1000/-; {'Transaction Charges Levied' if sub == 25 else 'Stamp Duty charges Levied ~'}"); p.r(310, f"{sub:.2f}"); p.y += 18
            if i in (0, 4):
                p.l(75, "***Additional Investor Payout Open Mandate", 0, "Times-Italic"); p.l(75, "Registration***", 8, "Times-Italic"); p.l(30, d.strftime("%d/%m/%Y"), 4); p.y += 18
            truth.append((d, u, nav))
        p.y += 10
    section("1101 / INF000X01AA1 / Omega Large Cap Fund (erstwhile Old Fund) - Growth", dt.date(2018, 6, 11), 48, 40.0)
    p.new(); section("8001 / INF000X01BB2 / Omega Large Cap Fund (erstwhile Old Fund) - Direct Plan - Growth", dt.date(2020, 12, 20), 30, 60.0)
    return p.done(), truth
pdf, truth = centred_rows()
got = imp_read.read_transactions("s.pdf", pdf); out = imp_infer.infer(got["txs"], today=dt.date(2023, 6, 1))
ok(sorted((t["date"], t["units"], t["nav"]) for t in got["txs"]) == sorted(truth), f"dates lower than the numbers: all {len(truth)} transactions, and nothing from the summary or the registrations (got {len(got['txs'])})")
ok({t["scheme"] for t in got["txs"]} == {"Omega Large Cap Fund - Growth", "Omega Large Cap Fund - Direct Plan - Growth"}, "... the name after the ISIN is found, without '(erstwhile ...)': " + str({t["scheme"] for t in got["txs"]}))
ok(sorted((r["kind"], r["amount"], len(r["pauses"])) for r in out["rows"]) == [("sip", 1000, 0), ("sip", 1000, 0)], "... they become two SIPs of 1,000 without a pause: " + str([(r["kind"], r["amount"], len(r["pauses"])) for r in out["rows"]]))
ok(not got["report"]["warnings"], "... and no warnings: " + str(got["report"]["warnings"]))
ok("99999999" not in json.dumps(out) and "someone@" not in json.dumps(out), "... no folio or e-mail in the result")

# --- 2. Random layouts (tests/pdf_layouts.py): every choice a statement designer can make is drawn at random. These seeds must be read without one error.
wrong = {}
for s in list(range(0, 60)) + list(range(7000, 7040)):
    data, exp, about = pdf_layouts.make(s)
    try: diff = pdf_layouts.compare(imp_read.read_transactions("x.pdf", data)["txs"], exp)
    except imp_read.ImportProblem as e: diff = [(e.code,)]
    if diff: wrong[s] = (diff[:1], about)
ok(not wrong, f"100 random layouts read without a single wrong date, fund, type, amount, units or NAV; wrong: {wrong}")

# --- 3. A line missing from the statement text is noticed from the running balance
def simple(rows, heads=("Date", "Transaction Type", "Amount", "NAV", "Units", "Balance Units"), name="Omega Mid Cap Fund - Direct Plan - Growth"):
    p = Page(); X = [30, 90, 310, 380, 450, 540]; p.l(30, "Scheme Name : " + name); p.y += 14
    if heads:
        for i, (x, t) in enumerate(zip(X, heads)): (p.l if i < 2 else p.r)(x, t)
        p.y += 14
    for r in rows:
        for i, (x, t) in enumerate(zip(X, r)): (p.l if i < 2 else p.r)(x, t)
        p.y += 13
    return p.done()
def tx(d, kind, amt, nav, bal, sign=1): u = round(amt / nav, 3); return [d, kind, f"{amt:,.2f}" if sign > 0 else f"({amt:,.2f})", f"{nav:.4f}", f"{u:.3f}" if sign > 0 else f"({u:.3f})", f"{bal:,.3f}"]
L = []; bal = 0.0
for i in range(8):
    bal = round(bal + round(1000 / (50 + i), 3), 3); L.append(tx(f"05/{i + 1:02d}/2024", "SIP", 1000.0, 50.0 + i, bal))
g = imp_read.read_transactions("a.pdf", simple(L[:3] + L[4:]))
ok(len(g["txs"]) == 7 and any("running unit balance" in w and "05 May 2024" in w for w in g["report"]["warnings"]), "a missing line is reported with its place: " + str(g["report"]["warnings"]))
g = imp_read.read_transactions("a.pdf", simple(L[3:]))
ok(any("already held" in w for w in g["report"]["warnings"]), "a statement that starts with an opening holding says so")
ok(not imp_read.read_transactions("a.pdf", simple(L))["report"]["warnings"], "a complete statement gives no warning")

off = [list(r) for r in L]; off[4][2] = "1,300.00"
g = imp_read.read_transactions("a.pdf", simple(off, heads=None))
ok(len(g["txs"]) == 8 and any("could not be checked" in w for w in g["report"]["warnings"]), "a row whose numbers do not multiply out is kept, with a warning: " + str(g["report"]["warnings"]))

# --- 4. A SIP instalment that bounced: both lines go
rej = tx("08/08/2024", "SIP Purchase Rejection - Insufficient Balance", 1000.0, 57.0, round(bal - round(1000 / 57.0, 3), 3), -1)
g = imp_read.read_transactions("a.pdf", simple(L + [rej]))
ok(len(g["txs"]) == 7 and max(t["date"] for t in g["txs"]) == dt.date(2024, 7, 5), "a rejected instalment takes its purchase with it")

# --- 5. Types the program does not know, told by the balance; words that only look like a fee
odd = L[:4] + [tx("20/04/2024", "Zorbing", 500.0, 54.0, round(float(L[3][5]) + round(500 / 54, 3), 3)), tx("22/04/2024", "Unzorbing", 200.0, 54.0, round(float(L[3][5]) + round(500 / 54, 3) - round(200 / 54, 3), 3))]
g = imp_read.read_transactions("a.pdf", simple(odd)); k = {t["raw_type"]: t["kind"] for t in g["txs"]}
ok(k.get("Zorbing") == "purchase" and k.get("Unzorbing") == "redeem" and any("do not know" in w for w in g["report"]["warnings"]), "an unknown type is read from the way the balance moves, and said so: " + str(k))
ct = imp_read.classify_type
ok([ct("Purchase - Cheque", 1, True), ct("Fresh Purchase (net of stamp duty)", 1, True), ct("Switch In - From Alpha IDCW Fund", 1, True), ct("S T P In", 1, True)] == ["purchase", "purchase", "switch_in", "switch_in"], "cheque, stamp duty and the other fund's name do not hide a purchase")
ok([ct("Stamp Duty", 1), ct("IDCW Payout", 1, True), ct("Change of address", 1)] == ["ignore"] * 3, "fees, dividends and notices are still ignored")

# --- 6. The fallback: a table that cannot be checked (no units, no headings that help) is shown, and the person says which column is what
def puzzle():
    p = Page(); p.l(30, "Omega Mid Cap Fund - Direct Plan - Growth"); p.y += 20
    for i in range(6): p.l(30, f"{i + 5:02d}/0{i + 1}/2024"); p.l(120, "SIP"); p.r(300, "1,000.00"); p.r(400, f"{7000 + i * 13}.10"); p.y += 13
    return p.done()
try: imp_read.read_transactions("p.pdf", puzzle()); e = None
except imp_read.ImportProblem as x: e = x
ok(e is not None and e.code == "pick_columns" and len(e.extra["columns"]) == 5 and e.extra["row_count"] == 6 and e.extra["guess"] == {"scheme": 0, "date": 1}, "an unknown table comes back with its columns and a guess: " + str(e and (e.code, e.extra.get("columns"), e.extra.get("guess"))))
ok(e and not any(ch in "12345678" for l in e.extra["sample_lines"] for ch in l), "the sketch of the layout holds no real digits: " + str(e and e.extra["sample_lines"][:3]))
g = imp_read.read_transactions("p.pdf", puzzle(), mapping={"_table": "raw", "_header": 0, "scheme": 0, "date": 1, "type": 2, "amount": 3})
ok(len(g["txs"]) == 6 and all(t["amount"] == 1000 and t["kind"] == "sip" and t["scheme"].startswith("Omega") for t in g["txs"]) and g["report"]["table"] == "raw", "with the person's choice it is read")
try: imp_read.read_transactions("p.pdf", puzzle(), mapping={"_table": "raw", "_header": 0, "scheme": 0, "date": 1}); e = None
except imp_read.ImportProblem as x: e = x
ok(e is not None and e.code == "pick_columns" and "amount" in e.message, "an incomplete choice is asked again")

# --- 7. Without pypdfium2 (an old .venv) the earlier reader still works
keep = imp_pdf.available; imp_pdf.available = lambda: False
p = Page(); p.l(30, "X12-Omega Mid Cap Fund - Direct Plan - Growth - ISIN: INF000X01000(Advisor: DIRECT)"); p.y += 14
for r in L: p.l(30, f"{r[0]} {r[1]} {r[2]} {r[4]} {r[3]} {r[5]}"); p.y += 12
ok(len(imp_read.read_transactions("o.pdf", p.done())["txs"]) == 8, "without the new PDF package the earlier reader is used")
imp_pdf.available = keep
print("FAILURES:", bad); sys.exit(1 if bad else 0)
