import io
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook, load_workbook
from pydantic import BaseModel

from . import auth, calc, report

app = FastAPI(title="SIP Calculator (standalone)")
VERSION = "V54"
auth.VERSION = VERSION
STATIC = Path(__file__).parent / "static"
auth.install(app)          # password gate; only active when SIP_PASSWORD is set (hosted use)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Sheet "SIPs": one row per entry. "#" is the entry number the other sheet refers to.
SIP_COLUMNS = ["#", "Fund Name", "Start Year", "Start Month", "Day Of Month", "Amount",
               "End Date", "Type", "Switched From #"]
# Sheet "Redemptions": money taken out of an entry on a date.
RED_COLUMNS = ["SIP #", "Fund Name", "Action", "Date", "Amount (blank = entire holding)",
               "Switch To #", "Switch To Fund"]
PAUSE_COLUMNS = ["SIP #", "Fund Name", "Paused From", "Resume On (blank = until resumed)", "Months"]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
README_LINES = [
    ["How this file works"],
    [""],
    ["Sheet SIPs: one row per SIP. # is its number; the Redemptions sheet points at it."],
    ["  Type = SIP (monthly) or Switch-in (a one-time buy created by a switch)."],
    ["  End Date blank = SIP still running. Switch-in rows need no Amount: it is whatever the switch brought in."],
    ["  Switched From # = the # of the SIP the switch-in came out of."],
    [""],
    ["Sheet Redemptions: one row per redemption or switch."],
    ["  SIP # = the SIP the money comes out of. Date = the day it happens."],
    ["  Action = Redeem (cash out) or Switch (move to another fund)."],
    ["  Amount blank = the entire holding on that day; otherwise the precise rupee amount."],
    ["  For a Switch, give either Switch To # (a Switch-in row already in SIPs) or just a fund name in"],
    ["  Switch To Fund and the app will create the Switch-in row for you."],
    [""],
    ["Sheet Pauses: one row per pause of a SIP (no installments while it is paused)."],
    ["  Paused From = first date with no installment. Resume On = the date installments start again;"],
    ["  leave it blank if the SIP stays paused until you resume it. If Resume On is blank but Months is filled,"],
    ["  the SIP resumes that many months after Paused From."],
    ["  To stop a SIP for good, fill in End Date on the SIPs sheet."],
]


def _norm(v):
    return "".join(ch for ch in str(v or "").lower() if ch.isalnum() or ch == "#")


def _cols(ws, wanted):
    """Map wanted {key: header prefixes} to column positions, by header text."""
    head = [_norm(c) for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
    pos = {}
    for key, prefixes in wanted.items():
        for i, h in enumerate(head):
            if any(h.startswith(p) for p in prefixes):
                pos[key] = i
                break
    return pos


class Redemption(BaseModel):
    date: str
    amount: Optional[float] = None      # None = entire holding on that day
    switch_to: Optional[str] = None     # id of the entry that receives the money


class Pause(BaseModel):
    paused_from: str                    # first date with no installment
    resume_on: Optional[str] = None     # blank = paused until the user resumes it
    months: Optional[int] = None        # how long it was set to last (for display only)


class Entry(BaseModel):
    id: Optional[str] = None
    kind: str = "sip"                   # "sip" or "lumpsum" (a switch-in)
    fund_name: str
    start_year: int
    start_month: int
    day_of_month: int
    amount: Optional[float] = None
    end_date: Optional[str] = None      # blank / None = SIP is still running
    redemptions: list[Redemption] = []
    pauses: list[Pause] = []
    switched_from: Optional[str] = None


SERVER = None   # set by run_server.py; None when started some other way (e.g. a web host)


@app.get("/api/config")
def config():
    # the Close button is shown only when the app was started by run_server.py on this computer
    return {"can_shutdown": SERVER is not None, "version": VERSION, "hosted": auth.ENABLED, "running_from": str(STATIC.parent.parent)}


@app.post("/api/shutdown")
def shutdown(request: Request):
    """Stop the app cleanly. The custom header cannot be sent by another website
    without a CORS preflight, so a random web page cannot switch your app off."""
    if SERVER is None:
        raise HTTPException(403, "Closing from the page is not enabled here.")
    if request.headers.get("x-sip-action") != "close":
        raise HTTPException(400, "Missing header.")
    SERVER.should_exit = True     # finishes the response, then uvicorn shuts down
    return {"closing": True}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    # never let the browser keep an old copy of the page: after an update it must load the new one
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/funds")
def fund_suggestions(q: str = ""):
    """Fund-name suggestions for the name boxes, from the same source the NAVs come from."""
    try:
        return {"results": calc.suggest_schemes(q)}
    except Exception:
        raise HTTPException(502, "Could not reach the fund list right now.")


@app.get("/api/fundlist")
def fund_list(q: str = "", institution: str = "", direct: bool = True, page: int = 1):
    """The 'Find fund name' page: every fund in the source, 20 per page, filtered by institution and words."""
    try:
        return calc.fund_page(q, institution, direct, page, 20)
    except Exception:
        raise HTTPException(502, "Could not load the fund list from MFApi.in right now.")


@app.post("/api/calculate")
def calculate(entries: list[Entry]):
    return calc.run([e.model_dump() for e in entries])


def _iso(d):
    d = calc.parse_end_date(d)
    return d.isoformat() if d else None


def _num(v):
    return float(v) if v not in (None, "") else None


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    """Parse an Excel file into entries. No validation. Columns are found by header
    text, so files from older versions (no # column) still load."""
    wb = load_workbook(io.BytesIO(await file.read()), data_only=True)
    ws = wb["SIPs"] if "SIPs" in wb.sheetnames else wb.worksheets[0]
    c = _cols(ws, {"no": ["#"], "name": ["fundname"], "year": ["startyear"],
                   "month": ["startmonth"], "day": ["dayofmonth"], "amount": ["amount"],
                   "end": ["enddate"], "type": ["type"], "src": ["switchedfrom"]})
    prefix = uuid.uuid4().hex[:6]
    rid = lambda n: f"u{prefix}-{n}"
    get = lambda row, k: row[c[k]] if k in c and c[k] < len(row) else None
    entries = {}
    for pos, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=1):
        if not row or not get(row, "name"):
            continue
        no = int(get(row, "no") or pos)        # old files: position in the sheet
        entry = {
            "id": rid(no), "kind": "sip", "fund_name": str(get(row, "name")),
            "start_year": int(get(row, "year")), "start_month": int(get(row, "month")),
            "day_of_month": int(get(row, "day")), "amount": _num(get(row, "amount")),
            "end_date": _iso(get(row, "end")), "redemptions": [], "pauses": [], "switched_from": None,
        }
        if str(get(row, "type") or "").strip().lower().startswith("switch"):
            entry.update(kind="lumpsum", amount=None, end_date=None)
            if get(row, "src") not in (None, ""):
                entry["switched_from"] = rid(int(get(row, "src")))
        entries[no] = entry

    if "Pauses" in wb.sheetnames:
        ps = wb["Pauses"]
        c2 = _cols(ps, {"src": ["sip#"], "start": ["pausedfrom"], "end": ["resumeon"], "months": ["months"]})
        for row in ps.iter_rows(min_row=2, values_only=True):
            g = lambda k: row[c2[k]] if k in c2 and c2[k] < len(row) else None
            if not row or g("src") in (None, "") or not g("start"):
                continue
            tgt = entries.get(int(g("src")))
            if tgt is None:
                continue
            start, end = _iso(g("start")), _iso(g("end"))
            months = int(g("months")) if g("months") not in (None, "") else None
            if end is None and months:
                end = calc.add_months(date.fromisoformat(start), months).isoformat()
            tgt["pauses"].append({"paused_from": start, "resume_on": end, "months": months})

    if "Redemptions" in wb.sheetnames:
        rs = wb["Redemptions"]
        r = _cols(rs, {"src": ["sip#", "row"], "action": ["action"], "date": ["date"],
                       "amount": ["amount"], "to_no": ["switchto#", "switchedtorow"],
                       "to_fund": ["switchtofund"]})
        g = lambda row, k: row[r[k]] if k in r and r[k] < len(row) else None
        extra = max(entries, default=0)
        for row in rs.iter_rows(min_row=2, values_only=True):
            if not row or g(row, "src") in (None, "") or not g(row, "date"):
                continue
            src = entries.get(int(g(row, "src")))
            if src is None:
                continue
            red = {"date": _iso(g(row, "date")), "amount": _num(g(row, "amount")),
                   "switch_to": None}
            to_no, to_fund = g(row, "to_no"), g(row, "to_fund")
            is_switch = str(g(row, "action") or "").strip().lower().startswith("switch")
            if to_no not in (None, "") and int(to_no) in entries:
                red["switch_to"] = rid(int(to_no))
                entries[int(to_no)]["switched_from"] = src["id"]
            elif (is_switch or to_fund) and to_fund:
                # a switch written with just a fund name: create the switch-in row
                extra += 1
                y, m, d = red["date"].split("-")
                entries[extra] = {
                    "id": rid(extra), "kind": "lumpsum", "fund_name": str(to_fund),
                    "start_year": int(y), "start_month": int(m), "day_of_month": int(d),
                    "amount": None, "end_date": None, "redemptions": [],
                    "switched_from": src["id"]}
                red["switch_to"] = rid(extra)
            src["redemptions"].append(red)
    return list(entries.values())


def _xlsx_response(wb: Workbook, filename: str):
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf, media_type=XLSX,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def _workbook(rows, redemptions, pauses=()):
    """rows: SIPs-sheet rows (without #); redemptions / pauses: rows of those sheets."""
    wb = Workbook()
    ws = wb.active
    ws.title = "SIPs"
    ws.append(SIP_COLUMNS)
    for i, r in enumerate(rows, start=1):
        ws.append([i] + r)
    for col, width in zip("ABCDEFGHI", (5, 48, 11, 12, 14, 10, 12, 10, 16)):
        ws.column_dimensions[col].width = width
    for cell in ws["G"][1:]:
        cell.number_format = "yyyy-mm-dd"
    for cell in ws["F"][1:]:                      # Amount: thousands, lakhs, crores
        if isinstance(cell.value, (int, float)):
            cell.number_format = report.indian_format(cell.value)
    rs = wb.create_sheet("Redemptions")
    rs.append(RED_COLUMNS)
    for r in redemptions:
        rs.append(r)
    for col, width in zip("ABCDEFG", (7, 48, 10, 12, 30, 12, 40)):
        rs.column_dimensions[col].width = width
    for cell in rs["D"][1:]:
        cell.number_format = "yyyy-mm-dd"
    for cell in rs["E"][1:]:
        if isinstance(cell.value, (int, float)):
            cell.number_format = report.indian_format(cell.value)
    pz = wb.create_sheet("Pauses")
    pz.append(PAUSE_COLUMNS)
    for r in pauses:
        pz.append(r)
    for col, width in zip("ABCDE", (7, 48, 14, 32, 9)):
        pz.column_dimensions[col].width = width
    for col in "CD":
        for cell in pz[col][1:]:
            cell.number_format = "yyyy-mm-dd"
    info = wb.create_sheet("Read me")
    for line in README_LINES:
        info.append(line)
    info.column_dimensions["A"].width = 110
    return wb


@app.post("/api/export")
def export(entries: list[Entry]):
    """Export the list in the same layout the upload expects."""
    no_of = {e.id: i for i, e in enumerate(entries, start=1) if e.id}
    rows, reds, pauses = [], [], []
    for i, e in enumerate(entries, start=1):
        for p in e.pauses:
            pauses.append([i, e.fund_name, calc.parse_end_date(p.paused_from),
                           calc.parse_end_date(p.resume_on), p.months])
        if e.kind == "lumpsum":
            rows.append([e.fund_name, e.start_year, e.start_month, e.day_of_month, None,
                         None, "Switch-in", no_of.get(e.switched_from)])
        else:
            rows.append([e.fund_name, e.start_year, e.start_month, e.day_of_month,
                         e.amount, calc.parse_end_date(e.end_date), "SIP", None])
        for r in e.redemptions:
            to_no = no_of.get(r.switch_to)
            reds.append([i, e.fund_name, "Switch" if to_no else "Redeem",
                         calc.parse_end_date(r.date), r.amount, to_no,
                         next((x.fund_name for x in entries if x.id == r.switch_to), None)])
    return _xlsx_response(_workbook(rows, reds, pauses), "my_sips.xlsx")


@app.get("/api/template")
def template():
    rows = [
        ["HDFC Flexi Cap Fund Direct Growth", 2022, 1, 5, 5000, None, "SIP", None],
        ["Parag Parikh Flexi Cap Fund Direct Growth", 2023, 6, 10, 3000, None, "SIP", None],
        ["SBI Bluechip Fund Direct Growth", 2021, 3, 15, 2000, date(2023, 12, 31), "SIP", None],
        ["HDFC Small Cap Fund Direct Growth", 2026, 1, 15, None, None, "Switch-in", 1],
    ]
    reds = [
        [2, "Parag Parikh Flexi Cap Fund Direct Growth", "Redeem", date(2025, 6, 10), 10000, None, None],
        [1, "HDFC Flexi Cap Fund Direct Growth", "Switch", date(2026, 1, 15), None, 4, "HDFC Small Cap Fund Direct Growth"],
        # a switch can also be written with just the fund name; the app adds the Switch-in row
        [3, "SBI Bluechip Fund Direct Growth", "Switch", date(2023, 9, 1), 5000, None, "Parag Parikh Flexi Cap Fund Direct Growth"],
    ]
    pauses = [[2, "Parag Parikh Flexi Cap Fund Direct Growth", date(2024, 3, 1), date(2024, 6, 1), 3]]
    return _xlsx_response(_workbook(rows, reds, pauses), "sip_template.xlsx")


def _focused(data, institution, fund):
    try:
        return report.focus(data, institution, fund)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/export-results")
def export_results(data: dict, institution: str | None = None, fund: str | None = None):
    """?institution=NAME or ?fund=SCHEME_CODE exports only what that View shows; neither = everything."""
    return _xlsx_response(report.results_xlsx(_focused(data, institution, fund)), "sip_results.xlsx")


@app.get("/api/holidays")
def market_holidays(year: int | None = None):
    """Market holidays of one year (default: this year), read only, from app/holidays.json."""
    from datetime import date as _d, timedelta as _td
    allyrs = calc.holiday_data()
    y = year or _d.today().year
    info = allyrs.get(str(y))
    days = []
    for h in (info["holidays"] if info else []):
        d = _d.fromisoformat(h["date"])
        days.append({"date": h["date"], "day": d.strftime("%A"), "name": h["name"], "weekend": d.weekday() >= 5})
    days.sort(key=lambda x: x["date"])
    return {"year": y, "years": sorted(int(k) for k in allyrs), "published": bool(info), "official": bool(info and info.get("official")),
            "source": info.get("source") if info else None, "today": _d.today().isoformat(),
            "weekday_count": sum(1 for x in days if not x["weekend"]), "weekend_count": sum(1 for x in days if x["weekend"]),
            "holidays": days}


@app.post("/api/charts-pdf")
def charts_pdf(data: dict):
    """The charts picture made in the browser (PNG as a data URL), placed on one PDF page sized to fit it."""
    import base64
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas as _cv
    try:
        raw = base64.b64decode(str(data.get("image", "")).split(",", 1)[-1], validate=False)
        w, h = float(data["width"]), float(data["height"])
        img = ImageReader(io.BytesIO(raw))
    except Exception:
        raise HTTPException(status_code=400, detail="That image could not be read.")
    if not (0 < w <= 12000 and 0 < h <= 40000):
        raise HTTPException(status_code=400, detail="Unreasonable image size.")
    pw = 210 * 72 / 25.4                       # page as wide as A4, as tall as the picture needs
    ph = pw * h / w
    buf = io.BytesIO()
    c = _cv.Canvas(buf, pagesize=(pw, ph))
    c.drawImage(img, 0, 0, width=pw, height=ph)
    c.save()
    return StreamingResponse(io.BytesIO(buf.getvalue()), media_type="application/pdf",
                             headers={"Content-Disposition": "attachment; filename=sip_charts.pdf"})


@app.post("/api/export-info")
def export_info(data: dict, institution: str | None = None, fund: str | None = None):
    """The SIP Info tab as Excel; institution/fund narrow it like the View."""
    return _xlsx_response(report.info_xlsx(_focused(data, institution, fund)), "sip_info.xlsx")


@app.post("/api/export-info-pdf")
def export_info_pdf(data: dict, institution: str | None = None, fund: str | None = None):
    buf = io.BytesIO(report.info_pdf(_focused(data, institution, fund)))
    return StreamingResponse(buf, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=sip_info.pdf"})


@app.post("/api/export-results-pdf")
def export_results_pdf(data: dict, transactions: bool = False, institution: str | None = None, fund: str | None = None):
    """Summary PDF by default; ?transactions=true adds the full transaction list; institution/fund narrow it like the View."""
    buf = io.BytesIO(report.results_pdf(_focused(data, institution, fund), with_transactions=transactions))
    name = "sip_results_with_transactions.pdf" if transactions else "sip_results.pdf"
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition": f"attachment; filename={name}"})
