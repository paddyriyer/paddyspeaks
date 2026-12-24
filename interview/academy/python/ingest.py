"""PY-LAB-01: resumable cursor ingestion from a REST API (standard library only).

Guarantee: at-least-once fetch + idempotent upsert = no lost and no duplicated *rows in the target*.
The page and its next cursor commit in ONE transaction, so there is no window between them.
"""
from __future__ import annotations

import json
import logging
import random
import sqlite3
import time
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator, Mapping, Protocol

log = logging.getLogger("academy.ingest")


@dataclass(frozen=True)
class Response:
    status: int
    body: Mapping[str, Any]
    headers: Mapping[str, str]


class Transport(Protocol):
    def get(self, path: str, params: Mapping[str, str], timeout: float) -> Response: ...


class TransientError(Exception):
    """Timeout, connection reset, 429 or 5xx: worth retrying."""


class PermanentError(Exception):
    """400/401/403/404: retrying cannot help and may lock the account."""


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 5
    base: float = 0.5
    cap: float = 30.0
    deadline: float = 120.0

    def delay(self, attempt: int, retry_after: float | None, rng: random.Random) -> float:
        # Full jitter spreads clients out. Retry-After is a floor set by the server, so jitter is added on top.
        jitter = rng.uniform(0, min(self.cap, self.base * 2 ** attempt))
        return jitter if retry_after is None else retry_after + jitter


class TokenBucket:
    def __init__(self, rate: float, burst: int, clock: Callable[[], float], sleep: Callable[[float], None]):
        self.rate, self.burst, self.clock, self.sleep = rate, burst, clock, sleep
        self.tokens, self.last = float(burst), clock()

    def take(self) -> None:
        now = self.clock()
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens < 1:
            self.sleep((1 - self.tokens) / self.rate)
            self.last, self.tokens = self.clock(), 1.0
        self.tokens -= 1


class Client:
    def __init__(self, transport: Transport, policy: RetryPolicy = RetryPolicy(), bucket: TokenBucket | None = None,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
                 rng: random.Random | None = None):
        self.t, self.p, self.bucket, self.clock, self.sleep = transport, policy, bucket, clock, sleep
        self.rng = rng or random.Random()

    def get(self, path: str, params: Mapping[str, str]) -> Mapping[str, Any]:
        start, last = self.clock(), None
        for attempt in range(self.p.attempts):
            if self.bucket:
                self.bucket.take()
            retry_after = None
            try:
                r = self.t.get(path, params, timeout=10.0)
                if r.status == 200:
                    return r.body
                if r.status != 429 and r.status < 500:
                    raise PermanentError(f"HTTP {r.status} for {path}")
                ra = r.headers.get("Retry-After", "")
                retry_after = float(ra) if ra.isdigit() else None  # the HTTP-date form needs its own parser
                last = TransientError(f"HTTP {r.status}")
            except (TimeoutError, ConnectionError) as e:
                last = TransientError(repr(e))
            wait = self.p.delay(attempt, retry_after, self.rng)
            if attempt + 1 == self.p.attempts or self.clock() - start + wait > self.p.deadline:
                break
            log.warning("retry path=%s attempt=%d wait=%.2fs cause=%s", path, attempt + 1, wait, last)
            self.sleep(wait)
        raise TransientError(f"gave up on {path}: {last}") from last


SCHEMA = """
create table if not exists orders(order_id text primary key, version integer not null, payload text not null);
create table if not exists checkpoint(stream text primary key, cursor text, done integer not null);
"""


class Store:
    """Target and checkpoint share one database, hence one transaction. When they cannot, see checkpoint.py."""

    def __init__(self, path: str):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript(SCHEMA)

    def checkpoint(self, stream: str) -> tuple[str | None, bool]:
        row = self.db.execute("select cursor, done from checkpoint where stream=?", (stream,)).fetchone()
        return (row[0], bool(row[1])) if row else (None, False)

    def commit_page(self, stream: str, rows: Iterable[Mapping[str, Any]], cursor: str | None) -> None:
        self.db.execute("begin immediate")
        try:
            self.db.executemany(
                "insert into orders values(?,?,?) on conflict(order_id) do update set version=excluded.version, "
                "payload=excluded.payload where excluded.version > orders.version",
                [(r["order_id"], r["version"], json.dumps(r, sort_keys=True)) for r in rows])
            self.db.execute("insert or replace into checkpoint values(?,?,?)", (stream, cursor, cursor is None))
            self.db.execute("commit")
        except BaseException:
            self.db.execute("rollback")
            raise


def ingest(client: Client, store: Store, stream: str) -> int:
    cursor, done = store.checkpoint(stream)
    pages = 0
    while not done:
        page = client.get("/orders", {"cursor": cursor} if cursor else {})
        nxt = page.get("next_cursor")
        if nxt is not None and nxt == cursor:
            raise PermanentError(f"cursor did not advance: {cursor}")  # otherwise an infinite loop
        store.commit_page(stream, page["items"], nxt)
        cursor, done, pages = nxt, nxt is None, pages + 1
    return pages


def bounded_map(fn: Callable[[Any], Any], items: Iterable[Any], workers: int, window: int) -> Iterator[Any]:
    """Ordered results with at most `window` requests outstanding: the consumer's pace limits the producer."""
    with ThreadPoolExecutor(workers) as pool:
        pending: deque[Future] = deque()
        try:
            for it in items:
                pending.append(pool.submit(fn, it))
                if len(pending) >= window:
                    yield pending.popleft().result()
            while pending:
                yield pending.popleft().result()
        finally:
            for f in pending:
                f.cancel()
