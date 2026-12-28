"""Excel and PDF versions of the Results screen. Input is the JSON /api/calculate returned."""
# Standard library, openpyxl (Excel files) and reportlab (PDF files; imported inside the PDF functions so Excel works even without it).
import io
from datetime import date
from xml.sax.saxutils import escape as xml_escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

# Screen type codes -> the words used in the Excel / PDF.
def type_label(r):
    """Transaction type as shown to people: a Lumpsum line's one-time buy reads 'Lumpsum', not 'Buy'."""
    if r["type"] == "buy" and r.get("topup"):
        return "Top-up"                    # V90: a one-time extra investment into a running SIP
    return "Lumpsum" if r.get("lump") and r["type"] == "buy" else TYPE.get(r["type"], r["type"])


TYPE = {"buy": "Buy", "switch_in": "Switch in", "redeem": "Redeem", "switch_out": "Switch out"}
# Chart colours (same blue / orange / red as the web page).
BLUE, ORANGE, RED = "#257de0", "#f47230", "#ec4647"


def focus(data, institution=None, fund=None):
    """Narrow the posted results to what the View on screen shows: one fund (by scheme code) or all the
    funds of one institution. Nothing given = everything, unchanged. Raises ValueError for an unknown choice."""
    # Nothing chosen means the whole portfolio, returned untouched.
    if not institution and not fund:
        return data
    funds = data.get("funds", [])
    if fund:
        f = next((x for x in funds if str(x.get("scheme_code")) == str(fund)), None)
        if f is None:
            raise ValueError("That fund is not in these results.")
        chosen, head, label = [f], f, "Fund: " + f["fund"]
        timeline = (data.get("fund_timelines") or {}).get(f["fund"], [])
        insts = []
    else:
        i = next((x for x in data.get("institutions", []) if x["institution"] == institution), None)
        if i is None:
            raise ValueError("That institution is not in these results.")
        chosen = [f for f in funds if f["institution"] == institution]
        head, label, insts = i, "Institution: " + institution, [i]
        timeline = (data.get("institution_timelines") or {}).get(institution, [])
    # Keep only the SIP rows that belong to the chosen fund(s), then swap in the matching totals and timeline.
    rows = {r for f in chosen for r in f["rows"]}
    out = dict(data)
    out.update(
        funds=chosen, institutions=insts, timeline=timeline, view_label=label,
        sips=[s for s in data.get("sips", []) if s.get("row") in rows],
        combined={k: head.get(k) for k in ("invested", "redeemed", "current_value", "gain", "xirr_pct", "active_sips", "monthly_total")})
    return out


# SIP rows that calculated properly (rows with an error, e.g. fund not found, are skipped).
def _ok(data):
    return [s for s in data.get("sips", []) if "error" not in s]


def grp(v):
    """Indian digit grouping: 12,34,567 (thousands, lakhs, crores)."""
    # Group digits the Indian way: the last 3 digits, then pairs (12,34,567).
    n = str(int(round(abs(v))))
    if len(n) > 3:
        head, tail = n[:-3], n[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        n = ",".join(parts + [tail])
    return n


def moves_text(s, sep="; ", esc=lambda t: t):
    """Redemptions and switches of one row, naming the fund on the other side."""
    # One line per redemption / switch, naming the fund on the other side of a switch.
    label = {"redeem": "Redeemed", "switch_out": "Switched out", "switch_in": "Switched in"}
    out = []
    for r in s.get("records", []):
        if r["type"] == "buy":
            continue
        t = f'{label[r["type"]]} ₹{grp(r["amount"])} on {r["date"]}'
        if r.get("peer_fund"):
            t += f' {"from" if r["type"] == "switch_in" else "to"} {esc(r["peer_fund"])} (#{r["peer_row"]})'
        out.append(t)
    return sep.join(out)


# Short status text used in the 'Type / status' column.
def _sip_status(s):
    if s.get("kind") == "lumpsum":
        # A one-time row is a Switch-in (money that came from another fund) or a plain Lumpsum (one investment the user made).
        return ("Switch-in" if s.get("is_switch_in") else "Lumpsum") + " (one-time)"
    if s.get("paused"):
        return "Paused" + (f" until {s['pause_to']}" if s.get("pause_to") else " (until resumed)")
    return "Active SIP" if s.get("active_sip") else "Stopped"


# Excel version of the Results screen (one sheet per table).
# ------------------------------------------------------------------ Excel
# Column headings whose numbers get Indian grouping (applied by format_money).
MONEY = {"Invested", "Redeemed", "Current value", "Gain / loss", "Per month", "SIP amount", "Switched in",
         "Switched out", "Amount", "Allocated (invested - switched out)", "Invested (cumulative)",
         "Value (incl. cash redeemed)"}


# Excel number format: thousands, lakhs (1,00,000) or crores (1,00,00,000), chosen by size.
def indian_format(v):
    """Excel number format that groups as thousands, lakhs, crores (12,34,567)."""
    n = abs(v)
    if n >= 1e7:
        return "##\\,##\\,##\\,##0"
    if n >= 1e5:
        return "##\\,##\\,##0"
    return "#,##0"


def format_money(ws, columns=None):
    """Give every money cell of a sheet Indian grouping. columns: header names (default MONEY)."""
    names = columns or MONEY
    head = [c.value for c in ws[1]]
    for idx, h in enumerate(head):
        if h in names:
            for cell in ws.iter_cols(min_col=idx + 1, max_col=idx + 1, min_row=2):
                for c in cell:
                    if isinstance(c.value, (int, float)):
                        c.number_format = indian_format(c.value)
# Build the Results workbook: Summary, Funds, SIP rows, Transactions, Institutions, Timeline.
def results_xlsx(data):
    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="DDE8F5")

    # Helper: add one sheet with a bold shaded header row, column widths and a frozen header.
    def sheet(title, header, rows, widths, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(header)
        for c in ws[1]:
            c.font, c.fill = Font(bold=True), head_fill
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for r in rows:
            ws.append(r)
        for i, w in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = w
        ws.freeze_panes = "A2"
        format_money(ws)
        return ws

    c = data.get("combined") or {}
    scoped = bool(data.get("view_label"))      # one institution or one fund, not the whole portfolio
    # The Summary sheet is a list of Measure / Value pairs; its wording changes when only one fund or institution is shown.
    summary = [["Report date", date.today()]]
    if scoped:
        summary.append(["View", data["view_label"]])
    summary += [["Active SIPs", c.get("active_sips")],
                ["Total going out every month (active SIPs)", c.get("monthly_total")]]
    summary += ([["Invested (includes money switched in)", c.get("invested")],
                 ["Redeemed (includes money switched out)", c.get("redeemed")]] if scoped else
                [["Invested (new money)", c.get("invested")],
                 ["Redeemed as cash", c.get("redeemed")],
                 ["Switched between funds (not counted as profit or loss)", c.get("switched")]])
    summary += [["Current value", c.get("current_value")], ["Gain / loss", c.get("gain")], ["XIRR %", c.get("xirr_pct")]]
    sheet("Summary", ["Measure", "Value"], summary, [52, 46 if scoped else 18], first=True)
    for row in wb["Summary"].iter_rows(min_row=2, max_col=2):
        label, cell = row
        if isinstance(cell.value, (int, float)) and "XIRR" not in str(label.value) and label.value != "Active SIPs":
            cell.number_format = indian_format(cell.value)

    # Sheet: one row per distinct fund.
    sheet("Funds", ["Fund", "Institution", "SIP rows", "Active SIPs", "Per month", "Invested", "Redeemed",
                    "Units", "Current value", "Gain / loss", "XIRR %"],
          [[f["fund"], f["institution"], len(f["rows"]), f["active_sips"], f["monthly_total"], f["invested"],
            f["redeemed"], f["units"], f["current_value"], f["gain"], f["xirr_pct"]]
           for f in data.get("funds", [])], [48, 22, 9, 11, 12, 14, 14, 12, 14, 14, 9])

    # Sheet: one row per entry in your list, with its redemptions and switches spelled out.
    sheet("SIP rows", ["#", "Fund", "Institution", "Type / status", "Active SIP", "SIP amount",
                       "End date", "Installments", "Invested", "Switched in", "Redeemed",
                       "Switched out", "Units", "Current value", "Gain / loss", "XIRR %",
                       "Redemptions and switches (fund on the other side)"],
          [[s["row"], s["matched_fund"], s["institution"], _sip_status(s),
            "Yes" if s["active_sip"] else "No", s["sip_amount"], s["end_date"], s["installments"],
            s["invested"], s["switched_in"], s["redeemed"], s["switched_out"], s["units"],
            s["current_value"], s["gain"], s["xirr_pct"], moves_text(s)] for s in _ok(data)],
          [5, 48, 22, 20, 11, 12, 12, 12, 14, 12, 14, 12, 12, 14, 14, 9, 70])

    # Sheet: every buy / redeem / switch, oldest first.
    sheet("Transactions", ["Date", "NAV date used", "#", "Fund", "Type", "From / to fund", "Amount", "NAV", "Units"],
          sorted([[r["date"], r["nav_date"], s["row"], s["matched_fund"], type_label(r),
                   (f'{r["peer_fund"]} (#{r["peer_row"]})' if r.get("peer_fund") else None),
                   r["amount"], r["nav"], r["units"]] for s in _ok(data) for r in s["records"]],
                 key=lambda x: (x[0], x[2])),
          [12, 14, 5, 48, 12, 48, 14, 12, 12])

    # Sheet: one row per institution (skipped when a single fund is shown).
    if data.get("institutions") or not scoped:
        sheet("Institutions", ["Institution", "SIP rows", "Allocated (invested - switched out)", "Share %",
                               "Redeemed", "Switched in", "Switched out", "Current value", "Gain / loss", "XIRR %"],
              [[i["institution"], i["sips"], i["net_invested"], i["share_pct"], i["cash_redeemed"],
                i["switched_in"], i["switched_out"], i["current_value"], i["gain"], i["xirr_pct"]]
               for i in data.get("institutions", [])],
              [28, 9, 24, 9, 14, 14, 14, 14, 14, 9])

    # Sheet: month-by-month invested vs value (the data behind the line chart).
    sheet("Timeline", ["Month", "Invested (cumulative)", "Value (incl. cash redeemed)", "Gain / loss"],
          [[t["month"], t["invested"], t["value"], t["gain"]] for t in data.get("timeline", [])],
          [10, 22, 26, 14])
    return wb


# PDF version of the Results screen (landscape A4).
# ------------------------------------------------------------------ PDF
def results_pdf(data, with_transactions=False):
    from reportlab.graphics.charts.barcharts import HorizontalBarChart
    from reportlab.graphics.charts.lineplots import LinePlot
    from reportlab.graphics.shapes import Drawing, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    from pathlib import Path
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    # a bundled font that has the rupee sign (the built-in PDF fonts do not)
    fdir = Path(__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont("DejaVu", str(fdir / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(fdir / "DejaVuSans-Bold.ttf")))
    st = getSampleStyleSheet()
    for name in ("Title", "Heading3"):
        st[name].fontName = "DejaVu-Bold"
    st["BodyText"].fontName = "DejaVu"
    small = st["BodyText"].clone("small", fontSize=8, leading=10)
    cell = st["BodyText"].clone("cell", fontSize=7.5, leading=9)

    # Small formatters: inr = rupee amount, sgn = rupee amount with + / -, pc = percentage ('-' when there is no value).
    def inr(v):
        return "-" if v is None else ("-" if v < 0 else "") + "₹" + grp(v)

    def sgn(v):
        return "-" if v is None else ("+" if v >= 0 else "-") + "₹" + grp(v)

    def pc(v):
        return "-" if v is None else f"{v}%"

    # Helper: a styled table. widths are in mm; gain_col colours that column red or blue by its sign; 'left' lists the left-aligned columns.
    def table(header, rows, widths, gain_col=None, left=(0,)):
        t = Table([header] + rows, colWidths=[w * mm for w in widths], repeatRows=1)
        style = [("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTSIZE", (0, 0), (-1, -1), 7.5), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde8f5")),
                 ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"), ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                 ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")),
                 ("VALIGN", (0, 0), (-1, -1), "TOP")]
        style += [("ALIGN", (c, 0), (c, -1), "LEFT") for c in left]
        if gain_col is not None:
            for i, r in enumerate(rows, start=1):
                bad = str(r[gain_col]).startswith("-")
                style.append(("TEXTCOLOR", (gain_col, i), (gain_col, i), colors.HexColor("#c0272a" if bad else "#1757ac")))
        t.setStyle(TableStyle(style))
        return t

    c = data.get("combined") or {}
    scoped = bool(data.get("view_label"))      # one institution or one fund, not the whole portfolio
    # 'story' is the list of items reportlab places on the pages, top to bottom.
    story = [Paragraph("SIP results", st["Title"]),
             Paragraph(f"Generated {date.today():%d %b %Y}. " + ("Here a switch counts as money in or out of what is shown." if scoped else
                       "Switches between your own funds are not counted as new money, cash out, profit or loss."), small)]
    if scoped:
        story.append(Paragraph(xml_escape(data["view_label"]), st["Heading3"]))
    story.append(Spacer(1, 4 * mm))
    story.append(table(["Invested (incl. switched in)" if scoped else "Invested (new money)",
                        "Redeemed (incl. switched out)" if scoped else "Redeemed as cash", "Current value", "Gain / loss", "XIRR"],
                       [[inr(c.get("invested")), inr(c.get("redeemed")), inr(c.get("current_value")),
                         sgn(c.get("gain")), pc(c.get("xirr_pct"))]], [48, 48, 48, 48, 30], gain_col=3))
    story += [Spacer(1, 2 * mm),
              table(["Active SIPs", "Total going out every month"],
                    [[str(c.get("active_sips", 0)), inr(c.get("monthly_total", 0))]], [48, 96])]

    # Charts are drawn with reportlab's own drawing tools (the page's Chart.js charts cannot be reused here).
    # ---- charts
    T, I = data.get("timeline", []), data.get("institutions", [])
    if T:
        story += [Spacer(1, 5 * mm), Paragraph("Invested vs current value over time", st["Heading3"])]
        d = Drawing(250 * mm, 62 * mm)
        lp = LinePlot()
        lp.x, lp.y, lp.width, lp.height = 18 * mm, 8 * mm, 220 * mm, 50 * mm
        lp.data = [[(i, t["value"]) for i, t in enumerate(T)], [(i, t["invested"]) for i, t in enumerate(T)]]
        lp.lines[0].strokeColor, lp.lines[1].strokeColor = colors.HexColor(BLUE), colors.HexColor(ORANGE)
        lp.lines[0].strokeWidth = lp.lines[1].strokeWidth = 1.6
        lp.yValueAxis.valueMin = 0
        lp.yValueAxis.labels.fontSize = lp.xValueAxis.labels.fontSize = 7
        lp.yValueAxis.labels.fontName = lp.xValueAxis.labels.fontName = "DejaVu"
        lp.yValueAxis.labelTextFormat = lambda v: f"{v/1000:,.0f}k"
        step = max(1, len(T) // 8)
        lp.xValueAxis.valueSteps = list(range(0, len(T), step))
        lp.xValueAxis.labelTextFormat = lambda i: T[int(i)]["month"] if 0 <= int(i) < len(T) else ""
        d.add(lp)
        d.add(String(20 * mm, 58 * mm, "Blue: current value    Orange: amount invested", fontSize=7, fontName="DejaVu"))
        story.append(d)

    # Helper: horizontal bar chart whose height grows with the number of bars; color_fn picks each bar's colour.
    def bars(title, labels, values, color_fn):
        h = 14 * mm + 8 * mm * len(labels)
        d = Drawing(250 * mm, h)
        bc = HorizontalBarChart()
        bc.x, bc.y, bc.width, bc.height = 55 * mm, 5 * mm, 170 * mm, h - 10 * mm
        bc.data = [values]
        bc.categoryAxis.categoryNames = [l[:26] for l in labels]
        bc.categoryAxis.labels.fontSize = bc.valueAxis.labels.fontSize = 7
        bc.categoryAxis.labels.fontName = bc.valueAxis.labels.fontName = "DejaVu"
        bc.categoryAxis.reverseDirection = 1
        bc.valueAxis.labelTextFormat = lambda v: f"{v/1000:,.0f}k"
        bc.bars.strokeColor = None
        bc.barWidth = 6 * mm
        for i, v in enumerate(values):
            bc.bars[(0, i)].fillColor = colors.HexColor(color_fn(v))
        d.add(bc)
        return [KeepTogether([Paragraph(title, st["Heading3"]), d])]

    if I:
        story += bars("Allocated money by institution (invested minus switched out)",
                      [i["institution"] for i in I], [i["net_invested"] for i in I], lambda v: BLUE)
        gl = sorted(I, key=lambda i: -i["gain"])
        story += bars("Profit / loss by institution", [i["institution"] for i in gl],
                      [i["gain"] for i in gl], lambda v: BLUE if v >= 0 else RED)

    # Tables: by fund, every SIP row, by institution, and (when asked) every transaction.
    # ---- tables
    funds = data.get("funds", [])
    if funds:
        story += [Paragraph("By fund", st["Heading3"]),
                  table(["Fund", "SIP rows", "Active SIPs", "Per month", "Invested", "Redeemed", "Current value", "Gain / loss", "XIRR"],
                        [[Paragraph(xml_escape(f["fund"]), cell), len(f["rows"]), f["active_sips"], inr(f["monthly_total"]), inr(f["invested"]),
                          inr(f["redeemed"]), inr(f["current_value"]), sgn(f["gain"]), pc(f["xirr_pct"])] for f in funds],
                        [78, 16, 18, 24, 26, 26, 28, 26, 16], gain_col=7)]
    sips = data.get("sips", [])
    if sips:
        rows = []
        for s in sips:
            if "error" in s:
                rows.append([s["row"], Paragraph(xml_escape(s["fund_input"]), cell), s["error"], "", "", "", "", "", ""])
            else:
                mv = moves_text(s, "<br/>", xml_escape)
                rows.append([s["row"], Paragraph(xml_escape(s["matched_fund"]) + (f'<br/><font size="6.5" color="#555555">{mv}</font>' if mv else ""), cell), _sip_status(s),
                             "Yes" if s["active_sip"] else "No", inr(s["invested"]), inr(s["redeemed"]),
                             inr(s["current_value"]), sgn(s["gain"]), pc(s["xirr_pct"])])
        story += [Paragraph("Every SIP row", st["Heading3"]),
                  table(["#", "Fund", "Type / status", "Active SIP", "Invested", "Redeemed", "Current value", "Gain / loss", "XIRR"],
                        rows, [8, 80, 34, 18, 24, 24, 26, 26, 14], gain_col=7, left=(0, 1, 2))]
    if I:
        story += [Paragraph("By institution", st["Heading3"]),
                  table(["Institution", "SIP rows", "Allocated", "Share", "Redeemed", "Switched in", "Switched out", "Current value", "Gain / loss", "XIRR"],
                        [[i["institution"], i["sips"], inr(i["net_invested"]), f"{i['share_pct']}%", inr(i["cash_redeemed"]),
                          inr(i["switched_in"]), inr(i["switched_out"]), inr(i["current_value"]), sgn(i["gain"]), pc(i["xirr_pct"])] for i in I],
                        [48, 14, 26, 14, 26, 26, 26, 28, 26, 14], gain_col=8)]

    # All transactions, oldest first (printed only when with_transactions is true).
    tx = sorted([[r["date"], s["row"], s["matched_fund"], type_label(r),
                  (f'{r["peer_fund"]} (#{r["peer_row"]})' if r.get("peer_fund") else ""), r["amount"], r["nav"], r["units"]]
                 for s in _ok(data) for r in s["records"]], key=lambda x: (x[0], x[1]))
    if tx and with_transactions:
        story += [Paragraph("All transactions", st["Heading3"]),
                  table(["Date", "#", "Fund", "Type", "From / to fund", "Amount", "NAV", "Units"],
                        [[t[0], t[1], Paragraph(xml_escape(t[2]), cell), t[3], Paragraph(xml_escape(t[4] or ""), cell), inr(t[5]), t[6], t[7]] for t in tx],
                        [20, 7, 70, 20, 70, 26, 18, 22], left=(0, 1, 2, 3, 4))]

    buf = io.BytesIO()
    # Build the PDF in memory and return its bytes.
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=12 * mm, bottomMargin=12 * mm, title="SIP results")
    doc.build(story)
    return buf.getvalue()


# SIP Info exports (first / last / next SIP date and instalment counts), Excel and PDF.
# ---------------------------------------------------------------- SIP Info exports
def _info_rows(data):
    """One tuple per SIP row, in the order the page shows them."""
    out = []
    for s in data.get("sips", []):
        if s.get("error"):
            out.append(dict(row=s.get("row"), fund=s.get("fund_input"), inst="", status="Error", amount=None, first=None, prev=None,
                            nxt=None, due=None, why=None, total=None, planned=None))
            continue
        out.append(dict(row=s.get("row"), fund=s.get("matched_fund"), inst=s.get("institution"), status=s.get("status"),
                        amount=s.get("sip_amount"), first=s.get("first_sip_date"), prev=s.get("last_sip_date"), nxt=s.get("next_sip_date"),
                        due=s.get("next_sip_due"), why=s.get("next_sip_why"), total=s.get("total_sips"), planned=s.get("planned_sips")))
    return out


# ISO text 'YYYY-MM-DD' -> date (None stays None).
def _day(iso):
    return date.fromisoformat(iso) if iso else None


# Build the SIP Info workbook.
def info_xlsx(data):
    wb = Workbook()
    ws = wb.active
    ws.title = "SIP Info"
    head = ["#", "Fund", "Institution", "Status", "SIP amount", "First SIP date", "Last SIP date", "Next SIP date",
            "Total SIPs (made so far)", "Of (fixed end)", "Note"]
    ws.append(head)
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="DDE8F5")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    for r in _info_rows(data):
        note = ""
        # A note appears when the due date was moved because it fell on a weekend or market holiday.
        if r["nxt"] and r["due"] and r["due"] != r["nxt"]:
            note = f"Due {_day(r['due']):%d %b %Y}" + (f" ({r['why']})" if r.get("why") else "") + ", so the next trading day."
        ws.append([r["row"], r["fund"], r["inst"], r["status"], r["amount"] if r["amount"] is not None else "-",
                   _day(r["first"]) or "-", _day(r["prev"]) or "-", _day(r["nxt"]) or "-", r["total"] if r["total"] is not None else "-",
                   r["planned"] if r["planned"] is not None else "-", note])
    for i, w in enumerate([5, 44, 30, 12, 14, 16, 16, 16, 14, 12, 60]):
        ws.column_dimensions[chr(65 + i)].width = w
    for row in ws.iter_rows(min_row=2):
        row[4].number_format = "#,##,##0" if isinstance(row[4].value, (int, float)) else "General"
        for k in (5, 6, 7):
            if isinstance(row[k].value, date):
                row[k].number_format = "DD MMM YYYY"
            row[k].alignment = Alignment(horizontal="right")
        for k in (4, 8, 9):
            row[k].alignment = Alignment(horizontal="right")
    ws.freeze_panes = "A2"
    # A few explanatory lines under the table.
    n = ws.max_row + 2
    notes = [f"Generated {date.today():%d %b %Y}."]
    if data.get("view_label"):
        notes.append("View: " + data["view_label"])
    if data.get("latest_nav_date"):
        notes.append("Latest NAV dated " + data["latest_nav_date"] + ". Source: " + str((data.get("source") or {}).get("name", "MFApi.in")))
    notes.append("First and last SIP dates are the first and the latest instalment made (a stopped or paused SIP keeps its last date); the next date is filled in for running SIPs only. A one-time or switch-in row shows -.")
    for i, t in enumerate(notes):
        ws.cell(row=n + i, column=2, value=t).font = Font(italic=True, color="666666")
    return wb


# Build the SIP Info PDF.
def info_pdf(data):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from pathlib import Path
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    fdir = Path(__file__).parent / "fonts"
    for name, f in (("DejaVu", "DejaVuSans.ttf"), ("DejaVu-Bold", "DejaVuSans-Bold.ttf")):
        try:
            # Register the bundled font only once per process.
            pdfmetrics.getFont(name)
        except KeyError:
            pdfmetrics.registerFont(TTFont(name, str(fdir / f)))
    st = getSampleStyleSheet()
    st["Title"].fontName = st["Heading3"].fontName = "DejaVu-Bold"
    st["BodyText"].fontName = "DejaVu"
    small = st["BodyText"].clone("small", fontSize=8, leading=10)
    cell = st["BodyText"].clone("cell", fontSize=7.5, leading=9)
    fmt = lambda iso: f"{_day(iso):%d %b %Y}" if iso else "-"

    story = [Paragraph("SIP Info", st["Title"]),
             Paragraph(f"Generated {date.today():%d %b %Y}." + (f" Latest NAV dated {data['latest_nav_date']}." if data.get("latest_nav_date") else "")
                       + f" Source: {xml_escape(str((data.get('source') or {}).get('name', 'MFApi.in')))}.", small)]
    if data.get("view_label"):
        story.append(Paragraph(xml_escape(data["view_label"]), st["Heading3"]))
    story.append(Spacer(1, 4 * mm))
    # 'weekend' becomes true when any next date was moved, which adds the * footnote.
    rows, weekend = [], False
    for r in _info_rows(data):
        adj = bool(r["nxt"] and r["due"] and r["due"] != r["nxt"])
        weekend = weekend or adj
        total = "-" if r["total"] is None else str(r["total"]) + (f" of {r['planned']}" if r["planned"] is not None else "")
        rows.append([str(r["row"]), Paragraph(xml_escape(str(r["fund"] or "")), cell), Paragraph(xml_escape(str(r["inst"] or "")), cell), r["status"],
                     "-" if r["amount"] is None else "₹" + grp(r["amount"]), fmt(r["first"]), fmt(r["prev"]), fmt(r["nxt"]) + ("*" if adj else ""), total])
    t = Table([["#", "Fund", "Institution", "Status", "SIP amount", "First SIP date", "Last SIP date", "Next SIP date", "Total SIPs"]] + rows,
              colWidths=[7 * mm, 66 * mm, 36 * mm, 17 * mm, 20 * mm, 25 * mm, 25 * mm, 25 * mm, 20 * mm], repeatRows=1)
    style = [("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTSIZE", (0, 0), (-1, -1), 7.5),
             ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde8f5")), ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold"),
             ("ALIGN", (0, 0), (-1, -1), "RIGHT"), ("ALIGN", (1, 0), (3, -1), "LEFT"), ("ALIGN", (0, 0), (0, -1), "LEFT"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    for i, r in enumerate(rows, start=1):
        if r[3] == "Active":
            style.append(("TEXTCOLOR", (3, i), (3, i), colors.HexColor("#138a3a")))
    t.setStyle(TableStyle(style))
    story += [t, Spacer(1, 3 * mm),
              Paragraph("First and last SIP dates are the first and the latest instalment made (a stopped or paused SIP keeps its last date); the next date is filled in for running SIPs only. A one-time or switch-in row shows -. "
                        "Total SIPs is the number of installments made so far (\"of N\" when the SIP has a fixed end date)."
                        + (" * The due date fell on a weekend or a market holiday, so it moves to the next trading day." if weekend else ""), small)]
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                      title="SIP Info").build(story)
    return buf.getvalue()
