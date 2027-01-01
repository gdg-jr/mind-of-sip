"""SIP calculation logic: NAV lookup (MFApi.in), monthly backfill, redemptions,
switches, XIRR.

Vocabulary used below
- buy         : a SIP instalment (new money)
- switch_in   : money arriving from another fund via a switch (a one-time purchase)
- redeem      : units sold, money goes back to the user (cash out)
- switch_out  : units sold, money goes into another fund
"""
# Standard library + httpx (the HTTP client used to call the free MFApi.in service).
import calendar
import logging
import os
import threading
import time
import difflib
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import httpx

# Base address of the NAV data source. /search?q= finds funds, /<schemeCode> returns a fund's full NAV history.
MFAPI = "https://api.mfapi.in/mf"
log = logging.getLogger("uvicorn.error")   # the server's own log (journalctl -u sip)


# ---------------------------------------------------------------- NAV helpers
# Match a typed fund name to MFApi's best-matching scheme (the result is cached on a hosted copy).
def find_scheme(client: httpx.Client, fund_name: str):
    return _cached(("scheme", fund_name.strip().lower()), lambda: _find_scheme(client, fund_name))


def _find_scheme(client: httpx.Client, fund_name: str):
    """Free-text fund name -> best matching scheme from MFApi.in search."""
    # MFApi's search returns candidates; keep the one whose name is closest to what was typed (difflib similarity).
    r = client.get(f"{MFAPI}/search", params={"q": fund_name})
    results = r.json()
    if not results:
        return None
    return max(
        results,
        key=lambda s: difflib.SequenceMatcher(
            None, fund_name.lower(), s["schemeName"].lower()
        ).ratio(),
    )  # {"schemeCode": ..., "schemeName": ...}


# Words that mark plans other than Direct/Regular Growth. Used to push IDCW / dividend / bonus plans to the bottom of suggestions.
_OTHER_PLANS = ("idcw", "dividend", "bonus", "payout", "reinvest")


def suggest_schemes(q: str, limit: int = 10):
    """Fund-name suggestions for what is being typed: every word must appear in the scheme name,
    Direct Growth plans first (unless the words typed ask for Regular, IDCW and so on)."""
    # Tidy the typed text; suggestions start only after 3 characters.
    q = " ".join((q or "").split())
    if len(q) < 3:
        return []
    return _cached(("suggest", q.lower(), limit), lambda: _suggest(q, limit))


# Look up and rank suggestions. The full text is searched first, then fewer words, because MFApi's search is picky.
def _suggest(q: str, limit: int):
    words = q.lower().split()
    tries = list(dict.fromkeys([q] + ([" ".join(words[:2])] if len(words) > 2 else []) + ([words[0]] if len(words) > 1 else [])))
    hits = []
    with httpx.Client(timeout=15) as client:
        for t in tries:
            r = client.get(f"{MFAPI}/search", params={"q": t})
            r.raise_for_status()
            hits = [s for s in r.json() if all(w in s["schemeName"].lower() for w in words)]
            if hits:
                break
    # Did the user type words like 'regular' or 'idcw'? Then those plans are not pushed down.
    asked = lambda *keys: any(k in w for k in keys for w in words)
    want_regular = asked("regular")
    want_other = asked(*_OTHER_PLANS)
    # Sort key (smaller = earlier): Direct plans first, then non-IDCW, then Growth, then names starting with the first word, then shorter names.
    def rank(s):
        n = s["schemeName"].lower()
        return (
            0 if ("direct" in n) != want_regular else 1,                 # Direct plans first, Regular first only if asked
            0 if want_other or not any(k in n for k in _OTHER_PLANS) else 1,   # IDCW, dividend and the like last
            0 if "growth" in n else 1,
            0 if n.startswith(words[0]) else 1,
            len(n),
        )
    hits.sort(key=rank)
    return [{"schemeCode": s["schemeCode"], "schemeName": s["schemeName"]} for s in hits[:limit]]


# ---------------------------------------------------------------- the full fund list (the "Find fund name" page)
import json
import math
import re
import threading
from collections import Counter

# Fund house (institution) lookup: scheme-name prefix -> institution. The longest matching prefix wins (see _PREFIX_ORDER).
# Add a line here when a new fund house appears.
# MFApi.in lists scheme names only, not the fund house, so the institution is worked out from how the name starts.
_AMC_PREFIXES = {
    "Aditya Birla Sun Life Mutual Fund": ["aditya birla sun life", "birla sun life", "absl"],
    "Angel One Mutual Fund": ["angel one"], "Axis Mutual Fund": ["axis"], "Bajaj Finserv Mutual Fund": ["bajaj finserv"],
    "Bandhan Mutual Fund": ["bandhan", "idfc"], "Bank of India Mutual Fund": ["bank of india", "boi axa"],
    "Baroda BNP Paribas Mutual Fund": ["baroda bnp paribas", "bnp paribas", "baroda pioneer", "baroda"],
    "Canara Robeco Mutual Fund": ["canara robeco"], "Capitalmind Mutual Fund": ["capitalmind"], "DSP Mutual Fund": ["dsp"],
    "Edelweiss Mutual Fund": ["edelweiss"], "Franklin Templeton Mutual Fund": ["franklin", "templeton"],
    "Groww Mutual Fund": ["groww", "indiabulls"], "HDFC Mutual Fund": ["hdfc"], "Helios Mutual Fund": ["helios"],
    "HSBC Mutual Fund": ["hsbc"], "ICICI Prudential Mutual Fund": ["icici prudential", "icici pru"],
    "Invesco Mutual Fund": ["invesco"], "ITI Mutual Fund": ["iti"], "JM Financial Mutual Fund": ["jm financial", "jm "],
    "Jio BlackRock Mutual Fund": ["jio blackrock"], "Kotak Mutual Fund": ["kotak"], "LIC Mutual Fund": ["lic mf", "lic "],
    "Mahindra Manulife Mutual Fund": ["mahindra manulife"], "Mirae Asset Mutual Fund": ["mirae asset"],
    "Motilal Oswal Mutual Fund": ["motilal oswal"], "Navi Mutual Fund": ["navi"], "NJ Mutual Fund": ["nj "],
    "Nippon India Mutual Fund": ["nippon india", "reliance"], "Old Bridge Mutual Fund": ["old bridge"],
    "Parag Parikh Mutual Fund": ["parag parikh", "ppfas"], "PGIM India Mutual Fund": ["pgim india"],
    "Quant Mutual Fund": ["quant "], "Quantum Mutual Fund": ["quantum"], "Samco Mutual Fund": ["samco"],
    "SBI Mutual Fund": ["sbi"], "Shriram Mutual Fund": ["shriram"], "Sundaram Mutual Fund": ["sundaram"],
    "Tata Mutual Fund": ["tata"], "Taurus Mutual Fund": ["taurus"], "Trust Mutual Fund": ["trust "],
    "UTI Mutual Fund": ["uti"], "Union Mutual Fund": ["union"], "Unifi Mutual Fund": ["unifi"],
    "WhiteOak Capital Mutual Fund": ["whiteoak"], "360 ONE Mutual Fund": ["360 one", "iifl"],
    "Zerodha Mutual Fund": ["zerodha"], "Choice Mutual Fund": ["choice"],
}
# ---- V80: official website of each fund house -------------------------------------------------------------------------------------
# app/amc_sites.json holds institution -> official address (only confirmed ones). The two name systems in the app (names worked out from the
# fund name, and MFApi's own 'fund house' text of a SIP row) differ a little ('PPFAS Mutual Fund' vs 'Parag Parikh Mutual Fund'), so every
# name is reduced to a plain key (lower case, no 'mutual fund', letters and digits only) and the file lists aliases for the odd ones.
def _site_key(name: str) -> str:
    n = (name or "").lower().replace("mutual fund", " ").replace("mutual funds", " ")
    return re.sub(r"[^a-z0-9]", "", n)


def _load_sites() -> dict:
    try:
        with open(os.path.join(os.path.dirname(__file__), "amc_sites.json"), encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for name, v in raw.items():
        if name.startswith("_") or not isinstance(v, dict) or not str(v.get("url", "")).startswith("https://"):
            continue
        for n in [name] + list(v.get("aliases") or []):
            out[_site_key(n)] = v["url"]
    return out


AMC_SITES = _load_sites()      # simple key -> address; the front end asks for it once (/api/amc-sites)


def _load_site_list() -> list:
    """V82: the same file as a plain list [{name, url}] sorted by name, for the 'Official MF sites' window (one row per fund house, aliases left out)."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "amc_sites.json"), encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return []
    rows = [{"name": n, "url": v["url"]} for n, v in raw.items()
            if not n.startswith("_") and isinstance(v, dict) and str(v.get("url", "")).startswith("https://")]
    return sorted(rows, key=lambda r: r["name"].lower())


AMC_LIST = _load_site_list()


def amc_site(name: str):
    """Official address of a fund house, or None when it is not in the file."""
    return AMC_SITES.get(_site_key(name))


# Label for funds whose name matches none of the prefixes above.
OTHER_INSTITUTION = "Other (not recognised from the name)"
# Every prefix with its institution, longest first, so 'baroda bnp paribas' is tried before 'baroda'.
_PREFIX_ORDER = sorted(((p, name) for name, ps in _AMC_PREFIXES.items() for p in ps), key=lambda x: -len(x[0]))


# Work out the institution of a scheme from how its name starts.
def institution_of(scheme_name: str) -> str:
    n = scheme_name.lower().strip()
    for p, name in _PREFIX_ORDER:
        if n.startswith(p) and (p.endswith(" ") or not n[len(p):len(p) + 1].isalnum()):
            return name
    return OTHER_INSTITUTION


# True for Regular + Growth plans (the 'Regular plans' tick in Find fund name): Regular is the plan without 'Direct' in its name.
def _is_regular_growth(n: str) -> bool:
    return "growth" in n and "direct" not in n and not any(k in n for k in _OTHER_PLANS)


# True for Direct + Growth plans (the 'Direct plans' tick in Find fund name).
def _is_direct_growth(n: str) -> bool:
    return "direct" in n and "growth" in n and not any(k in n for k in _OTHER_PLANS) and "regular" not in n


def _fetch_all_schemes(client):
    """All schemes from MFApi.in. It lists them in pages, so ask page by page until nothing new comes back."""
    # 'seen' avoids duplicates, 'out' collects every fund, 'offset' is where the next page of MFApi's list starts.
    seen, out, offset = set(), [], 0
    first = True
    for _ in range(300):
        # the first request has no paging at all: if the source answers with everything, that is one call
        r = client.get(MFAPI) if first else client.get(MFAPI, params={"limit": 1000, "offset": offset})
        r.raise_for_status()
        data = r.json()
        rows = data.get("data", []) if isinstance(data, dict) else data
        done = first and len(rows) > 1000
        first = False
        # V84: a fund can come twice INSIDE one page of MFApi's answer. The old check looked at 'seen' only before the page was added, so a repeat
        # within the same page got through (the same fund, same code, listed twice in Find fund name). 'seen' is now updated row by row.
        # Codes are compared as text (119721 and "119721" are the same fund); an empty name is skipped as before.
        fresh = []
        for s in rows:
            if not (isinstance(s, dict) and s.get("schemeName")):
                continue
            key = str(s.get("schemeCode"))
            if key in seen:
                continue
            seen.add(key)
            fresh.append(s)
        if not fresh:
            break
        for s in fresh:
            name = " ".join(str(s["schemeName"]).split())
            out.append({"schemeCode": s["schemeCode"], "schemeName": name, "n": name.lower(), "inst": institution_of(name)})
        offset += len(rows)
        if done:
            break
    return out


# In-memory copy of the full fund list (kept about 6 hours), shared by all visitors; the lock stops two requests downloading it at once.
_fundlist = {"at": 0.0, "items": None}
_fundlist_lock = threading.Lock()
FUNDLIST_SECONDS = 6 * 3600


# Return the saved full list, downloading it again when it is older than FUNDLIST_SECONDS.
def load_fund_list():
    with _fundlist_lock:
        if _fundlist["items"] is not None and time.time() - _fundlist["at"] < FUNDLIST_SECONDS:
            return _fundlist["items"]
        with httpx.Client(timeout=60) as client:
            items = _fetch_all_schemes(client)
        if not items:
            raise RuntimeError("The fund list came back empty.")
        _fundlist.update(at=time.time(), items=items)
        return items


def fund_page(q: str = "", institution: str = "", direct: bool = True, page: int = 1, size: int = 20, regular: bool = False):
    """One page of the full list, with the institution choices (and how many funds each has) for the current search.
    direct / regular = the two plan ticks (Growth option only): one or both ticked keeps those plans, none ticked keeps every plan."""
    items = load_fund_list()
    words = (q or "").lower().split()
    # The plan filter: tick Direct, tick Regular, tick both, or neither (= all plans, IDCW and the rest included)
    plan_ok = lambda n: (not direct and not regular) or (direct and _is_direct_growth(n)) or (regular and _is_regular_growth(n))
    # Funds matching every typed word and the plan ticks.
    base = [i for i in items if all(w in i["n"] for w in words) and plan_ok(i["n"])]
    # How many matching funds each institution has: this feeds the Institution drop-down.
    counts = Counter(i["inst"] for i in base)
    # Apply the chosen institution, sort by name, and cut out the requested page.
    chosen = [i for i in base if not institution or i["inst"] == institution]
    chosen.sort(key=lambda i: i["n"])
    total = len(chosen)
    pages = max(1, math.ceil(total / size))
    page = min(max(1, page), pages)
    rows = chosen[(page - 1) * size: page * size]
    insts = sorted(counts.items(), key=lambda kv: (kv[0] == OTHER_INSTITUTION, kv[0].lower()))
    return {"total": total, "page": page, "pages": pages, "size": size, "all_total": len(items),
            "items": [{"schemeCode": i["schemeCode"], "schemeName": i["schemeName"], "institution": i["inst"]} for i in rows],
            "institutions": [{"name": k, "count": v} for k, v in insts]}


# Is this exactly the name of a fund in the full list? (spaces and capital letters do not matter). Used to keep invented names out of the list.
def fund_exists(name: str):
    key = " ".join((name or "").split()).lower()
    if not key:
        return None
    return next((i["schemeName"] for i in load_fund_list() if i["n"] == key), None)


# On a hosted copy, remember downloaded data for a while so many page loads do not each hit the free NAV service.
# Off (0) on your own computer, so the Refresh NAVs button always fetches fresh data.
# Cache lifetime for NAV downloads, set with the SIP_CACHE_MINUTES environment variable (see /etc/sip.env on the server).
CACHE_SECONDS = int(os.environ.get("SIP_CACHE_MINUTES", "0")) * 60
_cache: dict = {}
CATEGORY: dict = {}   # scheme code -> MFApi 'scheme_category' text, filled when a fund's NAVs are downloaded


# Return fetch() directly, or a saved copy if it is still fresh. Keeps the hosted site fast and gentle on the free API.
def _cached(key, fetch):
    if CACHE_SECONDS <= 0:
        return fetch()
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    val = fetch()
    _cache[key] = (time.time(), val)
    return val


# Download (or reuse) the whole NAV history of one scheme.
def load_navs(client: httpx.Client, scheme_code):
    return _cached(("navs", scheme_code), lambda: _load_navs(client, scheme_code))


def _load_navs(client: httpx.Client, scheme_code):
    """Full NAV history (oldest -> newest) and the fund house (institution)."""
    payload = client.get(f"{MFAPI}/{scheme_code}").json()
    navs = [
        (datetime.strptime(d["date"], "%d-%m-%Y").date(), float(d["nav"]))
        for d in payload["data"]
    ]
    navs.sort()
    meta = payload.get("meta") or {}
    fund_house = meta.get("fund_house")
    # The fund's category (e.g. "Equity Scheme - Flexi Cap Fund") decides how it is taxed (app/tax.py). Kept beside the cache, not in the
    # (navs, fund_house) pair that the rest of the code unpacks.
    CATEGORY[scheme_code] = meta.get("scheme_category") or ""
    return navs, fund_house


# ---- V96: the newest days from AMFI when MFApi.in is behind ----
# MFApi.in copies its NAVs from AMFI, the official source, and sometimes stops for days (24 Dec 2026: nothing newer for a week). MFApi stays the
# main source; AMFI is asked only for the days after MFApi's newest one, and its answer is never stored over an MFApi day. Once MFApi has
# caught up, nothing is asked. Both use the same scheme codes. Rules that keep this safe:
# - AMFI is also asked for MFApi's newest day. The two NAVs of that day must agree, otherwise the answer is not used (wrong fund, or a changed page).
# - AMFI can be slow (1 second, at times 10), so a calculation waits AMFI_WAIT seconds in all, not per fund. What comes later is kept for the next
#   calculation. After a failure AMFI is left alone for a few minutes. Whatever goes wrong, the result is simply MFApi's own NAVs.
# - One small answer per fund (about 1 KB), not AMFI's file of all funds (3 MB per day): the server has little memory.
# SIP_AMFI=0 in /etc/sip.env turns it off.
AMFI = "https://www.amfiindia.com/api/nav-history"
AMFI_ON = os.environ.get("SIP_AMFI", "1") != "0"
AMFI_WAIT = 8            # seconds one calculation waits for AMFI, all funds together
AMFI_TIMEOUT = 20        # seconds one request may take (it goes on in the background after AMFI_WAIT)
AMFI_KEEP = 15 * 60      # seconds an answer is reused; also for "no newer NAV", so a fund that publishes late is not asked at every click
AMFI_PAUSE = 5 * 60      # seconds without AMFI after a failure
AMFI_MAX_DAYS = 365      # a fund silent for longer is merged or closed, not late
IST = timezone(timedelta(hours=5, minutes=30))
_amfi: dict = {}         # scheme code -> (time of the answer, first day asked, [(date, nav)])
_amfi_jobs: dict = {}    # scheme code -> request on its way, so two users do not ask for the same fund twice
_amfi_state = {"off_until": 0.0}
_amfi_lock = threading.Lock()
_amfi_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="amfi")


def _nav_is_late(last: date, now=None):
    """True when a working day after 'last' should have a NAV by now. Funds publish in the evening, so today counts from 9 pm Indian time."""
    now = now or datetime.now(IST)
    newest_due = now.date() if now.hour >= 21 else now.date() - timedelta(days=1)
    return next_trading_day(last + timedelta(days=1))[0] <= newest_due and (now.date() - last).days <= AMFI_MAX_DAYS


def _parse_amfi(payload, last: date, last_nav: float):
    """AMFI's answer for one fund -> [(date, nav)] after 'last'. Empty when there is nothing newer or the answer cannot be trusted."""
    groups = (payload.get("data") or {}).get("nav_groups") or []   # "No records to display" comes as {"message": ...} without data
    if len(groups) != 1:
        return []
    days = {date.fromisoformat(r["date"][:10]): float(r["nav"]) for r in groups[0]["historical_records"]}
    same_day = days.get(last)
    if same_day is None or abs(same_day - last_nav) > last_nav * 0.001:
        return []
    # Liquid funds also have weekend NAVs at AMFI, which MFApi carries only now and then. Here an instalment on a weekend buys on the next
    # working day, so those are left out.
    return sorted((d, n) for d, n in days.items() if d > last and n > 0 and d.weekday() < 5)


def _ask_amfi(code, last: date, last_nav: float):
    """Runs in the background pool: ask AMFI for one fund and remember the answer."""
    try:
        if time.time() < _amfi_state["off_until"]:
            return
        with httpx.Client(timeout=AMFI_TIMEOUT) as client:
            r = client.get(AMFI, params={"query_type": "historical_period", "from_date": last.isoformat(),
                                         "to_date": datetime.now(IST).date().isoformat(), "sd_id": str(code)})
        r.raise_for_status()
        _amfi[code] = (time.time(), last, _parse_amfi(r.json(), last, last_nav))
    except Exception as ex:   # AMFI is an extra: no failure here may ever stop a calculation
        _amfi_state["off_until"] = time.time() + AMFI_PAUSE
        log.warning("AMFI not used for %d minutes: %s", AMFI_PAUSE // 60, type(ex).__name__)
    finally:
        with _amfi_lock:
            _amfi_jobs.pop(code, None)


def load_navs_many(client: httpx.Client, codes):
    """{scheme code: (navs, fund house)} with the days missing at MFApi added from AMFI, and the set of codes that got such days."""
    base = {c: load_navs(client, c) for c in dict.fromkeys(codes)}
    late = [c for c, (navs, _) in base.items() if AMFI_ON and navs and _nav_is_late(navs[-1][0])]
    jobs = []
    for c in late:
        last, last_nav = base[c][0][-1]
        hit = _amfi.get(c)
        # An answer that started at an older day is still good: days MFApi has by now are dropped below.
        if (hit and hit[1] <= last and time.time() - hit[0] < AMFI_KEEP) or time.time() < _amfi_state["off_until"]:
            continue
        with _amfi_lock:
            if c not in _amfi_jobs:
                _amfi_jobs[c] = _amfi_pool.submit(_ask_amfi, c, last, last_nav)
            jobs.append(_amfi_jobs[c])
    if jobs:
        wait(jobs, timeout=AMFI_WAIT)
    filled = set()
    for c in late:
        navs, house = base[c]
        newer = [x for x in _amfi.get(c, (0, None, []))[2] if x[0] > navs[-1][0]]
        if newer:
            base[c] = (navs + newer, house)   # a new list: the one in the cache stays as MFApi sent it
            filled.add(c)
    return base, filled


# Binary search in the sorted NAV list. Used for redemptions, switches and month-end values.
def nav_on_or_before(navs, target: date):
    """NAV on target date, or previous business day's NAV if none published."""
    lo, hi = 0, len(navs)
    while lo < hi:
        mid = (lo + hi) // 2
        if navs[mid][0] <= target:
            lo = mid + 1
        else:
            hi = mid
    return navs[lo - 1] if lo > 0 else None


# Binary search for the first NAV at or after a date. Used for SIP buys: a weekend or holiday instalment buys on the next working day.
def nav_on_or_after(navs, target: date):
    """First NAV on or after target: the next working day when target is a weekend or holiday.
    None when that day has not come yet (no NAV published after target)."""
    lo, hi = 0, len(navs)
    while lo < hi:
        mid = (lo + hi) // 2
        if navs[mid][0] < target:
            lo = mid + 1
        else:
            hi = mid
    return navs[lo] if lo < len(navs) else None


# Date helpers.
# ---------------------------------------------------------------- dates
def parse_end_date(value) -> Optional[date]:
    """Dates from the form/Excel. Blank means 'no date' (e.g. SIP still running)."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


# Last calendar day of a month.
def month_end(y, m):
    return date(y, m, calendar.monthrange(y, m)[1])


# Market holidays come from app/holidays.json. A year missing from the file means only weekends count as closed.
# ---- market holidays (app/holidays.json)
_HOL = {"mtime": None, "data": {}}


def holiday_data():
    """The holiday file, re-read when it changes. {year: {"official", "source", "holidays": [{"date", "name"}]}}"""
    import json
    from pathlib import Path
    # The file is re-read automatically whenever it changes, so adding a year needs no restart.
    f = Path(__file__).parent / "holidays.json"
    try:
        m = f.stat().st_mtime
        if _HOL["mtime"] != m:
            _HOL["data"] = json.loads(f.read_text(encoding="utf-8")).get("years", {})
            _HOL["mtime"] = m
    except (OSError, ValueError):
        pass
    return _HOL["data"]


def holiday_name(d):
    """The name of the market holiday on this date, or None."""
    # Holidays of that year (None if the year is not in the file).
    y = holiday_data().get(str(d.year))
    if not y:
        return None
    iso = d.isoformat()
    for h in y["holidays"]:
        if h["date"] == iso:
            return h["name"]
    return None


def next_trading_day(d):
    """d itself if markets are open, otherwise the next day they are, plus why it moved (None, or a text)."""
    # 'why' remembers the first reason the date moved (a weekend or the holiday's name) for the SIP Info note.
    why = None
    while True:
        if d.weekday() >= 5:
            why = why or "a weekend"
        elif holiday_name(d):
            why = why or holiday_name(d)
        else:
            return d, why
        d += timedelta(days=1)


def month_dates(start_year, start_month, day_of_month, today=None, end_date=None):
    """Monthly investment dates from the start month up to today, or up to the
    end date if the SIP was stopped (end_date=None means still running)."""
    today = today or date.today()
    # Last date to generate: today, or the end date if the SIP was stopped earlier.
    last = min(today, end_date) if end_date else today
    y, m = int(start_year), int(start_month)
    out = []
    while (y, m) <= (last.year, last.month):
        # A SIP on the 31st falls on the last day of shorter months.
        day = min(int(day_of_month), calendar.monthrange(y, m)[1])
        d = date(y, m, day)
        if d <= last:
            out.append(d)
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


# XIRR: the yearly return worked out from exact dates and amounts.
# ---------------------------------------------------------------- XIRR
def xirr(cashflows):
    """cashflows: (date, amount, ...) tuples. Money in negative, money out positive."""
    cashflows = sorted(((c[0], c[1]) for c in cashflows), key=lambda c: c[0])
    if len(cashflows) < 2:
        return None
    t0 = cashflows[0][0]

    # Net present value of all cash flows at a yearly rate. XIRR is the rate where this is zero.
    def npv(rate):
        return sum(a / (1 + rate) ** ((d - t0).days / 365.0) for d, a in cashflows)

    # Search between -99% and +1000% a year. If both ends have the same sign there is no answer (None).
    lo, hi = -0.99, 10.0
    try:
        f_lo, f_hi = npv(lo), npv(hi)
    except ZeroDivisionError:
        return None
    if f_lo * f_hi > 0:
        return None
    # Bisection: halve the range 200 times, far more precision than needed.
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


# One list entry: its transactions, totals and status.
# ---------------------------------------------------------------- one entry
def build_timeline(events, navs, today):
    """Month by month: money put in (new money only) and total worth = value of
    units held + cash already taken out. Switches move value between funds
    without changing either line, so the gap is always the profit or loss."""
    if not events:
        return []
    # Walk month by month from the first transaction to this month.
    first = min(ev["_d"] for ev in events)
    out, (y, m) = [], (first.year, first.month)
    while (y, m) <= (today.year, today.month):
        # Each month is valued on its last day (or today for the current month).
        eval_date = min(month_end(y, m), today)
        done = [ev for ev in events if ev["_d"] <= eval_date]
        units = sum(ev["_u"] for ev in done)
        cash = sum(ev["amount"] for ev in done if ev["type"] == "redeem")
        new_money = sum(ev["amount"] for ev in done if ev["type"] == "buy")
        # Two points of view are kept. For an institution, a switch between its own funds is not new money (the '_ext' flag marks switches that cross institutions).
        # For one fund, every switch is real money moving in or out.
        # institution view: a switch is money in / out of that fund house
        money_in = new_money + sum(ev["amount"] for ev in done
                                   if ev["type"] == "switch_in" and ev.get("_ext"))
        sw_out = sum(ev["amount"] for ev in done
                     if ev["type"] == "switch_out" and ev.get("_ext"))
        hit = nav_on_or_before(navs, eval_date)
        held = units * hit[1] if hit else 0.0
        # single-fund view: every switch is real money moving in or out of that fund
        all_in = new_money + sum(ev["amount"] for ev in done if ev["type"] == "switch_in")
        all_out = sum(ev["amount"] for ev in done if ev["type"] == "switch_out")
        out.append(
            {"month": f"{y:04d}-{m:02d}", "invested": new_money, "value": held + cash,
             "money_in": money_in, "worth": held + cash + sw_out, "allocated": money_in - sw_out,
             "fund_in": all_in, "fund_worth": held + cash + all_out}
        )
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def add_months(d, n):
    """d plus n months; the day is clamped to the end of a shorter month."""
    # Month arithmetic through a running month count, so the year rolls over correctly.
    total = d.month - 1 + n
    y, m = d.year + total // 12, total % 12 + 1
    return date(y, m, min(d.day, month_end(y, m).day))


def parse_pauses(e):
    """[(paused_from, resume_on or None)]: installments dated from paused_from up to (not including)
    resume_on are skipped; resume_on None = paused until the user resumes it."""
    out = []
    for p in e.get("pauses") or []:
        start = parse_end_date(p.get("paused_from"))
        if start:
            out.append((start, parse_end_date(p.get("resume_on"))))
    return out


# True if date d falls inside any pause (from its start date up to, not including, its resume date).
def paused_on(pauses, d):
    return any(a <= d and (b is None or d < b) for a, b in pauses)


# The windows shown in Performance: 1 day, 1 week, 1 month, 6 months, 1 year.
PERIODS = ("d1", "w1", "m1", "m6", "y1")


def performance(events, navs):
    """How the holding moved over the last day / week / month / 6 months / year (counted back from the latest NAV).
    gain = value now - value at the start - money put in during the period + money taken out,
    so buying or selling does not look like a gain or loss."""
    # The newest NAV; every period is counted back from it.
    latest_date, latest_nav = navs[-1]
    starts = {"d1": navs[-2][0] if len(navs) > 1 else None,
              "w1": latest_date - timedelta(days=7),
              "m1": add_months(latest_date, -1),
              "m6": add_months(latest_date, -6),
              "y1": add_months(latest_date, -12)}
    value_end = sum(ev["_u"] for ev in events) * latest_nav
    out = {}
    for key, start in starts.items():
        if start is None:
            out[key] = None
            continue
        hit = nav_on_or_before(navs, start)
        units_start = sum(ev["_u"] for ev in events if ev["_d"] <= start)
        value_start = units_start * hit[1] if hit else 0.0
        bought = sum(ev["amount"] for ev in events if ev["_d"] > start and ev["_u"] > 0)
        sold = sum(ev["amount"] for ev in events if ev["_d"] > start and ev["_u"] < 0)
        out[key] = {"start_date": start.isoformat(), "start_nav": hit[1] if hit else None,
                    "value_start": value_start, "bought": bought,
                    "gain": value_end - value_start - bought + sold}
    return out


# Add up the performance of several rows (used for institution, fund and portfolio totals).
def sum_performance(items):
    """Add up the performance of several rows (their gains and bases simply add)."""
    out = {}
    for key in PERIODS:
        parts = [p[key] for p in items if p and p.get(key)]
        out[key] = None if not parts else {
            "start_date": parts[0]["start_date"], "start_nav": parts[0]["start_nav"],
            "value_start": sum(x["value_start"] for x in parts), "bought": sum(x["bought"] for x in parts),
            "gain": sum(x["gain"] for x in parts)}
    return out


def finish_performance(perf, latest_nav=None):
    """Round, and add the percentages (nav_pct only for a single fund)."""
    for p in perf.values():
        if not p:
            continue
        base = p["value_start"] + p["bought"]
        p["pct"] = round(p["gain"] / base * 100, 2) if base > 1e-9 else None
        p["nav_pct"] = round((latest_nav / p["start_nav"] - 1) * 100, 2) if latest_nav and p["start_nav"] else None
        for k in ("value_start", "bought", "gain"):
            p[k] = round(p[k], 2)
    return perf


def calculate_entry(e, by_id, today):
    """Events (buys, redemptions, switches) and totals for one entry.
    e carries _scheme/_navs/_house. A switch hands its proceeds to the target
    entry through target['_proceeds']."""
    scheme, navs = e["_scheme"], e["_navs"]
    end_date = parse_end_date(e.get("end_date"))
    lumpsum = e.get("kind") == "lumpsum"
    pauses = parse_pauses(e)
    events = []

    # Step 1: list every purchase. A lump sum (switch-in) is one buy; a SIP is one buy per month, skipping paused months.
    # ---- purchases
    if lumpsum:
        y, m = int(e["start_year"]), int(e["start_month"])
        d = date(y, m, min(int(e["day_of_month"]), calendar.monthrange(y, m)[1]))   # day 31 in a 30-day month means the last day
        switched = bool(e.get("switched_from"))
        amt = e.get("_proceeds") if switched else e.get("amount")
        buys = [(d, float(amt), switched, d)] if amt and d <= today else []
    else:
        amount = float(e["amount"])
        # "moves" = date changes the user made to single instalments in the Transactions table: {scheduled date: new date}.
        # The key is the date the schedule produced (before any weekend / holiday shift), so the change survives a refresh.
        moves = e.get("moves") or {}
        buys = []
        for d in month_dates(e["start_year"], e["start_month"], e["day_of_month"], today, end_date):
            if paused_on(pauses, d):             # no installment while the SIP is paused
                continue
            nd = parse_end_date(moves.get(d.isoformat()))
            if nd is not None and nd != d:
                if nd > today:
                    continue                      # moved to a day that has not come yet: not bought yet
                buys.append((nd, amount, False, d))   # (date to buy on, amount, internal, scheduled date)
            else:
                buys.append((d, amount, False, d))
    # V90: Top-ups. A top-up is a one-time extra investment into this SIP's fund on a date the person chose ({date, amount} in e["topups"]).
    # It is bought like a lumpsum (next working day's NAV, ignored while not yet reached) but belongs to this row: it counts as money put in
    # (invested / gain / XIRR), is NOT an instalment (not counted in total_sips, not affected by pauses or date moves) and is labelled "Top-up".
    if not lumpsum:
        for t in e.get("topups") or []:
            td, ta = parse_end_date(t.get("date")), t.get("amount")
            if td is not None and ta and float(ta) > 0 and td <= today:
                buys.append((td, float(ta), False, td, True))
    # Institution of an entry: the fund house from MFApi, or the first word of the scheme name if that is missing.
    inst_of = lambda x: x["_house"] or x["_scheme"]["schemeName"].split()[0]
    own_inst = inst_of(e)
    src = by_id.get(e.get("switched_from"))
    # a switch within the same institution is not money entering or leaving it
    switch_in_external = bool(src) and "_error" not in src and inst_of(src) != own_inst
    # Step 2: turn each purchase into units at the right NAV. 'internal' = money that arrived by a switch.
    for b in buys:
        d, amt, internal, scheduled = b[:4]
        is_topup = len(b) > 4          # the fifth item marks a top-up (see above)
        moved = scheduled != d and not internal      # the user moved this instalment to another day
        if internal:                       # a switch-in follows the redemption's date and NAV rule
            hit = nav_on_or_before(navs, d)
        else:                              # SIP / lump sum on a weekend or holiday happens on the next working day
            hit = nav_on_or_after(navs, d)
            if hit is not None:
                d = hit[0]
        if hit is None:
            continue                       # that working day has not come yet
        nd, nav = hit
        # Units are rounded to 4 decimals, like real statements.
        units = round(amt / nav, 4)
        # "lump" marks the one-time buy of a Lumpsum line, so screens and reports can call it "Lumpsum" instead of "Buy"
        events.append({"type": "switch_in" if internal else "buy", "lump": bool(lumpsum), "topup": is_topup, "date": d.isoformat(),
                       "scheduled": scheduled.isoformat() if scheduled != d else None,
                       "moved": moved,        # True = the date was changed by hand (shown as "moved from ..." instead of "due ...")
                       "nav_date": nd.isoformat(), "amount": round(amt, 2), "nav": nav,
                       "units": units, "_u": units, "_d": d, "_ext": switch_in_external,
                       "_peer": src["id"] if (internal and src) else None})

    # Step 3: apply redemptions and switches in date order. A switch hands its proceeds to the target entry (target['_proceeds']).
    # ---- redemptions / switches, oldest first
    for r in sorted(e.get("redemptions") or [], key=lambda r: str(r.get("date"))):
        d = parse_end_date(r.get("date"))
        if not d or d > today:
            continue
        hit = nav_on_or_before(navs, d)
        if hit is None:
            continue
        nd, nav = hit
        # Units held on that day; if none are held there is nothing to sell.
        held = sum(ev["_u"] for ev in events if ev["_d"] <= d)
        if held <= 1e-6:
            continue  # nothing to sell on that day
        want = r.get("amount")
        # No amount given = sell everything; otherwise sell the rupee amount, but never more than is held.
        units = held if want is None else min(float(want) / nav, held)
        units = round(units, 4)
        proceeds = units * nav
        target = by_id.get(r.get("switch_to"))
        is_switch = bool(target) and "_error" not in target
        if is_switch:
            target["_proceeds"] = (target.get("_proceeds") or 0.0) + proceeds
        events.append({"type": "switch_out" if is_switch else "redeem", "date": d.isoformat(),
                       "nav_date": nd.isoformat(), "amount": round(proceeds, 2), "nav": nav,
                       "units": -units, "_u": -units, "_d": d,
                       "_ext": is_switch and inst_of(target) != own_inst,
                       "_peer": target["id"] if is_switch else None})

    # Chronological order; on the same day buys come before sells.
    events.sort(key=lambda ev: (ev["_d"], 0 if ev["_u"] > 0 else 1))

    def total(*types):
        return sum(ev["amount"] for ev in events if ev["type"] in types)

    # Step 4: totals. new_money = SIP money put in; switched_in / switched_out = money moved between funds; cash_out = redemptions.
    new_money, switched_in = total("buy"), total("switch_in")
    cash_out, switched_out = total("redeem"), total("switch_out")
    units_left = round(sum(ev["_u"] for ev in events), 4)
    latest_date, latest_nav = navs[-1]
    current_value = units_left * latest_nav
    # Profit = worth now + cash already taken out + switched out - everything put in.
    gain = current_value + cash_out + switched_out - new_money - switched_in

    # Cash flows for XIRR: money in is negative; money out and today's value are positive.
    # (date, amount, internal): internal flows are switches between your own funds
    flows = [(ev["_d"], -ev["amount"] if ev["_u"] > 0 else ev["amount"],
              ev["type"] in ("switch_in", "switch_out")) for ev in events]
    flows.append((latest_date, current_value, False))
    x = xirr(flows)

    # Step 5: the status label shown in the lists.
    had_redemption = any(ev["_u"] < 0 for ev in events)
    if units_left <= 1e-4 and had_redemption:
        status = "Fully redeemed"
    elif lumpsum:
        status = "One-time"
    elif end_date and end_date < today:
        status = "Stopped"
    elif paused_on(pauses, today):
        status = "Paused"
    else:
        status = "Active"
    now_paused = [p for p in pauses if paused_on([p], today)]
    pause_from = max((a for a, _ in now_paused), default=None)
    pause_to = next((b for a, b in now_paused if a == pause_from), None)

    # Step 6: SIP Info fields (first / last / next SIP date and the instalment counts).
    institution = e["_house"] or scheme["schemeName"].split()[0]
    # a running SIP: not a one-time buy, and no end date in the past
    stopped = bool(end_date and end_date < today)
    active_sip = (not lumpsum) and not stopped and not now_paused
    # ---- SIP info: previous / next SIP date for a running SIP, and the instalment count
    sip_buys = [ev for ev in events if ev["type"] == "buy" and not ev.get("topup")]   # instalments only; top-ups are not instalments
    prev_sip = next_sip = next_due = planned = next_why = first_sip = None
    if not lumpsum and sip_buys:      # first and last instalment made, for running and dormant SIPs alike
        first_sip, prev_sip = sip_buys[0]["date"], sip_buys[-1]["date"]
    if active_sip:
        done = {ev["scheduled"] or ev["date"] for ev in sip_buys}
        for d in month_dates(e["start_year"], e["start_month"], e["day_of_month"], today + timedelta(days=500), end_date):
            # a due date from the last few days whose NAV has not been published yet still counts as next
            if d >= today - timedelta(days=5) and not paused_on(pauses, d) and d.isoformat() not in done:
                next_due = d
                break
        if next_due:
            next_sip, next_why = next_trading_day(next_due)   # skips weekends and listed market holidays
    if not lumpsum and end_date and end_date >= today:      # a fixed end: how many instalments in all
        planned = sum(1 for d in month_dates(e["start_year"], e["start_month"], e["day_of_month"], end_date, end_date)
                      if not paused_on(pauses, d))
    return {
        # The result row sent to the page. Keys starting with '_' are private working data, removed before the answer leaves (see run()).
        "id": e["id"],
        "kind": e.get("kind", "sip"),
        "is_switch_in": bool(e.get("switched_from")),     # a one-time row is either a Switch-in (true) or a plain Lumpsum (false)
        "first_sip_date": first_sip,
        "last_sip_date": prev_sip,
        "next_sip_date": next_sip.isoformat() if next_sip else None,
        "next_sip_due": next_due.isoformat() if next_due else None,
        "next_sip_why": next_why,
        "total_sips": None if lumpsum else len(sip_buys),
        "planned_sips": planned,
        "fund_input": e["fund_name"],
        "matched_fund": scheme["schemeName"],
        "scheme_code": scheme["schemeCode"],
        "institution": institution,
        "status": status,
        "active_sip": active_sip,
        "paused": status == "Paused" or (bool(now_paused) and not lumpsum and not stopped),
        "pause_from": pause_from.isoformat() if pause_from else None,
        "pause_to": pause_to.isoformat() if pause_to else None,
        "end_date": end_date.isoformat() if end_date else None,
        "sip_amount": None if lumpsum else float(e["amount"]),
        "installments": sum(1 for ev in events if ev["_u"] > 0),
        "invested": round(new_money + switched_in, 2),      # money in
        "switched_in": round(switched_in, 2),
        "redeemed": round(cash_out + switched_out, 2),      # money out
        "switched_out": round(switched_out, 2),
        "units": units_left,
        "latest_nav": latest_nav,
        "latest_nav_date": latest_date.isoformat(),
        "current_value": round(current_value, 2),
        "gain": round(gain, 2),
        "xirr_pct": None if x is None else round(x * 100, 2),
        "records": [{**{k: v for k, v in ev.items() if not k.startswith("_")}, "peer_id": ev.get("_peer"), "entry_id": e["id"]}
                    for ev in events],
        "_flows": flows,
        "_perf": performance(events, navs),
        "_timeline": build_timeline(events, navs, today),
    }


# Totals: whole portfolio, per institution, per fund.
# ---------------------------------------------------------------- aggregates
# Fraction -> percentage with 2 decimals (None stays None).
def pct(x):
    return None if x is None else round(x * 100, 2)


def combine(results):
    """Whole-portfolio numbers. Money moved between your own funds by a switch
    is not new money and not cash out, so it is left out of both."""
    new_money = sum(r["invested"] - r["switched_in"] for r in results)
    cash_out = sum(r["redeemed"] - r["switched_out"] for r in results)
    value = sum(r["current_value"] for r in results)
    # Portfolio XIRR ignores switches between your own funds (the flag f[2]).
    flows = [f for r in results for f in r["_flows"] if not f[2]]
    return {
        "invested": round(new_money, 2),
        "redeemed": round(cash_out, 2),
        # V89: the three columns of the Results tables. Here "redeemed" is already cash only (switches are left out of the combined view),
        # so it is also the Withdrawn figure; Switch in / Switch out are the money moved between your own funds.
        "cash_redeemed": round(cash_out, 2),
        "switched_in": round(sum(r["switched_in"] for r in results), 2),
        "switched_out": round(sum(r["switched_out"] for r in results), 2),
        "current_value": round(value, 2),
        "gain": round(value + cash_out - new_money, 2),
        "xirr_pct": pct(xirr(flows)),
        "switched": round(sum(r["switched_out"] for r in results), 2),
    }


# Month-by-month invested vs value for the whole portfolio (the line chart).
def combined_timeline(results):
    months = {}
    for r in results:
        for p in r["_timeline"]:
            row = months.setdefault(p["month"], [0.0, 0.0])
            row[0] += p["invested"]
            row[1] += p["value"]
    return [
        {"month": k, "invested": round(v[0], 2), "value": round(v[1], 2),
         "gain": round(v[1] - v[0], 2)}
        for k, v in sorted(months.items())
    ]


def institution_timelines(results):
    """Month-by-month series per institution. invested = money in (incl. switches in),
    value = holdings + everything taken out, so the gap is that institution's profit or loss."""
    groups = {}
    for r in results:
        months = groups.setdefault(r["institution"], {})
        for p in r["_timeline"]:
            row = months.setdefault(p["month"], [0.0, 0.0, 0.0])
            row[0] += p["money_in"]
            row[1] += p["worth"]
            row[2] += p["allocated"]
    return {
        inst: [{"month": k, "invested": round(v[0], 2), "value": round(v[1], 2),
                "allocated": round(max(0.0, v[2]), 2), "gain": round(v[1] - v[0], 2)}
               for k, v in sorted(months.items())]
        for inst, months in sorted(groups.items())
    }


def fund_timelines(results):
    """Same idea per distinct fund, where a switch counts as money in/out of that fund."""
    groups = {}
    for r in results:
        months = groups.setdefault(r["matched_fund"], {})
        for p in r["_timeline"]:
            row = months.setdefault(p["month"], [0.0, 0.0])
            row[0] += p["fund_in"]
            row[1] += p["fund_worth"]
    return {
        fund: [{"month": k, "invested": round(v[0], 2), "value": round(v[1], 2),
                "gain": round(v[1] - v[0], 2)} for k, v in sorted(months.items())]
        for fund, months in sorted(groups.items())
    }


# One summary row per institution (Results tab, institution view).
def by_institution(results):
    groups = {}
    for r in results:
        g = groups.setdefault(
            r["institution"],
            {"institution": r["institution"], "invested": 0.0, "redeemed": 0.0,
             "current_value": 0.0, "switched_out": 0.0, "switched_in": 0.0, "sips": 0,
             "active_sips": 0, "monthly_total": 0.0, "_cf": [], "_perf": []},
        )
        g["invested"] += r["invested"]
        g["redeemed"] += r["redeemed"]
        g["switched_out"] += r["switched_out"]
        g["switched_in"] += r["switched_in"]
        g["current_value"] += r["current_value"]
        g["sips"] += 1
        g["active_sips"] += 1 if r["active_sip"] else 0
        g["monthly_total"] += r["sip_amount"] if r["active_sip"] else 0
        g["_cf"].extend(r["_flows"])
        g["_perf"].append(r["_perf"])
    for g in groups.values():
        # money allocated here: money in, minus what was switched to other funds
        g["net_invested"] = max(0.0, g["invested"] - g["switched_out"])
    total = sum(g["net_invested"] for g in groups.values()) or 1
    out = []
    for g in groups.values():
        x = xirr(g.pop("_cf"))
        out.append({
            "institution": g["institution"], "sips": g["sips"], "active_sips": g["active_sips"],
            "monthly_total": round(g["monthly_total"], 2),
            "performance": finish_performance(sum_performance(g["_perf"])),
            "invested": round(g["invested"], 2), "redeemed": round(g["redeemed"], 2),
            # "redeemed" above is everything taken out; split it into its three parts
            "cash_redeemed": round(g["redeemed"] - g["switched_out"], 2),
            "switched_in": round(g["switched_in"], 2),
            "switched_out": round(g["switched_out"], 2),
            "net_invested": round(g["net_invested"], 2),
            "current_value": round(g["current_value"], 2),
            "gain": round(g["current_value"] + g["redeemed"] - g["invested"], 2),
            "share_pct": round(g["net_invested"] / total * 100, 1),
            "xirr_pct": pct(x),
        })
    # active first, then by institution name (the charts re-sort themselves by size)
    return sorted(out, key=lambda g: (g["active_sips"] == 0, g["institution"].lower()))


def row_order(results):
    """Default order of SIP rows everywhere: active SIPs first, then by fund name."""
    return sorted(results, key=lambda r: ("error" in r, not r.get("active_sip"),
                                          (r.get("matched_fund") or r.get("fund_input") or "").lower(),
                                          r["row"]))


def by_fund(results):
    """One row per distinct fund (all SIP rows / switch-ins of that fund together).
    From a single fund's point of view a switch is real money in or out."""
    groups = {}
    for r in results:
        g = groups.setdefault(r["scheme_code"], {
            "fund": r["matched_fund"], "scheme_code": r["scheme_code"],
            "institution": r["institution"], "rows": [], "_cf": [], "_perf": [],
            "invested": 0.0, "switched_in": 0.0, "redeemed": 0.0, "switched_out": 0.0,
            "units": 0.0, "current_value": 0.0, "gain": 0.0, "records": [],
            "active_sips": 0, "monthly_total": 0.0, "installments": 0})
        g["rows"].append(r["row"])
        for k in ("invested", "switched_in", "redeemed", "switched_out", "units",
                  "current_value", "gain", "installments"):
            g[k] += r[k]
        g["active_sips"] += 1 if r["active_sip"] else 0
        g["monthly_total"] += r["sip_amount"] if r["active_sip"] else 0
        g["_cf"].extend(r["_flows"])
        g["_perf"].append(r["_perf"])
        g["latest_nav"], g["latest_nav_date"] = r["latest_nav"], r["latest_nav_date"]
        g["records"].extend({**rec, "row": r["row"]} for rec in r["records"])
    out = []
    for g in groups.values():
        g["performance"] = finish_performance(sum_performance(g.pop("_perf")), g["latest_nav"])
        x = xirr(g.pop("_cf"))
        g["records"].sort(key=lambda rec: (rec["date"], rec["row"]))
        for k in ("invested", "switched_in", "redeemed", "switched_out", "current_value", "gain"):
            g[k] = round(g[k], 2)
        g["units"] = round(g["units"], 4)
        g["monthly_total"] = round(g["monthly_total"], 2)
        g["xirr_pct"] = pct(x)
        out.append(g)
    return sorted(out, key=lambda g: (g["active_sips"] == 0, g["fund"].lower()))   # active first


# Entry point, called by /api/calculate.
# ---------------------------------------------------------------- entry point
def run(entries, client=None, today=None):
    """Calculate all entries. Returns combined totals, per-entry results and chart data."""
    today = today or date.today()
    client = client or httpx.Client(timeout=30)
    for i, e in enumerate(entries):
        e["id"] = e.get("id") or f"e{i}"
    # Look-up by id: switches refer to other entries by id.
    by_id = {e["id"]: e for e in entries}

    # Step A: match every fund name to a scheme and download its NAVs once, even if several rows use the same fund.
    scheme_cache = {}
    for e in entries:  # match fund + load NAVs (cached: the same fund is often repeated)
        key = e["fund_name"].strip().lower()
        if key not in scheme_cache:
            scheme_cache[key] = find_scheme(client, e["fund_name"])
        scheme = scheme_cache[key]
        if scheme is None:
            e["_error"] = "No matching fund found"
            continue
        e["_scheme"] = scheme
    # V96: all funds together, so that the wait for AMFI (only when MFApi is behind) is one short wait and not one per fund.
    nav_cache, from_amfi = load_navs_many(client, [e["_scheme"]["schemeCode"] for e in entries if "_scheme" in e])
    for e in entries:
        if "_scheme" in e:
            e["_navs"], e["_house"] = nav_cache[e["_scheme"]["schemeCode"]]

    done = {}

    # Step B: calculate each entry. A switch-in depends on the entry it came from, so the source is calculated first (build() calls itself; 'done' stops loops).
    def build(e):
        if e["id"] in done:
            return
        done[e["id"]] = None  # in progress (guards against loops)
        src = by_id.get(e.get("switched_from"))
        if src is not None and "_error" not in src:
            build(src)  # the source decides how much arrives here
        done[e["id"]] = None if "_error" in e else calculate_entry(e, by_id, today)

    for e in entries:
        build(e)

    results = []
    for n, e in enumerate(entries, start=1):
        if "_error" in e:
            results.append({"id": e["id"], "row": n, "fund_input": e["fund_name"], "error": e["_error"]})
        else:
            done[e["id"]]["row"] = n          # position in your list (the # column)
            results.append(done[e["id"]])
    # Step C: put names on the other side of each switch (which fund the money came from or went to).
    # name the other side of every switch: which fund the money came from / went to
    for r in results:
        for rec in r.get("records", []):
            peer = done.get(rec.get("peer_id"))   # peer_id stays in the record: the page needs it to move both sides of a switch (Edit date)
            rec["peer_row"] = peer["row"] if peer else None
            rec["peer_fund"] = peer["matched_fund"] if peer else None
    # Step D: build the aggregates. Rows with errors (fund not found) are shown but left out of the totals.
    ok = [r for r in results if "error" not in r]
    out = {
        "combined": combine(ok) if ok else None,
        "timeline": combined_timeline(ok) if ok else [],
        "institutions": by_institution(ok) if ok else [],
        "funds": by_fund(ok) if ok else [],
        "institution_timelines": institution_timelines(ok) if ok else {},
        "fund_timelines": fund_timelines(ok) if ok else {},
        "sips": row_order(results),
        "performance": finish_performance(sum_performance([r["_perf"] for r in ok])) if ok else None,
        # when the NAVs were fetched, how recent the newest one is, and where they come from
        "as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "latest_nav_date": max((r["latest_nav_date"] for r in ok if r.get("latest_nav_date")), default=None),
        # The name is also printed in the Excel and PDF reports. amfi_funds: how many funds have their newest days from AMFI (V96).
        "source": {"name": "MFApi.in" + (" (newest days from AMFI)" if from_amfi else ""), "url": "https://www.mfapi.in/", "amfi_funds": len(from_amfi)},
    }
    if out["combined"]:
        live = [r for r in ok if r["active_sip"]]
        out["combined"]["active_sips"] = len(live)
        out["combined"]["monthly_total"] = round(sum(r["sip_amount"] for r in live), 2)
    for r in ok:
        # Remove the private working data so it is not sent to the browser.
        r.pop("_flows", None)
        r.pop("_timeline", None)
        r.pop("_perf", None)
    return out
