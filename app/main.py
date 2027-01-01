"""FastAPI entry point: defines every URL the page calls (calculate, upload/export, holidays, fund search).
The heavy work lives in calc.py (maths), report.py (Excel/PDF) and auth.py (password)."""

# Standard library and third-party imports. FastAPI serves the page and the JSON endpoints; openpyxl reads and writes Excel files.
import io
import json
import re
import os
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook, load_workbook
from pydantic import BaseModel

import httpx

# Our own modules: auth = password gate, calc = all the SIP maths and NAV downloads, report = Excel/PDF builders, tax = the Tax tab's estimate.
from . import auth, calc, imp_infer, imp_read, report, tax

# V76: accounts mode (email + password sign-in and a SIP list saved on the server). Off unless SIP_ACCOUNTS=1; the module (and its database
# packages) is only imported when it is on, so the app on your own PC needs nothing extra. See accounts.py for the settings.
ACCOUNTS = os.environ.get("SIP_ACCOUNTS", "") == "1"
if ACCOUNTS:
    from . import accounts

# The web application object. Everything below registers URLs ("routes") on it with @app.get / @app.post.
app = FastAPI(title="SIP Calculator (standalone)")
# Version shown in the page header and on the login page. Change it here when you release (the page header reads it from /api/info).
VERSION = "V98"
auth.VERSION = VERSION
STATIC = Path(__file__).parent / "static"
# The shared-password gate (login page + a check that every request is signed in). Does nothing unless SIP_PASSWORD is set (so not on your own PC).
# In accounts mode the per-person sign-in of accounts.py (installed below, after the Entry model it needs) takes its place.
if not ACCOUNTS:
    auth.install(app)      # password gate; only active when SIP_PASSWORD is set (hosted use)
# Serves the files in app/static (logo, Chart.js and so on) at /static/...
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# ---- Excel layout used by Upload and Export. Column titles are also how the upload finds its columns. ----
# Sheet "SIPs": one row per entry. "#" is the entry number the other sheet refers to.
SIP_COLUMNS = ["#", "Fund Name", "Start Year", "Start Month", "Day Of Month", "Amount",
               "End Date", "Type", "Switched From #"]
# Sheet "Redemptions": money taken out of an entry on a date.
RED_COLUMNS = ["SIP #", "Fund Name", "Action", "Date", "Amount (blank = entire holding)",
               "Switch To #", "Switch To Fund"]
PAUSE_COLUMNS = ["SIP #", "Fund Name", "Paused From", "Resume On (blank = until resumed)", "Months"]
# Sheet "Date changes": one SIP instalment bought on another day than the schedule says (changed in the Transactions table).
MOVE_COLUMNS = ["SIP #", "Fund Name", "Scheduled Date", "New Date"]
# Sheet "Top-ups" (V90): one-time extra investments into a running SIP.
TOPUP_COLUMNS = ["SIP #", "Fund Name", "Date", "Amount"]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# Text of the "Read me" sheet added to every exported workbook (one list = one row).
README_LINES = [
    ["How this file works"],
    [""],
    ["Sheet SIPs: one row per SIP. # is its number; the Redemptions sheet points at it."],
    ["  Type = SIP (monthly), Lumpsum (one investment on the given Start Year / Month / Day) or Switch-in (a one-time buy created by a switch)."],
    ["  End Date blank = SIP still running (leave it blank for a Lumpsum). Lumpsum rows need an Amount; Switch-in rows need none: it is whatever the switch brought in."],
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
    [""],
    ["Sheet Date changes (optional): one instalment of a SIP bought on a different day than its schedule says."],
    ["  Scheduled Date = the day the schedule gives (before any weekend / holiday shift). New Date = the day it was really bought."],
    [""],
    ["Sheet Top-ups (optional): a one-time extra investment into a SIP, on a date you choose (Actions > Top-up)."],
    ["  SIP # = the SIP it tops up. Date = the day it was invested. Amount = the rupee amount. It is not counted as an installment."],
]


# Normalise a header cell: lower case, only letters, digits and '#', so 'Fund Name ' and 'fund_name' match.
def _norm(v):
    return "".join(ch for ch in str(v or "").lower() if ch.isalnum() or ch == "#")


# Find which column holds what, by looking at the header row, so files from older versions (columns in a different order) still load.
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


# ---- Shapes of the JSON the page sends. FastAPI validates every request against these classes. ----
# One redemption or switch-out of a holding.
class Redemption(BaseModel):
    date: str
    amount: Optional[float] = None      # None = entire holding on that day
    switch_to: Optional[str] = None     # id of the entry that receives the money


# V90: one top-up of a running SIP: a one-time extra investment into the same fund on a date of the person's choice.
class Topup(BaseModel):
    date: str
    amount: float


# One pause of a SIP: no instalments from paused_from until resume_on.
class Pause(BaseModel):
    paused_from: str                    # first date with no installment
    resume_on: Optional[str] = None     # blank = paused until the user resumes it
    months: Optional[int] = None        # how long it was set to last (for display only)


# One line of 'SIPs to calculate': a monthly SIP, or a one-time buy (kind='lumpsum'). A one-time buy is a Switch-in when
# switched_from is set (it was created by a switch) and a plain Lumpsum otherwise (one investment the user made on the given date).
class Entry(BaseModel):
    id: Optional[str] = None
    kind: str = "sip"                   # "sip", or "lumpsum" (a switch-in or a plain one-time investment, see above)
    fund_name: str
    start_year: int
    start_month: int
    day_of_month: int
    amount: Optional[float] = None
    end_date: Optional[str] = None      # blank / None = SIP is still running
    redemptions: list[Redemption] = []
    pauses: list[Pause] = []
    topups: list[Topup] = []             # V90: extra one-time investments into this SIP (Actions > Top-up)
    switched_from: Optional[str] = None
    # One-off date changes to single SIP instalments: {scheduled date: new date}, both as YYYY-MM-DD (see calculate_entry)
    moves: dict[str, str] = {}


# V76: switch on the accounts routes (sign-up, sign-in, the saved list) now that Entry exists; it is used to check every saved list line.
if ACCOUNTS:
    accounts.install(app, Entry)


# Holds the running uvicorn server when started by run_server.py. It is what lets the Close button stop the app.
SERVER = None   # set by run_server.py; None when started some other way (e.g. a web host)


# ---- Small utility endpoints ----
# Tells the page which version it is talking to and whether the Close button / login features apply.
@app.get("/api/config")
def config():
    # the Close button is shown only when the app was started by run_server.py on this computer
    # 'accounts' = the page must show the sign-in / sign-up screen first and keep the list on the server; 'signup' = new accounts may be created
    return {"can_shutdown": SERVER is not None, "version": VERSION, "hosted": auth.ENABLED or ACCOUNTS, "running_from": str(STATIC.parent.parent),
            "accounts": ACCOUNTS, "signup": ACCOUNTS and accounts.signup_open(),
            # V76: the old shared password still works as the default sign-in when SIP_PASSWORD is set (see accounts.py)
            "shared": ACCOUNTS and auth.ENABLED}


# Close button: stops the app (only on your own PC, never on the hosted site).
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


# Used by the server's monitoring and the login page to check the app is alive.
@app.get("/api/health")
def health():
    return {"ok": True}


# V87: the tab icon. Browsers ask for /favicon.ico on their own (also on the sign-in screen), so it has its own address; the files live in app/static.
@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(STATIC / "favicon.ico", media_type="image/x-icon", headers={"Cache-Control": "public, max-age=86400"})


# The page itself. The one and only front end is the React build from the frontend/ folder (built files in app/static/react; run
# `npx vite build` in frontend/ to rebuild). Everything else is loaded by JavaScript from the /api/... URLs below.
# Since V69 there is no second "classic" page. If the build is missing, say so plainly instead of showing a blank screen.
@app.get("/")
def index():
    f = STATIC / "react" / "index.html"
    if not f.exists():
        raise HTTPException(503, "The page files are missing (app/static/react). Run the build in the frontend folder: npx vite build.")
    # never let the browser keep an old copy of the page: after an update it must load the new one
    return FileResponse(f, headers={"Cache-Control": "no-store"})


# "/classic" (the old plain-HTML page) was removed in V69. Old bookmarks still work: they go to the main page.
@app.get("/classic")
def classic_moved():
    return RedirectResponse("/", status_code=307)


# "/next" was the address of the React preview before V64. Old bookmarks still work: they go to the main page.
@app.get("/next")
def react_preview_moved():
    return RedirectResponse("/", status_code=307)


# ---- Fund search ----
# Autocomplete for the Fund name boxes.
@app.get("/api/funds")
def fund_suggestions(q: str = ""):
    """Fund-name suggestions for the name boxes, from the same source the NAVs come from."""
    try:
        return {"results": calc.suggest_schemes(q)}
    except Exception:
        raise HTTPException(502, "Could not reach the fund list right now.")


# Paged list behind the 'Find fund name' window.
@app.get("/api/fundlist")
def fund_list(q: str = "", institution: str = "", direct: bool = True, page: int = 1, regular: bool = False):
    """The 'Find fund name' page: every fund in the source, 20 per page, filtered by institution, words and the Direct / Regular plan ticks."""
    try:
        return calc.fund_page(q, institution, direct, page, 20, regular)
    except Exception:
        raise HTTPException(502, "Could not load the fund list from MFApi.in right now.")


# V80: official website of each fund house, as {simple key: address}; the front end reduces an institution name to the same key (see calc._site_key).
@app.get("/api/amc-sites")
def amc_sites():
    # V82: "list" = one row per fund house {name, url} for the Official MF sites window; "sites" is the key table InstLink uses (V80)
    return {"sites": calc.AMC_SITES, "list": calc.AMC_LIST}


# Does a fund with exactly this name exist? The Add SIP / Add Lumpsum buttons stay off until it does, so the list never holds an invented name.
@app.get("/api/fundcheck")
def fund_check(name: str = ""):
    try:
        found = calc.fund_exists(name)
    except Exception:
        raise HTTPException(502, "Could not reach the fund list right now.")
    return {"ok": found is not None, "name": found}


# ---- V91: Import transactions (any statement file) -> proposed rows ----
# The file is read in memory, analysed and forgotten: nothing is stored or logged, folio / PAN / name columns are never read.
# The page shows the proposed rows for the user to check and change; only the Confirm button there puts anything in the list.
def _name_resolver():
    """raw statement name -> (the name the app uses, True) when a fund with that name exists, (raw, False) when none does,
    (raw, None) when the fund list could not be reached (then nothing is claimed either way). The words Plan / Option and a former name in brackets are ignored."""
    try:
        funds = calc.load_fund_list()
    except Exception:
        return lambda raw: (raw, None)
    strict, loose = {}, {}
    squash = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    drop = lambda t: squash(re.sub(r"\([^()]*\b(?:formerly|erstwhile|earlier|previously)\b[^()]*\)", " ", t, flags=re.I)).replace("plan", "").replace("option", "")   # V94: a former name in brackets is ignored on both sides
    for f in funds:
        strict.setdefault(squash(f["schemeName"]), f["schemeName"])
        loose.setdefault(drop(f["schemeName"]), f["schemeName"])

    def resolve(raw):
        hit = strict.get(squash(raw)) or loose.get(drop(raw))
        return (hit, True) if hit else (raw, False)
    return resolve


@app.post("/api/import/analyse")
async def import_analyse(file: UploadFile = File(...), password: str = Form(""), date_order: str = Form("auto"), mapping: str = Form("")):
    """Read a statement (CSV, Excel, JSON or PDF) and propose SIP / Lumpsum rows with notes. Nothing is saved."""
    data = await file.read()
    try:
        forced = json.loads(mapping) if mapping else None
        got = imp_read.read_transactions(file.filename or "", data, password or None, date_order, forced)
        done = imp_infer.infer(got["txs"], resolve=_name_resolver())
    except imp_read.ImportProblem as e:
        # 'need_mapping' also returns the column names so the page can offer a choice
        extra = {}
        if e.code == "need_mapping":
            try:
                mode, grid = imp_read.read_grid(file.filename or "", data, password or None)
                if mode == "lines":
                    grid = imp_read.pdf_table(data, password or None, grid)[0]
                hi, _mp = imp_read.find_header(grid, None)
                hdr = grid[hi if hi is not None else 0] if grid else []
                extra = {"columns": [str(c) if c not in (None, "") else f"(column {i + 1})" for i, c in enumerate(hdr)], "header_row": hi or 0}
            except Exception:
                pass
        raise HTTPException(400, {"code": e.code, "message": e.message, **extra, **e.extra})
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, {"code": "unreadable", "message": "That file could not be understood. Try the CSV or Excel version of the statement."})
    rep = got["report"]
    return {"rows": done["rows"], "schemes": done["schemes"], "warnings": rep["warnings"] + done["warnings"], "report": {k: v for k, v in rep.items() if k != "column_index"} | {"column_index": rep["column_index"]},
            "summary": {"transactions": rep["read_rows"], "funds": len(done["schemes"]), "rows": len(done["rows"])}}


# ---- The main calculation ----
# Takes the whole list, downloads NAVs and returns every result the tabs show (see calc.run).
@app.post("/api/calculate")
def calculate(entries: list[Entry]):
    return calc.run([e.model_dump() for e in entries])


# ---- Tax estimate (the Tax tab) ----
# Runs the normal calculation (NAVs are cached, so this is quick), then app/tax.py works out gains and tax: FIFO matching, short / long term,
# yearly netting and exemption, and the "if sold today" view. slab = your income-tax slab in %, cess = add the 4% cess,
# overrides = {scheme code: "equity" | "specified" | "other"} to change a fund's tax class. It is an estimate, not tax advice.
class TaxRequest(BaseModel):
    entries: list[Entry]
    slab: float = 30.0
    cess: bool = True
    overrides: dict[str, str] = {}


@app.post("/api/tax")
def tax_estimate(req: TaxRequest):
    out = calc.run([e.model_dump() for e in req.entries])
    client = httpx.Client(timeout=30)
    # The same NAVs as the calculation above, including days filled in from AMFI (V96), so both show the same value.
    navs, _ = calc.load_navs_many(client, [f["scheme_code"] for f in out["funds"]])
    return tax.compute(out["funds"], lambda code: navs[code][0], req.slab, req.cess, req.overrides)


# Turn an Excel date cell (or text) into 'YYYY-MM-DD', or None if blank.
def _iso(d):
    d = calc.parse_end_date(d)
    return d.isoformat() if d else None


# Turn an Excel number cell into a float, or None if blank.
def _num(v):
    return float(v) if v not in (None, "") else None


# ---- Excel upload / export ----
# Read an Excel file into the list of entries the page works with.
@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    """Parse an Excel file into entries. No validation. Columns are found by header
    text, so files from older versions (no # column) still load."""
    wb = load_workbook(io.BytesIO(await file.read()), data_only=True)
    ws = wb["SIPs"] if "SIPs" in wb.sheetnames else wb.worksheets[0]
    c = _cols(ws, {"no": ["#"], "name": ["fundname"], "year": ["startyear"],
                   "month": ["startmonth"], "day": ["dayofmonth"], "amount": ["amount"],
                   "end": ["enddate"], "type": ["type"], "src": ["switchedfrom"]})
    # Each uploaded row gets an id like u3fa2c1-4 so redemptions and switches can point at their SIP; the random prefix stops clashes with ids already on the page.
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
            "end_date": _iso(get(row, "end")), "redemptions": [], "pauses": [], "topups": [], "switched_from": None, "moves": {},
        }
        kind_text = str(get(row, "type") or "").strip().lower()
        if kind_text.startswith("lump"):       # one investment on the date given; no end date, keeps its Amount
            entry.update(kind="lumpsum", end_date=None)
        elif kind_text.startswith("switch"):
            entry.update(kind="lumpsum", amount=None, end_date=None)
            if get(row, "src") not in (None, ""):
                entry["switched_from"] = rid(int(get(row, "src")))
        entries[no] = entry

    # Second sheet (optional): pauses, attached to the SIP whose # they name.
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

    # Optional sheet (V90): top-ups of a SIP, attached to the SIP whose # they name.
    if "Top-ups" in wb.sheetnames:
        ts = wb["Top-ups"]
        c4 = _cols(ts, {"src": ["sip#"], "date": ["date"], "amount": ["amount"]})
        for row in ts.iter_rows(min_row=2, values_only=True):
            g = lambda k: row[c4[k]] if k in c4 and c4[k] < len(row) else None
            if not row or g("src") in (None, "") or not g("date") or not _num(g("amount")):
                continue
            tgt = entries.get(int(g("src")))
            if tgt is not None and tgt["kind"] == "sip":
                tgt["topups"].append({"date": _iso(g("date")), "amount": _num(g("amount"))})

    # Optional sheet: date changes of single instalments, attached to the SIP whose # they name.
    if "Date changes" in wb.sheetnames:
        ms = wb["Date changes"]
        c3 = _cols(ms, {"src": ["sip#"], "old": ["scheduleddate"], "new": ["newdate"]})
        for row in ms.iter_rows(min_row=2, values_only=True):
            g = lambda k: row[c3[k]] if k in c3 and c3[k] < len(row) else None
            if not row or g("src") in (None, "") or not g("old") or not g("new"):
                continue
            tgt = entries.get(int(g("src")))
            if tgt is not None and tgt["kind"] == "sip":
                tgt["moves"][_iso(g("old"))] = _iso(g("new"))

    # Third sheet (optional): redemptions and switches, attached to the SIP whose # they name.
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


# Send an openpyxl workbook to the browser as a download.
def _xlsx_response(wb: Workbook, filename: str):
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf, media_type=XLSX,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# Build the export workbook: sheets SIPs, Redemptions, Pauses and a Read me, with column widths and date / rupee formats.
def _workbook(rows, redemptions, pauses=(), moves=(), topups=()):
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
    if moves:                                      # the sheet only exists when there is something in it
        mv = wb.create_sheet("Date changes")
        mv.append(MOVE_COLUMNS)
        for r in moves:
            mv.append(r)
        for col, width in zip("ABCD", (7, 48, 15, 12)):
            mv.column_dimensions[col].width = width
        for col in "CD":
            for cell in mv[col][1:]:
                cell.number_format = "yyyy-mm-dd"
    if topups:                                     # like Date changes: the sheet only exists when there is something in it
        tp = wb.create_sheet("Top-ups")
        tp.append(TOPUP_COLUMNS)
        for r in topups:
            tp.append(r)
        for col, width in zip("ABCD", (7, 48, 12, 14)):
            tp.column_dimensions[col].width = width
        for cell in tp["C"][1:]:
            cell.number_format = "yyyy-mm-dd"
        for cell in tp["D"][1:]:
            cell.number_format = report.indian_format(cell.value)
    info = wb.create_sheet("Read me")
    for line in README_LINES:
        info.append(line)
    info.column_dimensions["A"].width = 110
    return wb


# Export the list to Excel, in exactly the layout /api/upload reads back.
@app.post("/api/export")
def export(entries: list[Entry]):
    """Export the list in the same layout the upload expects."""
    no_of = {e.id: i for i, e in enumerate(entries, start=1) if e.id}
    rows, reds, pauses, moves, topups = [], [], [], [], []
    for i, e in enumerate(entries, start=1):
        for old, new in sorted(e.moves.items()):
            if e.kind == "sip":
                moves.append([i, e.fund_name, calc.parse_end_date(old), calc.parse_end_date(new)])
        for t in e.topups:
            if e.kind == "sip":
                topups.append([i, e.fund_name, calc.parse_end_date(t.date), t.amount])
        for p in e.pauses:
            pauses.append([i, e.fund_name, calc.parse_end_date(p.paused_from),
                           calc.parse_end_date(p.resume_on), p.months])
        if e.kind == "lumpsum" and not e.switched_from:      # a plain lumpsum keeps its amount and has no end date
            rows.append([e.fund_name, e.start_year, e.start_month, e.day_of_month, e.amount,
                         None, "Lumpsum", None])
        elif e.kind == "lumpsum":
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
    return _xlsx_response(_workbook(rows, reds, pauses, moves, topups), "my_sips.xlsx")


# A sample workbook with every feature (SIP, redeem, switch, pause) that users can download, fill in and upload.
@app.get("/api/template")
def template():
    rows = [
        ["HDFC Flexi Cap Fund Direct Growth", 2022, 1, 5, 5000, None, "SIP", None],
        ["Parag Parikh Flexi Cap Fund Direct Growth", 2023, 6, 10, 3000, None, "SIP", None],
        ["SBI Bluechip Fund Direct Growth", 2021, 3, 15, 2000, date(2023, 12, 31), "SIP", None],
        ["HDFC Small Cap Fund Direct Growth", 2026, 1, 15, None, None, "Switch-in", 1],
        # a Lumpsum: one investment on the date given, with its Amount and no End Date (last row, so the # numbers above stay as they are)
        ["Axis Bluechip Fund Direct Growth", 2024, 8, 12, 50000, None, "Lumpsum", None],
    ]
    reds = [
        [2, "Parag Parikh Flexi Cap Fund Direct Growth", "Redeem", date(2025, 6, 10), 10000, None, None],
        [1, "HDFC Flexi Cap Fund Direct Growth", "Switch", date(2026, 1, 15), None, 4, "HDFC Small Cap Fund Direct Growth"],
        # a switch can also be written with just the fund name; the app adds the Switch-in row
        [3, "SBI Bluechip Fund Direct Growth", "Switch", date(2023, 9, 1), 5000, None, "Parag Parikh Flexi Cap Fund Direct Growth"],
    ]
    pauses = [[2, "Parag Parikh Flexi Cap Fund Direct Growth", date(2024, 3, 1), date(2024, 6, 1), 3]]
    topups = [[1, "HDFC Flexi Cap Fund Direct Growth", date(2024, 11, 20), 25000]]      # V90: a one-time extra investment into SIP 1
    return _xlsx_response(_workbook(rows, reds, pauses, topups=topups), "sip_template.xlsx")


# Narrow a results object to one institution or fund (the page's Show / Fund view) before exporting; unknown names become HTTP 400.
def _focused(data, institution, fund):
    try:
        return report.focus(data, institution, fund)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ---- Result exports ----
# Results tab as Excel.
@app.post("/api/export-results")
def export_results(data: dict, institution: str | None = None, fund: str | None = None):
    """?institution=NAME or ?fund=SCHEME_CODE exports only what that View shows; neither = everything."""
    return _xlsx_response(report.results_xlsx(_focused(data, institution, fund)), "sip_results.xlsx")


# Market Holidays window: the list for one year from app/holidays.json, plus counts and whether it is official or tentative.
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


# Charts tab as PDF: the browser draws the chart picture, this puts it on a single page.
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


# SIP Info tab as Excel.
@app.post("/api/export-info")
def export_info(data: dict, institution: str | None = None, fund: str | None = None):
    """The SIP Info tab as Excel; institution/fund narrow it like the View."""
    return _xlsx_response(report.info_xlsx(_focused(data, institution, fund)), "sip_info.xlsx")


# SIP Info tab as PDF.
@app.post("/api/export-info-pdf")
def export_info_pdf(data: dict, institution: str | None = None, fund: str | None = None):
    buf = io.BytesIO(report.info_pdf(_focused(data, institution, fund)))
    return StreamingResponse(buf, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=sip_info.pdf"})


# Results tab as PDF (summary, or with every transaction).
@app.post("/api/export-results-pdf")
def export_results_pdf(data: dict, transactions: bool = False, institution: str | None = None, fund: str | None = None):
    """Summary PDF by default; ?transactions=true adds the full transaction list; institution/fund narrow it like the View."""
    buf = io.BytesIO(report.results_pdf(_focused(data, institution, fund), with_transactions=transactions))
    name = "sip_results_with_transactions.pdf" if transactions else "sip_results.pdf"
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition": f"attachment; filename={name}"})
