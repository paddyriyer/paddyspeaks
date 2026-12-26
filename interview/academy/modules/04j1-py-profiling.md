---
id: PY-16
title: Profiling: the reviewer was wrong about the slow line
area: Production Python
minutes: 35
visual: py16
labs: python/topics/profiling.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, one machine; compare the versions, not the milliseconds
summary: Everyone suspects the loop. The profiler points to a date function, and one changed word makes the job about five times as fast.
---
## Candidate
This job reads lines and adds up amounts per day. It's too slow:

{{py:python/topics/profiling.py:parse_slow}}

{{py:python/topics/profiling.py:total}}

In the review someone says: "Loops are slow in Python. Use `defaultdict`, and get rid of the `Decimal`."

1. What's your guess: where does the time go?
2. How do you find out in five minutes?
3. The job also needs too much memory. What do you look at?

## Learn
### Measure, change one thing, measure again
1. **How long** does the whole take, with data like in production?
2. **Where** does it go? Use a profiler.
3. Change the largest item.
4. Measure again, and check that the **result is the same**.

### Tools
| Tool | For |
|---|---|
| `time.perf_counter()` | the whole job |
| `cProfile` | which functions; slows the program down |
| `py-spy` | a process that's already running, without a restart |
| `timeit` | one line, repeated |
| `tracemalloc` | who asked for memory |

### Waiting or calculating?
If a job runs for 60 s and used 5 s of CPU, it's *waiting*: for a database, a network, a lock. Then faster code doesn't help. Compare `time.perf_counter()` with `time.process_time()` first.

### Amdahl's law
If a part takes 5% of the time, making it infinitely fast saves 5%.

## Trap
{{table:PY-16:profile}}

Adding up, the part that the reviewer wanted to change, takes about 4%. Reading the date takes most of it.

{{table:PY-16:versions}}

`defaultdict` brought nothing: the difference is noise. If you'd changed the `Decimal` to a `float`, it would have been a little faster and the amounts slightly wrong.

## Solution
**One word: `datetime.fromisoformat` for `strptime`.**

{{py:python/topics/profiling.py:parse_fast}}

`strptime` reads the format description for each line and works with a regular expression. `fromisoformat` knows only one format, and is written in C. The job is about five times as fast.

**Memory:** the list `[parse(l) for l in data]` holds all rows, though only the sum is needed.

{{py:python/topics/profiling.py:job_stream}}

`map` gives one row at a time. The peak falls to nearly nothing, and it's faster as well, because fewer objects are created and kept.

**When do you stop?** When the goal is reached. If the job may take ten minutes and takes four, the next hour of work is better spent elsewhere.

**And after that?** If it's still too slow, a better *loop* isn't the answer. Do the work in columns: Polars or DuckDB read, parse and add up in native code, on all cores (PY-19).

### 60–90 second answer
"I'd measure before I change anything. First: is it calculating or waiting? I compare elapsed time with CPU time. Then cProfile, sorted by cumulative time. In our example, over 80% was in strptime, and the loop that everybody suspected took 4%. fromisoformat does the same for ISO dates and made the job about five times as fast. The defaultdict made no difference. For memory, I'd use tracemalloc. Here a list held all rows although only the sum was needed, so a generator took the peak to almost zero. After each change I compare the result with the old one. And I stop when the goal is reached. If that's not enough, I'd move the work into Polars or DuckDB and not tune Python loops."

## Followups
1. Q: The job is slow only in production. What do you do?
   A: `py-spy dump` or `py-spy record` on the running process. It shows where it is, without a restart and with little load. The cause is often not the code but the data: one very large customer, or a slower database.
2. Q: cProfile says that a tiny function takes the most time. Do you believe it?
   A: With care. cProfile costs time per *call*, so small functions that are called millions of times look worse than they are. A sampling profiler such as py-spy doesn't have this effect. In the end, only the total time without a profiler counts.
3. Q: Memory grows from hour to hour in a service. How do you find the leak?
   A: Take two snapshots with `tracemalloc`, an hour apart, and compare them by line. Common causes: a cache without a limit, a list at module level, exceptions that are kept with all their variables. If tracemalloc shows nothing, it's memory outside Python, in a library.
4. Q: `lru_cache` on the date function: a good idea?
   A: Very effective if values repeat, and here only a few thousand different times exist. But it needs a maximum size, and it shouldn't be used for methods, because it keeps the objects alive. `fromisoformat` is simpler, so I'd take that first.
5. Q: Does the order of tests influence a measurement?
   A: Yes. The first run fills caches, and other programs disturb. Repeat, take the minimum or the median, and alternate the versions. A difference of 3% on a laptop isn't a result.
6. Q: Would you rewrite the slow part in Rust or C?
   A: Seldom, as a first step. Most of it exists: in NumPy, Polars, `orjson`, or the standard library, as here. Own native code has to be built for every platform, and maintained. It's worth it for a small, stable core that runs all day.

## Cards
- Q: [Method] First question about a slow program? | A: Is it calculating or waiting? Compare elapsed time with CPU time.
- Q: [Tool] Which profiler can look at a running process? | A: py-spy.
- Q: [Tool] What finds out who asked for memory? | A: tracemalloc.
- Q: [Rule] A function takes 4% of the time. What does making it twice as fast bring? | A: 2%.
- Q: [Trap] Why is strptime slow? | A: It works through the format for each value. fromisoformat knows one format and is written in C.
- Q: [Trap] cProfile makes small functions look worse. Why? | A: It adds a cost to each call.
- Q: [Memory] A list is built only to be summed. Better? | A: A generator, one row at a time.
- Q: [Method] What do you compare after every change? | A: The time and the result.
- Q: [Decision] When do you stop optimising? | A: When the goal is reached.
- Q: [Diagnosis] A service's memory grows slowly. How do you find the cause? | A: Compare two tracemalloc snapshots by line.

## References
- [Python: the profilers](https://docs.python.org/3/library/profile.html)
- [Python: tracemalloc](https://docs.python.org/3/library/tracemalloc.html)
- [py-spy](https://pypi.org/project/py-spy/)
