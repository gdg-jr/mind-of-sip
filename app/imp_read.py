"""V91 importer, part 1: READ any statement file and turn it into plain transactions.

What goes in : a CSV / TSV / TXT, an Excel file (.xlsx, .xlsm, .xls), a JSON file or a PDF (a CAMS / KFintech style
               statement, or any other layout: imp_pdf.py, V94).
What comes out: a list of transactions  {"date", "scheme", "kind", "amount", "nav", "units", "raw_type"}  and a small
               report of HOW the file was read (columns found, date order, rows ignored), shown on the review page.

Nothing here knows about SIPs: that is imp_infer.py. Nothing is stored: the file is read from memory and forgotten, and
folio numbers, PAN, names and e-mail addresses are never copied into the result (only fund names, dates and money).
Different fund houses and brokers word their statements differently, so every step is by header / keyword synonyms
and is told to the user, who can correct it on the review page (date order, column mapping).
"""
import csv
import io
import json
import re
from datetime import date, datetime, timedelta


class ImportProblem(Exception):
    """A problem the user can act on. code is a short key the page understands; message is shown as it is."""

    def __init__(self, code, message, extra=None):
        super().__init__(message)
        self.code, self.message, self.extra = code, message, extra or {}


MAX_BYTES = 12 * 1024 * 1024      # a statement of 20 years is a few hundred kB; this is a generous cap for the small server
MAX_ROWS = 30000

# ---------------------------------------------------------------- header synonyms
# A header is compared after removing everything except letters and digits, so "Scheme Name", "scheme_name" and "SCHEME-NAME" are the same.
# The first column that matches a field wins. (Folio / PAN / name columns are deliberately NOT listed: they are never read.)
SYNONYMS = {
    "date": ["date", "transactiondate", "trandate", "txndate", "tradedate", "orderdate", "navdate", "allotmentdate", "processdate", "postdate",
             "purchasedate", "valuedate", "transdate", "dateoftransaction"],
    "scheme": ["schemename", "scheme", "fundname", "fund", "schemedescription", "mutualfund", "productname", "securityname", "instrument",
               "schemenameoption", "folioscheme", "schemename&plan"],
    "type": ["type", "transactiontype", "txntype", "trantype", "transaction", "description", "transactiondescription", "narration", "ordertype",
             "side", "activity", "particulars", "transtype", "tradetype", "nature"],
    "amount": ["amount", "transactionamount", "amountinr", "amountrs", "amountinrs", "value", "investmentamount", "grossamount", "netamount",
               "txnamount", "purchaseamount", "amount(inr)", "amount(rs)", "amount(rs.)", "amount(₹)", "amount₹", "tranamount", "transamount"],
    "units": ["units", "unit", "quantity", "qty", "unitsallotted", "noofunits", "unitsalloted", "transactionunits", "unitsquantity"],
    "nav": ["nav", "price", "navrs", "navinr", "purchaseprice", "unitprice", "rate", "navprice", "tranprice", "priceperunit", "nav(rs)", "nav(rs.)"],
}
# Fields without which nothing can be done.
REQUIRED = ("date", "scheme", "amount")


def _key(s):
    return re.sub(r"[^a-z0-9()₹.&]", "", str(s or "").lower())


def _alnum(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


# ---------------------------------------------------------------- file -> grid of cells
def read_grid(name, data, password=None):
    """Return ("table", [rows of cells]) or ("lines", [text lines]) for any supported file type."""
    if len(data) > MAX_BYTES:
        raise ImportProblem("too_big", "That file is larger than 12 MB. A statement is normally far smaller: please send the transactions only.")
    if not data:
        raise ImportProblem("empty", "The file is empty.")
    ext = (name or "").lower().rsplit(".", 1)[-1] if "." in (name or "") else ""
    head = data[:8]
    # Decide by the first bytes, not only by the extension: people rename files.
    if head[:4] == b"%PDF":
        return "lines", _pdf_lines(data, password)
    if head[:2] == b"PK":                     # xlsx / xlsm / any zip-based workbook
        return "table", _xlsx_rows(data)
    if head[:4] == b"\xd0\xcf\x11\xe0":        # legacy .xls
        return "table", _xls_rows(data)
    text = _decode(data)
    stripped = text.lstrip()
    if ext == "json" or stripped[:1] in "[{":
        try:
            return "table", _json_rows(json.loads(text))
        except ValueError:
            if ext == "json":
                raise ImportProblem("bad_json", "That JSON file could not be read.")
    return "table", _delimited_rows(text)


def _decode(data):
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return data.decode("latin-1", "replace")


def _delimited_rows(text):
    """CSV, TSV, ';' or '|' separated text. The separator is the one that appears most often on the first lines."""
    sample = "\n".join(text.splitlines()[:30])
    counts = {d: sample.count(d) for d in [",", "\t", ";", "|"]}
    delim = max(counts, key=counts.get) if any(counts.values()) else ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim)]
    return [[c.strip() for c in r] for r in rows if any(c.strip() for c in r)]


def _xlsx_rows(data):
    """Rows of the first sheet that looks like transactions (a header with a date and an amount); else the biggest sheet."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception:
        raise ImportProblem("bad_excel", "That Excel file could not be opened. If it is password protected, save a copy without the password.")
    best, best_n = None, -1
    for ws in wb.worksheets:
        rows = [[("" if c is None else c) for c in r] for r in ws.iter_rows(values_only=True)]
        rows = [r for r in rows if any(str(c).strip() for c in r)]
        if len(rows) > MAX_ROWS:
            rows = rows[:MAX_ROWS]
        score = _header_score(rows)
        n = score * 100000 + len(rows)
        if n > best_n:
            best, best_n = rows, n
    return best or []


def _xls_rows(data):
    try:
        import xlrd
    except ImportError:
        raise ImportProblem("xls_unsupported", "Old .xls files are not supported on this server. Open it in Excel and save it as .xlsx or .csv, then try again.")
    try:
        wb = xlrd.open_workbook(file_contents=data)
    except Exception:
        raise ImportProblem("bad_excel", "That Excel file could not be opened.")
    best, best_n = None, -1
    for ws in wb.sheets():
        rows = []
        for r in range(ws.nrows):
            row = []
            for c in range(ws.ncols):
                cell = ws.cell(r, c)
                if cell.ctype == 3:        # xlrd date cell: convert the serial number
                    try:
                        row.append(xlrd.xldate.xldate_as_datetime(cell.value, wb.datemode))
                    except Exception:
                        row.append(cell.value)
                else:
                    row.append(cell.value)
            if any(str(x).strip() for x in row):
                rows.append(row)
        n = _header_score(rows) * 100000 + len(rows)
        if n > best_n:
            best, best_n = rows, n
    return best or []


def _json_rows(obj):
    """A JSON list of objects (or an object that holds one such list) becomes a table: header = the keys."""
    if isinstance(obj, dict):
        lists = [v for v in obj.values() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if not lists:
            raise ImportProblem("bad_json", "That JSON file has no list of transactions in it.")
        obj = max(lists, key=len)
    if not isinstance(obj, list) or not obj or not isinstance(obj[0], dict):
        raise ImportProblem("bad_json", "That JSON file has no list of transactions in it.")
    keys = []
    for o in obj[:200]:
        for k in o:
            if k not in keys and not isinstance(o[k], (dict, list)):
                keys.append(k)
    return [keys] + [[o.get(k, "") for k in keys] for o in obj[:MAX_ROWS]]


# ---------------------------------------------------------------- PDF
def _pdf_lines(data, password):
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ImportProblem("pdf_unsupported", "PDF reading is not installed on this server. Export the statement as CSV or Excel instead.")
    try:
        rd = PdfReader(io.BytesIO(data))
    except Exception:
        raise ImportProblem("bad_pdf", "That PDF could not be opened.")
    if rd.is_encrypted:
        # Statements from CAMS / KFintech are protected with a password the investor chose. It is used here only to open this one file.
        if not password:
            raise ImportProblem("password_required", "This PDF is password protected. Enter its password (it is used only to open the file and is not kept).")
        try:
            ok = rd.decrypt(password)
        except Exception:
            ok = 0
        if not ok:
            raise ImportProblem("password_wrong", "That password did not open the PDF. Check it and try again.")
    lines = []
    try:
        for pg in rd.pages:
            got = _positional_lines(pg)
            if not got:                                   # no usable positions: the plain text of the page, in file order
                got = [l.strip() for l in (pg.extract_text() or "").splitlines() if l.strip()]
            lines.extend(got)
    except Exception:
        raise ImportProblem("bad_pdf", "The text of that PDF could not be read. If it is a scan (a picture), it cannot be imported: download the CSV / Excel version instead.")
    if len(lines) < 3:
        raise ImportProblem("bad_pdf", "That PDF has no readable text (it may be a scanned picture). Download the CSV / Excel version of the statement instead.")
    return lines


def _positional_lines(page):
    """The text of one page as lines rebuilt from WHERE each piece of text sits, not from the order it is stored in the file.
    Statement tables are often stored column by column (a row's NAV and units first, its description and amount last, words stuck together), so the
    plain text comes out scrambled. Here every piece is placed at its x / y position, pieces with nearly the same y form one row, and each row is read
    left to right. Sideways (rotated) text, such as a document code in the margin, is left out."""
    pieces = []

    def visit(text, cm, tm, font_dict, font_size):
        if not text or not text.strip():
            return
        if abs(tm[1]) > 0.01 or abs(tm[2]) > 0.01:        # rotated text
            return
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
        y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
        size = abs(font_size or tm[3] or 8) * (abs(cm[3]) or 1) if (font_size or tm[3]) else 8
        pieces.append((y, x, text, size))
    try:
        page.extract_text(visitor_text=visit)
    except Exception:
        return []
    if not pieces:
        return []
    pieces.sort(key=lambda t: (-t[0], t[1]))
    rows, cur, cur_y = [], [], None
    for y, x, text, size in pieces:
        if cur_y is None or abs(y - cur_y) <= max(2.0, size * 0.35):
            cur.append((x, text, size))
            cur_y = y if cur_y is None else cur_y
        else:
            rows.append(cur)
            cur, cur_y = [(x, text, size)], y
    if cur:
        rows.append(cur)
    out = []
    for r in rows:
        r.sort(key=lambda t: t[0])
        line, prev_end = "", None
        for x, text, size in r:
            t = text.replace("\n", " ").strip()
            if not t:
                continue
            if prev_end is not None and (x - prev_end) > size * 0.12:
                line += " "
            elif prev_end is not None and line and not line.endswith(" "):
                line += ""
            line += t
            prev_end = x + len(text) * size * 0.5          # a rough width: enough to tell "next to" from "a column away"
        if line.strip():
            out.append(" ".join(line.split()))
    return out


# One transaction line of a statement:  <date> <description...> <number> <number> <number> [<number> ...]
_DATE_TXT = r"(\d{1,2}[-/ .][A-Za-z]{3,9}[-/ .]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})"
_NUM = r"\(?-?[\d,]+(?:\.\d+)?\)?"
_TX_LINE = re.compile(r"^" + _DATE_TXT + r"\s+(.*?)\s+((?:" + _NUM + r"\s+){2,}" + _NUM + r")\s*$")
# V92: statements that print the description FIRST and the date after it (Axis): "Net Systematic Investment-Mobile App (1/Perpetual) 15/12/2020 40.550000 15/12/2020 999.95 ...".
# Everything after the first date must be numbers or further dates (the NAV date); a row with fewer than 3 numbers (the Gross and Stamp Duty lines, the SIP
# registration table) is not a transaction.
_TX_AFTER = re.compile(r"^([A-Za-z][^\d]*?(?:\([^)]*\))?[^\d]*?)\s+" + _DATE_TXT + r"\s+(.*)$")
_DATE_ONLY = re.compile(r"^" + _DATE_TXT + r"\s*$")
_DATE_START = re.compile(r"^" + _DATE_TXT + r"\s+\S")
_NUMS_ONLY = re.compile(r"^(?:" + _NUM + r"\s+){2,}" + _NUM + r"\s*$")
_ISIN = re.compile(r"INF[A-Z0-9]{9}")      # an ISIN is 12 characters: INF + 9
# HDFC / CAMS print the full instalment under a charged one: "Gross Amount: Rs.1000/-; Transaction Charges Levied 25.00" (975 + 25 = 1000).
_GROSS = re.compile(r"gross\s*amount\s*:?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)", re.I)
# Words that make a line a possible scheme name when the statement has NO ISIN codes at all (otherwise only ISIN lines are used).
_SCHEME_HINT = re.compile(r"(fund|scheme|plan|growth|idcw|etf|fof|elss|nifty|sensex)", re.I)
_SKIP_LINE = re.compile(r"(opening unit balance|closing unit balance|opening balance|closing balance|nav on|total cost value|market value|page \d|statement|registrar|folio no|pan:|kyc|email|mobile|"
                        r"distributor|^date\b|transaction\b.*amount|continued)", re.I)


def _scheme_name(ln):
    """'4008 / HDFC Large Cap Fund - Regular Plan - Growth* - INF179K01BE2 UCC : MFHDFC0020' -> 'HDFC Large Cap Fund - Regular Plan - Growth'.
    Also the CAMS form 'B64G-SBI Large Cap Fund - Direct Plan - Growth - ISIN: INF...(Advisor: ...)'."""
    parts = _ISIN.split(ln)
    # V94: some print the name AFTER the code ("1234 / INF... / Alpha Large Cap Fund - Growth"): then the part in front holds no name
    s = parts[0] if len(parts) == 1 or len(re.findall(r"[A-Za-z]", re.sub(r"\bISIN\b", "", parts[0], flags=re.I))) >= 6 else parts[1].lstrip(" /:|-)")
    s = re.sub(r"\s*\(\s*(?:formerly|erstwhile|earlier|previously)\b[^()]*(?:\([^()]*\)[^()]*)*\)", " ", s, flags=re.I)   # "(erstwhile Bluechip Fund)" may stand in the middle
    s = " ".join(s.split())
    s = re.split(r"\s*-?\s*ISIN\b", s, flags=re.I)[0]
    s = re.sub(r"^\s*[A-Za-z0-9]{1,8}\s*/\s*", "", s)                                            # a fund-house code and slash in front: "4008 / "
    s = re.sub(r"^(?=[A-Z0-9]*\d)[A-Z0-9]{2,8}\s*-\s*(?=[A-Za-z])", "", s)                       # a registrar code in front, such as "B64G-" (it has a digit)
    s = re.sub(r"\(\s*(advisor|formerly|erstwhile|non-demat|demat).*?\)\s*$", "", s, flags=re.I)
    s = s.strip(" -:*")
    # Axis: "Axis Large Cap Fund - Direct Growth( EF-DG) (Non - Demat)" and "... Growth (EFDGG) - :" -> a short upper-case code in brackets at the end is the fund house's own code
    for _ in range(2):
        s = re.sub(r"\(\s*[A-Z0-9][A-Z0-9 -]{1,10}\)\s*$", "", s).strip(" -:*")
        s = re.sub(r"\(\s*(non\s*-?\s*demat|demat)\s*\)\s*$", "", s, flags=re.I).strip(" -:*")
    return s


def _tx_after(ln):
    """'Net Systematic Investment-Mobile App 15/12/2020 40.55 15/12/2020 999.95 40.55 24.660 24.660' -> (date, description, [numbers]) or None."""
    m = _TX_AFTER.match(ln)                                         # (no skip-word check here: "Mobile App" is part of Axis' own type text)
    if not m:
        return None
    desc, d, rest = m.group(1).strip(), m.group(2), m.group(3)
    rest = re.sub(_DATE_TXT, " ", rest)                             # the NAV date and any other date in the numbers
    toks = rest.split()
    if len(toks) < 3 or not all(re.fullmatch(_NUM, t) for t in toks):
        return None
    return d, desc, toks


def _layout(nums):
    """Which printed number is the amount, the units and the NAV. The layouts seen: HDFC = amount, NAV, price, units, balance (5);
    CAMS = amount, units, price, balance (4); amount, units, price (3); Axis = NAV, amount, price, units, balance (5). The layout whose units x NAV matches the amount best is used."""
    vals = [parse_number(x) for x in nums]
    n = len(vals)
    # (amount index, units index, nav index). Axis (V92) = NAV, amount, price, units, balance.
    cands = [(0, 3, 1), (1, 3, 0)] if n >= 5 else []
    cands += [(0, 1, 2)] if n >= 3 else []
    best = None
    for ai, ui, ni in cands:
        if max(ai, ui, ni) < n and vals[ai]:
            err = abs(abs(vals[ai]) - abs(vals[ui] * vals[ni])) / abs(vals[ai])
            if best is None or err < best[0]:
                best = (err, ai, ui, ni)
    ai, ui, ni = (best[1], best[2], best[3]) if best else (0, 1, 2)
    return nums[ai], nums[ui], nums[ni]


def pdf_table(data, password, lines):
    """V94: read the PDF with the layout-independent reader (imp_pdf) and with the earlier line reader, and keep the better result.
    -> (table rows with a header, info or None, sketch of the layout for the message when nothing was found)."""
    from . import imp_pdf
    old = pdf_transactions(lines)
    if not imp_pdf.available():                                       # pypdfium2 is missing (a .venv from before V94): work as V93 did
        return old, None, []
    try:
        pages = imp_pdf.page_rows(data, password)
        new, info = imp_pdf.transactions(pages)
    except Exception:                                                # an odd file must not lose what the earlier reader can do
        return old, None, []
    # Every row the new reader keeps has been checked (units x NAV = amount, or a column heading), so it wins unless the earlier reader found MORE rows that pass the same check.
    def sound(r):
        a, u, n = (parse_number(x) for x in r[3:6])
        return bool(a and u and n) and abs(abs(a) - abs(u * n)) <= 0.03 * abs(a)     # 3 %: a gross amount is up to 25 on 1,000 above units x NAV
    if len([r for r in old[1:] if sound(r)]) > len(new) - 1:
        return old, None, []
    return new, info, ([] if len(new) > 1 else imp_pdf.layout_sketch(pages))


def _pdf_raw(data, password):
    from . import imp_pdf
    if not imp_pdf.available():
        return None, {}
    try:
        return imp_pdf.raw_table(imp_pdf.page_rows(data, password))
    except Exception:
        return None, {}


def _pick_columns(data, password, message, sketch=None):
    """The problem that makes the page show the PDF's own table with a choice per field. Only dated lines are in it, and it goes to nobody but the person who sent the file."""
    grid, guess = _pdf_raw(data, password)
    if not grid:
        return ImportProblem("no_transactions", "I could not find lines with a date and numbers in that PDF.", {"sample_lines": sketch or []})
    step = max(1, (len(grid) - 1) // 10)                              # a few rows from the whole file, not only its start
    return ImportProblem("pick_columns", message, {"columns": grid[0], "preview": grid[1::step][:10], "row_count": len(grid) - 1, "guess": guess, "header_row": 0, "sample_lines": sketch or []})


def pdf_transactions(lines):
    """Statement text lines -> table rows with a header: [date, scheme, type, amount, units, nav].
    A line that starts with a date and ends with 3 or more numbers is a transaction. The scheme is the last scheme header above it: a line with an ISIN code
    (when the statement has any), else the last line that looks like a fund name. Personal lines (folio, PAN, e-mail, address) and the repeated page
    header / footer lines are skipped. A transaction whose numbers wrapped onto the next line is joined first; when nothing is found that way, a
    statement that prints every cell on its own line is tried."""
    strict = any(_ISIN.search(l) for l in lines)
    rows, scheme = [["Date", "Scheme", "Type", "Amount", "Units", "NAV"]], ""
    last = None
    i = 0
    while i < len(lines):
        ln = lines[i]
        i += 1
        if strict and _ISIN.search(ln) and not _TX_LINE.match(ln):
            scheme, last = _scheme_name(ln), None
            continue
        m = _TX_LINE.match(ln)
        if not m and _DATE_START.match(ln) and i < len(lines) and _NUMS_ONLY.match(lines[i]) and not _TX_LINE.match(lines[i]):
            m = _TX_LINE.match(ln + " " + lines[i])                # the numbers were wrapped onto the next line
            if m:
                i += 1
        if m:
            d, desc, nums = m.group(1), m.group(2), m.group(3).split()
        else:
            ta = _tx_after(ln) if (scheme and strict) else None    # description first, date after it (Axis); only inside a fund's section
            d, desc, nums = ta if ta else (None, None, None)
            m = ta
        if m:
            amount, units, nav = _layout(nums)
            if scheme:
                last = [d, scheme, desc, amount, units, nav]
                rows.append(last)
            continue
        g = _GROSS.search(ln)
        if g and last is not None:
            last[3] = g.group(1)                                     # the instalment before charges (975 + 25 charge -> 1,000)
            last[2] = last[2] + " [gross]"
            continue
        if strict or _SKIP_LINE.search(ln) or re.match(r"^[\d,.\s()-]+$", ln):
            continue
        if _SCHEME_HINT.search(ln) and len(ln) > 12:
            scheme, last = _scheme_name(ln), None
    if len(rows) > 1:
        return rows
    return _cell_per_line(lines, strict) or rows


def _cell_per_line(lines, strict):
    """Some PDFs give every table cell its own line: date, description, amount, NAV ... Gather the lines after each date line."""
    rows, scheme, i = [["Date", "Scheme", "Type", "Amount", "Units", "NAV"]], "", 0
    while i < len(lines):
        ln = lines[i]
        i += 1
        if _ISIN.search(ln):
            scheme = _scheme_name(ln)
            continue
        if not _DATE_ONLY.match(ln) or not scheme:
            continue
        desc, nums = [], []
        while i < len(lines) and len(nums) < 5 and not _DATE_ONLY.match(lines[i]) and not _ISIN.search(lines[i]):
            if re.match(r"^" + _NUM + r"$", lines[i].strip()):
                nums.append(lines[i].strip())
            elif not nums:
                desc.append(lines[i])
            else:
                break
            i += 1
        if len(nums) >= 3 and desc:
            a, u, n = _layout(nums)
            rows.append([ln.strip(), scheme, " ".join(desc), a, u, n])
    return rows if len(rows) > 1 else None


# ---------------------------------------------------------------- header detection and cell parsing
def _header_score(rows):
    """How much does one of the first rows look like a header of transactions? Used to pick the right sheet."""
    best = 0
    for r in rows[:40]:
        keys = [_key(c) for c in r]
        got = sum(1 for f in REQUIRED if any(k in SYNONYMS[f] for k in keys))
        best = max(best, got)
    return best


def find_header(rows, forced=None):
    """Return (header_row_index, {field: column index}). 'forced' is the user's own mapping from the review page: {field: column index}."""
    if forced:
        return int(forced.get("_header", 0)), {k: int(v) for k, v in forced.items() if k in SYNONYMS and v not in (None, "", -1)}
    best_i, best_map, best_n = None, {}, 0
    for i, r in enumerate(rows[:60]):
        keys = [_key(c) for c in r]
        mp = {}
        for field, syns in SYNONYMS.items():
            for j, k in enumerate(keys):
                if k in syns and j not in mp.values():
                    mp[field] = j
                    break
        n = sum(1 for f in REQUIRED if f in mp) * 10 + len(mp)
        if n > best_n:
            best_i, best_map, best_n = i, mp, n
    if best_i is None or not all(f in best_map for f in REQUIRED):
        return best_i, best_map
    return best_i, best_map


_MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def parse_number(v):
    """'1,234.50', '₹ 1,000', '(500.00)', '-500', 1000, '999.95 Cr' -> float (negative for brackets / minus). None if not a number."""
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("₹", "").replace("Rs.", "").replace("Rs", "").replace("INR", "").replace(",", "").strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").strip()
    s = re.sub(r"\s*(cr|dr)\.?$", "", s, flags=re.I)
    try:
        x = float(s)
    except ValueError:
        return None
    return -abs(x) if neg else x


def _split_date_text(s):
    """'12/21/2026' -> ('num', 12, 21, 2026); '21-Dec-2026' -> ('named', 21, 12, 2026); '2026-12-21' -> ('iso', ...). Else None."""
    s = str(s).strip()
    s = re.split(r"[T ](?=\d{1,2}:\d{2})", s)[0]                 # drop a time of day
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$", s)
    if m:
        return ("iso", int(m.group(3)), int(m.group(2)), int(m.group(1)))
    m = re.match(r"^(\d{1,2})[-/. ]([A-Za-z]{3,9})[-/. ,]+(\d{2,4})$", s)
    if m and m.group(2)[:3].lower() in _MONTHS:
        y = int(m.group(3))
        return ("named", int(m.group(1)), _MONTHS[m.group(2)[:3].lower()], y + 2000 if y < 100 else y)
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", s)
    if m:
        y = int(m.group(3))
        return ("num", int(m.group(1)), int(m.group(2)), y + 2000 if y < 100 else y)
    return None


def detect_date_order(values):
    """Look at every date in the file: 'dmy' (day first), 'mdy' (month first) or 'unknown' when every numeric date could be read either way, 'none' when no date is numeric (ISO or 12-Mar-2024 style)."""
    first_big = second_big = numeric = 0
    for v in values:
        t = _split_date_text(v) if isinstance(v, str) else None
        if t and t[0] == "num":
            numeric += 1
            if t[1] > 12:
                first_big += 1
            if t[2] > 12:
                second_big += 1
    if first_big and not second_big:
        return "dmy"
    if second_big and not first_big:
        return "mdy"
    return "unknown" if numeric else "none"      # 'none': real dates, ISO or 12-Mar-2024 style: there is nothing to be unsure about


def parse_date(v, order):
    """Any date cell -> datetime.date (or None). order is 'dmy' or 'mdy' and only matters for numeric dates like 03/04/2021."""
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if 20000 < v < 80000:                                    # an Excel serial day number
            return (datetime(1899, 12, 30) + timedelta(days=float(v))).date()
        return None
    t = _split_date_text(v) if v not in (None, "") else None
    if not t:
        return None
    kind, a, b, c = t
    try:
        if kind == "iso":
            return date(c, b, a)
        if kind == "named":
            return date(c, b, a)
        return date(c, a, b) if order == "mdy" else date(c, b, a)   # 'num': a/b = first/second part
    except ValueError:
        return None


# ---------------------------------------------------------------- transaction type words
# Order matters: the first rule that matches wins.
TYPE_RULES = [
    ("ignore", r"dividend|idcw|payout|reinvest|stamp|stt\b|tds\b|tax\b|charge|cheque|refund|rejected|failed|reversal|nfo\s*refund|bonus|consolidat|nomination|address|mobile\s*(?:no|number)|e-?mail"),
    ("switch_out", r"switch.{0,12}out|\bso\b|switch\s*over\s*out|transfer\s*out|stp\s*out|lateral\s*shift\s*out"),
    ("switch_in", r"switch.{0,12}in\b|\bsi\b|switch\s*over\s*in|transfer\s*in|stp\s*in|lateral\s*shift\s*in"),
    ("redeem", r"redemp|redeem|\bsell\b|withdraw|\bswp\b|repurchase|\bsale\b|exit"),
    ("sip", r"\bsip\b|systematic\s*(?:invest|purchase)|purchase\W{0,4}systematic|\bsys\.?\s*inv|s\.i\.p|\becs\b|auto\s*debit|\bsi\s*purchase|instalment|installment"),
    ("purchase", r"purchase|\bbuy\b|lump\s*sum|lumpsum|additional|subscription|invest|allot|initial|new\s*(folio|purchase)|nfo|fresh"),
]


# V94. Words of the 'ignore' rule that say nothing when the line really bought or sold units (units x NAV = amount): "SIP Purchase - Mobile App",
# "Purchase (net of stamp duty)", "Purchase - Cheque", "Switch In from Alpha ELSS Tax Saver". A fee, a tax or a change of address never has units.
_SOFT_IGNORE = re.compile(r"stamp|stt\b|tds\b|tax\b|charges?|cheque|address|mobile\s*(?:no|number)|e-?mail|nomination")
# A line that undoes an earlier one (a SIP instalment that bounced): both go.
_REVERSAL = re.compile(r"revers|reject|dishono|bounce|cancel|insufficient|not\s*received|payment\s*fail", re.I)


def classify_type(text, amount, has_units=False):
    """A statement's own wording -> one of sip | purchase | redeem | switch_in | switch_out | ignore | None (unknown).
    has_units: the line is known to have moved units (see _SOFT_IGNORE)."""
    t = " " + str(text or "").lower().strip() + " "
    if has_units:
        t = _SOFT_IGNORE.sub(" ", t)
        t = re.sub(r"\bs\s*t\s*p\b|systematic\s*transfer(\s*plan)?", "stp", t)       # KFintech letter-spaces it: "S T P In"
        m = re.match(r"\W*(?:switch|stp|lateral shift)\W{0,4}(in|out)\b", t)          # the rest is the other fund's name, which may contain 'IDCW'
        if m:
            return "switch_" + m.group(1)
    for kind, pat in TYPE_RULES:
        if re.search(pat, t):
            return kind
    if not str(text or "").strip():
        # no type column at all: money in is a purchase, money out a redemption
        return "redeem" if (amount or 0) < 0 else "purchase"
    return None


def _pdf_warnings(info, guessed):
    """V94: what the PDF reader could not be sure of, in plain words, for the top of the review page."""
    out = []
    if not info:
        return out
    if info["breaks"]:
        where = ", ".join(f"{f} near {parse_date(d, 'dmy').strftime('%d %b %Y') if parse_date(d, 'dmy') else d}" for d, f in info["breaks"][:4])
        out.append(f"The running unit balance does not follow in {len(info['breaks'])} place(s), so a line may be missing there: {where}" + (" …" if len(info["breaks"]) > 4 else "") + ". Compare with the statement.")
    if info["opening"]:
        out.append("The statement starts with units you already held (" + "; ".join(f"{f}: {u:,.3f} units" for f, u in info["opening"][:4]) + (" …" if len(info["opening"]) > 4 else "") +
                   "). The purchases before that are not in this file: use a statement from the first investment, or add them by hand.")
    if info["unverified"]:
        out.append(f"{info['unverified']} line(s) could not be checked with units x NAV = amount and were read from their columns only. Check their amounts.")
    if info["unnamed"]:
        out.append(f"No fund name was found for {info['unnamed']} line(s). Choose the fund with Find fund name; if they belong to more than one fund, do not import them together.")
    if guessed:
        out.append(f"{guessed} line(s) have a transaction type I do not know. The unit balance shows whether units came in or went out, so they were read as a purchase or a redemption.")
    return out


# ---------------------------------------------------------------- the whole reading step
def read_transactions(name, data, password=None, date_order="auto", mapping=None):
    """Read the file and return {"txs": [...], "report": {...}}. Raises ImportProblem for anything the user must fix first."""
    mode, grid = read_grid(name, data, password)
    note_pdf, pdf_info, raw = False, None, bool(mapping and mapping.get("_table") == "raw")
    if mode == "lines" and raw:
        # V94: the person picks the columns of the table as it was found in the PDF (see _pick_columns)
        grid, note_pdf = _pdf_raw(data, password)[0], True
        if not grid or not all(f in find_header(grid, mapping)[1] for f in REQUIRED):
            raise _pick_columns(data, password, "Tell me which column holds what: date, fund and amount are needed.")
    elif mode == "lines":
        text_lines = grid
        (grid, pdf_info, sketch), note_pdf = pdf_table(data, password, text_lines), True
        if len(grid) < 2 and pdf_info is None and not sketch:
            raise ImportProblem("no_transactions", "I could not find transaction lines in that PDF. The package that reads PDFs of any layout (pypdfium2) may be missing: on your own PC close the "
                                "app, delete the .venv folder and start run.bat again; on the server run deploy/update.sh again.", {"sample_lines": [], "line_count": len(text_lines)})
        if len(grid) < 2:
            pick = _pick_columns(data, password, "I could not work out this table by myself. Below are the lines with a date as I see them. Tell me which column holds what, then read the file again.", sketch)
            if pick.extra.get("columns"):
                raise pick
            raise ImportProblem("no_transactions", "I could not find transaction lines in that PDF. I look for lines with a date, an amount, units and a NAV where units x NAV gives the amount. "
                                "If the same site offers a CSV or Excel download, use that.", {"sample_lines": sketch, "line_count": len(text_lines)})
    if len(grid) > MAX_ROWS:
        grid = grid[:MAX_ROWS]
    hi, mp = find_header(grid, mapping)
    missing = [f for f in REQUIRED if f not in mp]
    # the columns in the file, so the page can offer a manual choice when the automatic reading is not enough
    sample_hdr = grid[hi] if hi is not None and hi < len(grid) else (grid[0] if grid else [])
    cols = [str(c) if c not in (None, "") else f"(column {i + 1})" for i, c in enumerate(sample_hdr)]
    if missing:
        raise ImportProblem("need_mapping", "I could not tell which column is the " + " / ".join(missing) + ". Choose the columns below.")
    body = grid[hi + 1:]
    dvals = [r[mp["date"]] for r in body if mp["date"] < len(r)]
    detected = detect_date_order(dvals)
    order = date_order if date_order in ("dmy", "mdy") else ("mdy" if detected == "mdy" else "dmy")
    txs, ignored, unknown, bad_dates, bad_amount, guessed = [], {}, {}, 0, 0, 0
    for r in body:
        def cell(f):
            j = mp.get(f)
            return r[j] if j is not None and j < len(r) else ""
        d = parse_date(cell("date"), order)
        sch = " ".join(str(cell("scheme")).split())
        if d is None:
            if sch or str(cell("amount")).strip():
                bad_dates += 1 if str(cell("date")).strip() else 0
            continue
        if not sch:
            continue
        amt, nav, units = parse_number(cell("amount")), parse_number(cell("nav")), parse_number(cell("units"))
        raw_type = str(cell("type")).strip() if "type" in mp else ""
        way = str(r[6]).strip() if pdf_info is not None and len(r) > 6 else ""     # imp_pdf's Direction column: did the units go up or down?
        moved = bool(amt and nav and units) and abs(abs(amt) - abs(units * nav)) <= 0.03 * abs(amt)
        kind = classify_type(raw_type, amt if amt is not None else units, moved)
        if moved and way and kind in (None, "redeem", "switch_in", "switch_out"):
            low = raw_type.lower()
            if kind is None and re.search(r"switch|\bstp\b|s\s?t\s?p\b|transfer", low):
                kind = "switch_in" if way == "in" else "switch_out"      # "Switch" without in / out: the balance tells
            elif kind is None:
                kind, guessed = ("purchase" if way == "in" else "redeem"), guessed + 1
        # an instalment that was taken back: remove the purchase it undoes
        if units and _REVERSAL.search(raw_type) and (units < 0 or amt is not None and amt < 0 or way == "out"):
            hit = next((t for t in reversed(txs) if t["scheme"] == sch and t["units"] and abs(t["units"] - abs(units)) < 0.002 and t["kind"] in ("sip", "purchase")), None)
            if hit:
                txs.remove(hit)
            kind = "ignore"
        if kind == "ignore":
            ignored[raw_type or "(no type)"] = ignored.get(raw_type or "(no type)", 0) + 1
            continue
        if kind is None:
            unknown[raw_type] = unknown.get(raw_type, 0) + 1
            continue
        if amt is None and units is not None and nav:
            amt = abs(units) * nav                                    # some statements give units and price only
        if amt is None:
            bad_amount += 1
            continue
        txs.append({"date": d, "scheme": sch, "kind": kind, "amount": abs(amt), "nav": nav, "units": abs(units) if units is not None else None,
                    "raw_type": raw_type})
    if not txs and raw:
        raise _pick_columns(data, password, "With those columns I found no purchases or redemptions" + (f" (types I do not know: {', '.join(list(unknown)[:4])})" if unknown else "") +
                            ". Choose other columns; leave Transaction type on (none) to read every line as a purchase, or as a redemption when its amount is negative.")
    if not txs:
        raise ImportProblem("no_transactions", "No transactions were found in that file. Check that it is a statement of purchases / SIPs, "
                            "or choose the columns below if the automatic reading chose wrongly.")
    report = {
        "columns": {f: cols[j] for f, j in mp.items() if j < len(cols)}, "column_index": mp, "header_row": hi, "all_columns": cols,
        "date_order": order, "date_order_detected": detected, "date_ambiguous": detected == "unknown" and date_order not in ("dmy", "mdy"),
        "read_rows": len(txs), "ignored": ignored, "unknown_types": unknown, "bad_dates": bad_dates, "bad_amounts": bad_amount,
        "from_pdf": note_pdf, "table": "raw" if note_pdf and raw else None, "warnings": _pdf_warnings(pdf_info, guessed),
    }
    return {"txs": txs, "report": report}
