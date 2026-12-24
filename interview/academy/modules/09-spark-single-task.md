---
id: SP-05
title: Hundreds of cores, one task: lost parallelism
area: Spark forensics
minutes: 45
visual: sp05
labs: spark/sp05_single_task.py, evidence/SP-05/EVIDENCE.md, evidence/SP-05/1_global_row_number.final_plan.txt
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Find SinglePartition, ask whether the requirement truly needs one place, and measure the redesign.
---
## Candidate
Finance wants every sale ranked by revenue across the company: `row_number() over (order by revenue desc, sale_id)`. The cluster has hundreds of cores. The last stage has **one** task, which reads {{SP-05:1_global_row_number:rec_max}} records and takes {{SP-05:1_global_row_number:dur_max}} ms, while everything else waits.

```
Window [row_number() …]
+- * Sort
   +- Exchange SinglePartition
      +- Scan parquet
```
Redesign it without changing the result. Then tell me when you'd *not* bother.

## Learn
### Four situations that look alike
| What you see | Cause | Remedy |
|---|---|---|
| 200 tasks, 1 very slow with large input | Skew | Split or avoid the hot key |
| 1 task in the stage, large input | No partitioning key: `SinglePartition` | Change the algorithm |
| 1 task in the stage, a few rows | Final step after partial aggregation | Nothing. It's healthy |
| 1 task, no Exchange before it | `coalesce(1)`, or an unsplittable file | Change the write or the input |

The number of tasks isn't the signal. **Records read by that task** is.

### Global aggregate against global window
`count(*)` and `sum(revenue)` over the same table also end in a single task. It read {{SP-05:5_global_aggregate:rec_max}} rows, one partial result from each map task. Sums can be combined, and ranks can't: a row's rank depends on every row above it.

### Measured
| Query | Median (s) | Tasks in the heaviest reduce stage | Largest task, records | Total task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|---:|---:|
| Global `row_number` | {{SP-05:1_global_row_number:median}} | {{SP-05:1_global_row_number:stage_tasks}} | {{SP-05:1_global_row_number:rec_max}} | {{SP-05:1_global_row_number:task_s}} | {{SP-05:1_global_row_number:shuffle_write}} |
| Distributed rank | {{SP-05:2_distributed_rank:median}} | {{SP-05:2_distributed_rank:stage_tasks}} | {{SP-05:2_distributed_rank:rec_max}} | {{SP-05:2_distributed_rank:task_s}} | {{SP-05:2_distributed_rank:shuffle_write}} |
| Top 100 via window | {{SP-05:3_top100_via_window:median}} | {{SP-05:3_top100_via_window:stage_tasks}} | {{SP-05:3_top100_via_window:rec_max}} | {{SP-05:3_top100_via_window:task_s}} | {{SP-05:3_top100_via_window:shuffle_write}} |

**The distributed version barely helped on 4 cores and used roughly twice the compute.** It scans several times and shuffles twice. Its value is different: no task has to hold the whole table, so it scales with cores and with data, while the original can't use a second core at any price. At three million rows I'd keep the simple query.

### Unsplittable input and coalesce
| Case | Scan or write tasks | Median (s) |
|---|---:|---:|
| One gzip CSV | 1 | {{SP-05:6_csv_gzip_one_file:median}} |
| The same CSV, uncompressed | 8 | {{SP-05:7_csv_plain_one_file:median}} |
| Expensive transform, then `coalesce(1)` | 1 | {{SP-05:8_coalesce_1:median}} |
| Expensive transform, then `repartition(1)` | 4, then 1 | {{SP-05:9_repartition_1:median}} |

- A gzip stream can only be decompressed from the start, so one file means one task. Parquet compressed with gzip is still splittable, because each column chunk is compressed separately.
- `coalesce(1)` adds no shuffle, so the *whole stage* shrinks to one task, including the expensive transform. `repartition(1)` wrote {{SP-05:9_repartition_1:shuffle_write}} MB of shuffle and still won, because the transform stayed parallel.

## Trap
"Add `PARTITION BY region`." The stage becomes parallel, and the query now answers a different question: rank *within* a region. A fast wrong answer to a requirement nobody changed.

## Solution
First ask what the rank is for.

- **Only the top N is shown** (most common): `order by … limit 100`. Spark plans `TakeOrderedAndProject`: every task keeps its own best 100. On this version, `row_number() <= 100` was planned the same way.
- **A percentile or band is enough**: `approx_percentile`, then assign bands. Fully parallel.
- **Every exact rank is needed**: rank inside ordered ranges and add offsets.

```python
r = sales.repartitionByRange(16, F.desc("revenue"), F.asc("sale_id")).withColumn("pid", F.spark_partition_id())
local = r.withColumn("lrn", F.row_number().over(Window.partitionBy("pid").orderBy(F.desc("revenue"), F.asc("sale_id"))))
counts = r.groupBy("pid").count()                      # 16 rows: a single-task window over these is harmless
offsets = counts.withColumn("off", F.coalesce(F.sum("count").over(
    Window.orderBy("pid").rowsBetween(Window.unboundedPreceding, -1)), F.lit(0)))
ranked = local.join(F.broadcast(offsets.select("pid", "off")), "pid").withColumn("rank", F.col("lrn") + F.col("off"))
```
Range partitions are ordered, so everything in partition 3 ranks after everything in partition 2. The unique tie-breaker `sale_id` makes the order total.

**Production hazard:** `r` is evaluated twice here, for ranks and for counts. Range boundaries come from sampling, so if the input changes between the two evaluations the offsets are wrong. Persist or write `r` first. The lab reads immutable files and checks the result against the global window.

### 60–90 second answer
"The plan has Exchange SinglePartition: the window has no partition key, so every row goes to one task to be sorted. That's not skew, so salting or more executors won't help. I'd ask what the ranking is for. If it's a top hundred, order by with a limit is enough, since each task keeps only its best hundred. If every sale needs an exact rank, I'd range-partition by the sort key, rank within each partition, and add the number of rows in earlier partitions. The result is identical as long as the order has a unique tie-breaker. It costs more total compute, so for a few million rows I'd leave the simple version. I wouldn't add PARTITION BY region, because that changes the question."

## Limits
Four cores limit the visible gain of any parallel redesign to at most four times, minus the extra shuffles. The top-N rows in the table have no large reduce stage; their work is in the map tasks.

## Followups
1. Q: How do you distinguish one harmless final task from this problem?
   A: Records and bytes read by that task. A few rows means partial aggregation did its job. Millions means the algorithm is serial.
2. Q: The business insists on exactly one output file.
   A: First ask why. If a consumer really needs it, do all heavy work in parallel, write normally, then merge in a small final step, or use repartition(1) so that only the write is serial. Not coalesce(1) after an expensive transform.
3. Q: Your range-partitioned rank still has one large partition.
   A: Many rows share the same leading value, for example revenue zero. Including the unique tie-breaker in the range key lets the boundary fall inside the tie. If the sample misjudged it, I raise the sample size per partition.
4. Q: You called collect() and ranked in pandas. It works on the test data.
   A: It moves the whole table to the driver, which is the same serial design with less memory and no spill. It fails the day the data grows, and takes the application with it.
5. Q: monotonically_increasing_id is parallel. Why not use it as a rank?
   A: It's unique and increasing within partitions, but it has gaps and depends on the partitioning. It's an identifier, not a rank.

## Cards
- Q: [Plan] What does Exchange SinglePartition mean? | A: All rows go to one task. Expected for a few pre-aggregated rows, a serious limit for raw rows.
- Q: [Mechanism] Why does a global SUM scale and a global ROW_NUMBER not? | A: Sums combine from partial results. A row's rank depends on all rows before it, so a plain plan orders them in one place.
- Q: [Trap] Is adding PARTITION BY region a valid fix for a company-wide rank? | A: No. It changes the result to rank within region.
- Q: [Mechanism] coalesce(1) versus repartition(1) after an expensive transform? | A: coalesce adds no shuffle, so the transform also runs in one task. repartition(1) shuffles but keeps the transform parallel.
- Q: [Performance] Best plan for the top 100 rows? | A: TakeOrderedAndProject: each task keeps 100 rows, and those are merged.
- Q: [Diagnosis] A 20 GB .csv.gz is read by one task. Why, and what do you do? | A: Gzip isn't splittable. Ask for many smaller files, or convert once to Parquet.
- Q: [Trap] Is gzip-compressed Parquet unsplittable too? | A: No. Compression is applied within column chunks, so row groups can be read independently.
- Q: [Correctness] What must the ORDER BY contain for a reproducible distributed rank? | A: A unique tie-breaker. Without it, equal rows can swap ranks between runs.
- Q: [Trade-off] When do you keep the single-task window? | A: When the data is small and stable enough that one task finishes comfortably. The redesign costs extra scans and shuffles.
- Q: [Failure] Why persist the range-partitioned data before counting and ranking? | A: Boundaries come from sampling. Two evaluations over changing input can disagree and make the offsets wrong.

## References
- [Spark SQL: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- [PySpark: DataFrame.coalesce](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.coalesce.html)
- [PySpark: repartitionByRange](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.repartitionByRange.html)
