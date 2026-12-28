"""V91 importer, part 2: turn plain transactions into the rows this app works with.

Input : the list made by imp_read (date, scheme, kind = sip | purchase | redeem | switch_in | switch_out, amount, nav, units).
Output: rows in the same shape as the SIPs list (kind sip / lumpsum, start year / month / day, amount, end date, pauses, top-ups,
        redemptions, switches), each with plain-language NOTES that tell the user what was concluded and what to check.

The rules (each one was needed by a real statement):
  1. AMOUNTS.  Since July 2020 a purchase shows the money AFTER stamp duty (0.005 %): a 1,000 SIP reads 999.95, a 35,000 switch 34,998.25.
     Such amounts are put back to the whole number. Other decimals in a SIP amount are rounded to a whole number as well.
  2. SIPS vs LUMPSUMS.  Rows labelled SIP are SIP instalments. If a fund has NO label at all but a steady monthly pattern of 4 or more
     purchases, that pattern is a SIP. Every other purchase is a Lumpsum, or a Top-up when a SIP of that fund was running that day.
  3. SEVERAL SIPS IN ONE FUND.  Instalments are dealt out one by one, oldest first: an instalment joins the series whose last instalment was
     about a month earlier and fell on a nearby day of the month. A second instalment in the same month starts a second series. Two SIPs
     of the same amount on the same day are therefore found because the file has TWO rows that month; identical rows are never dropped.
  4. THE SIP DAY.  Statements show the day the units were allotted, which can be a few days after the SIP day (weekends, holidays, fund-of-fund lag),
     and a month-end SIP lands on the 1st or 2nd when the 30th is a weekend. So the day is not the commonest date: it is the earliest of the
     frequent dates, and a month-end cluster means "day 30". Each instalment is matched to the NEAREST scheduled date, not to a calendar month.
  5. PAUSES.  A scheduled month with no instalment becomes a pause (one pause for a run of missed months). The same month missed in several
     funds is pointed out, because that is usually a bank or mandate problem rather than a decision.
  6. STOP / ONGOING.  If the next instalment is not yet 10 days overdue the SIP is ongoing. Otherwise it is stopped on its last instalment.
  7. AMOUNT CHANGES.  A short run of another amount that goes back to the old one (975 for 4 months, then 1,000 again) is one-off and is imported
     at the usual amount, with a note. A lasting change (1,000, then 2,000 for good) becomes two rows: the old one stops, the new one starts.
  8. REDEMPTIONS go on the oldest row of that fund that had started. A SWITCH OUT and a SWITCH IN on the same day (about the same money, two
     different schemes) are joined: a switch on the source row and a Switch-in row for the target fund.
Nothing here is certain, so every conclusion carries a note and the review page lets the user change it before anything is added.
"""
import calendar
from collections import Counter
from datetime import date, timedelta

STAMP = 0.00005          # stamp duty on purchases since 1 July 2020 (0.005 %)
CYCLE_MIN_DAYS = 21      # two instalments of one series are at least this many days apart
ROW_DAY_TOL = 7          # how far (in days of the month) an instalment may be from its series
GRACE_DAYS = 10          # an instalment this late is still "ongoing"


def mdays(y, m):
    return calendar.monthrange(y, m)[1]


def anchor_date(y, m, day):
    """The scheduled date in month (y, m): the SIP day, or the last day of a shorter month."""
    return date(y, m, min(day, mdays(y, m)))


def add_months(d, n):
    t = d.month - 1 + n
    y, m = d.year + t // 12, t % 12 + 1
    return date(y, m, min(d.day, mdays(y, m)))


def iso(d):
    return d.isoformat()


def whole(a):
    """(amount, stamp_adjusted). 999.95 -> (1000, True) because 1000 less 0.005 % stamp duty is 999.95; 19999.00 -> (20000, True).
    Amounts that are not 'a whole number less stamp duty' come back as they are."""
    base = int(a)
    for g in (base, base + 1, base + 2):                         # the whole number just above the money actually invested
        if g > 0 and abs((g - round(g * STAMP, 2)) - a) <= 0.011:
            return float(g), True
    return a, False


def ring(a, b):
    """Distance between two days of the month, treating the month as a ring (day 30 and day 2 are close)."""
    d = abs(a - b)
    return min(d, 31 - d)


# ---------------------------------------------------------------- series of instalments
def split_series(events):
    """events: [{'d': date, 'amt': float}] oldest first -> list of series (each a list of events). See rule 3."""
    series = []
    for ev in events:
        best, best_key = None, None
        for s in series:
            gap = (ev["d"] - s[-1]["d"]).days
            if gap < CYCLE_MIN_DAYS or gap > 800:
                continue
            dist = min(ring(ev["d"].day, e["d"].day) for e in s[-3:])
            if dist > ROW_DAY_TOL:
                continue
            key = (dist, abs(gap - 30))
            if best is None or key < best_key:
                best, best_key = s, key
        if best is None:
            series.append([ev])
        else:
            best.append(ev)
    # A SIP's FIRST instalment is often taken on the day it was registered, many days away from the SIP day that follows (11 Jun, then 22 Jul, 20 Aug ...).
    # A lone instalment of the same amount, 3 to 7 weeks before the start of another series, is that first instalment: join them.
    for single in [s for s in series if len(s) == 1]:
        e1 = single[0]
        for other in series:
            if other is single or len(other) < 2:
                continue
            gap = (other[0]["d"] - e1["d"]).days
            if 21 <= gap <= 50 and other[0]["amt"] == e1["amt"]:
                other.insert(0, e1)
                series.remove(single)
                break
    return series


def anchor_of(days):
    """The SIP day of a series, from the days its instalments landed on (rule 4)."""
    n = len(days)
    month_end = sum(1 for d in days if d >= 28 or d <= 3)
    big = sum(1 for d in days if d >= 29)
    if month_end >= 0.5 * n and big >= 0.25 * n:
        return 30                                           # a month-end SIP; the app uses the last day of a shorter month
    cnt = Counter(days)
    top = max(cnt.values())
    return min(d for d, c in cnt.items() if c >= 0.25 * top)


def attach_months(events, anchor):
    """The month index (year*12+month-1) each instalment belongs to: the month whose scheduled date is nearest to it."""
    out = []
    for e in events:
        best = None
        for off in (-1, 0, 1):
            t = e["d"].year * 12 + e["d"].month - 1 + off
            y, m = t // 12, t % 12 + 1
            dist = abs((e["d"] - anchor_date(y, m, anchor)).days)
            if best is None or dist < best[0]:
                best = (dist, t)
        out.append(best[1])
    return out


def amount_segments(events):
    """Rule 7. Returns (segments, notes): segments is a list of (list of events, amount); one-off odd amounts are folded into the usual one."""
    runs = []                                                    # [amount, [events]]
    for e in events:
        if runs and runs[-1][0] == e["amt"]:
            runs[-1][1].append(e)
        else:
            runs.append([e["amt"], [e]])
    notes, k = [], 1
    while k < len(runs) - 1:                                     # a middle run between two equal amounts is a one-off
        if runs[k - 1][0] == runs[k + 1][0]:
            odd = runs[k]
            notes.append((odd[0], len(odd[1]), runs[k - 1][0], odd[1][0]["d"], odd[1][-1]["d"]))
            runs[k - 1][1] += odd[1] + runs[k + 1][1]
            del runs[k:k + 2]
            k = max(1, k - 1)
        else:
            k += 1
    return [(r[1], r[0]) for r in runs], notes


def n_inr(x):
    """12,345 style number for notes (whole rupees when whole)."""
    return f"{x:,.0f}" if abs(x - round(x)) < 0.005 else f"{x:,.2f}"


class Builder:
    """Collects the rows. One Builder per analysis."""

    def __init__(self, today, resolve):
        self.today, self.resolve, self.rows, self.n = today, resolve, [], 0
        self.name_cache = {}

    def new_id(self):
        self.n += 1
        return f"n{self.n}"

    def fund(self, raw):
        if raw not in self.name_cache:
            self.name_cache[raw] = self.resolve(raw) if self.resolve else (raw, None)
        return self.name_cache[raw]

    def row(self, kind, scheme_key, raw_name, start, amount, **extra):
        name, ok = self.fund(raw_name)
        r = {"id": self.new_id(), "kind": kind, "fund_name": name, "start_year": start.year, "start_month": start.month, "day_of_month": start.day,
             "amount": amount, "end_date": None, "redemptions": [], "pauses": [], "topups": [], "switched_from": None, "moves": {},
             "notes": [], "scheme_label": raw_name, "name_ok": ok, "tx_count": 0, "_key": scheme_key, "_missing": set()}
        r.update(extra)
        self.rows.append(r)
        return r


def note(row, text, level="info"):
    row["notes"].append({"level": level, "text": text})


def row_start(r):
    return date(r["start_year"], r["start_month"], min(r["day_of_month"], mdays(r["start_year"], r["start_month"])))


# ---------------------------------------------------------------- one SIP series -> one or more rows
def sip_rows_from_series(b, key, raw, series, inferred=False):
    events = [{"d": e["d"], "amt": e["amt"]} for e in series]
    segs, odd = amount_segments(events)
    out = []
    for si, (evs, amt) in enumerate(segs):
        days = [e["d"].day for e in evs]
        anchor = anchor_of(days)
        idx = attach_months(evs, anchor)
        first_d, last_d = evs[0]["d"], evs[-1]["d"]
        lo, hi = min(idx), max(idx)
        start = anchor_date(lo // 12, lo % 12 + 1, anchor)
        r = b.row("sip", key, raw, start, amt)
        r["tx_count"] = len(evs)
        r["first_date"], r["last_date"] = iso(first_d), iso(last_d)
        if inferred:
            note(r, "The file did not say SIP; a steady monthly pattern of the same amount was recognised as a SIP.", "check")
        have = set(idx)
        missing = [i for i in range(lo, hi + 1) if i not in have]
        r["_missing"] = {(i // 12, i % 12 + 1) for i in missing}
        # --- pauses: one per run of missed months (rule 5)
        run = []
        for i in missing + [None]:
            if run and (i is None or i != run[-1] + 1):
                a, nxt = run[0], run[-1] + 1
                pf, ro = anchor_date(a // 12, a % 12 + 1, anchor), anchor_date(nxt // 12, nxt % 12 + 1, anchor)
                months = len(run)
                r["pauses"].append({"paused_from": iso(pf), "resume_on": iso(ro), "months": months if add_months(pf, months) == ro else None})
                names = ", ".join(calendar.month_abbr[x % 12 + 1] + " " + str(x // 12) for x in run[:4]) + (" …" if len(run) > 4 else "")
                note(r, f"No instalment for {months} month{'s' if months > 1 else ''} ({names}): imported as a pause. Change it if the SIP was stopped and restarted.", "check")
                run = []
            if i is not None:
                run.append(i)
        # --- the first instalment may not be on the SIP day
        if abs((first_d - start).days) >= 2:
            note(r, f"The first instalment was on {first_d.strftime('%d %b %Y')}; the SIP day is taken as {anchor}.")
        # --- ongoing or stopped (rule 6)
        last_anchor_month = hi
        nxt = anchor_date((last_anchor_month + 1) // 12, (last_anchor_month + 1) % 12 + 1, anchor)
        last_segment = si == len(segs) - 1
        if last_segment and nxt + timedelta(days=GRACE_DAYS) >= b.today:
            r["end_date"] = None
        else:
            r["end_date"] = iso(last_d)
            if last_segment:
                note(r, f"No instalment since {last_d.strftime('%d %b %Y')}: imported as stopped on that day. Remove the end date if it is still running.", "check")
        if len(segs) > 1:
            if not last_segment:
                note(r, f"The amount changed to {n_inr(segs[si + 1][1])} after this: it continues as the next row.", "check")
            if si > 0:
                note(r, f"The amount changed here from {n_inr(segs[si - 1][1])}: this row continues the earlier one.", "check")
        for (oamt, cnt, usual, d1, d2) in odd:
            if any(e["d"] == d1 for e in evs):
                note(r, f"{cnt} instalment{'s' if cnt > 1 else ''} of {n_inr(oamt)} ({d1.strftime('%b %Y')}" + (f" to {d2.strftime('%b %Y')}" if d2 != d1 else "") +
                     f") are imported as {n_inr(usual)}, the usual amount.", "check")
        if amt != round(amt):
            note(r, "The amount has paise; check it.", "check")
        out.append(r)
    return out


# ---------------------------------------------------------------- the whole analysis
def infer(txs, today=None, resolve=None):
    today = today or date.today()
    b = Builder(today, resolve)
    warnings = []
    # ---- group by scheme (letters and digits only, so small spelling differences do not split a fund)
    groups, label_count = {}, {}
    for t in txs:
        k = "".join(ch for ch in t["scheme"].lower() if ch.isalnum())
        groups.setdefault(k, []).append(t)
        label_count.setdefault(k, Counter())[t["scheme"]] += 1
    label = {k: label_count[k].most_common(1)[0][0] for k in groups}

    sip_rows_by_key, lump_events, red_events, in_events, out_events = {}, [], [], [], []
    for k, lst in sorted(groups.items(), key=lambda kv: min(t["date"] for t in kv[1])):
        lst.sort(key=lambda t: (t["date"], t["kind"]))
        sips = [t for t in lst if t["kind"] == "sip"]
        buys = [t for t in lst if t["kind"] == "purchase"]
        inferred = False
        # unlabelled monthly pattern (rule 2)
        if not sips and len(buys) >= 4:
            ev = [{"d": t["date"], "amt": whole(t["amount"])[0], "t": t} for t in buys]
            keep = []
            for s in split_series(ev):
                gaps = [(s[i + 1]["d"] - s[i]["d"]).days for i in range(len(s) - 1)]
                steady = gaps and sum(1 for g in gaps if 24 <= g <= 40) >= 0.7 * len(gaps)
                top = Counter(e["amt"] for e in s).most_common(1)[0][1]
                if len(s) >= 4 and steady and top >= 0.7 * len(s):
                    keep.append(s)
            if keep:
                used = {id(e["t"]) for s in keep for e in s}
                sips = [e["t"] for s in keep for e in s]
                buys = [t for t in buys if id(t) not in used]
                inferred = True
        rows = []
        if sips:
            ev = []
            for t in sips:
                amt, stamped = whole(t["amount"])
                ev.append({"d": t["date"], "amt": float(round(amt)) if not stamped else amt})
            for s in split_series(ev):
                rows += sip_rows_from_series(b, k, label[k], s, inferred)
        sip_rows_by_key[k] = rows
        for t in buys:
            lump_events.append((k, t))
        for t in lst:
            if t["kind"] == "redeem":
                red_events.append((k, t))
            elif t["kind"] == "switch_in":
                in_events.append((k, t))
            elif t["kind"] == "switch_out":
                out_events.append((k, t))

    # ---- purchases that are not SIP instalments: a Top-up when a SIP of that fund was running, else a Lumpsum (rule 2)
    for k, t in sorted(lump_events, key=lambda kt: kt[1]["date"]):
        amt, stamped = whole(t["amount"])
        host = None
        for r in sip_rows_by_key.get(k, []):
            end = date.fromisoformat(r["end_date"]) if r["end_date"] else date(2999, 1, 1)
            if row_start(r) <= t["date"] <= end + timedelta(days=GRACE_DAYS):
                host = r
        if host:
            host["topups"].append({"date": iso(t["date"]), "amount": amt})
            note(host, f"{t['date'].strftime('%d %b %Y')}: an extra purchase of {n_inr(amt)} while the SIP was running is imported as a Top-up.", "check")
            host["tx_count"] += 1
        else:
            r = b.row("lumpsum", k, label[k], t["date"], amt)
            r["tx_count"], r["first_date"], r["last_date"] = 1, iso(t["date"]), iso(t["date"])
            sip_rows_by_key.setdefault(k, []).append(r)

    # ---- redemptions and switches, in date order, so a switch-in row exists before a later redemption from it
    def source_row(k, d):
        cands = [r for r in b.rows if r["_key"] == k and row_start(r) <= d]
        return min(cands, key=lambda r: row_start(r)) if cands else None

    pairs, used_in = [], set()
    for ko, to in sorted(out_events, key=lambda kt: kt[1]["date"]):
        best = None
        for j, (ki, ti) in enumerate(in_events):
            if j in used_in or ki == ko or abs((ti["date"] - to["date"]).days) > 2:
                continue
            ratio = ti["amount"] / to["amount"] if to["amount"] else 0
            if not 0.99 <= ratio <= 1.001:
                continue
            diff = abs(ti["amount"] - to["amount"])
            if best is None or diff < best[0]:
                best = (diff, j)
        if best:
            used_in.add(best[1])
            pairs.append((ko, to, in_events[best[1]]))
        else:
            red_events.append((ko, dict(to, _was_switch=True)))
    actions = [(t["date"], 1, "pair", (ko, t, ki, ti)) for (ko, t, (ki, ti)) in pairs]
    actions += [(t["date"], 2, "red", (k, t)) for k, t in red_events]
    actions += [(ti["date"], 0, "buyin", (ki, ti)) for j, (ki, ti) in enumerate(in_events) if j not in used_in]
    actions.sort(key=lambda a: (a[0], a[1]))
    skipped = []
    for d, _, what, payload in actions:
        if what == "buyin":
            ki, ti = payload
            amt, _s = whole(ti["amount"])
            r = b.row("lumpsum", ki, label[ki], ti["date"], amt)
            r["tx_count"], r["first_date"], r["last_date"] = 1, iso(ti["date"]), iso(ti["date"])
            note(r, "A switch-in with no matching switch-out in the file: imported as a Lumpsum.", "check")
        elif what == "red":
            k, t = payload
            src = source_row(k, t["date"])
            if not src:
                skipped.append(f"{t['date'].isoformat()} {label[k]}")
                continue
            amt, _s = whole(t["amount"])
            src["redemptions"].append({"date": iso(t["date"]), "amount": amt, "switch_to": None})
            src["tx_count"] += 1
            if t.get("_was_switch"):
                note(src, f"{t['date'].strftime('%d %b %Y')}: a switch-out with no matching switch-in in the file: imported as a redemption.", "check")
            elif sum(1 for r in b.rows if r["_key"] == k and row_start(r) <= t["date"]) > 1:
                note(src, f"{t['date'].strftime('%d %b %Y')}: redemption of {n_inr(amt)} is kept on this row; the fund has more than one row, so move it if needed.")
        else:
            ko, to, ki, ti = payload
            src = source_row(ko, to["date"])
            amt, _s = whole(to["amount"])
            if not src:
                skipped.append(f"{to['date'].isoformat()} {label[ko]} (switch)")
                r = b.row("lumpsum", ki, label[ki], ti["date"], whole(ti["amount"])[0])
                r["tx_count"], r["first_date"], r["last_date"] = 1, iso(ti["date"]), iso(ti["date"])
                note(r, "Switched in from a fund whose purchases are not in the file: imported as a Lumpsum.", "check")
                continue
            tgt = b.row("lumpsum", ki, label[ki], ti["date"], None, switched_from=src["id"])
            tgt["tx_count"], tgt["first_date"], tgt["last_date"] = 1, iso(ti["date"]), iso(ti["date"])
            note(tgt, f"Switched in from {src['fund_name']} on {ti['date'].strftime('%d %b %Y')}.")
            src["redemptions"].append({"date": iso(to["date"]), "amount": amt, "switch_to": tgt["id"]})
            src["tx_count"] += 1
    if skipped:
        warnings.append("These could not be placed because the file has no earlier purchase of that fund (the statement may start after your first "
                        "investment): " + "; ".join(skipped[:8]) + (" …" if len(skipped) > 8 else ""))

    # ---- the same month missed in several funds
    missed = Counter(m for r in b.rows for m in r["_missing"])
    for r in b.rows:
        for m in sorted(r["_missing"]):
            if missed[m] >= 2:
                note(r, f"{calendar.month_name[m[1]]} {m[0]} is missing in {missed[m]} SIPs: probably a bank or mandate problem, not your choice.")

    # ---- units the file implies per fund (a check against your statement's closing balance)
    schemes = []
    for k, lst in groups.items():
        u, known = 0.0, True
        for t in lst:
            x = t["units"] if t["units"] else (t["amount"] / t["nav"] if t.get("nav") else None)
            if x is None:
                known = False
                continue
            u += x if t["kind"] in ("sip", "purchase", "switch_in") else -x
        buys = sum(t["amount"] for t in lst if t["kind"] in ("sip", "purchase", "switch_in"))
        sells = sum(t["amount"] for t in lst if t["kind"] in ("redeem", "switch_out"))
        schemes.append({"name": label[k], "transactions": len(lst), "units": round(u, 3) if known else None, "money_in": round(buys, 2), "money_out": round(sells, 2),
                        "first": iso(min(t["date"] for t in lst)), "last": iso(max(t["date"] for t in lst))})
    schemes.sort(key=lambda s: s["name"])

    rows = sorted(b.rows, key=lambda r: (r["fund_name"].lower(), r["start_year"], r["start_month"], r["id"]))
    for r in rows:
        r.pop("_missing", None)
        r.pop("_key", None)
        r["topups"].sort(key=lambda x: x["date"])
        r["redemptions"].sort(key=lambda x: x["date"])
        r.setdefault("first_date", iso(row_start(r)))
        r.setdefault("last_date", r["first_date"])
    return {"rows": rows, "schemes": schemes, "warnings": warnings}
