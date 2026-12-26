"""Business rules for cases 04 to 22: same contract as rules.py. All facts of one key in, that key's rows out. Money is integer cents."""
from __future__ import annotations

from datetime import date, datetime, timedelta

D, T = date.fromisoformat, datetime.fromisoformat


def split(total: int, weights: list[int]) -> list[int]:
    """Whole cents by weight that add up to `total` exactly: round down, then one cent each to the largest remainders."""
    whole = sum(weights)
    if whole <= 0: raise ValueError("weights must add up to more than 0")
    out = [total * w // whole for w in weights]
    for i in sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % whole), i))[:total - sum(out)]: out[i] += 1
    return out


def cents(r, field="amount"):
    if type(r[field]) is not int: return f"{field} must be an integer number of cents"


# ---- CASE-04 Marketplace: one item's sale and refunds -> ledger lines. The sale carries the commission rate of its day.
def check_item_event(r):
    if r["type"] not in ("sale", "refund"): return f"unknown type {r['type']!r}"
    if r["type"] == "sale" and not 0 <= r["pct"] <= 100: return "commission must be between 0 and 100 percent"
    D(r["day"]); return cents(r) or ("amount must be positive" if r["amount"] <= 0 else None)


def ledger(events):
    sale = next((e for e in events if e["type"] == "sale"), None)
    if sale is None: return [{"item": events[0]["item_id"], "posted": e["day"], "kind": "waiting for the sale", "amount": 0} for e in events]
    fee = lambda x: (x * sale["pct"] + 50) // 100
    out, row = [], lambda e, kind, amount: {"item": sale["item_id"], "posted": e["day"], "kind": kind, "amount": amount}
    out += [row(sale, "sale", sale["amount"]), row(sale, "commission", -fee(sale["amount"]))]
    done = 0
    for e in sorted((e for e in events if e["type"] == "refund"), key=lambda e: (e["day"], e["id"])):
        if done + e["amount"] > sale["amount"]: out.append(row(e, "refund too high, check", 0)); continue
        back = fee(done + e["amount"]) - fee(done); done += e["amount"]            # from the running total, so that cents never drift
        out += [row(e, "refund", -e["amount"]), row(e, "commission returned", back)]
    return out


# ---- CASE-06 Insurance: one claim's events -> paid and reserve at each valuation date
VALUATIONS = ["2024-12-31", "2025-12-31", "2026-03-31"]


def check_claim_event(r):
    if r["kind"] not in ("reserve", "payment"): return f"unknown kind {r['kind']!r}"
    D(r["day"]); return cents(r) or ("a reserve can't be negative" if r["kind"] == "reserve" and r["amount"] < 0 else None)


def valuations(events, dates=VALUATIONS):
    out, events = [], sorted(events, key=lambda e: e["seq"])
    for d in dates:
        known = [e for e in events if e["day"] <= d]
        if known: out.append({"claim": events[0]["claim_id"], "as_of": d, "paid": sum(e["amount"] for e in known if e["kind"] == "payment"),
                              "reserve": next((e["amount"] for e in reversed(known) if e["kind"] == "reserve"), 0)})
    return out


# ---- CASE-08 Logistics: one parcel's scans -> one row with its milestones
def check_scan(r):
    if r["kind"] not in ("pickup", "hub", "attempt", "delivered"): return f"unknown kind {r['kind']!r}"
    T(r["ts"])


def workdays_after(day, n, holidays=frozenset()):
    d = D(day)
    while n:
        d += timedelta(1)
        if d.isoweekday() < 6 and d.isoformat() not in holidays: n -= 1
    return d.isoformat()


def milestones(scans, service_days=2):
    first = lambda *k: min((s["ts"] for s in scans if s["kind"] in k), default=None)
    picked = first("pickup"); done = first("delivered")
    return [{"parcel": scans[0]["parcel_id"], "picked": picked, "due": workdays_after(picked[:10], service_days) if picked else None,
             "first_try": first("attempt", "delivered"), "delivered": done}]


# ---- CASE-10 Inventory: one product's movements -> demand per day, without the days when the shelf was empty
LAST_DAY = "2026-03-10"


def check_movement(r):
    if type(r["qty"]) is not int: return "qty must be an integer"
    if r["kind"] == "sale" and r["qty"] >= 0: return "a sale must reduce stock"
    if r["kind"] not in ("count", "receipt", "sale"): return f"unknown kind {r['kind']!r}"
    D(r["day"])


def demand(movements, last=LAST_DAY, lead_days=5):
    d, stock, sold, open_days, empty = D(min(m["day"] for m in movements)), 0, 0, 0, 0
    while d <= D(last):
        today = [m for m in movements if m["day"] == d.isoformat()]; s = -sum(m["qty"] for m in today if m["kind"] == "sale")
        stock += sum(m["qty"] for m in today); sold += s
        if stock <= 0 and s == 0: empty += 1
        else: open_days += 1
        d += timedelta(1)
    return [{"product": movements[0]["product"], "days_empty": empty, "sold": sold, "reorder_point": -(-sold * lead_days // open_days) if open_days else None}]


# ---- CASE-14 Payments: one payment's events and settlement lines -> state and reconciliation status
SETTLED_UNTIL = "2026-03-06"


def check_payment_event(r):
    if r["kind"] not in ("authorised", "captured", "refunded", "settled"): return f"unknown kind {r['kind']!r}"
    D(r["day"]); return cents(r) or ("amount must be positive" if r["kind"] != "settled" and r["amount"] <= 0 else None)


def reconcile(events):
    s = lambda k: sum(e["amount"] for e in events if e["kind"] == k)
    days = [e["day"] for e in events if e["kind"] == "captured"]; ours = s("captured") - s("refunded") if days else None
    theirs = s("settled") if any(e["kind"] == "settled" for e in events) else None
    status = ("captured more than authorised" if s("captured") > s("authorised") and days else "refunded more than captured" if s("refunded") > s("captured") else
              "not captured" if ours is None and theirs is None else "unknown to us" if ours is None else "equal" if ours == theirs else
              "amount differs" if theirs is not None else "on its way" if min(days) >= SETTLED_UNTIL else "missing at the processor")
    return [{"payment": events[0]["payment_id"], "ours": ours, "theirs": theirs, "status": status}]


# ---- CASE-16 B2B sales: one opportunity's versions -> its movement between two dates
def check_opp(r):
    if r["stage"] not in ("open", "won", "lost"): return f"unknown stage {r['stage']!r}"
    D(r["changed_on"]); return cents(r)


def pipeline_movement(versions, start="2026-03-31", end="2026-06-30"):
    at = lambda d: max((v for v in versions if v["changed_on"] <= d), key=lambda v: (v["changed_on"], v["id"]), default=None)
    a, b = at(start), at(end); was = a["amount"] if a and a["stage"] == "open" else None; now = b["amount"] if b and b["stage"] == "open" else None
    if was is None and now is None:                                               # created and closed inside the period, or closed long ago
        return [{"opp": b["opp"], "movement": "created and " + b["stage"], "amount": 0}] if b and a is None else []
    kind = "new" if was is None else b["stage"] if now is None else "increased" if now > was else "decreased" if now < was else "unchanged"
    return [{"opp": b["opp"], "movement": kind, "amount": (now or 0) - (was or 0)}]


# ---- CASE-19 Travel: one booking (price, legs) -> revenue per leg
def check_booking(r):
    if not r["legs"] or any(type(l["km"]) is not int or l["km"] <= 0 for l in r["legs"]): return "every booking needs legs with a positive distance"
    return cents(r, "price")


def leg_revenue(bookings):
    return [{"booking": b["booking_id"], "leg": i + 1, "flight": l["flight"], "amount": c} for b in bookings if not b.get("cancelled_on")
            for i, (l, c) in enumerate(zip(b["legs"], split(b["price"], [l["km"] for l in b["legs"]])))]


# ---- CASE-20 Finance: one journal entry's lines -> posted lines, or the entire entry in suspense
def check_line(r):
    D(r["day"]); return cents(r) or ("amount must not be 0" if r["amount"] == 0 else None)


def post(lines):
    ok = sum(l["amount"] for l in lines) == 0 and len(lines) == lines[0]["lines"]
    return [{"entry": l["entry"], "dept": l["dept"], "month": l["day"][:7], "amount": l["amount"], "status": "posted" if ok else "suspense"} for l in sorted(lines, key=lambda l: l["id"])]


# ---- CASE-21 FinOps: one cluster-day's cost, usage and capacity -> cost per team, idle time included
def check_usage(r):
    if r["type"] not in ("cost", "usage", "capacity"): return f"unknown type {r['type']!r}"
    return cents(r) if r["type"] == "cost" else "core_hours must be a whole number of 0 or more" if type(r["core_hours"]) is not int or r["core_hours"] < 0 else None


def allocate(facts):
    cost = sum(f["amount"] for f in facts if f["type"] == "cost"); cap = sum(f["core_hours"] for f in facts if f["type"] == "capacity"); teams = {}
    for f in facts:
        if f["type"] == "usage": teams[f["team"]] = teams.get(f["team"], 0) + f["core_hours"]
    used = sum(teams.values()); parts = sorted(teams.items()) + ([("idle", cap - used)] if cap > used else [])
    if not sum(w for _, w in parts): return [{"cluster": facts[0]["cluster"], "team": "not assigned", "amount": cost}] if cost else []
    return [{"cluster": facts[0]["cluster"], "team": t, "amount": c} for (t, _), c in zip(parts, split(cost, [w for _, w in parts]))]


# ---- CASE-22 IoT: one sensor's readings -> how long each value was valid
def check_reading(r):
    if type(r["temp"]) not in (int, float) or not -60 <= r["temp"] <= 80: return f"temperature {r['temp']!r} is outside the sensor's range"
    T(r["ts"])


def spans(readings, end="2026-03-01T01:00", longest=timedelta(minutes=10)):
    once = sorted({r["ts"]: r for r in sorted(readings, key=lambda r: r["id"])}.values(), key=lambda r: r["ts"])
    ends = [r["ts"] for r in once[1:]] + [end]
    return [{"sensor": r["sensor"], "from": r["ts"], "minutes": int((min(T(e), T(r["ts"]) + longest) - T(r["ts"])).total_seconds() // 60), "temp": r["temp"]} for r, e in zip(once, ends)]
