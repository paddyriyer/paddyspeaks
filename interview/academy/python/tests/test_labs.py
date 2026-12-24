import json, random, sys, threading, time
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path
import sqlite3
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ingest import *
from validate import validate, gate
import cdc
from cdc import Change
from checkpoint import Pipeline, Crash, POINTS
from reconcile import reconcile

PAGES = {None: ([1, 2], "a"), "a": ([3, 4], "b"), "b": ([4, 5], None)}  # order 4 is on two pages


class Fake:
    def __init__(self, faults=()): self.faults, self.calls = list(faults), []
    def get(self, path, params, timeout):
        self.calls.append(params.get("cursor"))
        if self.faults:
            f = self.faults.pop(0)
            if isinstance(f, Exception): raise f
            if f: return Response(f[0], {}, f[1])
        ids, nxt = PAGES[params.get("cursor")]
        return Response(200, {"items": [{"order_id": str(i), "version": 1} for i in ids], "next_cursor": nxt}, {})


class Clock:
    def __init__(self): self.t, self.sleeps = 0.0, []
    def __call__(self): return self.t
    def sleep(self, s): self.sleeps.append(s); self.t += s


def client(fake, clock, **kw): return Client(fake, RetryPolicy(**kw), clock=clock, sleep=clock.sleep, rng=random.Random(1))
def ids(store): return [r[0] for r in store.db.execute("select order_id from orders order by 1")]


def test_transient_failures_recover():
    f, c, s = Fake([TimeoutError(), (503, {}), ConnectionResetError()]), Clock(), Store(":memory:")
    assert ingest(client(f, c), s, "o") == 3 and ids(s) == list("12345") and len(c.sleeps) == 3

def test_429_waits_at_least_retry_after():
    f, c = Fake([(429, {"Retry-After": "7"})]), Clock()
    client(f, c).get("/orders", {}); assert c.sleeps[0] >= 7

def test_auth_failure_is_not_retried():
    f, c = Fake([(401, {})]), Clock()
    with pytest.raises(PermanentError): client(f, c).get("/orders", {})
    assert len(f.calls) == 1 and c.sleeps == []

def test_retries_are_bounded_by_attempts_and_deadline():
    f, c = Fake([(500, {})] * 99), Clock()
    with pytest.raises(TransientError): client(f, c, attempts=4).get("/orders", {})
    assert len(f.calls) == 4
    f, c = Fake([(429, {"Retry-After": "50"})] * 99), Clock()
    with pytest.raises(TransientError): client(f, c, attempts=99, deadline=120).get("/orders", {})
    assert c.t <= 120

def test_resume_continues_from_the_committed_cursor(tmp_path):
    p = str(tmp_path / "x.db"); f = Fake([None] + [(500, {})] * 5)
    with pytest.raises(TransientError): ingest(client(f, Clock()), Store(p), "o")
    f2 = Fake(); s = Store(p); ingest(client(f2, Clock()), s, "o")
    assert f2.calls == ["a", "b"] and ids(s) == list("12345")

def test_page_and_cursor_are_atomic():
    s = Store(":memory:")
    with pytest.raises(KeyError): s.commit_page("o", [{"order_id": "1", "version": 1}, {"bad": 1}], "a")
    assert ids(s) == [] and s.checkpoint("o") == (None, False)

def test_older_version_never_overwrites():
    s = Store(":memory:"); s.commit_page("o", [{"order_id": "1", "version": 5}], "a"); s.commit_page("o", [{"order_id": "1", "version": 4}], "b")
    assert s.db.execute("select version from orders").fetchone() == (5,)

def test_stuck_cursor_is_detected():
    class Stuck:
        def get(self, *a, **k): return Response(200, {"items": [], "next_cursor": "z"}, {})
    with pytest.raises(PermanentError): ingest(client(Stuck(), Clock()), Store(":memory:"), "o")

def test_token_bucket_paces():
    c = Clock(); b = TokenBucket(2, 1, c, c.sleep)
    for _ in range(5): b.take()
    assert c.t == pytest.approx(2.0)

def test_bounded_map_limits_in_flight_and_keeps_order():
    lock, live, peak, started = threading.Lock(), 0, 0, 0
    def work(x):
        nonlocal live, peak, started
        with lock: live += 1; started += 1; peak = max(peak, live)
        time.sleep(.005)
        with lock: live -= 1
        return x
    g = bounded_map(work, iter(range(1000)), 3, 6); first = next(g); assert started <= 6
    assert [first] + [next(g) for _ in range(50)] == list(range(51)) and peak <= 3; g.close()


GOOD = {"order_id": "1", "event_ts": "2026-03-01T23:30:00-08:00", "currency": "USD", "amount": "10.00"}
@pytest.mark.parametrize("line,reason", [
    ("{bad", "INVALID_JSON"), ("[1]", "NOT_AN_OBJECT"), ('{"a":1,"a":2}', "INVALID_JSON"),
    (json.dumps({**GOOD, "order_id": None}), "MISSING:order_id"), (json.dumps({**GOOD, "amount": 10.1}), "WRONG_TYPE:amount"),
    (json.dumps({**GOOD, "amount": "NaN"}), "NONFINITE:amount"), (json.dumps({**GOOD, "amount": "Infinity"}), "NONFINITE:amount"),
    (json.dumps({**GOOD, "amount": "ten"}), "NOT_DECIMAL:amount"), (json.dumps({**GOOD, "amount": "10.001"}), "PRECISION:amount"),
    (json.dumps({**GOOD, "currency": "JPY", "amount": "10.5"}), "PRECISION:amount"), (json.dumps({**GOOD, "currency": "ZZZ"}), "UNKNOWN_CURRENCY"),
    (json.dumps({**GOOD, "event_ts": "2026-03-01T10:00:00"}), "NAIVE_TIMESTAMP"), (json.dumps({**GOOD, "event_ts": "soon"}), "BAD_TIMESTAMP"),
    (json.dumps({**GOOD, "discount": "1"}), "UNEXPECTED_FIELD:discount")])
def test_rejection_reasons(line, reason):
    good, bad = validate([line]); assert not good and bad[0].reasons == (reason,) and bad[0].raw == line

def test_every_line_is_accounted_for_and_time_is_utc():
    g = json.dumps(GOOD); lines = [g, g, json.dumps({**GOOD, "amount": "11.00"}), "x"]
    good, bad = validate(lines); assert len(good) + len(bad) == len(lines)
    assert [b.reasons[0] for b in bad] == ["DUPLICATE_IDENTICAL", "DUPLICATE_CONFLICT", "INVALID_JSON"]
    assert good[0].event_ts == datetime(2026, 3, 2, 7, 30, tzinfo=timezone.utc)

def test_gate():
    gate(99, 1)
    for a, r in ((90, 10), (0, 0)):
        with pytest.raises(RuntimeError): gate(a, r)


CDC = [Change(1, 10, "I", 1, "a"), Change(1, 20, "U", 2, "b"), Change(1, 30, "D", 3, None), Change(1, 20, "U", 4, "b"),
       Change(2, 11, "I", 1, "x"), Change(2, 25, "U", 5, "z"), Change(2, 22, "U", 6, "y"), Change(3, 12, "I", 2, "k"), Change(3, 12, "I", 2, "k")]
def test_arrival_order_is_wrong(): assert cdc.wrong_latest_by_arrival(CDC) == {1: "b", 2: "y", 3: "k"}

def test_any_order_and_any_batching_converges():
    for seed in range(200):
        r = random.Random(seed); ev = CDC * 2; r.shuffle(ev); db = sqlite3.connect(":memory:")
        while ev:
            n = r.randint(1, 5); cdc.apply(db, ev[:n]); ev = ev[n:]
        assert cdc.current(db) == {2: "z", 3: "k"}

def test_conflicting_version_is_an_error():
    with pytest.raises(cdc.ConflictingVersion): cdc.latest([Change(1, 5, "U", 1, "a"), Change(1, 5, "U", 2, "b")])


def crash_once(point, nth):
    seen = 0
    def f(p):
        nonlocal seen
        if p == point:
            seen += 1
            if seen == nth: raise Crash(p)
    return f

def crashed(tmp, point, nth=2, **kw):
    a = dict(source=range(1, 9), db=str(tmp / "s.db"), ckpt=tmp / "c.json", **kw)
    with pytest.raises(Crash): Pipeline(**a, crash=crash_once(point, nth)).run()
    p = Pipeline(**a); p.run(); return p.values()

WANT = [i * 10 for i in range(1, 9)]
@pytest.mark.parametrize("point", POINTS)
def test_every_crash_point_recovers_exactly(tmp_path, point): assert crashed(tmp_path, point) == WANT
def test_without_idempotence_replay_duplicates(tmp_path): assert crashed(tmp_path, "after_commit", idempotent=False) == sorted(WANT + [40, 50, 60])
def test_checkpoint_first_loses_a_batch(tmp_path): assert crashed(tmp_path, "after_checkpoint", checkpoint_first=True) == [10, 20, 30, 70, 80]


NOW = datetime(2026, 3, 2, tzinfo=timezone.utc)
def rec(s, t, lag=0, **k):
    return [f.check for f in reconcile(s, t, key="id", amount="amt", required=["cur"], schema={"amt": D}, watermark=NOW - timedelta(hours=lag), now=NOW, max_lag=timedelta(hours=2))]
def row(i, a, **k): return {"id": i, "amt": D(a), "cur": "USD", **k}
def test_clean(): assert rec([row(1, "5")], [row(1, "5")]) == []
def test_equal_count_and_total_still_wrong():
    assert rec([row(1, "80"), row(2, "70"), row(3, "25")], [row(1, "85"), row(2, "65"), row(4, "25")]) == ["MISSING_IN_TARGET", "UNEXPECTED_IN_TARGET", "AMOUNT_DIFF", "AMOUNT_DIFF"]
def test_duplicate_hidden_by_missing_row(): assert rec([row(1, "5"), row(2, "5")], [row(1, "5"), row(1, "5")]) == ["DUPLICATE_KEY", "MISSING_IN_TARGET"]
def test_completeness_schema_invariant_freshness():
    assert rec([row(1, "5")], [{"id": 1, "amt": D("5"), "cur": None, "refunded": D("6")}], lag=5) == ["INCOMPLETE", "INVARIANT_REFUND_GT_SALE", "STALE"]
