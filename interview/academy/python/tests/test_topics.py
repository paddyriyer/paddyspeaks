import asyncio, itertools, json, random, sys, threading
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "topics"))
from backpressure import Frontier, pipeline
from chunks import fake_file, load, read_rows
from gil import Counter
from timemoney import allocate, day_bounds_utc, local_to_utc, tax


# --- PY-01
def race(method):
    c, gate = Counter(), threading.Barrier(2, timeout=0.3)
    def pause():
        try: gate.wait()                       # both threads have read before either writes, if the code allows that
        except threading.BrokenBarrierError: pass
    ts = [threading.Thread(target=getattr(c, method), args=(pause,)) for _ in range(2)]
    [t.start() for t in ts]; [t.join() for t in ts]
    return c.value

def test_lost_update_despite_the_gil(): assert race("unsafe") == 1
def test_lock_keeps_both_updates(): assert race("safe") == 2


# --- PY-04
@pytest.mark.parametrize("n,sizes", [(0, []), (3, [3]), (1000, [1000]), (2500, [1000, 1000, 500])])
def test_chunks_lose_nothing(n, sizes):
    got = []
    assert load(fake_file(n), got.append) == n
    assert [len(c) for c in got] == sizes and [r["id"] for c in got for r in c] == list(range(n))

def test_reading_is_lazy():
    seen = []
    source = (seen.append(i) or line for i, line in enumerate(fake_file(1000)))
    list(itertools.islice(read_rows(source), 3))
    assert len(seen) == 3

def test_a_generator_is_empty_the_second_time():
    rows = (r["amount"] for _, r in read_rows(fake_file(10)))
    assert (sum(rows), sum(rows)) == (45, 0)

def test_an_error_appears_only_when_consumed():
    rows = read_rows(["not json"])
    with pytest.raises(json.JSONDecodeError): next(rows)


# --- PY-09
@pytest.mark.parametrize("day,hours", [(date(2026, 3, 7), 24), (date(2026, 3, 8), 23), (date(2026, 11, 1), 25)])
def test_a_local_day_is_not_always_24_hours(day, hours):
    a, b = day_bounds_utc(day, "America/New_York")
    assert b - a == timedelta(hours=hours)

def test_days_neither_overlap_nor_leave_gaps():
    d = [day_bounds_utc(date(2026, 1, 1) + timedelta(days=i), "America/New_York") for i in range(365)]
    assert all(x[1] == y[0] for x, y in zip(d, d[1:]))

def test_impossible_and_ambiguous_times_are_refused():
    with pytest.raises(ValueError, match="not a valid"): local_to_utc(datetime(2026, 3, 8, 2, 30), "America/New_York")
    with pytest.raises(ValueError, match="ambiguous"): local_to_utc(datetime(2026, 11, 1, 1, 30), "America/New_York")
    assert local_to_utc(datetime(2026, 7, 1, 12), "America/New_York").hour == 16

def test_allocation():
    assert allocate(D("100.00"), [1, 1, 1]) == [D("33.34"), D("33.33"), D("33.33")]
    rng = random.Random(1)
    for _ in range(300):
        total, w = D(rng.randint(-10**6, 10**6)) / 100, [rng.randint(1, 9) for _ in range(rng.randint(1, 8))]
        assert sum(allocate(total, w)) == total
    with pytest.raises(ValueError): allocate(D("1.005"), [1])

def test_float_and_default_rounding_surprise():
    assert 0.1 + 0.2 != 0.3 and round(2.675, 2) == 2.67 and round(D("0.125"), 2) == D("0.12")
    assert tax(D("0.50"), D("0.25")) == D("0.13")


# --- PY-17
def test_frontier_waits_for_the_gap():
    f = Frontier()
    assert [f.finish(o) for o in (1, 2, 0, 4, 3)] == [0, 0, 3, 3, 5]

def run_pipeline(n, fail_at=None):
    read, wrote, rng = [], [], random.Random(3)
    async def source():
        for i in range(n): read.append(i); yield i, i
    async def fetch(i):
        await asyncio.sleep(rng.random() / 500)
        if i == fail_at: raise RuntimeError("boom")
        return i * 2
    async def write(o, v): wrote.append((o, v))
    return asyncio.run(pipeline(source(), fetch, write)), read, wrote

def test_bounded_and_complete():
    s, read, wrote = run_pipeline(300)
    assert s["running"] <= 8 and s["queued"] <= 16 and s["checkpoint"] == 300
    assert sorted(wrote) == [(i, i * 2) for i in range(300)] and wrote != sorted(wrote)   # complete, although out of order

def test_failure_stops_reading_and_never_skips():
    s, read, wrote = run_pipeline(10_000, fail_at=100)
    done = {o for o, _ in wrote}
    assert "boom" in s["error"] and len(read) < 200
    assert s["checkpoint"] <= 100 and set(range(s["checkpoint"])) <= done
