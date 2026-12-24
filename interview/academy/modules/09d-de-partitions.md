---
id: DE-07
title: Repartition or coalesce: the one-line change that took all the cores away
area: Distributed data engineering
minutes: 35
visual: de07
labs: spark/topics.py, evidence/DE-07/EVIDENCE.md
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: coalesce(1) avoids a shuffle and makes your whole pipeline run in one task. And the number of files is tasks times partitions.
---
## Candidate
A job calculates an expensive value for 3 million rows and writes one file for a partner. Someone replaced `repartition(1)` with `coalesce(1)` "to avoid the shuffle". The job is now about three times slower.

1. Explain it.
2. The same team writes a table with `partitionBy("day")` for 90 days, and gets hundreds of small files. Where do they come from, and how do you fix it?

## Learn
### Three things called "partition"
| Name | What it is | You control it with |
|---|---|---|
| Input partition | A piece of the files read by one task | File sizes, `maxPartitionBytes` |
| Shuffle partition | Rows with the same key hash, after an exchange | `spark.sql.shuffle.partitions`, AQE |
| Storage partition | A directory such as `day=2026-03-01` | `partitionBy` on write |

One partition is processed by **one task on one core**. Many misunderstandings in Spark interviews come from mixing these three.

### The two functions
| | `repartition(n)` | `coalesce(n)` |
|---|---|---|
| Shuffle | Yes, complete | No |
| Can increase the number | Yes | No |
| Result sizes | Even | Can be uneven: existing partitions are glued together |
| Effect on earlier steps | None; they keep their parallelism | **They run with `n` tasks too** |

### Why coalesce reaches backwards
Without a shuffle there's no stage boundary. Read, calculate and write belong to the same stage, and a stage has *one* number of tasks. `coalesce(1)` sets it to one, back to the last exchange.

## Trap
"Avoid shuffles" as a rule. A shuffle costs something, and it also *separates*. Here it moved {{DE-07:2_repartition_1:shuffle_write}} MB and gave the expensive step its cores back.

## Solution
| Version | Median (s) | Task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|
| `coalesce(1)` | {{DE-07:1_coalesce_1:median}} | {{DE-07:1_coalesce_1:task_s}} | {{DE-07:1_coalesce_1:shuffle_write}} |
| `repartition(1)` | {{DE-07:2_repartition_1:median}} | {{DE-07:2_repartition_1:task_s}} | {{DE-07:2_repartition_1:shuffle_write}} |

`repartition(1)` did slightly *more* work in total, and finished far earlier. With `coalesce(1)`, elapsed time and task time are equal: the sign of one task working alone. On a cluster with 200 cores, the difference would be much larger than on our four.

`coalesce` is right when the earlier work is cheap, or already behind a shuffle: for example from 200 to 50 partitions after a filter that removed most rows.

### The small files
Each task writes its own file for each day it holds. With rows for all days in all tasks, that's tasks × days:

{{table:DE-07:files}}

`repartition("day")` before the write sends each day to one task, so one file per day. The danger: a very large day is now a single task and a single huge file. Two ways to limit it:

- `repartition("day", F.floor(F.rand(seed=7) * 4))` spreads each day over up to four tasks. A random value can differ if a stage is recomputed; a hash of the row's key is safer.
- The `REBALANCE` hint lets AQE choose sizes, and split large partitions.

Table formats have their own tools: optimised writes and compaction. Aim for files of roughly 128 MB to 1 GB.

### 60–90 second answer
"coalesce doesn't add a stage boundary, so the whole stage, including the expensive calculation, runs with one task. repartition adds a shuffle: the calculation keeps all its cores, and only the write runs alone. In the lab that was almost three times faster on four cores. I'd recognise it in the UI, as one task whose time equals the job's time. The small files come from tasks times days, since each task writes one file per day it sees. Repartition by day before the write gives one file per day, and for large days I'd add a second key or use rebalance, so a single task doesn't get everything."

## Followups
1. Q: How many shuffle partitions would you choose for a 1 TB shuffle?
   A: Aim at 100 to 200 MB per partition: 1 TB / 128 MB is about 8,000. With AQE I'd set the start value high and let it combine. Then check spill: with many cores per executor, each task has less memory.
2. Q: The partner insists on one file of 200 GB.
   A: One task would write it for hours, and a failure starts over. Offer several files with a manifest. If it must be one, write parts in parallel and join them outside Spark, with a format that allows it, such as CSV without repeated headers, or a multipart upload.
3. Q: `repartition(200, "customer_id")` gives 40 empty partitions and one giant.
   A: Hash collisions leave some empty, which is normal. The giant is a hot customer. More partitions can't split one key; see SP-01.
4. Q: After reading 100,000 small files, the job has 100,000 tasks?
   A: Usually fewer. Spark packs small files into one input partition up to `maxPartitionBytes`, counting an opening cost per file. The larger costs are listing and opening them. Compact the source.
5. Q: Is it useful to call `repartition` before a join?
   A: Seldom. The join adds its own exchange, unless yours already matches the key and number. It can help if several joins on the same key follow one another. Check that the plan has one exchange and not two.
6. Q: Does sorting within partitions before a write help?
   A: Often. Values that lie together compress better, and narrow min/max ranges let readers skip row groups. Use `sortWithinPartitions`, which needs no additional shuffle. A global `orderBy` would add one.

## Cards
- Q: [Trap] coalesce(1) after an expensive map: what happens? | A: The map runs in one task as well, because there's no stage boundary. repartition(1) keeps it parallel.
- Q: [Definition] Can coalesce increase the number of partitions? | A: No. It only combines. Use repartition.
- Q: [Performance] When is coalesce the better choice? | A: When the earlier work in the stage is cheap, for example reducing 200 small partitions to 50 after a strong filter.
- Q: [Diagnosis] Elapsed time equals total task time on a large cluster. Meaning? | A: One task did the work. Look for coalesce(1), a window without partitions or an input that can't be split.
- Q: [Scenario] 200 tasks write a table partitioned by 365 days. Worst-case files? | A: 73,000: each task writes one file per day it holds.
- Q: [Code] One file per day without tiny files? | A: repartition("day") before write.partitionBy("day"). Split large days with a second key.
- Q: [Definition] Name three meanings of partition in Spark. | A: Input partition, shuffle partition and storage directory.
- Q: [Scenario] Partitions for a 1 TB shuffle at 128 MB each? | A: About 8,000. Let AQE combine small ones, and check for spill.
- Q: [Trade-off] Is "avoid shuffles" a good rule? | A: As a default. But a shuffle also separates stages, which can give an expensive step its parallelism back.
- Q: [Trap] repartition by a random number before a write: what's the risk? | A: If a stage is recomputed, rows may move to other partitions. Use a hash of a stable key.

## References
- [Spark: DataFrame.coalesce](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.coalesce.html)
- [Spark: partitioning hints](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-hints.html)
