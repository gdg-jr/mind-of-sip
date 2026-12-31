"""V94 importer, PDF part: read the transaction table of ANY statement, without knowing the fund house.

The earlier reader (imp_read.pdf_transactions) knew three printed layouts (HDFC, Axis, CAMS) and needed every number of a transaction on one line.
This one relies on what is the same in every statement, whoever printed it:

  1. WHERE the text is.  Every character is taken with its exact box on the page (pypdfium2, the PDF engine of Chrome), so words, rows and columns are
     rebuilt from geometry. The order of storage, the font, a sideways page and "fake bold" (text printed twice) do not matter.
  2. THE ARITHMETIC.  In a transaction, units x NAV = amount. Of all the numbers near a date, the three that satisfy this ARE the units, NAV and amount,
     in whatever order they are printed. Which of the two factors is the units is decided for the whole file at once: the running balance must
     move by the units; the column headings and the number of decimals help.
  3. THE ROW BAND.  Many statements do not print one transaction on one baseline (the date sits in the middle of a two-line description, the numbers a
     few points higher or lower). So the pieces are gathered around each date in several ways (same line, nearest, below, above), and the
     way that makes the arithmetic work for the most transactions is used.
  4. THE RUNNING BALANCE is also the check at the end: where it jumps, a line was missed, and the review page says so.

The fund name is the last heading above the row (an ISIN, a "Scheme Name:" label, or a line that reads like a fund name), or a column of the table.
Lines with folio, PAN, name or address are never copied out. No name of a fund house appears in this file on purpose: a new layout should be solved by a
better general rule, not by one more special case.
"""
import re
from collections import Counter
from datetime import date

HEADER = ["Date", "Scheme", "Type", "Amount", "Units", "NAV", "Direction"]
NO_NAME = "Fund name not found in the PDF"
_MON = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
_MONTHS = {m: i + 1 for i, m in enumerate(_MON.split("|"))}
_DATE = re.compile(r"(?<![\d./-])(?:"
                   r"(?P<d1>\d{1,2})(?:st|nd|rd|th)?[-/ .]{0,2}(?P<m1>(?:" + _MON + r")[a-z]*)[-/ .,']{0,2}(?P<y1>\d{4}|\d{2}(?!,\s*\d{4}))"
                   r"|(?P<m2>(?:" + _MON + r")[a-z]*)[- .]{1,2}(?P<d2>\d{1,2})(?:st|nd|rd|th)?[, -]{1,2}(?P<y2>\d{4})"
                   r"|(?P<y3>\d{4})[-/.](?P<m3>\d{1,2})[-/.](?P<d3>\d{1,2})"
                   r"|(?P<num>\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2})))(?!\d)", re.I)
_NUMBER = re.compile(r"^(?P<open>\()?(?P<s1>[-+\u2212])?(?:rs\.?|inr|₹)?(?P<s2>[-+\u2212])?(?P<v>\d[\d,]*(?:\.\d+)?|\.\d+)(?:/-)?(?P<close>\))?(?P<s3>-|cr|dr)?\*?$", re.I)
_ISIN = re.compile(r"\bINF[A-Z0-9]{9}")
# lines that carry a date and numbers but are not transactions
_NOT_TX = re.compile(r"opening|closing\s*(unit)?\s*bal|balance\s*(as\s*on|b/?f|c/?f)|brought\s*forward|carried\s*forward|\bas\s*(on|of|at)\b|nav\s*(on|date\s*:)|valuation|market\s*value|current\s*value|"
                     r"cost\s*value|\btotal\b|once\s*a\s*month|\bfrom\b.*\bto\b.*(period|statement)|statement\s*(date|period|for|from)|date\s*of\s*birth|maturity", re.I)
_SUMMARY_HEAD = re.compile(r"market\s*value|current\s*(value|cost)|valuation|cost\s*(value|of)|appreciation|gain|xirr|cagr|%", re.I)
_OTHER_TABLE = re.compile(r"frequency|registration|(from|to|start|end|maturity)\s*date|instal+ment\s*amount", re.I)     # the list of SIPs that are registered: dates and amounts, but plans, not transactions
_PERSONAL = re.compile(r"folio\s*(no|number)|\bpan\b|e-?mail\s*(id|:)|mobile\s*(no|number|:)|phone|address|nominee|unit\s*holder|bank\s*(name|a/?c)|\bifsc\b|\bkyc\b|date\s*of\s*birth", re.I)
_GROSS = re.compile(r"gross\s*amount\s*:?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d+)?)", re.I)
_VARIANT = re.compile(r"\b(growth|idcw|dividend|direct|regular|payout|reinvest\w*|option|plan|dp|rp|gr)\b|\(g\)", re.I)
_VEHICLE = re.compile(r"\b(funds?|fof|etf|scheme|bees)\b", re.I)
_LABEL = re.compile(r"^\s*(?:name\s*of\s*(?:the\s*)?)?(?:scheme|fund|product)(?:\s*/\s*(?:plan|scheme|fund))?\s*(?:(?:name|description|details)?\s*:|(?:name|description)\s*-(?=\s))\s*(.*)$", re.I)
# a second line of a transaction that only splits its money (stamp duty, tax, charges): never a transaction, never its description
_SUBLINE = re.compile(r"^\W*(less\W*|add\W*|net of\s*)?(stamp|stt\b|tds\b|gst\b|transaction\s*charge|entry\s*load|exit\s*load)|gross\s*amount", re.I)
_CUT = re.compile(r"\s*[-|,(]*\s*\b(folio|isin|ucc|nav\b|advis[eo]r|arn|broker|distributor|pan\b|amfi|rta\b|registrar|kyc|nominee|holding|status|mode|currency|formerly|erstwhile|contd|continued|sip\s*reg)\b.*$", re.I)
_SENTENCE = re.compile(r"\b(is|are|was|has|have|shall|will|may|please|you|your|we|our|subject|thank|visit|read|invested|investors?|download)\b", re.I)
_TYPE_START = re.compile(r"^\W*(net|gross|sip|systematic|sys|purchase|additional|redemption|redeem|switch|stp|swp|s\s?t\s?p|lateral|transfer|buy|sell|initial|new|fresh|lump|stamp|dividend|idcw|reinvest|allot)", re.I)


# ---------------------------------------------------------------- 1. geometry: characters -> words -> rows
class Word:
    __slots__ = ("x0", "x1", "y", "h", "t")

    def __init__(self, x0, x1, y, h, t):
        self.x0, self.x1, self.y, self.h, self.t = x0, x1, y, h, t


def available():
    """False when pypdfium2 is not installed (an old .venv): imp_read then uses only the earlier reader."""
    try:
        import pypdfium2  # noqa: F401
        return True
    except Exception:
        return False


def page_rows(data, password=None):
    """[[row, ...] per page]; a row is a list of Words from left to right, rows from top to bottom. (pdfium is not thread safe; the import request handler runs on one thread.)"""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(data, password=password or None)
    try:
        out = []
        for i in range(len(doc)):
            pg = doc[i]
            tp = pg.get_textpage()
            try:
                out.append(_rows(_words(tp)))
            finally:
                tp.close()
                pg.close()
        return out
    finally:
        doc.close()


def _words(tp):
    import pypdfium2.raw as raw
    chars, turn = [], Counter()
    for i in range(tp.count_chars()):
        code = raw.FPDFText_GetUnicode(tp, i)
        if raw.FPDFText_IsGenerated(tp, i) == 1:
            continue                                                 # a space or line break the engine made up
        q = round(raw.FPDFText_GetCharAngle(tp, i) / 1.5707963) % 4   # quarter turns: a landscape table is often printed sideways
        l, b, r, t = tp.get_charbox(i, loose=True)
        ch = " " if code in (0, 9, 10, 13, 32, 160) else chr(code)
        chars.append((ch, q, l, b, r, t))
        if ch != " ":
            turn[q] += 1
    if not turn:
        return []
    main = turn.most_common(1)[0][0]                                  # text in any other direction (a code in the margin, a watermark) is left out
    words, cur, seen = [], None, {}
    for ch, q, l, b, r, t in chars:
        if q != main:
            continue
        x0, x1, lo, hi = {0: (l, r, b, t), 1: (-t, -b, l, r), 2: (-r, -l, -t, -b), 3: (b, t, -r, -l)}[main]
        y, h = (lo + hi) / 2, max(hi - lo, 1.0)
        if ch == " ":
            cur = None
            continue
        cell = (ch, round(x0 / 2), round(y / 2))
        if any(abs(x0 - a) < 0.12 * h and abs(y - c) < 0.12 * h for a, c in seen.get(cell, ())):
            continue                                                 # the same letter printed again at the same place: fake bold
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                seen.setdefault((ch, cell[1] + dx, cell[2] + dy), []).append((x0, y))
        if cur and abs(y - cur.y) < 0.2 * h and -0.25 * h < x0 - cur.x1 < 0.12 * h:
            cur.t += ch
            cur.x1 = max(cur.x1, x1)
        else:
            cur = Word(x0, x1, y, h, ch)
            words.append(cur)
    return words


def _rows(words):
    rows = []
    for w in sorted(words, key=lambda w: -w.y):
        if rows and abs(rows[-1][0].y - w.y) <= 0.3 * min(w.h, rows[-1][0].h):
            rows[-1].append(w)
        else:
            rows.append([w])
    out = []
    for r in rows:
        r.sort(key=lambda w: w.x0)
        line = [r[0]]
        for w in r[1:]:                                              # letters or halves of words that were drawn separately but touch
            p = line[-1]
            if -0.1 * w.h < w.x0 - p.x1 < 0.1 * w.h:
                p.t, p.x1 = p.t + w.t, max(p.x1, w.x1)
            else:
                line.append(w)
        out.append(line)
    return out


def text(words):
    return " ".join(w.t for w in words)


def _joined(a, b):
    """Is the gap from word a to word b an ordinary space? (the space of a typewriter font is as wide as its letters)"""
    wide = max((a.x1 - a.x0) / len(a.t), (b.x1 - b.x0) / len(b.t))
    return b.x0 - a.x1 < max(0.55 * b.h, min(1.35 * wide, 0.8 * b.h))


def cells(words):
    """Neighbouring words with an ordinary space between them form one cell; a wider gap is a new column. -> [(x0, x1, text)]"""
    out, last = [], None
    for w in words:
        near, last = last is not None and _joined(last, w), w
        if near:
            out[-1] = (out[-1][0], max(out[-1][1], w.x1), out[-1][2] + " " + w.t)
        else:
            out.append((w.x0, w.x1, w.t))
    return out


# ---------------------------------------------------------------- 2. dates and numbers in a row
def norm_date(m):
    """A date match -> text that imp_read.parse_date understands, or None. Numeric dates stay as printed: day first or month first is decided there, from the whole file."""
    if m.group("num"):
        a, b, y = re.split(r"[-/.]", m.group("num"))
        ok = 1 <= int(a) <= 31 and 1 <= int(b) <= 31 and min(int(a), int(b)) <= 12 and (len(y) == 2 or 1990 <= int(y) <= 2100)
        return f"{a}/{b}/{y}" if ok else None
    if m.group("y3"):
        y, mo, d = int(m.group("y3")), int(m.group("m3")), int(m.group("d3"))
    else:
        k = "1" if m.group("d1") else "2"
        y, mo, d = int(m.group("y" + k)), _MONTHS[m.group("m" + k)[:3].lower()], int(m.group("d" + k))
        y += 2000 if y < 100 else 0
    try:
        return date(y, mo, d).isoformat() if 1990 <= y <= 2100 else None
    except ValueError:
        return None


class Num:
    __slots__ = ("x0", "x1", "v", "dec", "neg", "raw", "field")

    def __init__(self, w, m):
        s = m.group("v")
        self.x0, self.x1, self.raw = w.x0, w.x1, w.t
        self.v, self.dec = float(s.replace(",", "")), len(s.split(".")[1]) if "." in s else 0
        self.neg = bool((m.group("open") and m.group("close")) or any(m.group(k) in ("-", "\u2212") for k in ("s1", "s2")) or m.group("s3") == "-")
        self.field = None


class Row:
    """One printed line, taken apart: its dates, its numbers and the words that are neither."""

    def __init__(self, words, page):
        self.words, self.page = words, page
        self.y, self.h, self.x0 = words[0].y, max(w.h for w in words), words[0].x0
        self.text = text(words)
        self.dates, used, pos, spans, glued = [], set(), 0, [], {}
        for w in words:
            spans.append((pos, pos + len(w.t)))
            pos += len(w.t) + 1
        for m in _DATE.finditer(self.text):
            d = norm_date(m)
            if d:
                hit = [i for i, (a, b) in enumerate(spans) if a < m.end() and b > m.start()]
                self.dates.append((d, words[hit[0]].x0, words[hit[-1]].x1))
                used.update(hit)
                glued[hit[-1]] = words[hit[-1]].t[m.end() - spans[hit[-1]][0]:].strip(" -:")      # '05/01/2024SIP' keeps its 'SIP'
        self.nums, self.rest = [], []
        for i, w in enumerate(words):
            if i in used:
                left = glued.get(i, "")
                if re.match(r"[A-Za-z*(]{2}", left):
                    self.rest.append(Word(w.x1 - (w.x1 - w.x0) * len(left) / len(w.t), w.x1, w.y, w.h, left))
                continue
            m = _NUMBER.match(w.t)
            if re.fullmatch(r"\d{7,}", w.t):
                continue                                             # an application, folio or ARN number, not money
            if m and "." not in w.t and any(re.search(r"[A-Za-z]{2}", o.t) and (_joined(o, w) if o.x0 < w.x0 else _joined(w, o)) for o in words[max(0, i - 1):i + 2] if o is not w) \
                    and not re.match(r"(rs|inr)\b", words[i - 1].t if i else "", re.I):
                self.rest.append(w)                                  # a number inside words: "Nifty 50 Index", "Instalment No 12"
            elif m:
                self.nums.append(Num(w, m))
            elif re.search(r"[A-Za-z]{2}", w.t) or (self.rest and re.search(r"[A-Za-z&/-]", w.t)):
                if not re.fullmatch(r"(rs\.?|inr|n\.?a\.?|nil|cr\.?|dr\.?)", w.t, re.I):
                    self.rest.append(w)
        self.isin = bool(_ISIN.search(self.text))
        self.role = None                                             # 'scheme' | 'head' | 'skip' | None


# ---------------------------------------------------------------- 3. column headings
def _field(t):
    t = t.lower()
    for f, pat in (("fee", r"stamp|\bstt\b|\btds\b|load|charge|\btax\b"), ("balance", r"balance|cumulative|closing|holding"), ("navdate", r"nav\s*date|value\s*date"),
                   ("nav", r"\bnav\b|price|\brate\b"), ("date", r"\bdate\b|\bdt\b"), ("units", r"\bunits?\b|quantity|\bqty\b"), ("gross", r"gross"),
                   ("amount", r"amount|\bamt\b|\bvalue\b|\bdebit\b|\bcredit\b"), ("type", r"transaction|description|particular|narration|\btype\b|nature|details"),
                   ("scheme", r"scheme|\bfund\b"), ("other", r"folio|sr\.?\s*no|s\.?\s*no|ref|order|status")):
        if re.search(pat, t):
            return f
    return None


# Headings of narrow columns can stand so close together that they look like one run of words ("Stamp Duty Units Allotted"): these phrases show where the next one starts.
_PHRASE = re.compile(r"(?:transaction|txn|trade|nav|value|order|process)?\s*date\b|(?:transaction|net|gross|txn|invest\w*)?\s*amount\b|(?:unit|closing|cumulative|balance)s?\s+(?:balance|units?)\b|balance\b|"
                     r"stamp\s*duty|\bstt\b|(?:no\.?\s*of\s*)?units?\b|quantity\b|(?:purchase\s*)?price(?:\s*per\s*unit)?|\bnav\b|(?:nature\s*of\s*)?transaction(?:\s*(?:type|details|description))?\b|description\b|"
                     r"particulars\b|(?:scheme|fund)(?:\s*name)?\b|s(?:r|l)?\.?\s*no\b|(?:order|folio|ref)\.?\s*no\b", re.I)


def _head_cells(words):
    out, last = [], None
    for w in words:                                                  # groups of words, as in cells(), but keeping the words
        if last is not None and _joined(last, w):
            out[-1].append(w)
        else:
            out.append([w])
        last = w
    for g in out:
        t, cut = text(g), []
        starts = [m.start() + len(m.group()) - len(m.group().lstrip()) for m in _PHRASE.finditer(t)]
        pos, part = 0, []
        for w in g:
            if part and any(pos <= s < pos + len(w.t) for s in starts[1:]):
                cut.append(part)
                part = []
            part.append(w)
            pos += len(w.t) + 1
        for part in cut + [part]:
            yield part[0].x0, part[-1].x1, text(part)


def _heading(rows, i):
    """Is a table heading starting at rows[i]? (it may be stacked over up to 4 lines) -> (next index, [(field, x0, x1)], is_summary) or None"""
    win = []
    for r in rows[i:i + 4]:
        if r.dates or r.nums or r.isin or _name_strength(r)[0] >= 2 or (win and (r.page != win[-1].page or win[-1].y - r.y > 1.7 * r.h)):
            break
        if not _field(r.text) and not re.fullmatch(r"[\s(]*(in|inr|rs\.?|₹|`|allotted|per|no\.?|of|[\s().])+", r.text, re.I):
            break
        win.append(r)
    best = None
    for n in range(1, len(win) + 1):
        cols = []
        for r in win[:n]:
            for x0, x1, t in _head_cells(r.words):
                for c in cols:
                    if x0 < c[1] and x1 > c[0]:
                        c[0], c[1], c[2] = min(c[0], x0), max(c[1], x1), c[2] + " " + t
                        break
                else:
                    cols.append([x0, x1, t])
        named = [(_field(t), x0, x1) for x0, x1, t in cols]
        whole = " ".join(r.text for r in win[:n])
        words = {f for f in (_field(w) for w in re.findall(r"[A-Za-z]+", whole)) if f}
        if "date" in words and len(words & {"amount", "units", "nav", "balance", "type", "scheme", "gross"}) >= 2:
            fields = {f for f, _, _ in named if f}
            usable = [c for c in named if c[0]] if len(fields) >= 3 else []      # one run of words without column gaps names nothing
            if best is None or len(fields) >= best[3]:
                above = rows[i - 1].text if i and rows[i - 1].page == win[0].page and rows[i - 1].y - win[0].y < 1.7 * win[0].h else ""
                only_nav_date = not re.search(r"\bdate\b", re.sub(r"nav\s*date", "", whole, flags=re.I), re.I)
                holdings = "type" not in words and (only_nav_date or _SUMMARY_HEAD.search(above + " " + whole))
                best = (i + n, usable, bool(holdings or _OTHER_TABLE.search(whole)), len(fields))
    return best[:3] if best else None


def _name_field(nums, cols):
    for n in nums:
        best = None
        for f, x0, x1 in cols or ():
            if f in ("date", "type", "scheme", "navdate"):
                continue
            d = min(abs(n.x0 + n.x1 - x0 - x1) / 2, abs(n.x1 - x1), abs(n.x0 - x0))
            if best is None or d < best[0]:
                best = (d, f)
        n.field = best[1] if best and best[0] < 40 else None


# ---------------------------------------------------------------- 4. fund names
def clean_name(s):
    from .imp_read import _scheme_name
    s = re.sub(r"^\s*folio\s*(?:no|number)?\.?\s*:?\s*[\d/ -]+", "", s, flags=re.I)
    if _LABEL.match(s):
        s = _LABEL.match(s).group(1)
    s = _CUT.sub("", _scheme_name(s))
    if s.count("(") > s.count(")"):                                  # the cut above can leave an open bracket behind
        s = s[:s.rindex("(")]
    return s.strip(" -:*,|")


def _own_words(name):
    """'Direct Plan - Growth' or 'Fund - Regular Plan' is only a piece of a name: something must be left beside those words."""
    return len(re.findall(r"[A-Za-z]", _VARIANT.sub("", _VEHICLE.sub("", name)))) >= 3


def _name_strength(r):
    """3 = ISIN or a 'Scheme:' label, 2 = reads like a full fund name with its plan / option, 1 = only '... Fund', 0 = not a fund name. -> (strength, name)"""
    lab = _LABEL.match(r.text)
    if (r.dates or sum(1 for n in r.nums if n.dec) > 1) and not r.isin:
        return 0, ""
    name = clean_name(r.text)
    letters = len(re.findall(r"[A-Za-z]", name))
    if letters < 6:
        return (3, "") if r.isin or (lab and not name) else (0, "")
    if r.isin or (lab and (_VEHICLE.search(name) or _VARIANT.search(name))):
        return 3, name
    if len(name) > 130 or name.endswith(".") or not re.match(r"[A-Z0-9]", name) or _SENTENCE.search(name) or _PERSONAL.search(name) or _TYPE_START.match(name):
        return 0, ""
    if re.search(r"mutual\s*fund|asset\s*management|\bamc\b|trustee", name, re.I) and not re.search(r"growth|idcw|direct|regular", name, re.I):
        return 0, ""                                                 # the fund HOUSE, in the page heading
    if not _own_words(name):
        return 0, ""                                                 # only 'Direct Plan - Growth': the second half of something
    if _VEHICLE.search(name) and _VARIANT.search(_VEHICLE.sub(" ", name)) or re.search(r"\b(direct|regular)\b.*\b(growth|idcw|dividend)\b", name, re.I):
        return 2, name
    return (1, name) if re.search(r"\b(fund|fof|etf|bees)$", name, re.I) and len(name.split()) >= 2 else (0, "")


def _mark(rows):
    """Give every line its role and return, per line, (fund heading in force, column headings in force, in a summary table?)."""
    from .imp_read import classify_type
    ctx, scheme, cols, summary = [], "", [], False
    strengths = [_name_strength(r) for r in rows]
    floor = 2 if any(s >= 2 and n for s, n in strengths) else 1        # plain '... Fund' lines count only when the file has nothing better
    skip_to = 0
    for i, r in enumerate(rows):
        if i < skip_to:
            ctx.append((scheme, cols, summary))
            continue
        head = _heading(rows, i)
        if head:
            skip_to, cols, summary = head
            for k in range(i, skip_to):
                rows[k].role = "head"
            ctx.append((scheme, cols, summary))
            continue
        s, name = strengths[i]
        if s >= floor and (_part_of_row(rows, i, s, [] if summary else cols) or (summary and s < 3 and any(
                0 <= k < len(rows) and rows[k].dates and rows[k].page == r.page and abs(rows[k].y - r.y) < 1.6 * r.h and (k < i or classify_type(text(rows[k].rest), 1) is None) for k in (i - 1, i + 1)))):
            s = 0                                                    # wrapped words of a row, not a heading
        if s >= floor:
            if summary:
                cols = []                                            # the headings of a holdings table do not hold for the transactions that follow
            prev = rows[i - 1] if i else None
            nxt = rows[i + 1] if i + 1 < len(rows) else None
            near = lambda a, b: a and b and a.page == b.page and abs(a.y - b.y) <= 2.2 * max(a.h, b.h)
            if not name:                                             # 'ISIN: INF...' alone: the name is on a line just above or already known; an empty label: just below
                for k in range(i - 1, max(-1, i - 4), -1):
                    if rows[k].role == "scheme":
                        break
                    ps, pn = strengths[k]
                    if ps and pn:
                        scheme, summary = pn, False
                        break
                else:
                    if near(r, nxt) and _LABEL.match(r.text) and not nxt.dates and not nxt.nums:
                        scheme, summary = clean_name(nxt.text), False
            else:
                if re.match(r"(fund|-|plan|direct|regular)\b", name, re.I) and near(prev, r) and prev.role is None and not prev.dates and not prev.nums and not _PERSONAL.search(prev.text):
                    name = clean_name(prev.text + " " + r.text)      # the name was printed on two lines and this is the second
                elif not re.search(r"growth|idcw|dividend|payout", name, re.I) and near(r, nxt) and not nxt.dates and not nxt.nums and not nxt.isin and len(nxt.rest) <= 7 \
                        and re.match(r"\W*(plan|option|growth|direct|regular|idcw|dividend|fund)\b", nxt.text, re.I) and not _field(nxt.text.split()[-1]):
                    name = clean_name(re.sub(r"\s*-?\s*$", "", name) + (" " if re.match(r"\s*[A-Za-z]", nxt.text) and not r.text.rstrip().endswith("-") else " - ") + nxt.text.lstrip(" -"))
                    nxt.role = "scheme"
                scheme, summary = name, False
            r.role = "scheme"
        elif r.role is None and (_GROSS.search(r.text) or _SUBLINE.search(text(r.rest) if r.rest else "") or (not r.dates and not any(n.dec for n in r.nums) and (
                _PERSONAL.search(r.text) or (len(r.text) > 70 and _SENTENCE.search(r.text))))):
            r.role = "skip"
        # A 'NAV Date' printed at another height than the transaction date must not look like a second transaction
        if r.dates and any(c[0] == "navdate" for c in cols):
            r.dates = [d for d in r.dates if min(cols, key=lambda c: min(abs(c[1] - d[1]), abs(c[2] - d[2]), abs(c[1] + c[2] - d[1] - d[2]) / 2))[0] != "navdate"]
        ctx.append((scheme, cols, summary))
    # Two dated lines closer than a line of text, with the dates in different columns, are ONE transaction whose second date (NAV date) is printed a little higher or lower
    for a, b in zip(rows, rows[1:]):
        if a.dates and b.dates and a.page == b.page and a.y - b.y < 0.95 * min(a.h, b.h) and (a.dates[0][2] < b.dates[0][1] or b.dates[0][2] < a.dates[0][1]):
            (a if a.dates[0][1] > b.dates[0][1] else b).dates = []
    return ctx


def _part_of_row(rows, i, strength, cols):
    """A line that reads like a fund name but is really the wrapped text of a transaction ('Switch In - From Beta Fund' / 'Direct Plan - Growth')."""
    r = rows[i]
    column = any(c[0] == "scheme" for c in cols)                     # the table has a column for the fund name
    if strength == 3 or (r.nums and not column):
        return False
    for k, step in ((i - 1, "above"), (i + 1, "below")):
        if not 0 <= k < len(rows):
            continue
        o = rows[k]
        if o.page != r.page or not o.dates or abs(o.y - r.y) > 1.5 * max(o.h, r.h):
            continue
        if column:
            return True
        if o.dates[0][1] <= o.x0 + 1:                                # the row starts with its date: wrapped text sits further right than the date
            if r.x0 > o.dates[0][2]:
                return True
        elif step == "above" and abs(o.y - r.y) <= 1.5 * r.h and not _heading(rows, i + 1):
            return True
        elif abs(o.y - r.y) <= 1.3 * r.h and not (_VEHICLE.search(r.text) and _VARIANT.search(r.text) and step == "below"):
            return True
    return False


# ---------------------------------------------------------------- 5. blocks: everything that belongs to one date
class Block:
    def __init__(self, i, row, ctx):
        self.i, self.row, (self.scheme, self.cols, self.summary) = i, row, ctx
        self.nums, self.lines = list(row.nums), [row]
        self.cands, self.pick, self.unverified, self.dir, self.gross, self.above, self.same = [], None, False, 0, None, False, None

    def day(self):
        """The transaction date: the date under a 'Date' heading, else the first one (a NAV date is usually printed after it)."""
        for d, x0, x1 in self.row.dates:
            for f, a, b in self.cols:
                if f == "date" and x0 < b + 3 and x1 > a - 3:
                    return d
        return self.row.dates[0][0]


def _blocks(rows, ctx, how):
    """how = 'line' | 'near' | 'below' | 'above': which lines without a date give their numbers to which date."""
    out, by = [], {}
    for i, r in enumerate(rows):
        if r.dates and r.role is None and not _NOT_TX.search(r.text):
            by[i] = Block(i, r, ctx[i])
            out.append(by[i])
    idx = sorted(by)
    if not idx:
        return out
    # Is the wrapped text of a transaction only below its date (top-aligned cells), or around it (centred cells)? The first line after a heading tells.
    firsts = []
    for i in idx:
        k = i - 1
        while k >= 0 and rows[k].role in (None, "skip") and not rows[k].dates and _NOT_TX.search(rows[k].text):
            k -= 1
        if k >= 0 and rows[k].role in ("head", "scheme") and rows[k].page == rows[i].page:
            firsts.append(bool(rows[i].rest))
        elif k > 0 and not rows[k].dates and rows[k].role is None and (rows[k - 1].role in ("head", "scheme") or _NOT_TX.search(rows[k - 1].text)):
            firsts.append(False)
    top = bool(firsts) and sum(firsts) > 0.8 * len(firsts)
    for n, i in enumerate(idx):
        lo, hi = idx[n - 1] if n else -1, idx[n + 1] if n + 1 < len(idx) else len(rows)
        for step, stop in ((-1, lo), (1, hi)):
            k, last = i + step, rows[i]
            while k != stop and 0 <= k < len(rows) and abs(k - i) <= 12:
                r = rows[k]
                if r.page != rows[i].page or r.role in ("scheme", "head") or (r.dates and k not in by and r.nums) or abs(r.y - last.y) > 3.2 * r.h:
                    break
                other = rows[idx[n + step]] if 0 <= n + step < len(idx) else None
                nearer = not other or other.page != r.page or abs(r.y - rows[i].y) < abs(r.y - other.y) - (0 if step == 1 else 0.01) or (step == 1 and abs(r.y - rows[i].y) <= abs(r.y - other.y))
                take = {"line": False, "near": nearer, "below": step == 1, "above": step == -1}[how]
                close = (step == 1 if top and rows[i].rest else nearer) and abs(r.y - last.y) <= 1.6 * r.h      # wrapped words
                if r.role is None and take and not _NOT_TX.search(r.text):
                    by[i].nums += [x for x in r.nums]
                    by[i].lines.append(r)
                elif r.role is None and close and (not r.nums or (nearer and abs(r.y - rows[i].y) < r.h)) and not r.dates and not _NOT_TX.search(r.text):
                    by[i].lines.append(r)                            # only its words
                elif how == "line" and not (r.role is None and close):
                    break
                last = r
                k += step
        # 'Gross Amount: Rs.1000/-; Transaction Charges 25.00' printed just under a row: the instalment before charges
        for r in rows[i + 1:min(hi, i + 3)]:
            g = _GROSS.search(r.text)
            if g:
                by[i].gross = g.group(1)
                break
    for b in out:
        b.nums.sort(key=lambda x: (x.x0, x.x1))
        b.lines.sort(key=lambda r: -r.y)
    return out


# ---------------------------------------------------------------- 6. which number is which: units x NAV = amount
def _fits(a, u, n):
    """Within rounding: units are printed to 3 or 4 decimals, NAV to 2-4, and the amount may be before or after stamp duty (0.005 %)."""
    off = abs(a.v - u.v * n.v)
    return off <= 0.02 + 0.00006 * a.v + 0.55 * n.v * 10 ** -max(u.dec, 1) + 0.55 * u.v * 10 ** -max(n.dec, 1)


def _solve(blocks):
    """Fill block.pick = (amount, units, nav, balance or None) for every block whose numbers satisfy the arithmetic. Returns how many do."""
    # printed columns: numbers of different rows that overlap sideways are in the same column
    spans = sorted((n.x0, n.x1) for b in blocks for n in b.nums)
    edges = []
    for x0, x1 in spans:
        if edges and x0 < edges[-1][1]:
            edges[-1][1] = max(edges[-1][1], x1)
        else:
            edges.append([x0, x1])
    col = lambda n: next(k for k, (a, b) in enumerate(edges) if a <= n.x0 <= b)
    votes, chains = Counter(), {}
    for b in blocks:
        _name_field(b.nums, b.cols)
        ns = b.nums[:14]
        ids = [col(n) for n in ns]
        if len(set(ids)) < len(ids):                                 # one long string per line has no columns: use "third number of five" instead
            ids = [(len(ns), k) for k in range(len(ns))]
        b.cands = []
        for iu, u in enumerate(ns):
            for ip, p in enumerate(ns):
                if iu == ip or not u.v or not p.v or not p.dec or (u.v == 1 and u.dec < 2) or p.v == 1:
                    continue
                for ia, a in enumerate(ns):
                    if ia in (iu, ip) or a.v < 1 or not _fits(a, u, p):
                        continue
                    if a.dec > 2 or (u.dec == 0 and a.dec == 0):
                        s = 0.3
                    else:
                        s = 1.0
                    s += 0.2 * (u.dec in (3, 4)) - 0.2 * (u.dec == 0) + 0.1 * (p.dec >= u.dec)
                    for n, want in ((a, "amount"), (u, "units"), (p, "nav")):
                        if n.field:
                            s += 0.5 if n.field == want else (-0.7 if n.field in ("balance", "fee", "other") else -0.3 if n.field != "gross" else 0)
                    b.cands.append((s, ids[ia], ids[iu], ids[ip], a, u, p))
        b.ids = dict(zip(ids, ns))
        for c in b.cands:
            votes[c[1:4]] += c[0]
    # The running balance settles units against NAV: from one row of a fund to the next it moves by the units.
    for key in votes:
        seq = [(b, next((c for c in b.cands if c[1:4] == key), None)) for b in blocks]
        best = (0, None)
        for ib in {k for b, c in seq if c for k in b.ids} - set(key):
            hit = 0
            for (b1, c1), (b2, c2) in zip(seq, seq[1:]):
                if c1 and c2 and b1.scheme == b2.scheme and ib in b1.ids and ib in b2.ids:
                    step = abs(b1.ids[ib].v - b2.ids[ib].v)
                    hit += abs(step - c2[5].v) < 0.0025 or abs(step - c1[5].v) < 0.0025     # oldest first, or newest first
            field = sum(1 for b, c in seq if c and ib in b.ids and b.ids[ib].field == "balance")
            if hit + 0.1 * field > best[0]:
                best = (hit + 0.1 * field, ib)
        chains[key] = best
        votes[key] += 2 * best[0]
    done = 0
    for b in blocks:
        if b.cands:
            c = max(b.cands, key=lambda c: (votes[c[1:4]], c[0]))
            bal = b.ids.get(chains[c[1:4]][1])
            b.pick = (c[4], c[5], c[6], bal if bal not in (c[4], c[5], c[6]) else None)
            done += 1
    # A row whose numbers do not multiply out, in a table where the others do: remember the numbers that stand in the same columns (used only with a warning)
    if done:
        key = max(votes, key=votes.get)
        for b in blocks:
            if not b.cands and all(k in b.ids for k in key) and b.ids[key[0]].v >= 1:
                b.same = tuple(b.ids[k] for k in key) + (b.ids.get(chains[key][1]) if chains[key][1] not in key else None,)
    return done


def _by_heading(b):
    """A row whose numbers do not multiply out (or a table without NAV / units): trust the column headings, and mark it as not checked."""
    if b.same:
        b.pick, b.unverified = b.same, True
        return True
    got = {}
    for n in b.nums:
        got.setdefault(n.field, n)
    heads = {c[0] for c in b.cols}
    a = got.get("amount") or got.get("gross")
    if not a or a.v < 1 or len(b.row.dates) > 2:
        return False
    if ("units" in heads or "nav" in heads) and not (got.get("units") or got.get("nav")):
        return False                                                 # stamp duty, STT, a rejected instalment ... : money but no units
    b.pick, b.unverified = (a, got.get("units"), got.get("nav"), got.get("balance")), True
    return True


# ---------------------------------------------------------------- 7. words of a block: type of transaction, and the fund when it is a column
def _words_of(b):
    """-> (type text, fund name or None). Pieces of text that stand above each other are one table cell, so a name wrapped over two lines is joined."""
    from .imp_read import classify_type
    # A line of words above the date may be the tail of the transaction before it: it is used only when the rest does not say what this is.
    own = [r for r in b.lines if r.y <= b.row.y or r.nums]
    kind, fund = _cells_of(b, own)
    if len(own) < len(b.lines):
        all_kind, all_fund = _cells_of(b, b.lines)
        if not re.search(r"[A-Za-z]{2}", kind) or classify_type(kind, 1, True) is None or b.above or (all_fund and not fund):
            return all_kind, all_fund
    return kind, fund


def _cells_of(b, lines):
    from .imp_read import classify_type
    cols = []
    for r in lines:
        for x0, x1, t in cells(r.rest):
            for c in cols:
                if x0 < c[1] and x1 > c[0]:
                    c[0], c[1], c[2] = min(c[0], x0), max(c[1], x1), c[2] + " " + t
                    break
            else:
                cols.append([x0, x1, t])
    cols.sort()
    fund, kinds = None, []
    for x0, x1, t in cols:
        named = _VEHICLE.search(t) or re.search(r"\b(direct|regular)\b.*\b(growth|idcw|dividend)\b", t, re.I)
        if named and _own_words(t) and not _TYPE_START.match(t) and fund is None and len(cols) > 1:
            fund = clean_name(t)
        else:
            kinds.append(t)
    kind = " ".join(kinds)
    if fund and classify_type(kind, 1) is None and not any(c[0] == "scheme" for c in b.cols):
        fund, kind = None, " ".join(c[2] for c in cols)
    return kind[:120], fund


_TAIL = re.compile(r"^((direct|regular|plan|growth|option|idcw)\b[\s-]*)+(?=[A-Z])", re.I)


def _settle_wrapping(rows, blocks):
    """In a tight table with the fund name in a column and wrapped over 2 or 3 lines, distance alone cannot tell whether 'Growth' ends one row or starts the next.
    But the table is regular: every row starts the same number of lines above its date. The number that gives the fewest different fund names is right."""
    where = {b.i: b for b in blocks}
    idx = sorted(where)
    if len(idx) < 3 or not any(_words_of(b)[1] for b in blocks):
        return
    plain = [(b.lines, b.above) for b in blocks]
    def unlike():                                                    # different names, and rows left without one
        got = Counter(_words_of(b)[1] for b in blocks)
        return len(got) + got.get(None, 0) + sum(n for f, n in got.items() if f and _TAIL.match(f))      # 'Growth Alpha Fund': the tail of the row before
    best = (unlike(), plain)
    usable = lambda r: r.role is None and not r.dates and not r.nums and not _NOT_TX.search(r.text)
    for start in (0, 1, 2):
        for b in blocks:
            mine = [b.row] + [l for l in b.lines if l.nums and l is not b.row]      # lines that gave their numbers stay
            for step in (-1, 1):
                k, last, n = b.i + step, b.row, 0
                while 0 <= k < len(rows) and rows[k] in mine:        # start beyond the lines that are its own already
                    last, k, n = rows[k], k + step, n + (step < 0)
                while 0 <= k < len(rows) and usable(rows[k]) and rows[k].page == b.row.page and abs(rows[k].y - last.y) < 1.6 * rows[k].h and n < (start if step < 0 else 5):
                    if step > 0 and any(k + j in where for j in range(1, start + 1)):
                        break                                        # this line already starts the next row
                    if rows[k] not in mine:
                        mine.append(rows[k])
                    last, k, n = rows[k], k + step, n + 1
            b.lines, b.above = sorted(mine, key=lambda r: -r.y), start > 0
        names = unlike()
        if names < best[0]:
            best = (names, [(b.lines, b.above) for b in blocks])
    for b, (lines, above) in zip(blocks, best[1]):
        b.lines, b.above = lines, above


# ---------------------------------------------------------------- 8. the whole reading
def transactions(pages):
    """pages (from page_rows) -> (table rows with HEADER, info) ; info = {verified, unverified, breaks, opening, unnamed, guessed}"""
    from .imp_read import classify_type
    rows = [Row(w, p) for p, page in enumerate(pages) for w in page if w]
    ctx = _mark(rows)
    best = None
    for how in ("line", "near", "below", "above"):                   # a later way must be strictly better to be chosen
        blocks = _blocks(rows, ctx, how)
        n = _solve(blocks)
        if best is None or n > best[0]:
            best = (n, how, blocks)
    n, how, blocks = best
    _settle_wrapping(rows, [b for b in blocks if b.pick])
    table, info = [HEADER], {"verified": 0, "unverified": 0, "breaks": [], "opening": [], "unnamed": 0, "how": how}
    kept = []
    for b in blocks:
        if not b.pick and not _by_heading(b):
            continue
        kind, fund = _words_of(b)
        known = classify_type(kind, 1, True) if kind else None
        if b.summary and (b.unverified or known is None):
            continue                                                 # a line of the holdings or registrations table
        if b.unverified and (known is None or re.search(r"\b(monthly|once\s*a|registration|registered|perpetual)\b", kind, re.I)):
            continue
        if not b.unverified and known is None and not fund and (_VEHICLE.search(kind) or _VARIANT.search(kind)):
            continue                                                 # 'Alpha Fund - Growth  29-Dec-2026  units  NAV  value': a line of a holdings summary
        if not b.unverified and not kind and not b.cols and not b.scheme:
            continue                                                 # three numbers that happen to multiply, with nothing around them
        fund = _TAIL.sub("", fund) if fund else fund
        b.kind, b.fund, b.column = kind, fund or b.scheme or NO_NAME, bool(fund)
        kept.append(b)
    # A fund name in a column is often wrapped, and its last word can end up nearer to the next row: 'Alpha Fund - Direct Plan' is then the same fund as the
    # only longer name that starts the same way.
    seen = Counter(b.fund for b in kept if b.fund != NO_NAME)
    squash = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    for b in kept:
        if b.column:
            longer = {squash(n): n for n in seen if len(squash(n)) > len(squash(b.fund)) and squash(n).startswith(squash(b.fund)) and seen[n] > 1}
            if len(longer) == 1:
                b.fund = next(iter(longer.values()))
    _directions(kept, info)
    for b in kept:
        a, u, p, _ = b.pick
        amount = b.gross or a.raw
        num = lambda n: "" if n is None else f"{n.v:.{n.dec}f}"
        info["unverified" if b.unverified else "verified"] += 1
        info["unnamed"] += b.fund == NO_NAME
        table.append([b.day(), b.fund, b.kind + (" [gross]" if b.gross else ""), b.gross or num(a), num(u), num(p), {1: "in", -1: "out", 0: ""}[b.dir]])
    return table, info


def _directions(blocks, info):
    """Money in or out, from brackets / minus signs and from the running balance; and the places where the balance does not follow (a missed line)."""
    funds = {}
    for b in blocks:
        a, u, p, bal = b.pick
        if a.neg or (u and u.neg):
            b.dir = -1
        funds.setdefault(b.fund, []).append(b)
    for name, seq in funds.items():
        seq = [b for b in seq if b.pick[3] and b.pick[1]]
        if len(seq) < 2:
            continue
        def walk(s):
            return [(y, y.pick[3].v - x.pick[3].v) for x, y in zip(s, s[1:])]
        good = lambda pairs: sum(abs(abs(d) - b.pick[1].v) < 0.0025 for b, d in pairs)
        pairs = max(walk(seq), walk(seq[::-1]), key=good)             # some statements print the newest line first
        if good(pairs) < 0.5 * len(pairs):
            continue                                                 # that column is not a running balance after all
        first = pairs[0][0]
        for b, d in pairs:
            if abs(abs(d) - b.pick[1].v) < 0.0025:
                b.dir = 1 if d > 0 else -1
            else:
                info["breaks"].append((b.day(), name))
        start = next(b for b in (seq[0], seq[-1]) if b is not first or len(seq) == 1)
        start = seq[0] if first is seq[1] else seq[-1]
        left = start.pick[3].v - start.pick[1].v
        if left > 0.0025 and start.dir >= 0:
            info["opening"].append((name, round(left, 3)))


# ---------------------------------------------------------------- 9. the fallback: the person picks the columns
RAW_FUND = "Fund name (heading above the row)"


def raw_table(pages):
    """The dated lines as a plain table, for a statement the reader cannot make sense of: the page shows it and the person says which column is what.
    -> ([header, row, ...], {field: column guessed from the headings}) or (None, {}) when there are no dated lines with numbers."""
    rows = [Row(w, p) for p, page in enumerate(pages) for w in page if w]
    ctx = _mark(rows)
    best = None
    for how in ("line", "near"):                                     # 'near' only when it brings clearly more numbers to the dates
        blocks = [b for b in _blocks(rows, ctx, how) if b.nums and not b.summary]
        n = sum(len(b.nums) for b in blocks)
        if blocks and (best is None or n > 1.5 * best[0]):
            best = (n, blocks)
    if not best:
        return None, {}
    blocks, found = best[1], []                                      # found: (block no, kind of cell, x0, x1, text)
    for i, b in enumerate(blocks):
        found += [(i, "date", x0, x1, d) for d, x0, x1 in b.row.dates]
        for n in b.nums:
            _name_field([n], b.cols)
            found.append((i, "num", n.x0, n.x1, ("-" if n.neg else "") + f"{n.v:.{n.dec}f}"))
        for r in b.lines:
            found += [(i, "text", x0, x1, t) for x0, x1, t in cells(r.rest)]
    cols = []
    for kind in ("date", "num", "text"):                             # cells of one kind that overlap sideways form a column
        merged = []
        for _, k, x0, x1, _t in sorted((f for f in found if f[1] == kind), key=lambda f: f[2]):
            if merged and x0 < merged[-1][2]:
                merged[-1][2] = max(merged[-1][2], x1)
            else:
                merged.append([kind, x0, x1])
        cols += merged
    cols.sort(key=lambda c: c[1])
    table = [[b.scheme or NO_NAME] + [""] * len(cols) for b in blocks]
    for i, kind, x0, x1, t in found:
        k = next(k for k, c in enumerate(cols) if c[0] == kind and c[1] <= x0 <= c[2])
        table[i][k + 1] = (table[i][k + 1] + " " + t).strip() if kind == "text" else table[i][k + 1] or t
    keep = [0] + [k for k in range(1, len(cols) + 1) if any(r[k] for r in table)]
    guess, heads = {"scheme": 0}, [c for b in blocks for c in b.cols]
    header = [RAW_FUND]
    for k in keep[1:]:
        kind, x0, x1 = cols[k - 1]
        near = Counter(f for f, a, b in heads if a < x1 and b > x0).most_common(1)
        f = near[0][0] if near else None
        if f in ("date", "type", "amount", "units", "nav") and f not in guess and (kind == "num") == (f in ("amount", "units", "nav")):
            guess[f] = len(header)
        eg = next(r[k] for r in table if r[k])
        header.append(f"Column {len(header)} (e.g. {eg[:28]})")
    if "date" not in guess:
        guess["date"] = next((n for n, k in enumerate(keep) if k and cols[k - 1][0] == "date"), 0)
    return [header] + [[r[k] for k in keep] for r in table], guess


# ---------------------------------------------------------------- 10. what can be sent to somebody who improves the reader
_KNOWN = re.compile(r"^(date|transaction|type|description|particulars|amount|nav|price|units?|balance|gross|net|stamp|duty|sip|systematic|investment|purchase|redemption|switch|in|out|opening|closing|"
                    r"scheme|fund|plan|direct|regular|growth|idcw|option|instal+ment|no|of|rs|inr|total|value|cost|as|on|from|to|"
                    + _MON + r")$", re.I)


def layout_sketch(pages, limit=14):
    """The shape of the lines around the first dates: digits become 9 and every word that is not statement vocabulary becomes x's, so it can be sent to
    somebody who is to improve the reader without giving away any name, folio or amount."""
    rows = [Row(w, p) for p, page in enumerate(pages) for w in page if w]
    hits = [i for i, r in enumerate(rows) if r.dates]
    # the longest run of dated lines that are close together is the table; start two lines above it
    start = max(hits, key=lambda i: (sum(1 for k in hits if i <= k < i + 12), -i), default=0)
    out = []
    for r in rows[max(0, start - 2):start - 2 + limit if start >= 2 else limit]:
        words = [w.t if _KNOWN.match(re.sub(r"[^A-Za-z]", "", w.t) or "-") else re.sub(r"[A-Za-z]", "x", w.t) for w in r.words]
        out.append(re.sub(r"\d", "9", "  ".join(t for t in words))[:120])
    return out
