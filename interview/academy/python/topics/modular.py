"""PY-14: the decision in the middle, the outside world handed in. A test needs no network, no clock and no patches."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterable, Protocol
from evidence import write


class Source(Protocol):
    def orders_since(self, t: datetime) -> Iterable[dict]: ...


class Store(Protocol):
    def mark(self) -> datetime | None: ...
    def save(self, rows: list[dict], mark: datetime) -> None: ...


def plan(orders, now, lag=timedelta(minutes=5)):
    """Pure: which orders are final, and up to where may the mark move? Orders younger than `lag` can still change."""
    limit = now - lag; ready = sorted((o for o in orders if o["updated"] <= limit), key=lambda o: (o["updated"], o["id"]))
    return ready, (ready[-1]["updated"] if ready else None)


def run(source: Source, store: Store, clock) -> int:
    """The shell: reads, asks `plan`, writes. No decisions here."""
    start = store.mark() or datetime(1970, 1, 1, tzinfo=timezone.utc)
    ready, mark = plan(source.orders_since(start), clock())
    if ready: store.save(ready, mark)
    return len(ready)


@dataclass
class FakeSource:
    rows: list
    def orders_since(self, t): return [r for r in self.rows if r["updated"] > t]


@dataclass
class FakeStore:
    rows: dict = field(default_factory=dict)
    at: datetime | None = None
    fail: bool = False
    def mark(self): return self.at
    def save(self, rows, mark):
        if self.fail: raise ConnectionError("target is down")
        self.rows |= {r["id"]: r for r in rows}; self.at = mark


def main():
    t = lambda m: datetime(2026, 3, 1, 10, m, tzinfo=timezone.utc); src = FakeSource([{"id": 1, "updated": t(0)}, {"id": 2, "updated": t(8)}]); st = FakeStore(); out = []
    for name, now, fail in (("10:10", t(10), False), ("10:14, target is down", t(14), True), ("10:15", t(15), False), ("10:20", t(20), False)):
        st.fail = fail
        try: n = str(run(src, st, lambda: now))
        except ConnectionError as e: n = f"error: {e}"
        out.append([name, n, len(st.rows), st.at.strftime("%H:%M")])
    write("PY-14", runs=(["run at", "orders saved", "orders in the target", "mark"], out))


if __name__ == "__main__": main()
