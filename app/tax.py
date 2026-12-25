"""Capital-gains tax ESTIMATE for mutual funds (the Tax tab). Not tax advice.

What it does, in plain steps (details are in the README, section V73):
  1. Every fund's purchases and sales (switch-outs count as sales) are put in date order and matched FIRST-IN-FIRST-OUT (FIFO):
     a sale uses up the oldest units first. Each match is a "piece" (some units bought on one day, sold on another).
  2. Each piece gets a class (equity / specified-debt / other), a term (short or long) and so a bucket:
         eq_st    equity fund, held 12 months or less          (20%, 15% for sales before 23 Jul 2024)
         eq_lt    equity fund, held more than 12 months        (12.5% above the yearly exemption; 10% before 23 Jul 2024)
         slab_st  any non-equity gain taxed at your slab rate  (debt funds bought on/after 1 Apr 2023, non-equity held 24 months or less)
         oth_lt   non-equity fund, held more than 24 months    (12.5%, no indexation)
  3. Per financial year (April - March): losses are set off, carried-forward losses are used, the equity long-term exemption is
     applied once across all funds, and the tax is added up. Losses left over carry to the next year (within the data you entered).
  4. The same is done for the units you still hold, as if all of them were sold today ("If sold today").

Simplifications (also listed in the README and on the tab): surcharge is not added, only the 4% cess (switchable); exit load and
IDCW payouts are ignored; sales before 23 Jul 2024 of pre-April-2023 debt-fund units use today's rules (the old indexation rules are not
modelled); the exemption is used on the earlier (lower-rate) gains first; carried-forward losses assume the return was filed in time.
"""
from collections import deque
from datetime import date, timedelta

from . import calc

NEW_REGIME = date(2024, 7, 23)        # the Budget 2024 rates apply to sales on or after this day
SPECIFIED_FROM = date(2023, 4, 1)     # debt-fund units bought on/after this day: always slab rate
GRANDFATHER_DAY = date(2018, 1, 31)   # equity units bought on/before this day: cost is raised to the 31 Jan 2018 value if higher
EXEMPT_NEW, EXEMPT_OLD = 125000.0, 100000.0   # yearly long-term equity exemption (FY 2024-25 onwards / before)
CESS = 0.04

BUCKETS = ("slab_st", "eq_st", "oth_lt", "eq_lt")        # the order losses are used against gains (highest tax rate first)
LABEL = {"eq_st": "Equity short-term", "eq_lt": "Equity long-term", "slab_st": "Taxed at your slab", "oth_lt": "Other long-term"}
CLASS_LABEL = {"equity": "Equity-oriented", "specified": "Debt (specified fund)", "other": "Other (gold, overseas, ...)"}


def fy_start(d: date) -> int:
    """Financial year of a date, as its first calendar year: 2025-12-01 and 2026-02-01 are both FY 2025-26 -> 2025."""
    return d.year if d.month >= 4 else d.year - 1


def fy_label(y: int) -> str:
    return f"{y}-{str(y + 1)[2:]}"


def classify(category: str) -> str:
    """Tax class from MFApi's category text ('Equity Scheme - Flexi Cap Fund', 'Debt Scheme - Liquid Fund', ...).
    Equity-oriented = at least 65% in Indian equity (counting hedged arbitrage). Unknown or mixed categories fall back to 'other'
    so nothing is silently taxed as equity; the tab lets you change the class of each fund."""
    c = (category or "").lower()
    if not c:
        return "other"
    if c.startswith("equity scheme"):
        return "equity"
    if "arbitrage" in c or "equity savings" in c or "aggressive hybrid" in c or "balanced advantage" in c or "dynamic asset" in c:
        return "equity"                                    # these normally keep 65% or more in equity
    if c.startswith("debt scheme") or "conservative hybrid" in c:
        return "specified"
    if "index fund" in c or "etf" in c:
        return "equity" if "gold" not in c and "silver" not in c and "debt" not in c and "gilt" not in c and "bond" not in c else "other"
    return "other"


# ---------------------------------------------------------------- step 1: FIFO matching
def match_fifo(events):
    """events: dicts with date (date), units (+ buy / - sell), amount (rupees, always +).
    Returns (pieces, open_lots). A piece = units bought on buy_date and sold on sale_date, with cost and proceeds in rupees."""
    evs = sorted(events, key=lambda e: (e["date"], 0 if e["units"] > 0 else 1))     # same day: buys first, as in calc.py
    lots, pieces = deque(), []
    for e in evs:
        u = e["units"]
        if u > 0:
            lots.append({"date": e["date"], "units": u, "per_unit": e["amount"] / u})
            continue
        need, per_sale = -u, e["amount"] / -u
        while need > 1e-9 and lots:
            lot = lots[0]
            take = min(lot["units"], need)
            pieces.append({"buy_date": lot["date"], "sale_date": e["date"], "units": take,
                           "cost": take * lot["per_unit"], "proceeds": take * per_sale})
            lot["units"] -= take
            need -= take
            if lot["units"] <= 1e-9:
                lots.popleft()
    return pieces, list(lots)


# ---------------------------------------------------------------- step 2: class + term -> bucket
def bucket_of(cls: str, buy: date, sale: date) -> str:
    if cls == "equity":
        return "eq_lt" if sale > calc.add_months(buy, 12) else "eq_st"
    if cls == "specified" and buy >= SPECIFIED_FROM:
        return "slab_st"                                    # bought on/after 1 Apr 2023: slab rate whatever the holding time
    return "oth_lt" if sale > calc.add_months(buy, 24) else "slab_st"


def rate_of(bucket: str, sale: date, slab: float) -> float:
    new = sale >= NEW_REGIME
    return {"eq_st": 0.20 if new else 0.15, "eq_lt": 0.125 if new else 0.10, "oth_lt": 0.125, "slab_st": slab}[bucket]


def grandfather_cost(piece, navs):
    """Equity units bought on or before 31 Jan 2018: cost = the higher of what was paid and the 31 Jan 2018 value, but never more than
    the sale value. Needs the fund's NAV on that day (navs = sorted (date, nav) list); without it the real cost is kept."""
    if piece["buy_date"] > GRANDFATHER_DAY or not navs:
        return piece["cost"], False
    hit = calc.nav_on_or_before(navs, GRANDFATHER_DAY)
    if hit is None:
        return piece["cost"], False
    fmv = hit[1] * piece["units"]
    new = max(piece["cost"], min(fmv, piece["proceeds"]))
    return new, new > piece["cost"] + 0.005


def make_pieces(pieces, cls, slab, navs=None):
    """Fill in bucket, rate and gain on each piece (returns new dicts)."""
    out = []
    for p in pieces:
        b = bucket_of(cls, p["buy_date"], p["sale_date"])
        cost, gf = (p["cost"], False)
        if b == "eq_lt":
            cost, gf = grandfather_cost(p, navs)
        out.append({**p, "bucket": b, "cost_used": cost, "grandfathered": gf, "gain": p["proceeds"] - cost,
                    "rate": rate_of(b, p["sale_date"], slab), "days": (p["sale_date"] - p["buy_date"]).days})
    return out


# ---------------------------------------------------------------- step 3: one financial year
def year_tax(pieces, slab, cess_on, carry_st=0.0, carry_lt=0.0, fy=None):
    """Tax for ONE financial year's pieces. carry_st / carry_lt = losses brought forward. Returns the figures and the losses carried out."""
    # (a) net each bucket, separately before / after 23 Jul 2024 (the rates differ). 'items' = [bucket, regime, amount, rate]
    cells = {}
    for p in pieces:
        cells.setdefault((p["bucket"], p["sale_date"] >= NEW_REGIME), 0.0)
        cells[(p["bucket"], p["sale_date"] >= NEW_REGIME)] += p["gain"]
    gross = {b: round(sum(v for (bb, _), v in cells.items() if bb == b), 2) for b in BUCKETS}
    st_loss, lt_loss = carry_st, carry_lt
    brought_st, brought_lt = carry_st, carry_lt
    items = []
    for b in BUCKETS:
        pre, post = cells.get((b, False), 0.0), cells.get((b, True), 0.0)
        if pre < 0 < post: post, pre = post + pre, 0.0       # a loss before the change offsets a gain after it, and the other way round
        elif post < 0 < pre: pre, post = pre + post, 0.0
        net = pre + post
        if net < 0:                                          # the bucket as a whole is a loss: it goes to the loss pool
            if b in ("eq_lt", "oth_lt"): lt_loss += -net
            else: st_loss += -net
            continue
        for regime, amt in ((False, pre), (True, post)):
            if amt > 1e-9:
                items.append({"bucket": b, "new": regime, "amt": amt, "rate": rate_of(b, date(2025, 1, 1) if regime else date(2024, 1, 1), slab)})
    # (b) use the losses: short-term losses against any gain, long-term losses only against long-term gains, highest tax rate first
    absorbed = {"st": 0.0, "lt": 0.0}
    for it in sorted(items, key=lambda i: (-i["rate"], 0 if i["bucket"] == "oth_lt" else 1)):
        for kind, pool_name in (("st", "st"), ("lt", "lt")):
            pool = st_loss if kind == "st" else lt_loss
            if kind == "lt" and it["bucket"] not in ("eq_lt", "oth_lt"):
                continue
            use = min(pool, it["amt"])
            if use > 0:
                it["amt"] -= use
                absorbed[kind] += use
                if kind == "st": st_loss -= use
                else: lt_loss -= use
    # (c) the yearly exemption on equity long-term gains, taken from the earlier (10%) gains first
    limit = EXEMPT_NEW if (fy is None or fy >= 2024) else EXEMPT_OLD
    left = limit
    for it in sorted([i for i in items if i["bucket"] == "eq_lt"], key=lambda i: i["new"]):
        use = min(left, it["amt"]); it["amt"] -= use; left -= use
    exempt_used = limit - left
    # (d) tax
    tax = {b: 0.0 for b in BUCKETS}
    taxable = {b: 0.0 for b in BUCKETS}
    for it in items:
        taxable[it["bucket"]] += it["amt"]
        tax[it["bucket"]] += it["amt"] * it["rate"]
    base = sum(tax.values())
    cess = base * CESS if cess_on else 0.0
    return {"gross": gross, "taxable": {b: round(v, 2) for b, v in taxable.items()}, "tax_by_bucket": {b: round(v, 2) for b, v in tax.items()},
            "exemption_limit": limit, "exemption_used": round(exempt_used, 2), "exemption_left": round(left, 2),
            "loss_used_st": round(absorbed["st"], 2), "loss_used_lt": round(absorbed["lt"], 2),
            "brought_st": round(brought_st, 2), "brought_lt": round(brought_lt, 2),
            "tax": round(base, 2), "cess": round(cess, 2), "total_tax": round(base + cess, 2),
            "carry_st": round(st_loss, 2), "carry_lt": round(lt_loss, 2)}


def chain(by_fy, slab, cess_on, extra_fy=None, extra=()):
    """year_tax for every year in order, carrying losses forward. extra = pieces added to extra_fy (the 'sold today' what-if)."""
    years = sorted(set(by_fy) | ({extra_fy} if extra_fy is not None else set()))
    out, cst, clt = {}, 0.0, 0.0
    for y in years:
        ps = list(by_fy.get(y, [])) + (list(extra) if y == extra_fy else [])
        r = year_tax(ps, slab, cess_on, cst, clt, fy=y)
        cst, clt = r["carry_st"], r["carry_lt"]
        out[y] = r
    return out


# ---------------------------------------------------------------- step 4: everything for the tab
def compute(funds, get_navs, slab=30.0, cess_on=True, overrides=None, today=None):
    """funds = calc.run()['funds'] (each has scheme_code, fund, records, latest_nav, latest_nav_date).
    get_navs(scheme_code) -> sorted [(date, nav)] (used only for the 31 Jan 2018 value). overrides = {scheme_code: class}."""
    today = today or date.today()
    overrides = {str(k): v for k, v in (overrides or {}).items() if v in CLASS_LABEL}
    slab_r = max(0.0, min(float(slab), 100.0)) / 100.0
    fund_info, realised, held = [], [], []
    for f in funds:
        code = f["scheme_code"]
        cat = calc.CATEGORY.get(code, "")
        auto = classify(cat)
        cls = overrides.get(str(code), auto)
        navs = get_navs(code) if cls == "equity" else None
        evs = [{"date": date.fromisoformat(r["date"]), "units": r["units"], "amount": r["amount"]} for r in f["records"]]
        pieces, lots = match_fifo(evs)
        for p in make_pieces(pieces, cls, slab_r, navs):
            realised.append({**p, "fund": f["fund"], "scheme_code": code, "class": cls})
        # the units still held: valued at the latest published NAV, but short / long-term is judged by TODAY's date
        # (the newest NAV can be a day or two old, and a unit that turned long-term in between should count as long-term)
        sale_day = today
        open_p = [{"buy_date": l["date"], "sale_date": sale_day, "units": l["units"], "cost": l["units"] * l["per_unit"],
                   "proceeds": l["units"] * f["latest_nav"]} for l in lots if l["units"] > 1e-6]
        for p in make_pieces(open_p, cls, slab_r, navs):
            held.append({**p, "fund": f["fund"], "scheme_code": code, "class": cls})
        fund_info.append({"scheme_code": code, "fund": f["fund"], "category": cat or None, "auto_class": auto, "class": cls,
                          "class_label": CLASS_LABEL[cls], "overridden": str(code) in overrides})

    by_fy = {}
    for p in realised:
        by_fy.setdefault(fy_start(p["sale_date"]), []).append(p)
    years = chain(by_fy, slab_r, cess_on)
    cur = fy_start(today)

    def piece_out(p):
        return {"fund": p["fund"], "class": p["class"], "bucket": p["bucket"], "buy_date": p["buy_date"].isoformat(),
                "sale_date": p["sale_date"].isoformat(), "units": round(p["units"], 4), "cost": round(p["cost_used"], 2),
                "proceeds": round(p["proceeds"], 2), "gain": round(p["gain"], 2), "grandfathered": p["grandfathered"], "days": p["days"]}

    year_rows = []
    for y in sorted(years, reverse=True):
        r = years[y]
        year_rows.append({"fy": fy_label(y), "fy_start": y, **r, "sales": [piece_out(p) for p in sorted(by_fy.get(y, []), key=lambda p: (p["sale_date"], p["fund"]))]})

    # "If sold today": the open lots as extra sales in the current financial year, on top of what was already sold this year
    with_today = chain(by_fy, slab_r, cess_on, extra_fy=cur, extra=held)[cur]
    base_cur = years.get(cur) or year_tax([], slab_r, cess_on, fy=cur)
    # the same chain without the what-if gives the tax already due this year; the difference is the tax on selling everything now
    today_by_fund = {}
    for p in held:
        g = today_by_fund.setdefault(p["scheme_code"], {"scheme_code": p["scheme_code"], "fund": p["fund"], "class": p["class"], "units": 0.0, "cost": 0.0,
                                                         "value": 0.0, "gain": 0.0, "buckets": {b: 0.0 for b in BUCKETS}, "next_long_term": None})
        g["units"] += p["units"]; g["cost"] += p["cost_used"]; g["value"] += p["proceeds"]; g["gain"] += p["gain"]
        g["buckets"][p["bucket"]] += p["gain"]
        # the date the oldest still-short lot turns long-term (equity: after 12 months, others after 24), if there is one
        if p["bucket"] in ("eq_st", "slab_st") and not (p["class"] == "specified" and p["buy_date"] >= SPECIFIED_FROM):
            months = 12 if p["class"] == "equity" else 24
            d = calc.add_months(p["buy_date"], months) + timedelta(days=1)
            if g["next_long_term"] is None or d < g["next_long_term"]:
                g["next_long_term"] = d
    fund_today = []
    for g in today_by_fund.values():
        fund_today.append({**g, "units": round(g["units"], 4), "cost": round(g["cost"], 2), "value": round(g["value"], 2), "gain": round(g["gain"], 2),
                           "buckets": {b: round(v, 2) for b, v in g["buckets"].items()}, "next_long_term": g["next_long_term"].isoformat() if g["next_long_term"] else None})
    fund_today.sort(key=lambda g: g["fund"].lower())
    tot = {b: round(sum(p["gain"] for p in held if p["bucket"] == b), 2) for b in BUCKETS}
    today_block = {"fy": fy_label(cur), "funds": fund_today, "totals": tot, "gain": round(sum(tot.values()), 2),
                   "value": round(sum(p["proceeds"] for p in held), 2), "cost": round(sum(p["cost_used"] for p in held), 2),
                   "tax_now": base_cur["total_tax"], "tax_with_sale": with_today["total_tax"],
                   "extra_tax": round(with_today["total_tax"] - base_cur["total_tax"], 2),
                   "exemption_limit": base_cur["exemption_limit"], "exemption_left_now": base_cur["exemption_left"],
                   "exemption_left_after": with_today["exemption_left"]}
    return {"settings": {"slab": slab_r * 100, "cess": cess_on}, "funds": fund_info, "years": year_rows, "today": today_block,
            "classes": [{"value": k, "label": v} for k, v in CLASS_LABEL.items()], "bucket_labels": LABEL}
