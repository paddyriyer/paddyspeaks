---
id: DE-08
title: Caching: when it pays, when it costs, and what it does not promise
area: Distributed data engineering
minutes: 35
visual: de08
labs: spark/topics.py, evidence/DE-08/metrics.json
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Four actions, four full recomputations. A cache fixes that, but it's not a snapshot: random ids can still change under you.
---
## Candidate
A job calculates an expensive DataFrame and uses it four times: a count, two aggregates and a write. It takes four times as long as expected.

1. Why? What do you change?
2. After that success, someone adds `.cache()` to every DataFrame in the code base. What do you say in the review?
3. The DataFrame has a random `key` for each row. Two outputs written from it have different keys for the same row. How can that be?

## Learn
### Lazy, and forgetful
A DataFrame is a recipe, not data. Each action walks the recipe back to the source. Spark doesn't keep intermediate results between actions, unless you ask. Within *one* query it can reuse an identical exchange, and it can sometimes skip stages whose shuffle files still exist.

### Three ways to keep a result
| | `cache` / `persist` | `checkpoint` | Write a table |
|---|---|---|---|
| Stored in | Executor memory, then disk | Reliable storage | Your table |
| Recipe (lineage) | Kept, for recomputing | Cut | Cut |
| Survives an executor loss | Recomputed | Yes | Yes |
| Usable by other jobs | No | No | **Yes** |
| Can be inspected | Hardly | Hardly | Yes |

`cache()` is lazy too: the first action fills it. For DataFrames the default level is memory and disk, so what doesn't fit is written to local disk. An action that reads only part of the data, such as `show()`, fills only part of the cache.

### What it costs
Converting to columns, compressing, and memory. Execution can push cached blocks out, but only down to a protected share. A large cache leaves less room for joins and sorts, so they may spill.

## Trap
"Cached means fixed." A cache is an optimisation and not a promise. If an executor is lost, or a block is evicted from memory with a memory-only level, Spark recomputes it from the recipe. With `rand()`, `uuid()`, the current time or a source that changes, the recomputed part has *different values*.

## Solution
Measured, with the same expensive column over 3 million rows:

| | No cache (s) | Cache (s) |
|---|---:|---:|
| Used once | {{DE-08:1_use_no_cache:median}} | {{DE-08:1_use_cache:median}} |
| Used four times | {{DE-08:4_uses_no_cache:median}} | {{DE-08:4_uses_cache:median}} |

The cache took {{DE-08:4_uses_cache:cached_mb}} MB of storage memory. For a single use it brought nothing: those runs were, if anything, a little slower. From the second use on, it saves a whole recomputation each time.

**The rule:** cache if the result is used at least twice, is expensive to compute, and fits. Release it with `unpersist()`. Then check in the Storage tab that it's 100% cached.

**The review.** Ask for the reason per cache. Data used once gains nothing. Caching a plain table scan can even be slower: Spark then reads all the selected columns and rows into the cache, and later filters can no longer skip files.

**The changing keys.** We created 1,000 random keys and collected them twice. The two results had **{{note:DE-08:Random keys that two actions agree on}} keys in common**. Each action ran the function again.

Two repairs:
1. Derive the key from the data, such as a hash of the business key. Then recomputing gives the same value.
2. If it must be random, write it to a table once, and read both outputs from that table.

### 60–90 second answer
"DataFrames are lazy, so each of the four actions recomputes everything from the source. I'd cache the expensive result before the first action, or write it to a table if other jobs need it. I wouldn't cache everywhere. It costs memory that joins need, and it's useless for data that's read once. For the random keys: each action evaluates the function again, and even a cache doesn't guarantee one version, since lost blocks are recomputed. I'd use a hash of the business key, or persist the keys in a table first. Then I'd check the Storage tab and the plan, where an InMemoryTableScan shows that the cache was used."

## Followups
1. Q: You cached a DataFrame, but the plan doesn't use it. Why?
   A: Spark matches the cache by the analysed plan. If you cache `df` and then build a slightly different query from the source, it isn't recognised. Use the cached variable itself, and look for `InMemoryTableScan`.
2. Q: The source table changes while your cached job is running.
   A: Cached parts are old and recomputed parts are new, so a single result can mix both. With Delta or Iceberg, read a fixed version or snapshot.
3. Q: A loop adds a join in each of 200 iterations, and the driver becomes slower and slower.
   A: The plan grows with each step, so analysis and optimisation take longer, and a cache doesn't cut it. Use `checkpoint`, or write and read back every few steps.
4. Q: The dataset is 2 TB and the cluster has 500 GB for storage. Cache?
   A: Most of it would go to local disk. That can still beat a very expensive recomputation, but a well-partitioned table does the same, survives failures and can be queried selectively. I'd write the table.
5. Q: Is a cache shared between two notebooks?
   A: Only if they use the same Spark application, and then it's shared by plan. Otherwise no. For sharing between jobs, use a table.
6. Q: The platform has a disk cache for remote files. Is it the same?
   A: No. That one keeps copies of source file blocks on local disk, automatically, and notices changed files. It saves network reads, not calculations. `cache()` stores the *result* of a plan.

## Cards
- Q: [Definition] What happens on the second action without a cache? | A: The whole plan runs again from the source, apart from shuffle files that can be reused.
- Q: [Trade-off] When is caching worth it? | A: When the result is used at least twice, is expensive and fits. Otherwise it only costs memory and conversion.
- Q: [Trap] Does cache() run anything? | A: No. It's lazy. The first action fills it, and only for the partitions that action reads.
- Q: [Correctness] Does a cache guarantee stable random values? | A: No. Lost or evicted blocks are recomputed with new values. Write them to a table, or derive them from the data.
- Q: [Definition] checkpoint versus cache? | A: checkpoint writes to reliable storage and cuts the lineage. cache keeps the lineage, for recomputing.
- Q: [Diagnosis] How do you see that a cache was used? | A: InMemoryTableScan in the plan, and the share cached in the Storage tab.
- Q: [Trap] Why can caching a raw table scan make a query slower? | A: Everything is read into the cache, and later filters can't skip files or partitions any more.
- Q: [Performance] An iterative job gets slower with every step. Why? | A: The plan keeps growing. Cut it with a checkpoint, or by writing and reading back.
- Q: [Architecture] Three jobs need the same expensive result. Cache? | A: No. Write a table. A cache belongs to one application.
- Q: [Recovery] The source changes during a cached job. What may you get? | A: A mix of old cached and new recomputed partitions. Read a fixed table version.

## References
- [Spark: caching data in memory](https://spark.apache.org/docs/latest/sql-performance-tuning.html#caching-data)
- [Spark: RDD persistence](https://spark.apache.org/docs/latest/rdd-programming-guide.html#rdd-persistence)
