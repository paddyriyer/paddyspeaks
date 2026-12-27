---
id: NB-09
title: An API that doesn't want you
kind: Python
level: Senior
minutes: 45
covers: PY-11, PY-17, PY-21
summary: Decide what to retry, wait politely, read pages while the data changes, and limit parallel requests.
---
No network is needed. The checks play the server, and time is simulated, so waiting costs nothing. Standard library only.
```python
import asyncio, random, threading

class ApiError(Exception):
    def __init__(self, status, retry_after=None):
        super().__init__(f"HTTP {status}")
        self.status, self.retry_after = status, retry_after
```
## Retry what can heal
Write `call(request, sleep, attempts=4)`. It calls `request()` and returns its result.

- Status 429 and all from 500 to 599 are tried again, up to `attempts` calls in total. Then the last error is raised.
- Every other status is raised immediately.
- Before attempt 2, 3, 4 wait at most 1, 2, 4 seconds: choose a random time between 0 and this limit. If the server sent `retry_after`, wait exactly that long.
```start
def call(request, sleep, attempts=4):
    raise NotImplementedError
```
```check
("works at the first attempt, without waiting", lambda: attempt(call, ["ok"]), ("ok", 1, 0)),
("heals after two errors", lambda: attempt(call, [503, 503, "ok"])[:2], ("ok", 3)),
("a 404 never heals", lambda: attempt(call, [404, "ok"]), ("HTTP 404", 1, 0)),
("gives up after four calls, without a last wait", lambda: attempt(call, [500] * 9)[:2] + (len(WAITS),), ("HTTP 500", 4, 3)),
("respects retry_after", lambda: attempt(call, [(429, 30), "ok"]), ("ok", 2, 30)),
("waiting times stay within 1, 2 and 4 seconds", lambda: limits_kept(call), True),
("a hundred clients don't all come back at once", lambda: spread(call) > 50, True),
```
```helpers
WAITS = []

def attempt(call, answers):
    WAITS.clear()
    answers, count = iter(answers), 0
    def request():
        nonlocal count
        count += 1
        a = next(answers)
        if isinstance(a, tuple): raise ApiError(*a)
        if isinstance(a, int): raise ApiError(a)
        return a
    try: result = call(request, WAITS.append)
    except ApiError as e: result = str(e)
    return result, count, sum(WAITS)

def limits_kept(call):
    for _ in range(200):
        attempt(call, [500] * 9)
        if not all(0 <= w <= limit for w, limit in zip(WAITS, (1, 2, 4))): return False
    return True

def spread(call):
    first = set()
    for _ in range(100):
        attempt(call, [500, "ok"]); first.add(round(WAITS[0], 6))
    return len(first)
```
### Hint
`random.uniform(0, 2 ** n)`. And look at the last round: there's nothing left to wait for.
### Solution
```python
def call(request, sleep, attempts=4):
    for n in range(attempts):
        try:
            return request()
        except ApiError as e:
            if not (e.status == 429 or 500 <= e.status <= 599) or n == attempts - 1:
                raise
            sleep(e.retry_after if e.retry_after is not None else random.uniform(0, 2 ** n))
```
Randomness is the important part. Without it, all clients that failed together come back together and overload the server again. For a request that *changes* something, you'd also need a key that lets the server recognise the repeat.
### Trap
```python
def call(request, sleep, attempts=4):
    for n in range(attempts):
        try:
            return request()
        except Exception as e:
            error = e
            sleep(2 ** n)
    raise error
```
It repeats a 404 four times, waits once more before giving up, ignores `retry_after`, and all clients wait for exactly the same time.
## Pages that don't slip
`fetch(after, limit)` returns at most `limit` rows with an `id` greater than `after`, sorted by `id`. (There's also an older one, `fetch_offset(offset, limit)`.) Write a generator `all_rows(api)` that returns every row that exists throughout the reading, exactly once, while other people insert and delete.
```start
def all_rows(api):
    raise NotImplementedError
    yield
```
```check
("a quiet table", lambda: list(all_rows(Api(7))), [1, 2, 3, 4, 5, 6, 7]),
("exactly two full pages", lambda: list(all_rows(Api(6))), [1, 2, 3, 4, 5, 6]),
("an empty table", lambda: list(all_rows(Api(0))), []),
("row 1 is deleted after the first page", lambda: list(all_rows(Api(7, delete_after_first=1))), [1, 2, 3, 4, 5, 6, 7]),
```
```helpers
class Api:
    page = 3
    def __init__(self, n, delete_after_first=None):
        self.ids, self.victim, self.calls = list(range(1, n + 1)), delete_after_first, 0
    def _after_call(self):
        self.calls += 1
        if self.calls > 20: raise RuntimeError("too many calls: does your loop end?")
        if self.calls == 1 and self.victim in self.ids: self.ids.remove(self.victim)
    def fetch(self, after, limit=3):
        rows = [i for i in self.ids if i > after][:limit]; self._after_call(); return rows
    def fetch_offset(self, offset, limit=3):
        rows = self.ids[offset:offset + limit]; self._after_call(); return rows
```
### Hint
After a row has been deleted, everything behind it moves up by one place. An `id` doesn't move.
### Solution
```python
def all_rows(api):
    last = 0
    while rows := api.fetch(last, api.page):
        yield from rows
        last = rows[-1]
```
The next page starts after the last id you've seen. The database finds that place in an index, so page 10,000 is as quick as page 1.
### Trap
```python
def all_rows(api):
    offset = 0
    while rows := api.fetch_offset(offset, api.page):
        yield from rows
        offset += len(rows)
```
Row 1 disappears, the others move up, and row 4 is skipped. Nobody notices one missing row among millions.
## Quick, but not too quick
Write `async def fetch_all(keys, fetch, limit)`. It calls `await fetch(key)` for all keys, with at most `limit` running at the same time. Return the results **in the order of the keys**. If one call fails, raise its error.
```start
async def fetch_all(keys, fetch, limit):
    raise NotImplementedError
```
```check
("results in the right order", lambda: parallel(fetch_all, 10, 3)[0], [k * k for k in range(10)]),
("never more than the limit", lambda: parallel(fetch_all, 30, 4)[1], at_most(4)),
("but the limit is used", lambda: parallel(fetch_all, 30, 4)[1] >= 4, True),
("an error isn't swallowed", lambda: parallel(fetch_all, 10, 3, broken=5), "ApiError"),
("no keys", lambda: parallel(fetch_all, 0, 3)[0], []),
```
```helpers
def run(coroutine):
    "Notebooks already have a running event loop, so this uses a thread of its own."
    box = {}
    def target():
        try: box["value"] = asyncio.run(coroutine)
        except BaseException as e: box["error"] = e
    t = threading.Thread(target=target); t.start(); t.join()
    if "error" in box: raise box["error"]
    return box["value"]

def parallel(fetch_all, n, limit, broken=None):
    running = most = 0
    async def fetch(key):
        nonlocal running, most
        running += 1; most = max(most, running)
        await asyncio.sleep(0.001 * (n - key) / max(n, 1))      # later keys finish earlier
        running -= 1
        if key == broken: raise ApiError(500)
        return key * key
    try: return run(fetch_all(range(n), fetch, limit)), most
    except (ApiError, ExceptionGroup): return "ApiError"
```
### Hint
`asyncio.Semaphore(limit)` around each call, and `asyncio.gather`, which returns results in the order of its arguments.
### Solution
```python
async def fetch_all(keys, fetch, limit):
    gate = asyncio.Semaphore(limit)
    async def one(key):
        async with gate:
            return await fetch(key)
    return await asyncio.gather(*(one(k) for k in keys))
```
Simple and right for thousands of keys. For millions, don't create all tasks at once: use a bounded queue with a fixed number of workers, as in PY-17.
### Trap
```python
async def fetch_all(keys, fetch, limit):
    results, keys = [], list(keys)
    for i in range(0, len(keys), limit):
        results += await asyncio.gather(*(fetch(k) for k in keys[i:i + limit]), return_exceptions=True)
    return results
```
`return_exceptions=True` puts the error into the results list as if it were a value. The caller stores it or skips it. Also, each block waits for its slowest call.
