---
id: DE-05
title: Join strategies: what moves, what must fit in memory
area: Distributed data engineering
minutes: 45
visual: de05
labs: spark/topics.py, evidence/DE-05/EVIDENCE.md
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Same join, three algorithms, one result. A small file can be a large hash table, and that decides whether a broadcast is safe.
---
## Candidate
Join 12 million fact rows to 300,000 dimension rows and sum by group. The dimension is {{note:DE-05:Dimension MB on disk}} MB of Parquet.

1. Name the join algorithms Spark can use here. What does each one move, and what must fit in memory?
2. You want to force a broadcast. What do you check first?
3. The dimension grows by 20% each month. What do you do about that?

## Learn
### Three algorithms with an equality key
| | Sort-merge | Shuffled hash | Broadcast hash |
|---|---|---|---|
| Moves | Both sides | Both sides | Small side, to every executor |
| Holds in memory | Little; sorts can spill | Hash table of one partition | **The whole small side**, per executor |
| Fails when | Rarely; skew makes it slow | A partition's table is too large | The small side isn't small |
| Skewed key | Slow task | Slow or failing task | No problem: the large side doesn't move |

Without an equality key there's only a nested loop or a Cartesian product; see DE-02.

### Which side may be broadcast?
| Join | Side that can be broadcast |
|---|---|
| Inner | Either |
| Left outer, left semi, left anti | Right |
| Right outer | Left |
| Full outer | None |

For a left join, Spark must know whether a left row matched *anywhere*. If the left side were copied to all executors, none of them could know that alone.

### What AQE adds
After a shuffle has been written, Spark knows its true size. It can then change sort-merge to broadcast, combine small partitions and split skewed ones. It acts at shuffle boundaries, so a shuffle it no longer needs has already been written.

## Trap
"It's a 1 MB file, so broadcast it." Look at the statistics in the final plan:

{{plan:DE-05:4_no_hint_defaults:11:19}}

{{note:DE-05:Dimension MB on disk}} MB on disk became the size shown by `BroadcastQueryStage`. Parquet encodes and compresses; a hash table needs decoded rows, pointers and free space. The driver also collects the table first. With a hint, Spark doesn't compare the size with the threshold, so a table that has grown can take down the driver.

## Solution
| Strategy | Median (s) | Task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|
| Sort-merge (hint) | {{DE-05:1_sort_merge:median}} | {{DE-05:1_sort_merge:task_s}} | {{DE-05:1_sort_merge:shuffle_write}} |
| Shuffled hash (hint) | {{DE-05:2_shuffled_hash:median}} | {{DE-05:2_shuffled_hash:task_s}} | {{DE-05:2_shuffled_hash:shuffle_write}} |
| Broadcast hash (hint) | {{DE-05:3_broadcast_hash:median}} | {{DE-05:3_broadcast_hash:task_s}} | {{DE-05:3_broadcast_hash:shuffle_write}} |
| No hint, default settings | {{DE-05:4_no_hint_defaults:median}} | {{DE-05:4_no_hint_defaults:task_s}} | {{DE-05:4_no_hint_defaults:shuffle_write}} |

All four return the same result. Without a hint, Spark chose the broadcast itself, since the file is under the default 10 MB threshold. The hint adds nothing here; the difference between the last two rows is noise and warm-up.

Shuffled hash avoids the sort, and beat sort-merge on this data. Spark prefers sort-merge by default because it can spill.

**Before forcing a broadcast, check:**
1. Size in memory, not on disk.
2. Free memory on the driver and on each executor, and how many broadcasts are alive at the same time.
3. The join type.
4. Growth, and who notices.

**About the 20% growth:** it doubles in about four months. Prefer the threshold to a hint, so Spark can return to sort-merge by itself. Put an alert on the size in memory. Reduce the dimension first: only the needed columns and rows.

### 60–90 second answer
"With an equality key Spark has three choices. Sort-merge shuffles and sorts both sides and can spill, so it's the safe default. Shuffled hash skips the sort but needs each partition's hash table in memory. Broadcast copies the small side to every executor, so the large side doesn't move at all, which also avoids skew. Before I force it, I check the size in memory, because Parquet can be many times smaller. I check driver and executor memory, the number of broadcasts and the join type. For a growing table I'd use the threshold and an alert, not a permanent hint."

## Followups
1. Q: The job fails with "Could not execute broadcast in 300 secs". What do you do?
   A: The time covers computing the small side, not only sending it. So the "small" side may come from an expensive query. Look at its stage first. A longer timeout only helps if the result really is small.
2. Q: Both tables are 5 TB and are joined every hour. What now?
   A: Avoid the shuffle by storing both sides bucketed or partitioned the same way on the key; Iceberg calls it a storage-partitioned join. Or process only changes. And I'd ask whether the report could read a pre-joined table.
3. Q: AQE changed the join to a broadcast at runtime. Why wasn't the job faster?
   A: The shuffle had already been written. AQE saved the sort and perhaps some network reads. To save the shuffle too, the size must be known at planning time: collect statistics, or filter earlier.
4. Q: You broadcast ten dimensions in one query.
   A: Each table is small, but all ten live in memory at once on each executor, next to shuffle and aggregation memory. Add them up at their size in memory. Splitting the query, or reducing columns, helps.
5. Q: How does this differ in Snowflake, BigQuery or Trino?
   A: The idea is the same: broadcast, or redistribute both sides. Trino has a session property for the distribution type. BigQuery shows "broadcast" or "hash" stages in its execution details. Snowflake chooses alone, and you influence it with filters and clustering. I'd check the current documentation before I name a setting.
6. Q: A left join with a broadcast hint on the *left* table. What happens?
   A: Spark can't build a broadcast hash join that way, so the hint isn't honoured, with a warning at most. If the left table is the small one, a shuffled hash join may build on it, or rewrite the query.

## Cards
- Q: [Definition] What does each equality join move? | A: Sort-merge and shuffled hash move both sides. Broadcast hash copies only the small side.
- Q: [Trap] A dimension is 1 MB of Parquet. Its size as a broadcast? | A: Possibly tens of MB. Decoded rows and the hash table are much larger than encoded files. Read it in the final plan.
- Q: [Correctness] Which side of a left outer join can be broadcast? | A: The right side. The left side must be preserved, and no executor could know alone whether a row matched.
- Q: [Performance] Why does a broadcast avoid skew? | A: The large side isn't repartitioned by key, so a hot key stays spread over its input partitions.
- Q: [Trade-off] Why does Spark prefer sort-merge to shuffled hash by default? | A: Sorting can spill to disk. A hash table that's too large can fail the task.
- Q: [Trap] What does a broadcast hint skip? | A: The size threshold. A table that has grown is still collected to the driver and copied everywhere.
- Q: [Definition] What can AQE no longer save when it switches to a broadcast? | A: The shuffle already written. It avoids the sort and some reads.
- Q: [Scenario] A broadcast side grows 20% a month. When has it doubled? | A: After about four months. Use a threshold and an alert, not a fixed hint.
- Q: [Diagnosis] Broadcast timeout after 300 seconds. First look? | A: At the stage that computes the small side. It's often an expensive query, not a slow network.
- Q: [Architecture] Two 5 TB tables are joined hourly on one key. Structural fix? | A: Lay both out the same way on that key, or process only changes, so the shuffle disappears.

## References
- [Spark: join strategy hints](https://spark.apache.org/docs/latest/sql-performance-tuning.html#join-strategy-hints)
- [Spark: adaptive query execution](https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution)
