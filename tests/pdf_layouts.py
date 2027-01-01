"""V94: makes statement PDFs in RANDOM layouts, to test that the reader is not tuned to the fund houses seen so far. All data is made up.
make(seed) -> (pdf bytes, [expected transactions], description of the layout). Every choice (column order, headings, date style, fund heading, alignment, lines of one
transaction at different heights, wrapped text, storage order, sideways pages ...) comes from the seed, so a failing layout can be made again."""
import io, random, datetime as dt
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth

FUNDS = [("Alpha Large Cap Fund", "Direct Plan", "Growth"), ("Beta Flexi Cap Fund", "Regular Plan", "Growth"), ("Gamma ELSS Tax Saver Fund", "Direct Plan", "Growth Option"),
         ("Delta Nifty 50 Index Fund", "Direct Plan", "Growth"), ("Epsilon Gold ETF Fund of Fund", "Regular Plan", "Growth"), ("Zeta Mid Cap Fund", "Direct", "Growth")]
DATES = ["%d-%b-%Y", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%b-%y", "%b %d, %Y", "%d %B %Y", "%d/%m/%y"]
HEADS = dict(date=["Date", "Transaction Date", "Txn Date", "Trade Date"], type=["Transaction Type", "Description", "Particulars", "Transaction", "Transaction Details", "Nature of Transaction"],
             amount=["Amount", "Amount (INR)", "Amount (Rs.)", "Amount in Rs.", "Transaction Amount", "Net Amount"], nav=["NAV", "NAV (INR)", "Price", "Price per unit", "NAV (Rs.)", "Purchase Price"],
             units=["Units", "No. of Units", "Units Allotted", "Quantity"], balance=["Balance Units", "Unit Balance", "Closing Units", "Cumulative Units"], price=["Price (INR)"],
             navdate=["NAV Date"], stamp=["Stamp Duty", "Stamp Duty (Rs.)"], scheme=["Scheme Name", "Scheme", "Fund Name", "Fund"], sr=["Sr. No.", "S.No"], ref=["Order No"])
WORDS = dict(sip=["SIP Purchase", "Systematic Investment", "SIP PLUS - Instalment {n}/120 Appln : 11122233 - ARN-99999/E000000", "Systematic Investment Purchase - Mobile App", "Purchase - SIP", "SIP Instalment No {n}"],
             purchase=["Purchase", "Additional Purchase", "Lumpsum Purchase - Cheque", "Fresh Purchase (net of stamp duty)"], redeem=["Redemption", "Redemption - Electronic Payment", "Repurchase"],
             switch_out=["Switch Out - To {o}", "Switch-Out", "Lateral Shift Out"], switch_in=["Switch In - From {o}", "Switch-In", "Lateral Shift In"])


def make(seed):
    R = random.Random(seed); pick = R.choice; some = lambda p: R.random() < p
    size = pick([6.5, 7, 7.5, 8, 9]); font = pick(["Helvetica", "Times-Roman", "Courier", "Helvetica-Bold"]) ; size = 6 if font == "Courier" else size
    fmt = pick(DATES); perrow = some(0.25); neg = pick(["()", "-", ""]) ; has_bal = some(0.8) or neg == ""
    align = pick(["r", "r", "r", "l", "c"]); wrap = some(0.45); newest = some(0.12) and has_bal; rs = some(0.12); stampline = pick([None, None, "gross", "dated", "undated"])
    # ---- the data
    nf = R.randint(1, 4); funds = R.sample(FUNDS, nf); full = {f: f"{f[0]} - {f[1]} - {f[2]}" for f in funds}; nd = pick([2, 3, 4]); ud = pick([3, 3, 3, 4])
    txs = {}
    words = {k: pick(v) for k, v in WORDS.items()}
    for f in funds:
        L, bal = [], 0.0; y, m = R.randint(2018, 2023), R.randint(1, 12); day = R.randint(1, 28); base = R.choice([12, 45, 130, 900, 2400]) * R.uniform(0.9, 1.1)
        for k in range(R.randint(4, 26)):
            t = y * 12 + m - 1 + k; d = dt.date(t // 12, t % 12 + 1, min(28, day + R.randint(0, 2)))
            kind = "sip"
            if k and some(0.08): kind = "purchase"
            elif k > 3 and some(0.08): kind = pick(["redeem", "switch_out"])
            elif k > 3 and some(0.04): kind = "switch_in"
            nav = round(base * (1 + 0.01 * k + R.uniform(-0.05, 0.05)), nd); gross = {"sip": pick([1000, 1000, 2500]), "purchase": 20000, "switch_in": 7000}.get(kind, 0)
            if gross: amt = round(gross - round(gross * 0.00005, 2), 2) if d >= dt.date(2020, 7, 1) else float(gross); un = round(amt / nav, ud); bal = round(bal + un, ud)
            else: un = round(bal * R.uniform(0.1, 0.4), ud); amt = round(un * nav, 2); bal = round(bal - un, ud)
            other = full[pick([g for g in funds if g != f] or [f])]
            L.append(dict(d=d, kind=kind, amt=amt, nav=nav, un=un, bal=bal, gross=gross, text=words[kind].format(n=k + 1, o=other), fund=f))
        txs[f] = L[::-1] if newest else L
    # ---- the columns
    nums = ["amount", "nav", "units"] + (["price"] if some(0.3) else []) + (["stamp"] if some(0.25) else [])
    R.shuffle(nums)
    if has_bal: nums.append("balance") if some(0.85) else nums.insert(0, "balance")
    texts = ["date", "type"] if some(0.75) else ["type", "date"]
    if perrow: texts.insert(R.randint(0, 2), "scheme")
    if some(0.15): texts.insert(0, "sr")
    if some(0.12): nums.insert(R.randint(0, len(nums)), "navdate")
    cols = texts + nums if some(0.93) else ["date"] + nums + [c for c in texts if c != "date"]
    w = {"date": stringWidth("28 September 2028"[:len(dt.date(2028, 9, 28).strftime(fmt))], font, size) + 2, "type": 34 * size * .5, "scheme": 30 * size * .5, "sr": 5 * size, }; w["navdate"] = w["date"]
    headings = {c: pick(HEADS[c]) for c in cols}
    for c in cols: w[c] = max(w.get(c, size * 8), stringWidth(headings[c], "Courier-Bold" if font == "Courier" else "Helvetica-Bold", size))     # a heading is never wider than its column
    x, X = 25, {}
    for c in cols: X[c] = (x, x + w[c]); x += w[c] + size * 1.2
    width = max(595, x + 25); height = pick([842, 842, 595]); sideways = some(0.15)
    heading = pick(["one", "one", "stack", "none" if has_bal and not perrow else "one"])
    lead = size * 1.25; offs = {c: 0.0 for c in cols}
    if some(0.4):                                                 # the cells of one transaction at different heights, as when a table centres some of them
        o = R.uniform(0.35, 0.95) * size
        for c in cols: offs[c] = -o if some(0.5) or c == "date" else 0.0
    order = pick(["row", "row", "column", "shuffled"]); bychar = some(0.1); bold = some(0.15)
    bio = io.BytesIO(); cv = canvas.Canvas(bio, pagesize=(height, width) if sideways else (width, height)); st = dict(y=height - 30, page=1); buf = []

    def flush():
        if sideways: cv.translate(height, 0); cv.rotate(90)
        items = buf[:]
        if order == "column": items.sort(key=lambda t: -t[0])
        if order == "shuffled": R.shuffle(items)
        for px, py, t, fn in items:
            cv.setFont(fn, size)
            if bychar:
                for ch in t: cv.drawString(px, py, ch); px += stringWidth(ch, fn, size)
            else:
                cv.drawString(px, py, t)
                if bold and fn != font: cv.drawString(px + 0.2, py, t)
        buf.clear()
    def put(px, py, t, fn=None): buf.append((px, py, t, fn or font))
    def page():
        put(width - 90, 20, f"Page {st['page']} of 9"); flush(); cv.showPage(); st["page"] += 1; st["y"] = height - 30
        put(25, st["y"], "Omega Mutual Fund"); put(200, st["y"], "Statement Date : 30-Dec-2026"); st["y"] -= 2.2 * lead
    def need(n):
        if st["y"] - n * lead < 45: page(); return True
    def line(t, fn=None, gap=1.0): need(1); put(25, st["y"], t, fn); st["y"] -= gap * lead
    BF = "Times-Bold" if font.startswith("Times") else "Courier-Bold" if font == "Courier" else "Helvetica-Bold"
    def head():
        if heading == "none": return
        stack = {c: (headings[c].split(" ", 1) if heading == "stack" and " " in headings[c] else [headings[c]]) for c in cols}
        for c in cols:
            for k, t in enumerate(stack[c]):
                tw = stringWidth(t, BF, size); l, r = X[c]
                put(l if c in texts or align == "l" else (l + r - tw) / 2 if align == "c" else r - tw, st["y"] - k * lead, t, BF)
        st["y"] -= lead * (max(map(len, stack.values())) + 0.6)
    def fold(t, c):
        room, out = X[c][1] - X[c][0], [""]
        for wd in t.split(" "):
            if out[-1] and stringWidth(out[-1] + " " + wd, font, size) > room: out.append(wd)
            else: out[-1] = (out[-1] + " " + wd).strip()
        return out if wrap or c == "scheme" else [out[0]]
    # ---- first page: personal block, a holdings table and a table of registered SIPs: dates and numbers that are NOT transactions
    line("Account Statement for the period 01-Jan-2016 to 30-Dec-2026", BF); line("Folio No : 12345678 / 90    PAN : ABCDE1234F"); line("MR TEST PERSON   Email : someone@example.com   Mobile : 9999999999", gap=2)
    if some(0.6):
        line("Account Summary as on 30-Dec-2026", BF); hx = [25, 230, 300, 370, 440, 510]
        for a, t in zip(hx, ["Scheme Name", "Units", "NAV", "NAV Date", "Cost Value", "Current Value"]): put(a, st["y"], t, BF)
        st["y"] -= 1.4 * lead
        for f in funds:
            last = max(txs[f], key=lambda t: t["d"])
            for a, t in zip(hx, [full[f][:40], f"{last['bal']:,.3f}", f"{last['nav']:.4f}", "29-Dec-2026", "10,000.00", f"{last['bal'] * last['nav']:,.2f}"]): put(a, st["y"], t)
            st["y"] -= 1.4 * lead
        st["y"] -= lead
    if some(0.4):
        line("Systematic Registrations", BF); hx = [25, 100, 290, 360, 430, 500]
        for a, t in zip(hx, ["Type", "Scheme", "From Date", "To Date", "Frequency", "Amount"]): put(a, st["y"], t, BF)
        st["y"] -= 1.4 * lead
        for f in funds:
            for a, t in zip(hx, ["SIP", full[f][:36], "10-Jan-2020", "10-Jan-2099", "Monthly", "1,000.00"]): put(a, st["y"], t)
            st["y"] -= 1.4 * lead
        st["y"] -= lead
    # ---- the transactions
    hs = pick(["code/name-isin", "code/isin/name", "name-isin-label", "label", "plain", "name+isin below", "two lines", "label+folio"])
    def fund_head(f, i):
        need(8); n, isin = full[f], f"INF000X01{i:03d}"
        if hs == "code/name-isin": line(f"40{i}8 / {n}* - {isin} UCC : ABCD0020", BF)
        elif hs == "code/isin/name": line(f"11{i}1 / {isin} / {f[0]} (erstwhile Old Name Fund) - {f[1]} - {f[2]}", BF)
        elif hs == "name-isin-label": line(f"X{i}2-{n} - ISIN: {isin}(Advisor: DIRECT)   Registrar : RTA", BF)
        elif hs == "label": line(f"Scheme Name : {n}", BF)
        elif hs == "label+folio": line(f"Folio No: 1234567/{i}   Scheme: {n}   Status: Active", BF)
        elif hs == "plain": line(n, BF)
        elif hs == "name+isin below": line(n, BF); line(f"ISIN : {isin}    Nominee : Registered")
        else: line(f"{f[0]} - {f[1]} -", BF); line(f[2], BF)
        st["y"] -= 0.3 * lead
    every = [t for f in funds for t in txs[f]]
    groups = [("all", sorted(every, key=lambda t: t["d"]))] if perrow else [(f, txs[f]) for f in funds]
    exp, n = [], 0
    pitch = pick([1.0, 1.15, 1.6, 2.0])
    for i, (f, L) in enumerate(groups):
        if not perrow: fund_head(f, i)
        need(5); head()
        if not perrow and has_bal and some(0.6): line("Opening Unit Balance : 0.000")
        for t in L:
            n += 1; q = lambda v, d: f"{v:,.{d}f}"; out = t["kind"] in ("redeem", "switch_out")
            sg = lambda s: s if not out or neg == "" else f"({s})" if neg == "()" else "-" + s
            val = dict(date=t["d"].strftime(fmt), type=t["text"], amount=("Rs. " if rs else "") + sg(q(t["amt"], 2)), nav=q(t["nav"], nd), price=q(t["nav"], nd), units=sg(q(t["un"], ud)), balance=q(t["bal"], ud),
                       stamp=q(t["gross"] * 0.00005, 2) if t["amt"] != t["gross"] and t["gross"] else "-", scheme=full[t["fund"]], sr=str(n), navdate=t["d"].strftime(fmt))
            ls = {c: fold(val[c], c) if c in ("type", "scheme") else [val[c]] for c in cols}; high = max(map(len, ls.values()))
            if need(high + 2): head()
            if stampline == "gross" and t["amt"] != t["gross"] and t["gross"]: pass
            for c in cols:
                for k, s in enumerate(ls[c]):
                    tw = stringWidth(s, font, size); l, r = X[c]
                    put(l if c in texts or align == "l" else (l + r - tw) / 2 if align == "c" else r - tw, st["y"] - k * lead + (offs[c] if high > 1 or pitch > 1.5 else 0), s)
            st["y"] -= lead * (high - 1 + pitch)
            if t["amt"] != t["gross"] and t["gross"] and stampline and t["kind"] == "sip":
                if stampline == "gross": put(X["type"][0], st["y"], f"Gross Amount: Rs.{t['gross']}/-; Stamp Duty charges Levied")
                else:
                    put(X["type"][0], st["y"], "*** Stamp Duty ***")
                    if stampline == "dated": put(X["date"][0], st["y"], val["date"])
                    put(X["amount"][1] - stringWidth("0.05", font, size), st["y"], q(t["gross"] * 0.00005, 2))
                st["y"] -= lead * pitch
            if some(0.04):
                if need(2): head()
                put(X["date"][0], st["y"], val["date"]); put(X["type"][0], st["y"], "***Address Updated from KRA Data***"); st["y"] -= lead * pitch
            exp.append(dict(date=t["d"], kind=t["kind"], amount=t["amt"], gross=t["gross"], nav=t["nav"], units=t["un"], scheme=full[t["fund"]]))
        if not perrow and has_bal: line(f"Closing Unit Balance : {L[0 if newest else -1]['bal']:,.3f}   NAV as on 29-Dec-2026 : INR {L[-1]['nav']:.4f}"); 
        st["y"] -= lead
    line("This is a computer generated statement. Mutual Fund investments are subject to market risks, read all scheme related documents carefully.")
    flush(); cv.showPage(); cv.save()
    about = dict(cols=cols, fmt=fmt, perrow=perrow, head=heading, fund=hs if not perrow else "column", offs=any(offs.values()), wrap=wrap, order=order, sideways=sideways, neg=neg, bal=has_bal, stamp=stampline, align=align, newest=newest,
                 bychar=bychar, font=font, pitch=pitch)
    return bio.getvalue(), exp, about


def norm(s): return "".join(ch for ch in s.lower() if ch.isalnum()).replace("plan", "").replace("option", "")
def compare(got, exp):
    """-> list of differences between the transactions read and those printed (order does not matter)."""
    key = lambda t: (t["date"], norm(t["scheme"]), t["kind"], round(t["units"] or 0, 2), round(t["nav"] or 0, 2))
    a = sorted(key(t) for t in got); b = sorted(key(t) for t in exp)
    bad = [("extra", x) for x in a if x not in b] + [("missing", x) for x in b if x not in a] + ([("count", len(a), len(b))] if len(a) != len(b) else [])
    money = {key(t): (t["amount"], t["gross"]) for t in exp}
    bad += [("amount", key(t), t["amount"]) for t in got if key(t) in money and min(abs(t["amount"] - m) for m in money[key(t)]) > 0.011]
    return bad
