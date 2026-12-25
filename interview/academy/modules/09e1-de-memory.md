---
id: DE-09
title: Executor memory: six times the heap, the same speed
area: Distributed data engineering
minutes: 45
visual: de09
labs: spark/engine.py
evidence: EXECUTED on Spark 4.3.0, local[4]; container limits from documentation
summary: One sort with three heap sizes, and one query that no reasonable heap can save.
---
## Candidate
A nightly job "has memory problems". The logs show three different things:

1. Spill to disk in the sort stage
2. `java.lang.OutOfMemoryError: Java heap space`
3. `Container killed by YARN for exceeding memory limits` (or, on Kubernetes, `OOMKilled`)

The team wants to double `spark.executor.memory`.

- Which of the three would that help?
- An executor has 1 GB of heap. How much can Spark use for sorting and joining?
- We ran the same sort of 9 million rows with 1, 2 and 6 GB. What do you expect?

## Learn
### Inside the heap
| Part | Size | For |
|---|---|---|
| Reserved | 300 MB | Spark itself |
| **Unified** | 60% of the rest | sorting, joining, grouping, and cached data |
| User | 40% of the rest | your own objects and data structures |

With a 1 GB heap: (1,024 − 300) × 0.6 ≈ 434 MB. All tasks of the executor share it.

### Outside the heap
**Overhead** is by default 10% of the heap, and at least 384 MB. It holds Python workers, network buffers and native libraries. The container's limit is heap plus overhead. If the *process* goes over it, the system kills it, and Java never gets the chance to report an error.

### What can be spilled, and what can't
| Can go to disk | Must fit in memory |
|---|---|
| sort, sort-merge join, most group bys | one single value, such as a giant list |
| cached data (`MEMORY_AND_DISK`) | the table of a broadcast join |
| | what `collect()` brings to the driver |

## Trap
"Memory problem, so more memory."

{{table:DE-09:heaps}}

Six times the heap, and practically the same time. The spill disappeared, and it hadn't been the problem: the disk was fast, and garbage collection took about 2% of the time. The CPU was busy with creating and hashing the rows.

Buying memory here would have cost six times as much and changed nothing.

## Solution
**1. Spill:** often harmless. Compare the spilled bytes with the input, and look at how long the stage takes. If it hurts, make the pieces smaller: more partitions, fewer columns. More memory comes last.

**2. OutOfMemoryError:** something has to fit in memory and doesn't. We tried it:

{{table:DE-09:oom}}

One list with all rows is **one value**, and a value can't be spilled. More heap only moves the limit. Change the query: no giant `collect_list`, no broadcast of a big table, no `collect()`.

**3. Container killed:** the process, not the heap. Usual causes are pandas functions and Python libraries. Raise `spark.executor.memoryOverhead` or limit Python (`spark.executor.pyspark.memory`), and use smaller Arrow batches. Doubling the heap helps only by accident, because the overhead grows by 10% of it.

### Memory per task
What counts is memory per **task**. An executor with 4 cores shares its unified memory between 4 tasks. Fewer cores per executor give each task more, and you pay for idle CPUs. More partitions give each task less to do, and that's free.

### When is garbage collection the problem?
Above roughly 10% of task time, look closer. Typical causes: many small objects from RDD code or own functions, large caches, and very large heaps. DataFrames keep rows in a compact binary form and create few objects.

### 60–90 second answer
"These are three different problems. Spill means that a sort or join didn't fit and used the disk. It's often harmless: in our test, a heap six times larger removed the spill and didn't make it faster. OutOfMemoryError means that something must fit and doesn't, such as one huge collected list or a broadcast table. More heap only postpones it, so I'd change the query. A killed container means the whole process went over its limit, usually Python memory outside the heap, so I'd raise the overhead. With 1 GB of heap, Spark has about 430 MB for all tasks together. So before I buy memory I'd use more partitions, fewer columns, and look at the slowest task."

## Followups
1. Q: How do you size an executor?
   A: From the task backwards. A partition of 150 MB on disk may need several times that in memory. Times the number of cores, divided by 0.6, plus reserve and overhead. Four or five cores with 16 to 32 GB is a common start. Then measure the peak and adjust.
2. Q: Few large executors or many small ones?
   A: Large ones share broadcast tables and need fewer copies, but their garbage collection takes longer, and losing one hurts more. Very small ones waste memory on the fixed part. Something in between is right, and the exact number rarely matters as much as the query.
3. Q: One task gets an OutOfMemoryError, the other 199 finish quickly. More memory?
   A: That's skew. One task has much more data than the others. Look at its input against the median. You'd have to size every executor for the one worst key. Split the key instead.
4. Q: Does caching a table take memory from the joins?
   A: Yes, they share the unified area. Joins and sorts can push cached blocks out, down to a protected share of one half by default. So a large cache leads to spill, and heavy joins empty your cache. Release what you no longer need.
5. Q: Why can a broadcast join fail with a table of only 200 MB?
   A: 200 MB is the compressed size on disk. In memory, as a hash table, it can be several times larger. It's built on the driver and then copied to each executor. The driver often has the smallest memory of all.
6. Q: Off-heap memory: when?
   A: If garbage collection of a big heap is the measured problem, or if an engine such as Photon, Gluten or Comet needs it. Then it's part of the container's limit and has to be planned. I wouldn't switch it on because of a blog post.

## Cards
- Q: [Calculation] How much of a 1 GB heap can Spark use for joins and caching? | A: About 434 MB: (1,024 − 300) × 0.6.
- Q: [Diagnosis] Container killed, no Java error. Where do you look? | A: Outside the heap: Python workers and native libraries. Raise the memory overhead.
- Q: [Diagnosis] OutOfMemoryError in one task, the others are fast. Cause? | A: Skew, or one giant value. Not a cluster that's too small.
- Q: [Concept] What can't be spilled to disk? | A: One single value such as a giant collected list, a broadcast table, and what collect() brings to the driver.
- Q: [Trap] Is spill always bad? | A: No. Compare it with the input and the stage time. On fast disks it may cost little.
- Q: [Rule] What do you try before more memory? | A: More partitions, fewer columns, a different query.
- Q: [Mechanism] Who shares the unified memory? | A: All tasks of the executor, and cached data.
- Q: [Rule] When is garbage collection suspicious? | A: Above roughly 10% of the task time.
- Q: [Trap] A 200 MB table on disk fails to broadcast. Why? | A: Unpacked as a hash table it's several times larger, and it has to fit on the driver first.
- Q: [Trade-off] What do fewer cores per executor change? | A: Each task gets more memory, and you pay for more machines with idle CPUs.

## References
- [Spark: tuning guide, memory management](https://spark.apache.org/docs/latest/tuning.html#memory-management-overview)
- [Spark: configuration](https://spark.apache.org/docs/latest/configuration.html)
- [Spark on Kubernetes](https://spark.apache.org/docs/latest/running-on-kubernetes.html)
