---
id: SP-02
title: Every task is slow: spill and memory pressure
area: Spark forensics
minutes: 45
visual: sp02
labs: spark/sp02_spill.py, evidence/SP-02/EVIDENCE.md
evidence: EXECUTED on Spark 4.3.0, local[4], 1 GB heap
summary: Too few partitions spill, too many drown in overhead, and carrying fewer bytes beats both.
---
## Candidate
A window function over 1.5 million wide events runs with 4 shuffle partitions on a small executor. In the window stage, median task time is {{SP-02:1_partitions_4:dur_p50}} ms and the maximum is {{SP-02:1_partitions_4:dur_max}} ms. The job spilled {{SP-02:1_partitions_4:mem_spill}} MB (memory) and {{SP-02:1_partitions_4:disk_spill}} MB (disk).

1. Is this skew?
2. Someone suggests 2,000 partitions "to be safe". Predict the result.
3. What would you do that isn't a setting?

## Learn
### Not skew
Median and maximum are nearly equal, and so are the records per task. Every task has the same problem: its data doesn't fit in the memory it's given. Skew is one tall bar; pressure is all of them over the line.

### Where the memory goes
For a heap of 1 GB with default settings:

| Region | Calculation | Size |
|---|---|---:|
| Reserved | fixed | 300 MB |
| Unified (execution + storage) | (1024 − 300) × 0.6 | about 434 MB |
| User memory | the rest | about 290 MB |
| Fair share for each of 4 running tasks | 434 ÷ 4 | about 109 MB |

This is the nominal calculation; the JVM reports slightly less than 1 GB as its maximum. Each task had to sort about {{SP-02:1_partitions_4:sread_p50}} MB of *serialised, compressed* shuffle data, and more once decompressed. So the sorter writes sorted runs to disk and merges them.

`spill (memory)` is the size of the spilled data in memory; `spill (disk)` is what was written after serialisation and compression. They're the same data measured twice, so don't add them.

### Measured
| Shuffle partitions | Median runtime (s) | Window task p50 (ms) | Spill to disk (MB) | GC (ms) | Total task time (s) |
|---|---:|---:|---:|---:|---:|
| 4 | {{SP-02:1_partitions_4:median}} | {{SP-02:1_partitions_4:dur_p50}} | {{SP-02:1_partitions_4:disk_spill}} | {{SP-02:1_partitions_4:gc_ms}} | {{SP-02:1_partitions_4:task_s}} |
| 16 | {{SP-02:2_partitions_16:median}} | {{SP-02:2_partitions_16:dur_p50}} | {{SP-02:2_partitions_16:disk_spill}} | {{SP-02:2_partitions_16:gc_ms}} | {{SP-02:2_partitions_16:task_s}} |
| 64 | {{SP-02:3_partitions_64:median}} | {{SP-02:3_partitions_64:dur_p50}} | {{SP-02:3_partitions_64:disk_spill}} | {{SP-02:3_partitions_64:gc_ms}} | {{SP-02:3_partitions_64:task_s}} |
| 2,000 | {{SP-02:4_partitions_2000:median}} | {{SP-02:4_partitions_2000:dur_p50}} | {{SP-02:4_partitions_2000:disk_spill}} | {{SP-02:4_partitions_2000:gc_ms}} | {{SP-02:4_partitions_2000:task_s}} |
| AQE, starting at 200 | {{SP-02:5_aqe_from_200:median}} | {{SP-02:5_aqe_from_200:dur_p50}} | {{SP-02:5_aqe_from_200:disk_spill}} | {{SP-02:5_aqe_from_200:gc_ms}} | {{SP-02:5_aqe_from_200:task_s}} |
| **4, narrow rows** | {{SP-02:6_reduce_width_before_shuffle:median}} | {{SP-02:6_reduce_width_before_shuffle:dur_p50}} | {{SP-02:6_reduce_width_before_shuffle:disk_spill}} | {{SP-02:6_reduce_width_before_shuffle:gc_ms}} | {{SP-02:6_reduce_width_before_shuffle:task_s}} |

- 4 → 16 partitions: no spill, faster.
- 2,000 partitions: also no spill, and by far the slowest. Eight map tasks times 2,000 reducers is 16,000 shuffle blocks, plus 2,000 task launches for a few hundred rows each.
- AQE merged 200 partitions into {{SP-02:5_aqe_from_200:stage_tasks}} using a 64 MB target. Safe, but not the fastest here: the target is a general default, not a measurement of your job.
- The last row keeps **4** partitions and shuffles {{SP-02:6_reduce_width_before_shuffle:shuffle_write}} MB instead of {{SP-02:1_partitions_4:shuffle_write}} MB. The query needed only the payload's *length*, so it computes that before the shuffle.

### Sizing
`partitions ≈ shuffle bytes ÷ target bytes per task`, with a target commonly between 100 and 200 MB on production executors. Set the initial count a little high and let AQE merge. The target must fit the *memory share per task*, not the executor's total: 4 cores in 8 GB and 16 cores in 8 GB are very different machines.

## Trap
"Increase executor memory." It can work, and it's often the wrong lever:

- Adding cores along with memory leaves the share per task unchanged.
- A container killed for exceeding its limit may have died of *overhead* (Python workers, network buffers, native libraries), which heap doesn't help.
- Larger heaps can mean longer GC pauses.
- If the rows are ten times wider than necessary, you pay for memory to carry data you'll throw away.

## Solution
1. Confirm it's uniform: p50 ≈ max for duration, bytes and spill.
2. **Move fewer bytes**: project early, compute derived values before the shuffle, filter first.
3. Set partition size from measured shuffle bytes, then leave AQE on.
4. Reduce concurrency per executor (`spark.task.cpus`, or fewer cores) if one task legitimately needs more.
5. Only then add memory, and look at heap and overhead separately.

```python
# the payload column no longer crosses the network
events.select("id", "account_id", "event_seq", F.length("payload").alias("payload_len"))
```

### 60–90 second answer
"It isn't skew, because the median and the slowest task look the same. Every task sorts more than its share of execution memory, so they all spill. With one gigabyte and four concurrent tasks, each gets roughly a hundred megabytes. More partitions fix that up to a point: sixteen removed the spill. Two thousand would also remove it and be slower, because you pay for thousands of tiny tasks and shuffle blocks. What I'd do first isn't a setting. I'd check what's being shuffled. Here we carried a wide text column through a sort only to take its length, so computing the length first cut the shuffle by more than twenty times, with the original four partitions."

## Limits
Disk was a fast local SSD and the page cache was warm, so spill costs less here than on busy cloud disks. A one-gigabyte heap was chosen to make the effect visible. Runs at 16 and 64 partitions differ too little to rank.

## Followups
1. Q: Spill dropped to zero, but the job is no faster. Explain.
   A: Spill wasn't the bottleneck. A sequential spill to local SSD may cost little compared with decompression, shuffle fetch or CPU. I'd compare executor CPU time to run time, and fetch wait, before and after. Zero spill isn't the goal; the runtime and the cost are.
2. Q: Executors are killed with "container exceeded memory limits", yet heap usage is 50%.
   A: Then the memory is outside the heap: Python workers, Arrow buffers, off-heap shuffle, or native code. I'd raise memoryOverhead or reduce batch size and concurrency. Raising the heap within the same container makes this worse.
3. Q: GC time is 40% of task time.
   A: Too many live objects for the heap. Common causes are UDFs creating objects, cached deserialised data, and wide aggregation buffers. I'd prefer built-in functions, serialised or disk caching, fewer concurrent tasks, and then look at the collector.
4. Q: A first attempt at this lab kept only the latest event per account, and nothing spilled at 4 partitions. Why?
   A: For a filter like row_number = 1, Spark plans a WindowGroupLimit that drops losing rows on the map side, before the shuffle. Far fewer rows arrive. This lab uses lag, which needs every row. It's a reminder to check the plan before assuming what is shuffled.
5. Q: Why did AQE not choose 16 partitions?
   A: It merges neighbours up to the advisory size, 64 MB by default. It never knows your memory per task. If tasks at that size spill, I lower the advisory size.

## Cards
- Q: [Diagnosis] All 200 tasks spill about the same amount. Skew? | A: No, uniform memory pressure. Change partition size, row width or concurrency; salting does nothing.
- Q: [Definition] Spill (memory) 400 MB, spill (disk) 100 MB. How much was spilled? | A: The same data measured twice: 400 MB in memory form, 100 MB written after serialisation and compression.
- Q: [Mechanism] Roughly how much execution memory does a task get? | A: Unified memory, (heap − 300 MB) × 0.6 by default, shared by running tasks. With N active tasks each can get up to 1/N, and is guaranteed at least 1/(2N) before it must spill.
- Q: [Performance] Why can 2,000 partitions be slower than 16 on the same data? | A: Task launch overhead and maps × reducers small blocks, each with metadata and a separate read.
- Q: [Trap] You double memory and cores together. What happens to spill? | A: Nearly nothing. Memory per concurrent task is unchanged.
- Q: [Performance] Cheapest way to reduce sort memory? | A: Carry fewer bytes: project, filter and derive values before the shuffle.
- Q: [Diagnosis] Container killed, heap half empty. Where is the memory? | A: Outside the heap: Python workers, Arrow, native buffers. Raise overhead or reduce concurrency.
- Q: [Definition] What does spark.sql.adaptive.advisoryPartitionSizeInBytes do? | A: It sets the target size when AQE merges small partitions or splits skewed ones. The default is 64 MB.
- Q: [Trap] Is any spill a problem? | A: No. A moderate spill can be cheaper than more memory. Act when it is a significant share of the task's time or endangers disk space.
- Q: [Plan] What does WindowGroupLimit in a plan mean? | A: Spark is using a rank filter such as rn <= k to discard rows early, partly before the shuffle.

## References
- [Spark: memory management](https://spark.apache.org/docs/latest/tuning.html#memory-management-overview)
- [Spark: coalescing post-shuffle partitions](https://spark.apache.org/docs/latest/sql-performance-tuning.html#coalescing-post-shuffle-partitions)
- [Spark: configuration](https://spark.apache.org/docs/4.3.0/configuration.html)
