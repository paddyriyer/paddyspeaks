"""DE-20: three alarms on the same daily row counts, and which reports a broken table reaches."""
import json, random, statistics
from pathlib import Path

WEEK = (1.0, 1.02, 1.0, 1.05, 1.2, 0.55, 0.4)            # Monday to Sunday
INCIDENTS = {71: ("half of Tuesday's files missing", 0.5), 87: ("a Thursday loaded twice", 2.0), 102: ("a Friday 25% too low", 0.75), 116: ("a Friday with no data", 0.0), 124: ("a Saturday 40% too low", 0.6)}


def history(days=140, seed=11):
    r = random.Random(seed)
    return [round(100_000 * (1 + d * 0.002) * WEEK[d % 7] * r.gauss(1, 0.04) * INCIDENTS.get(d, ("", 1))[1]) for d in range(days)]


def fixed(past, today): return today < 50_000                                                  # "tell me when it's below 50,000"


def sigma(past, today):
    w = past[-28:]; return abs(today - statistics.mean(w)) > 3 * statistics.stdev(w)


def same_weekday(past, today, weeks=6, limit=0.18):
    """Compare with the middle of the last six of the same weekday. A median isn't moved by one earlier incident."""
    usual = statistics.median(past[-7 * k] for k in range(1, weeks + 1)); return abs(today / usual - 1) > limit


def score(alarm, data, start=56):
    hits = [d for d in range(start, len(data)) if alarm(data[:d], data[d])]
    return sorted(set(hits) & set(INCIDENTS)), sorted(set(hits) - set(INCIDENTS))


FLOW = {"orders_raw": ["orders"], "customers_raw": ["customers"], "orders": ["sales_daily", "fraud_features"], "customers": ["sales_daily", "crm_export"],
        "sales_daily": ["CFO dashboard", "sales report"], "fraud_features": ["fraud model"], "crm_export": [], "CFO dashboard": [], "sales report": [], "fraud model": []}


def reached(table, flow=FLOW):
    """Everything downstream of a table, nearest first."""
    out, todo = [], [table]
    while todo:
        for n in flow[todo.pop(0)]:
            if n not in out: out.append(n); todo.append(n)
    return out


def first_broken(flow, broken):
    """Broken tables that have no broken table before them: where to start looking."""
    up = {n: [p for p, c in flow.items() if n in c] for n in flow}
    return sorted(b for b in broken if not set(up[b]) & set(broken))


def main():
    data = history(); rows = []
    for name, f in (("fixed limit of 50,000", fixed), ("3 standard deviations, last 28 days", sigma), ("same weekday, 18%", same_weekday)):
        hit, false = score(f, data); rows.append([name, len(hit), len(INCIDENTS) - len(hit), len(false)])
    found = {n: score(f, data)[0] for n, f in (("f", fixed), ("s", sigma), ("w", same_weekday))}
    each = [[t, data[d], *("found" if d in found[k] else "missed" for k in "fsw")] for d, (t, _) in INCIDENTS.items()]
    p = Path(__file__).parents[2] / "evidence" / "DE-20"; p.mkdir(exist_ok=True)
    (p / "tables.json").write_text(json.dumps({"DE-20:alarms": {"cols": ["alarm", "incidents found", "incidents missed", "false alarms in 12 weeks"], "rows": rows},
        "DE-20:incidents": {"cols": ["incident", "rows", "fixed limit", "standard deviations", "same weekday"], "rows": each},
        "DE-20:reach": {"cols": ["broken table", "what it reaches"], "rows": [[t, ", ".join(reached(t))] for t in ("orders_raw", "customers_raw")]}}, indent=1) + "\n")
    print(*rows, *each, reached("orders_raw"), sep="\n")


if __name__ == "__main__": main()
