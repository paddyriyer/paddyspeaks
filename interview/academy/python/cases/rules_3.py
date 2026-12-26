"""Business rules for cases 01, 07, 09, 11, 12, 15, 17, 23, 24 and 25: same contract as rules.py. All facts of one key in, that key's rows out."""
from __future__ import annotations

from datetime import date, datetime, timedelta

D, T = date.fromisoformat, datetime.fromisoformat
whole = lambda x: type(x) is int


# ---- CASE-01 Omnichannel retail: one order line's events -> what was ordered, shipped, returned, and what's still open
def check_retail(r):
    if r["kind"] not in ("ordered", "shipped", "refunded"): return f"unknown kind {r['kind']!r}"
    D(r["day"]); return None if whole(r["qty"]) and whole(r["amount"]) and r["qty"] > 0 and r["amount"] >= 0 else "qty must be above 0 and amount a whole number of cents"


def order_line(events):
    q = lambda k, f="qty": sum(e[f] for e in events if e["kind"] == k)
    problem = ("no order yet" if not q("ordered") else "shipped more than ordered" if q("shipped") > q("ordered") else "returned more than shipped" if q("refunded") > q("shipped")
               else "refund above the price paid" if q("refunded", "amount") > q("shipped", "amount") else None)
    return [{"line": events[0]["line_id"], "ordered": q("ordered"), "shipped": q("shipped"), "returned": q("refunded"), "net_cents": q("shipped", "amount") - q("refunded", "amount"),
             "status": problem or ("complete" if q("shipped") == q("ordered") else "open")}]


# ---- CASE-07 Healthcare: one room-day's visits -> minutes in use, overlaps counted once, only inside opening hours
def check_visit(r):
    if r["status"] not in ("done", "no show", "cancelled"): return f"unknown status {r['status']!r}"
    return None if whole(r["starts"]) and whole(r["ends"]) and 0 <= r["starts"] < r["ends"] <= 1440 else "a visit must start before it ends, on the same day"


def room_use(visits, opens=540, closes=720):
    used, until = 0, opens
    for s, e in sorted((v["starts"], v["ends"]) for v in visits if v["status"] == "done"):
        s, e = max(s, until), min(e, closes)
        if e > s: used += e - s; until = e
    return [{"room": visits[0]["room"], "used": used, "percent": round(100 * used / (closes - opens), 1)}]


def protect(counts, least=5):
    """Hide small groups. If only one is hidden, hide the next smallest too, or the total gives it away."""
    small = sorted(counts, key=lambda k: (counts[k], k)); n = sum(v < least for v in counts.values()); hide = small[:2 if n == 1 else n]
    return {k: None if k in hide else v for k, v in counts.items()}


# ---- CASE-09 Manufacturing: one unit's tests -> per station: good at once, good in the end
def check_test(r):
    return None if type(r["passed"]) is bool and whole(r["attempt"]) and r["attempt"] >= 1 else "passed must be true or false, attempt must be 1 or more"


def unit_result(tests):
    out = []
    for s in sorted({t["station"] for t in tests}):
        a = {t["attempt"]: t["passed"] for t in sorted(tests, key=lambda t: t["id"]) if t["station"] == s}
        out.append({"unit": tests[0]["unit"], "station": s, "attempts": max(a), "first_ok": a.get(1), "final_ok": a[max(a)], "gap": len(a) < max(a)})   # gap: a test result is missing
    return out


# ---- CASE-11 Gaming: one player's actions -> sessions
def check_play(r):
    T(r["ts"]); return None if whole(r["cents"]) and r["cents"] >= 0 else "cents must be a whole number of 0 or more"


def sessions(actions, gap=timedelta(minutes=30)):
    out = []
    for a in sorted(actions, key=lambda a: (a["ts"], a["id"])):
        if not out or T(a["ts"]) - T(out[-1]["ends"]) > gap: out.append({"player": a["player"], "starts": a["ts"], "ends": a["ts"], "actions": 0, "cents": 0})
        out[-1]["ends"] = a["ts"]; out[-1]["actions"] += 1; out[-1]["cents"] += a["cents"]
    return out


# ---- CASE-12 Social: one device's actions -> who did it. Anonymous actions go to the last member signed in, or to the first one afterwards.
def check_action(r):
    if r["kind"] not in ("view", "like", "login"): return f"unknown kind {r['kind']!r}"
    T(r["ts"]); return "a login needs a member" if r["kind"] == "login" and not r["member"] else None


def stitch(actions):
    actions = sorted(actions, key=lambda a: (a["ts"], a["id"])); who = next((a["member"] for a in actions if a["member"]), None); out = []
    for a in actions:
        how = "signed in" if a["member"] else "assigned" if who else "unknown"; who = a["member"] or who
        out.append({"action": a["id"], "device": a["device"], "person": who, "how": how})
    return out


# ---- CASE-15 Customer 360: records that share an identifier -> people; one person's records -> golden record
TRUST = {"shop": 3, "app": 2, "crm": 1}                                          # whose name do we believe?


def people(records, most_names=2):
    """Union-find over e-mail and phone. A value used by many different names is shared and connects nobody."""
    by, names, root = {}, {}, {r["rec"]: r["rec"] for r in records}
    for r in records:
        for k in ("email", "phone"):
            if r[k]: by.setdefault((k, r[k]), []).append(r["rec"]); names.setdefault((k, r[k]), set()).add(r["name"])
    def find(x):
        while root[x] != x: root[x] = root[root[x]]; x = root[x]
        return x
    for value, recs in by.items():
        if len(names[value] - {None}) > most_names: continue
        for other in recs[1:]: a, b = sorted((find(recs[0]), find(other))); root[b] = a
    return {r: find(r) for r in root}


def check_record(r):
    if r["source"] not in TRUST: return f"unknown source {r['source']!r}"
    D(r["updated_on"]); return "e-mail without @" if r["email"] and "@" not in r["email"] else None


def golden(records):
    pick = lambda f, key: max((r for r in records if r[f]), key=key, default={f: None})[f]; new = lambda r: (r["updated_on"], r["id"])
    return [{"person": records[0]["person"], "name": pick("name", lambda r: (TRUST[r["source"]], *new(r))), **{f: pick(f, new) for f in ("email", "phone", "city")}}]


# ---- CASE-17 Procurement: one order line's order, receipts and invoices -> pay or not, and why
def check_purchase(r):
    if r["type"] not in ("order", "receipt", "invoice"): return f"unknown type {r['type']!r}"
    return None if whole(r["qty"]) and r["qty"] > 0 and (r["type"] == "receipt" or whole(r["price"]) and r["price"] >= 0) else "qty must be above 0 and price a whole number of cents"


def three_way(facts, tolerance_pct=2):
    q = lambda t: sum(f["qty"] for f in facts if f["type"] == t); order = [f for f in facts if f["type"] == "order"]; bills = [f for f in facts if f["type"] == "invoice"]
    decision = ("no order" if not order else "invoiced more than ordered" if q("invoice") > q("order") else "invoiced, not received" if q("invoice") > q("receipt")
                else "price too high" if any(b["price"] * 100 > order[0]["price"] * (100 + tolerance_pct) for b in bills) else "invoice is missing" if q("invoice") < q("receipt") else "pay" if bills else "waiting")
    return [{"po_line": facts[0]["po_line"], "ordered": q("order"), "received": q("receipt"), "invoiced": q("invoice"), "decision": decision}]


# ---- CASE-23 HR: one employee's jobs -> what each ending means
def check_job(r):
    return None if D(r["valid_from"]) < D(r["valid_to"]) and 0 < r["fte"] <= 1 else "a job must end after it starts, with fte above 0 and up to 1"


def exits(jobs, forever="9999-12-31"):
    jobs = sorted(jobs, key=lambda j: j["valid_from"]); out = []
    for j, n in zip(jobs, jobs[1:] + [None]):
        if j["valid_to"] == forever: continue
        kind = "left" if n is None else "overlap, check" if n["valid_from"] < j["valid_to"] else "moved" if n["valid_from"] == j["valid_to"] else "came back"
        out.append({"employee": j["employee"], "dept": j["dept"], "ended": j["valid_to"], "kind": kind})
    return out


# ---- CASE-24 RAG: one question's label, search hits and answer -> where did it go wrong?
def check_trace(r):
    if r["type"] not in ("label", "hit", "answer"): return f"unknown type {r['type']!r}"
    return "rank must be 1 or more" if r["type"] == "hit" and not (whole(r["rank"]) and r["rank"] >= 1) else None


def outcome(facts):
    label = next((f for f in facts if f["type"] == "label"), None); a = next((f for f in facts if f["type"] == "answer"), None)
    if not label or not a: return [{"q": facts[0]["q"], "rank": None, "outcome": "incomplete"}]
    rank = min((f["rank"] for f in facts if f["type"] == "hit" and f["doc"] == label["doc"]), default=None)
    what = (("invented: no document has it" if a["answered"] else "rightly refused") if label["doc"] is None else "search: document not found" if rank is None
            else "refused, though found" if not a["answered"] else "correct" if a["grounded"] else "model: ignored the document")
    return [{"q": label["q"], "rank": rank, "outcome": what}]


# ---- CASE-25 Modernisation: one id in the old and the new system -> equal, explained or a real difference
def check_side(r):
    if r["side"] not in ("old", "new"): return f"unknown side {r['side']!r}"
    T(r["sold_at"]); return None if type(r["amount"]) in (int, float) else "amount must be a number"


def compare(facts, offset=timedelta(hours=1)):
    old, new = (next((f for f in facts if f["side"] == s), None) for s in ("old", "new"))
    finding = ("missing in new" if not new else "only in new" if not old else "amount differs" if abs(old["amount"] - new["amount"]) >= 0.005 else
               "other field differs" if old["customer"] != new["customer"] or T(old["sold_at"]) != T(new["sold_at"]) + offset else "note differs" if (old["note"] or "") != (new["note"] or "") else
               "explained: rounding" if old["amount"] != new["amount"] else "explained: empty text" if old["note"] == "" and new["note"] is None else "explained: UTC only")
    return [{"id": facts[0]["key"], "finding": finding}]
