"""DE-19: test a batch before readers can see it. Write, audit, publish."""
import json, statistics
from dataclasses import dataclass, field
from pathlib import Path

CONTRACT = {"key": "order_id", "required": ("order_id", "customer_id", "amount"), "bad_rows_allowed": 0.02, "volume": (0.7, 1.5), "median": (0.5, 2.0)}


def split(rows, c=CONTRACT):
    """Row rules: a broken row goes to quarantine, with a reason."""
    good, bad, seen = [], [], set()
    for r in rows:
        why = next((f"{k} is missing" for k in c["required"] if r.get(k) is None), None) or ("duplicate key" if r[c["key"]] in seen else None)
        if why: bad.append((why, r))
        else: seen.add(r[c["key"]]); good.append(r)
    return good, bad


def audit(rows, last, c=CONTRACT):
    """Batch rules: things that no single row can show. Returns (good rows, quarantined rows, reasons to stop)."""
    good, bad = split(rows, c); stop = []
    if len(bad) > c["bad_rows_allowed"] * max(len(rows), 1): stop.append(f"{len(bad)} of {len(rows)} rows broken")
    if last:
        low, high = c["volume"]; ratio = len(rows) / len(last)
        if not low <= ratio <= high: stop.append(f"{ratio:.0%} of the usual rows")
        if good:
            low, high = c["median"]; m = statistics.median(r["amount"] for r in good) / statistics.median(r["amount"] for r in last)
            if not low <= m <= high: stop.append(f"typical amount is {m:g} times the last one")
    return good, bad, stop


@dataclass
class Table:
    """Readers see `versions[current]`. Publishing moves one pointer, so nobody ever sees half a load."""
    versions: list = field(default_factory=list)
    current: int = -1
    quarantine: list = field(default_factory=list)

    def read(self): return self.versions[self.current] if self.current >= 0 else []

    def load(self, rows):
        good, bad, stop = audit(rows, self.read())
        self.versions.append(good); self.quarantine += bad        # written, but not visible yet
        if not stop: self.current = len(self.versions) - 1
        return stop


def batches():
    day = lambda n=100, f=1: [{"order_id": i, "customer_id": i % 9 + 1, "amount": (20 + i % 30) * f} for i in range(n)]
    empty = lambda k: [r | ({"customer_id": None} if r["order_id"] < k else {}) for r in day()]
    return [("a normal day", day()), ("one customer missing", empty(1)), ("30 customers missing", empty(30)), ("one file missing", day(48)),
            ("the file was sent twice", day() + day()), ("amounts in cents", day(f=100)), ("a normal day again", day(104))]


def results():
    t, out = Table(), []
    for name, rows in batches():
        naive = "passes" if all(r.get("order_id") is not None for r in rows) else "stops"
        stop = t.load(rows); out.append([name, naive, "; ".join(stop) or "published", len(t.read()), sum(r["amount"] for r in t.read())])
    return out


def main():
    p = Path(__file__).parents[2] / "evidence" / "DE-19"; p.mkdir(exist_ok=True)
    (p / "tables.json").write_text(json.dumps({"DE-19:batches": {"cols": ["batch", "test for an empty order id", "audit before publishing", "rows readers see", "revenue readers see"], "rows": results()}}, indent=1) + "\n")
    print(*results(), sep="\n")


if __name__ == "__main__": main()
