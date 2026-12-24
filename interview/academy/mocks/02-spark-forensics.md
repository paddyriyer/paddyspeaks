---
id: MOCK-02
title: Spark performance deep dive
level: Senior to Staff
minutes: 45
summary: Metrics and plans from executed labs. Diagnose before you prescribe.
---
## Q: Execution-plan interpretation and performance
A join stage finished with these numbers:

| Metric | Median task | Slowest task |
|---|---:|---:|
| Duration | {{SP-01:1_baseline_aqe_off:dur_p50}} ms | {{SP-01:1_baseline_aqe_off:dur_max}} ms |
| Shuffle read | {{SP-01:1_baseline_aqe_off:sread_p50}} MB | {{SP-01:1_baseline_aqe_off:sread_max}} MB |
| Records | {{SP-01:1_baseline_aqe_off:rec_p50}} | {{SP-01:1_baseline_aqe_off:rec_max}} |

What do you conclude, and what do you check to exclude other explanations?
### Checks
- Concluded skew, because duration follows input
- Excluded a slow node, GC or fetch wait
- Explained that equal keys hash to the same partition
- Proposed counting rows per key to find the hot one
- Asked who the hot key is: guest, default or a real customer
### Probe
Would 256 partitions instead of 32 solve it?
### Probe answer
No. One key still goes to one partition. In the lab the largest task read {{SP-01:2_more_partitions_256:rec_max}} records with 256 partitions.
### Hard
Adaptive execution was on, and the partition still wasn't split. Why might that be?
### Hard answer
The partition must be larger than 256 MB and more than five times the median, by default. This one was {{SP-01:3_aqe_default_thresholds:sread_max}} MB. Also check the join type, and whether the skew comes from one map task's output, since splits follow map outputs.
### Strong
"The slowest task read about forty times the median records and took correspondingly longer, so this is skew and not a sick machine. I'd confirm it with a count per key, and look at GC and fetch time to be sure. Hash partitioning sends one key to one partition, so neither more partitions nor more executors split it. Next question: is the hot key a guest account? Then the best fix is to not join it at all."
### Revise
SP-01

## Q: Execution-plan interpretation and performance
A query for one day reports `PushedFilters: [GreaterThanOrEqual(event_ts, ...), LessThan(event_ts, ...)]`. It also reports {{SP-03:1_timestamp_only:scan_partitions}} partitions read and {{SP-03:1_timestamp_only:scan_rows}} rows out of the scan, which is the entire table. Explain the contradiction, and fix it.
### Checks
- Said that a pushed filter is an attempt, not proof
- Distinguished partition pruning from row-group skipping
- Noted there's no partition filter, because Spark can't derive the date from the timestamp
- Proposed adding the partition predicate and keeping the timestamp
- Mentioned the time zone risk in the partition date
### Probe
Which numbers would you compare before and after to prove your fix?
### Probe answer
Partitions and files read, input bytes, rows out of the scan, and an identical result. Runtime comes last, because other work may dominate it.
### Hard
Partitions fell from 90 to 1, but the query is only about three times faster. Is something wrong?
### Hard answer
Not necessarily. Only the scan shrinks. Planning, scheduling and aggregation remain, so the scan's share of runtime limits the gain. In the lab it went from {{SP-03:1_timestamp_only:median}} s to {{SP-03:3_with_partition_predicate:median}} s.
### Strong
"The filter was handed to the Parquet reader, but every row came out, so no row group was skipped; the statistics may be missing or unusable, as with INT96 timestamps. More important, there's no partition filter: the table is partitioned by date and we filter by timestamp, and Spark doesn't know they're related. I'd add the date predicate, keep the timestamp as the business rule, and check that both use the same time zone."
### Revise
SP-03, DE-02

## Q: Execution-plan interpretation and performance
Different job. All 200 tasks take about the same time and all spill to disk. The team wants to double the executor memory. Your opinion?
### Checks
- Said it isn't skew, because the tasks are uniform
- Related partition size to memory per *concurrent task*
- Asked what's being shuffled, and whether all columns are needed
- Suggested more partitions, with the limit that too many are slow as well
- Said that some spill can be acceptable
### Probe
They double memory and cores together. What happens?
### Probe answer
Almost nothing. Memory per concurrent task stays the same, so each task still spills.
### Hard
Spill is now zero, and the job isn't faster. Explain.
### Hard answer
Spill wasn't the bottleneck. Sequential writes to a local disk can be cheap beside decompression, fetch or CPU. Find the largest part of the task time before changing anything else.
### Strong
"Uniform tasks mean memory pressure, not skew. First I'd look at the rows: if we shuffle a wide column we don't need, removing it helps memory, network and disk together. Then I'd size partitions from the measured shuffle bytes against the memory share of one task. More memory is the third option, and only if cores stay the same. In our lab, dropping one wide column cut the shuffle from {{SP-02:1_partitions_4:shuffle_write}} to {{SP-02:6_reduce_width_before_shuffle:shuffle_write}} MB."
### Revise
SP-02

## Q: Advanced SQL correctness
A revenue job runs in 90 seconds and no task fails. The join nodes show 2 million, then 4 million, then 4.04 million output rows. The fact table has 1 million rows. I ask you to make it faster. What do you say?
### Checks
- Refused to tune before questioning the result
- Read the row counts as fan-out: ×2, ×2, ×1.01
- Said revenue is overstated about 4.04 times
- Proposed aggregating each many-side to the line first
- Suspected overlapping dimension versions for the 1%
### Probe
Would a broadcast join change the result?
### Probe answer
No. It avoids a shuffle. The matching pairs are the same, so the number is wrong sooner.
### Hard
Your corrected query is slower than the wrong one. The manager is unhappy. What do you answer?
### Hard answer
The wrong query isn't a baseline. Now we can tune: maintain the per-line totals at load, cluster by line so that joins reuse the layout, or stack the facts with UNION ALL if the report allows it. Every version must return the same total.
### Strong
"I'd first ask whether anyone has checked the number. A million lines became 4.04 million rows, so each line is counted about four times: twice by shipments, twice by refunds, and one percent by a second dimension version. Tuning this delivers a wrong total sooner. I'd aggregate both to the line, repair the overlap, and assert that rows equal distinct lines. Then we talk about speed."
### Revise
SP-04, SQL-03, DE-02

## Q: Execution-plan interpretation and performance
`row_number() over (order by revenue desc)` over 3 billion rows runs in one task. Someone adds `partition by region` and it becomes fast. Do you approve the change?
### Checks
- Rejected it: the result is now a rank within a region
- Explained that a global order sends all rows to one partition
- Asked what the rank is used for
- Proposed a limit for top N
- Proposed range partitioning with offsets for a complete exact rank
### Probe
Why can a global sum run in parallel, when a global rank can't in the same way?
### Probe answer
Partial sums can be combined. A rank depends on every row before it, so the plain plan orders all rows in one place.
### Hard
Describe the parallel version, and one way in which it can be wrong.
### Hard answer
Range-partition by revenue and a unique id, rank within each partition, and add the number of rows in earlier partitions. If the data is computed twice, for ranks and for counts, sampled boundaries can differ, so save the partitioned data first. Without a unique tie-breaker, ranks change between runs.
### Strong
"No. It's fast because it answers a different question. The original has no partition key, so all rows go to one task. I'd ask who uses the rank. For a top hundred, order by and limit is enough, as each task keeps only its best hundred. For bands, approximate percentiles work. For every exact rank, I'd range-partition, rank locally and add offsets, and accept more total compute."
### Revise
SP-05
