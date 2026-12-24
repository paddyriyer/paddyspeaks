---
id: PY-01
title: Threads, processes and the GIL: four workers, no speedup
area: Production Python
minutes: 35
visual: py01
labs: python/topics/gil.py, python/tests/test_topics.py
evidence: EXECUTED (CPython 3.13 with the GIL, 4 cores)
summary: Threads made waiting four times faster and calculation slower. And the GIL does not protect your counter.
---
## Candidate
A job downloads 400 files, then parses each in pure Python. It takes an hour. A colleague added a `ThreadPoolExecutor` with four workers to both steps.

The download became about four times faster. The parsing didn't improve at all.

1. Explain both results.
2. Fix the parsing.
3. All threads increase a shared counter with `count += 1`. "That's safe, because of the GIL." Is it?

## Learn
### What the GIL does
In the standard CPython build, one lock (the Global Interpreter Lock) allows only one thread at a time to execute Python bytecode. A thread **releases** it while waiting for the network or the disk. Many C libraries, such as compression and large NumPy operations, release it during long calculations too.

| Work | Threads | Processes | asyncio |
|---|---|---|---|
| Waiting for network | Good | Works, but heavy | Good for thousands of connections |
| Pure Python calculation | No gain | Good | No gain; blocks everything |
| NumPy, Arrow, compression | Often good | Copying may cost more | Not suitable |

### Measured
Four equal jobs each. The calculation is a pure Python loop, and the waiting is a sleep that stands in for a request.

| Variant | Median (s) |
|---|---:|
| Calculation, one after another | {{PY-01:cpu_serial:median}} |
| Calculation, 4 threads | {{PY-01:cpu_threads:median}} |
| Calculation, 4 processes | {{PY-01:cpu_processes:median}} |
| Waiting, one after another | {{PY-01:wait_serial:median}} |
| Waiting, 4 threads | {{PY-01:wait_threads:median}} |

Threads made the calculation *slower*, since they compete for the lock. Processes helped, but by less than four times: starting them and moving data costs time.

### Free-threaded Python
Since 3.13 there's a separate build without the GIL, and from 3.14 it's officially supported. It isn't the default. Extensions must support it, and code that was accidentally safe can fail. Don't assume it: `sys._is_gil_enabled()` tells you.

## Trap
"The GIL makes `+= 1` safe." It's three steps: read, add, write. The GIL can move to another thread between them.

{{py:python/topics/gil.py:Counter}}

The test makes both threads read before either writes. Two increments, and the counter shows **1**. In real life this happens rarely and at random, which is worse than always.

## Solution
**Download:** keep the threads. Limit their number to what the service allows, and set timeouts.

**Parsing:** use a `ProcessPoolExecutor`. Send *file paths* to the workers, not file contents, because every argument is serialised and copied. Return small results, or write Parquet and return its path. Before that, ask whether a library such as `pyarrow.csv` can do the parsing in C++. That's often a bigger gain than four processes.

**Counter:** best is no sharing. Each worker returns its own count, and the main thread adds them. If you must share, use a `Lock`.

```python
with ProcessPoolExecutor(max_workers=4) as pool:
    counts = list(pool.map(parse_file, paths, chunksize=8))   # results in order; an exception is raised here
total = sum(counts)
```

### 60–90 second answer
"The GIL lets one thread at a time run Python bytecode. A download mostly waits, and a waiting thread releases the lock, so four downloads overlap. Parsing in pure Python holds the lock, so four threads take turns and add some overhead. I'd use processes for parsing, pass paths and not data, and first check whether Arrow can parse it natively. The counter isn't safe: plus-equals is a read and a write, and a switch between them loses an update. I'd let each worker return its count. And I'd measure, because process start-up can cost more than it saves on small jobs."

## Followups
1. Q: Four processes give 2.5 times, not four. Where did the rest go?
   A: Process start, serialising arguments and results, and uneven jobs. Other limits are memory bandwidth and the disk. I'd reuse the pool, send larger chunks and look at the longest job.
2. Q: How many threads for downloads?
   A: Start from the service's limit, not from the number of cores. By Little's law, needed concurrency is the request rate times the latency: 50 requests a second at 0.4 seconds is 20. More threads only move the queue to the server.
3. Q: A worker process is killed for using too much memory. What does your code see?
   A: `BrokenProcessPool`, and all unfinished work is lost. Results already returned are fine. So each task should be repeatable and record its own completion, and memory per worker should be limited by chunk size.
4. Q: Is `dict` or `list.append` thread-safe?
   A: A single `append` is, in CPython in practice. "Check, then act" isn't: `if key not in d: d[key] = ...` has a gap between the two steps. I'd use a lock or a `queue.Queue` and not rely on an implementation detail.
5. Q: Does the GIL matter in PySpark?
   A: Less than people think. Spark runs a separate Python process per task slot, so tasks run in parallel. The cost there is moving rows between the JVM and Python; see PY-23.
6. Q: Why do some programs hang when you use processes with threads?
   A: With `fork`, the child copies a lock that another thread held, and nobody will release it. Use the `spawn` or `forkserver` start method, and create the pool before starting threads. Since 3.14, `forkserver` is the default on Linux.

## Cards
- Q: [Definition] What does the GIL prevent? | A: Two threads executing Python bytecode at the same time in one process. Waiting threads release it.
- Q: [Diagnosis] Threads speed up downloads but not parsing. Why? | A: Downloads wait without the GIL. Pure Python parsing holds it, so threads take turns.
- Q: [Trap] Is count += 1 safe because of the GIL? | A: No. It is read, add, write, and a switch between them loses an update.
- Q: [Code] The simplest correct way to count across workers? | A: Each worker returns its own count and the parent adds them. No shared state.
- Q: [Performance] Why pass file paths and not contents to a process pool? | A: Arguments are serialised and copied between processes.
- Q: [Scenario] 50 requests a second at 0.4 s latency: how much concurrency? | A: About 20, by Little's law (rate × latency).
- Q: [Trade-off] Before adding processes for CSV parsing, what do you try? | A: A native parser such as Arrow. It works outside the GIL and is usually much faster than Python code.
- Q: [Recovery] A pool worker is killed by the operating system. What follows? | A: BrokenProcessPool, and unfinished tasks are lost. Make tasks repeatable and record completion per task.
- Q: [Definition] Is free-threaded Python the default? | A: No. It's a separate build, officially supported from 3.14. Extensions must support it.
- Q: [Trap] Does asyncio speed up calculation? | A: No. It runs in one thread, and a long calculation blocks every other coroutine.

## References
- [Python: concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html)
- [Python: free-threading HOWTO](https://docs.python.org/3/howto/free-threading-python.html)
- [PEP 779: supported status for free-threaded Python](https://peps.python.org/pep-0779/)
