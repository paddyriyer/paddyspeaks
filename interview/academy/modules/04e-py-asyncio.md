---
id: PY-17
title: Bounded concurrency: 10,000 requests without falling over
area: Production Python
minutes: 45
visual: py17
labs: python/topics/backpressure.py, python/tests/test_topics.py
evidence: EXECUTED (CPython asyncio, pytest; injected failure)
summary: gather() starts everything at once. A bounded queue slows the reader down, and the checkpoint waits for the gap.
---
## Candidate
You must call an API once for each of 10 million ids and store the answers. The first version:

```python
results = await asyncio.gather(*(fetch(i) for i in ids))
await save(results)
```

It works for a hundred ids. For all of them it runs out of memory, and the API blocks you.

Redesign it. Then: requests finish out of order, and the process dies at some point. Where do you restart?

## Learn
### Three limits
| Limit | Protects | Tool |
|---|---|---|
| Requests at the same time | Sockets, the API | Number of workers, or `Semaphore` |
| Requests per second | The API's quota | Rate limiter |
| Items waiting in memory | Your process | `Queue(maxsize=...)` |

A semaphore around `fetch` limits the first one only. With `gather`, 10 million coroutine objects still exist, all waiting for it.

### Backpressure
When the queue is full, `await queue.put(...)` waits. The reader stops reading until a worker is free. The slowest part sets the speed of the whole pipeline, and memory stays constant. Without a limit, a slow writer turns into an out-of-memory error an hour later.

### Failure
By default, `gather` raises the first exception, and **the other tasks continue in the background**. `TaskGroup` (Python 3.11) cancels the rest and waits for them, so nothing is left running.

## Trap
Saving the highest finished id as the checkpoint. Requests finish out of order: 7, 8 and 9 may be done while 6 is still running. If the process stops now and restarts from 10, id 6 is never fetched, and nothing reports it.

## Solution
A producer, a bounded queue and a fixed number of workers:

{{py:python/topics/backpressure.py:pipeline}}

The checkpoint is the end of the *unbroken* run of finished ids:

{{py:python/topics/backpressure.py:Frontier}}

Finish 1, then 2, and the checkpoint stays at 0. When 0 finishes, it moves to 3.

**What the tests prove:** never more than 8 requests at once and 16 items waiting; all 300 results are written, though out of order; and when id 100 of 10,000 fails, reading stops after fewer than 200 ids, and every id below the checkpoint has been written.

After a restart, ids above the checkpoint may be fetched again. That's fine as long as the write is idempotent: use the id as key.

### 60–90 second answer
"gather creates every task at once, so memory and the API both suffer. I'd use one producer, a bounded queue and a fixed number of workers. When workers fall behind, put waits, so reading slows down by itself. I choose the worker count from the API's quota and its latency, add a timeout per request, and retry only temporary errors. Results arrive out of order, so I can't save the highest id. I save the end of the unbroken run, and writes are keyed by id, so a repeat is harmless. With a TaskGroup, one permanent failure cancels the rest cleanly."

## Followups
1. Q: One slow id blocks the checkpoint for an hour. Now what?
   A: The set of finished ids above the gap grows, and a crash would repeat them all. Use a timeout per request, then move the id to a retry table and count it as handled. The checkpoint can pass, because the failure is stored.
2. Q: Eight workers, 200 ms per request. What's the maximum throughput?
   A: 8 / 0.2 = 40 requests a second. For 10 million ids that's almost three days. So the first question is whether the API has a bulk endpoint or an export.
3. Q: Someone calls `requests.get` in a coroutine.
   A: It's a blocking call, so it stops the whole event loop, and the requests run one at a time. Use an async client, or `asyncio.to_thread` for a library that has no async version. Debug mode logs slow callbacks.
4. Q: The API answers 429 to one worker. What do the other seven do?
   A: If each one backs off alone, they keep hitting the limit. Share the limit: one rate limiter for all workers, which pauses everyone until `Retry-After` has passed.
5. Q: Kubernetes sends SIGTERM and gives you 30 seconds.
   A: Stop the producer, let the workers finish what's in the queue within a deadline, save the checkpoint and exit. If the deadline passes, cancel. That's safe, since the checkpoint never claims unfinished work.
6. Q: Why not Spark for this?
   A: It works, but parallelism is harder to control: tasks times connections per task, plus retries and speculative copies that repeat calls. For limits measured in requests per second, one process is often enough and easier to control.

## Cards
- Q: [Trap] Does a semaphore solve gather() over ten million ids? | A: No. It limits requests, but all ten million coroutines still exist in memory.
- Q: [Definition] What is backpressure? | A: A slow consumer makes the producer wait, for example through a bounded queue, so memory stays constant.
- Q: [Correctness] Ids 7, 8 and 9 are done and 6 is running. What's the checkpoint? | A: 6 is the next one needed. Only the unbroken run below it is safe.
- Q: [Definition] gather() or TaskGroup when one task fails? | A: gather raises, and the others keep running. TaskGroup cancels them and waits.
- Q: [Scenario] 8 workers, 200 ms per call: requests per second? | A: At most 40.
- Q: [Trap] requests.get inside a coroutine: effect? | A: It blocks the event loop, so nothing runs concurrently. Use an async client or to_thread.
- Q: [Recovery] One id never answers and holds up the checkpoint. | A: Time out, store it for a later retry, and mark it as handled. Then the checkpoint can advance.
- Q: [Architecture] One worker gets a 429. Who should slow down? | A: All of them. The quota is shared, so the rate limiter must be too.
- Q: [Recovery] What do you do on SIGTERM? | A: Stop reading, finish the queue within a deadline, save the checkpoint, then exit.
- Q: [Correctness] Why must the write be idempotent here? | A: After a restart, ids above the checkpoint may be fetched and written again.

## References
- [Python: asyncio queues](https://docs.python.org/3/library/asyncio-queue.html)
- [Python: task groups](https://docs.python.org/3/library/asyncio-task.html#task-groups)
