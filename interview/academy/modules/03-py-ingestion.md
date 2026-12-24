---
id: PY-11
title: API ingestion that survives failure
area: Production Python
minutes: 55
visual: py11
labs: python/ingest.py, python/validate.py, python/tests/test_labs.py
evidence: EXECUTED (CPython, pytest, simulated clock and transport)
summary: Retry only what can heal, bound everything, and commit the data with its cursor.
---
## Candidate
A partner exposes `GET /orders?cursor=…`. Pages overlap, the service returns 429 with `Retry-After`, 5xx and timeouts, and the token sometimes expires. Your job runs every ten minutes and is occasionally killed.

Write an ingester that never loses an order and never shows one twice. Then show how you would test it without the real API.

## Learn
### Classify before you retry
| Outcome | Retry? | Reason |
|---|---|---|
| Timeout, connection reset, 500, 502, 503, 504 | Yes, with backoff | May heal. The request may also have *succeeded*, so repeating it must be safe |
| 429 | Yes, not before `Retry-After` | The server told you when |
| 401, 403 | No (one token refresh at most) | Repeating a bad credential can lock the account |
| 400, 404, 422 | No | The request is wrong and will stay wrong |
| Cursor that doesn't advance | No, fail loudly | Otherwise the loop never ends and looks busy |

### Why jitter
Clients that failed together retry together. Exponential backoff spaces the waves out but keeps them synchronised; randomness breaks the waves up. Full jitter picks a uniform delay between zero and the capped exponential. The AWS Architecture Blog simulation reports jitter cutting the call count by more than half with 100 contending clients (**PUBLISHED**, not measured here).

When the server sends `Retry-After`, that is a floor. The lab adds jitter *on top of it*, so clients don't all return at the same second.

### Three limits, not one
- **Attempts**: stops hopeless repetition.
- **Deadline**: total time, so that ten retries at 30 s can't outlive the schedule.
- **In-flight window**: `bounded_map` stops submitting when the consumer falls behind. `ThreadPoolExecutor.map` over a huge iterable submits everything up front, which is an unbounded queue in disguise (Python 3.14 adds a `buffersize` argument for this).

### The GIL here
Threads are fine for this job: they spend their time waiting on sockets, and CPython releases the GIL during blocking I/O. Decompressing and parsing gigabytes in pure Python is CPU work, and needs processes, a native library, or Spark.

### Where the guarantee comes from
Pages arrive **at least once**. The target key makes a repeat harmless. The page and its next cursor commit in the *same transaction*, so no crash can separate them. Together: no lost rows and no duplicate rows *in this target*. That is a much narrower claim than "exactly once".

## Trap
```python
for attempt in range(10):
    try:
        page = requests.get(url, params={"cursor": cursor}).json()   # no timeout, status ignored
        save_cursor(page["next_cursor"])                             # advances first
        insert(page["items"])                                        # crash here = page lost forever
        break
    except Exception:                                                # retries a 401 ten times
        time.sleep(2 ** attempt)                                     # every client in step
```
Five separate bugs. The serious one is silent: the cursor moves before the data is safe.

## Solution
The core of `python/ingest.py`:
```python
def commit_page(self, stream, rows, cursor):
    self.db.execute("begin immediate")
    try:
        self.db.executemany(UPSERT_IF_NEWER, rows_as_tuples)
        self.db.execute("insert or replace into checkpoint values(?,?,?)", (stream, cursor, cursor is None))
        self.db.execute("commit")
    except BaseException:
        self.db.execute("rollback")
        raise
```
`UPSERT_IF_NEWER` ends with `where excluded.version > orders.version`, so a stale page can't overwrite a newer order.

### What the tests inject
| Fault | Assertion |
|---|---|
| Timeout, then 503, then reset | All five orders arrive; exactly three sleeps |
| 429 with `Retry-After: 7` | First wait is at least 7 s |
| 401 | One call, zero sleeps |
| Permanent 500 | Stops at the attempt limit; separately, never passes the deadline |
| Death after page 1 | A new process starts at cursor `a`, not at the beginning |
| Bad row in the middle of a page | Neither the page nor the cursor is saved |
| Same cursor twice | Raises instead of looping |

Clock, sleep, random source and transport are injected, so the suite needs no network and doesn't wait.

### Validation and quarantine
`validate.py` sends every input line to exactly one place and keeps the raw text with a hash and structured reasons. Money must arrive as a **string**: a JSON number like `10.10` becomes a binary float in most parsers. A timestamp with no offset is rejected, because guessing the zone can move a sale to another day. Then `gate()` stops the publish if the reject rate is abnormal, since 40% quarantined isn't a data problem but an outage.

### 60–90 second answer
"I split failures into those that can heal and those that can't. Timeouts, 5xx and 429 are retried with full jitter, a limit on attempts and an overall deadline; Retry-After is respected as a minimum. A 401 fails immediately. Fetching is at-least-once, so the target is an upsert on order id guarded by version. The key decision is that the page and its next cursor commit in one transaction. If the process dies before the commit, both are absent and we refetch; after it, both are there. If the target can't share a transaction with the checkpoint, I write the data first and make the batch idempotent. I test by injecting the transport and the clock."

## Hardening
What this teaching version leaves out: token refresh, the HTTP-date form of `Retry-After`, a circuit breaker shared across workers, schema registry checks, metrics export, and a landing zone for raw responses so you can replay without calling the partner again. SQLite stands in for the warehouse.

## Followups
1. Q: The API filters by `updated_since`. What can you still miss?
   A: Records that commit late with an earlier timestamp, and records that share the boundary timestamp. I overlap the window by more than the longest expected delay, rely on the idempotent upsert, and run a periodic key reconciliation, because no overlap is provably long enough.
2. Q: You doubled the worker threads and throughput fell. Why?
   A: Most likely the server's rate limit: more 429s, more backoff. The limit must be shared by all workers, not one per thread. I'd compare request rate, 429 share and latency before touching thread count.
3. Q: Is a retried POST safe?
   A: Only with an idempotency key the server honours, or a natural key it de-duplicates on. A timeout means unknown, not failed.
4. Q: How does a deleted order show up?
   A: In an incremental feed, often not at all. I need delete events, a status field, or a periodic full key comparison. I'd raise that with the partner on day one.
5. Q: Your cursor expires after 24 hours and the job was down for two days.
   A: The cursor can't be the only recovery path. I also store the highest confirmed business watermark, start a new cursor from there minus an overlap, and let the upsert absorb the repeats.

## Cards
- Q: [Mechanism] Why isn't exponential backoff enough without jitter? | A: Clients that failed together stay synchronised and retry in waves. Random delays spread the load.
- Q: [Diagnosis] A request times out. Did it fail? | A: Unknown. The server may have completed it. Repeat only if the operation is idempotent.
- Q: [Failure] Cursor is saved, then the process dies before the insert. Result? | A: The page is lost silently: on restart the job continues after it. Save data first, or both in one transaction.
- Q: [Trade-off] Retry-After says 30. Why wait 30 plus something? | A: 30 is the minimum. Added jitter stops every throttled client returning at the same instant.
- Q: [Trap] Is Retry-After always a number of seconds? | A: No. HTTP also allows a date. Parse both, or fall back to your own backoff.
- Q: [Mechanism] Why are threads useful for API calls in spite of the GIL? | A: The GIL is released during blocking I/O, so waiting overlaps. CPU-bound parsing does not benefit in the standard build.
- Q: [Code] pool.map(fn, ten_million_ids): what's the risk? | A: All tasks are submitted up front, so memory grows with the input. Keep a bounded window of outstanding futures.
- Q: [Trap] Why reject a timestamp without an offset instead of assuming UTC? | A: A wrong guess moves events across a day or month boundary, and nothing ever errors.
- Q: [Trap] Why parse money from a string? | A: A JSON number usually becomes a binary float, which can't represent 0.10 exactly and loses the original scale.
- Q: [Architecture] How do you test retry logic without slow tests? | A: Inject the clock, sleep, random source and transport. Assert on the recorded sleeps.
- Q: [Recovery] The reject rate jumps from 0.1% to 40%. Load the good 60%? | A: No. Stop at the gate: it is probably an upstream schema change. Publishing 60% creates a believable but wrong total.

## References
- [AWS Architecture Blog: exponential backoff and jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/)
- [AWS Builders' Library: timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter)
- [RFC 9110, section 10.2.3: Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3)
- [Python: concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html)
