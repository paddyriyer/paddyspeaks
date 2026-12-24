"""The business rule of each case as a pure function: all facts of one key in, that key's rows out. Money is integer cents."""
from __future__ import annotations

from datetime import date, datetime, timedelta

D, T = date.fromisoformat, datetime.fromisoformat
MONTH_ENDS = ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30"]


# ---- CASE-02 SaaS: one customer's subscription versions -> MRR movements
def check_subscription(r):
    if type(r["mrr"]) is not int or r["mrr"] < 0:
        return "mrr must be a non-negative integer number of cents"
    if r["valid_to"] is not None and D(r["valid_to"]) <= D(r["valid_from"]):
        return "valid_to must be after valid_from"
    D(r["valid_from"])


def movements(versions, month_ends=MONTH_ENDS):
    out, prev, ever = [], 0, False
    for m in month_ends:
        mrr = sum(v["mrr"] for v in versions if v["valid_from"] <= m and (v["valid_to"] is None or v["valid_to"] > m))
        if mrr != prev:
            kind = ("reactivation" if ever else "new") if prev == 0 else "churn" if mrr == 0 else "expansion" if mrr > prev else "contraction"
            out.append({"customer": versions[0]["customer_id"], "month": m[:7], "movement": kind, "amount": mrr - prev})
        prev, ever = mrr, ever or mrr > 0
    return out


# ---- CASE-03 Ads: one user's touches and conversions -> one row per conversion
def check_ad_event(r):
    if r["type"] not in ("touch", "conversion"):
        return f"unknown type {r['type']!r}"
    if r["type"] == "touch" and r["kind"] not in ("click", "view"):
        return f"unknown kind {r['kind']!r}"
    if r["type"] == "conversion" and type(r["value"]) is not int:
        return "value must be integer cents"
    T(r["ts"])


WINDOW = {"click": timedelta(days=7), "view": timedelta(days=1)}


def attribute(events):
    touches = [e for e in events if e["type"] == "touch"]
    out = []
    for c in sorted((e for e in events if e["type"] == "conversion"), key=lambda e: e["id"]):
        eligible = [t for t in touches if timedelta(0) <= T(c["ts"]) - T(t["ts"]) <= WINDOW[t["kind"]]]
        best = max(eligible, key=lambda t: (t["kind"] == "click", t["ts"], t["id"]), default=None)
        out.append({"conversion": c["id"], "channel": best["channel"] if best else "unattributed", "value": c["value"]})
    return out


# ---- CASE-05 Banking: one account's postings -> balance intervals
def check_posting(r):
    if type(r["amount"]) is not int or r["amount"] == 0:
        return "amount must be a non-zero integer number of cents"
    D(r["value_date"])


def balance_intervals(postings):
    days, total, out = {}, 0, []
    for p in postings:
        days[p["value_date"]] = days.get(p["value_date"], 0) + p["amount"]
    order = sorted(days)
    for i, d in enumerate(order):
        total += days[d]
        out.append({"account": postings[0]["account_id"], "from": d, "to": order[i + 1] if i + 1 < len(order) else "9999-12-31", "balance": total})
    return out


def average_daily_balance(intervals, start, end):
    """Cents, over [start, end)."""
    s, e = D(start), D(end)
    area = sum(i["balance"] * max(0, (min(D(i["to"]), e) - max(D(i["from"]), s)).days) for i in intervals)
    return area / (e - s).days


# ---- CASE-13 Fraud: one card's transactions -> features known strictly before each transaction
def check_txn(r):
    if type(r["amount"]) is not int or r["amount"] <= 0:
        return "amount must be a positive integer number of cents"
    T(r["ts"])


def features(txns, window=timedelta(hours=24)):
    rows, start = sorted(txns, key=lambda t: (t["ts"], t["id"])), 0
    out = []
    for t in rows:
        now = T(t["ts"])
        while T(rows[start]["ts"]) < now - window:
            start += 1
        prior = [p for p in rows[start:] if T(p["ts"]) < now]   # ties are not history
        out.append({"txn": t["id"], "n_24h": len(prior), "amount_24h": sum(p["amount"] for p in prior)})
    return out


# ---- CASE-18 Streaming: one profile's plays -> merged viewing intervals
def check_play(r):
    if T(r["end"]) <= T(r["start"]):
        return "end must be after start"
    if T(r["end"]) - T(r["start"]) > timedelta(hours=24):
        return "longer than 24 hours: the player never sent a stop"


def viewing_intervals(plays):
    out = []
    for p in sorted(plays, key=lambda p: (p["start"], p["end"])):
        if out and p["start"] <= out[-1]["end"]:
            out[-1]["end"] = max(out[-1]["end"], p["end"])
        else:
            out.append({"profile": p["profile_id"], "start": p["start"], "end": p["end"]})
    return out


def minutes(intervals):
    return sum(int((T(i["end"]) - T(i["start"])).total_seconds() // 60) for i in intervals)
