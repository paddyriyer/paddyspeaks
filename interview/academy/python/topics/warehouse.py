"""DE-21: what an idle warehouse costs. Billing rule simulated: per second while it runs, at least 60 seconds per start."""
import json, random
from pathlib import Path


def queries(seed=5):
    """One working day: (start second, seconds of work). People from 8 to 18, a load every hour, a dashboard that refreshes every 5 minutes."""
    r = random.Random(seed)
    people = [(8 * 3600 + r.random() * 36_000, r.expovariate(1 / 12)) for _ in range(180)]
    loads = [(h * 3600 + 120, 150) for h in range(24)]
    dash = [(m * 300, 4) for m in range(288)]
    return people, loads, dash


def simulate(work, suspend, cold=6, speed=1.0):
    """Returns (hours billed, starts, seconds of real work). A query after a pause waits `cold` seconds: local cache is gone."""
    on = until = None; billed = starts = busy = 0
    for start, sec in sorted(work):
        if until is None or start > until + suspend:
            if until is not None: billed += max(60, until + suspend - on)
            on, until, starts, sec = start, start, starts + 1, sec + cold
        until = max(until, start + sec / speed); busy += sec / speed
    billed += max(60, until + suspend - on)
    return round(billed / 3600, 1), starts, round(busy / 3600, 1)


def results():
    people, loads, dash = queries(); every = people + loads + dash; out = []
    for name, work, s in (("everything, stops after 10 minutes", every, 600), ("everything, stops after 1 minute", every, 60),
                          ("dashboard every 30 minutes, stops after 1 minute", people + loads + [d for d in dash if d[0] % 1800 == 0], 60),
                          ("dashboard once an hour, with the load, stops after 1 minute", people + loads + [(h * 3600 + 280, 4) for h in range(24)], 60)):
        out.append([name, *simulate(work, s)])
    return out


def scanned_gb(rows, columns, wanted=None, days=1, of_days=1):
    """Bytes billed by a price per byte scanned: only the columns and partitions that are read. LIMIT doesn't appear, because it doesn't help."""
    return rows * sum(b for c, b in columns.items() if wanted is None or c in wanted) * days / of_days / 1e9


def main():
    cols = {"event_time": 8, "user_id": 8, "page": 60, "payload": 900, "amount": 8}; n = 2_000_000_000
    scan = [["select * … limit 100", scanned_gb(n, cols)], ["two columns", scanned_gb(n, cols, {"user_id", "amount"})], ["two columns, 7 of 365 days", scanned_gb(n, cols, {"user_id", "amount", "event_time"}, 7, 365)]]
    p = Path(__file__).parents[2] / "evidence" / "DE-21"; p.mkdir(exist_ok=True)
    (p / "tables.json").write_text(json.dumps({"DE-21:idle": {"cols": ["setup", "hours billed", "starts", "hours of work"], "rows": results()},
        "DE-21:scan": {"cols": ["query on 2 billion rows", "GB billed"], "rows": [[a, round(b, 1)] for a, b in scan]}}, indent=1) + "\n")
    print(*results(), *scan, sep="\n")


if __name__ == "__main__": main()
