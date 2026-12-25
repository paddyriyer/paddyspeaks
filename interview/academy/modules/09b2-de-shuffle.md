---
id: DE-04
title: Shuffle: move less before you tune anything
area: Distributed data engineering
minutes: 45
visual: de04
labs: spark/engine.py, spark/sp02_spill.py
evidence: EXECUTED on Spark 4.3.0, local[4] (local disk instead of a network)
summary: Three pairs of queries with the same result. The better one of each moves a small fraction of the data.
---
## Candidate
{{note:DE-04:Clicks}} clicks on {{note:DE-04:Pages}} pages. The columns are `page`, `ms` and `session`, a text of 64 characters. A colleague wants to raise `spark.sql.shuffle.partitions` and buy more memory, because three jobs are slow:

1. Total time per page, with `collect_list(ms)` and then a sum over the list
2. Total time per section: join the clicks with the page table, then group by section
3. Repartition the clicks by page, all columns, and then use only `ms`

Broadcast joins are switched off here, as if the page table were too large.

What would you change, without touching a setting? Estimate how much less data moves.

## Learn
### What happens in a shuffle
1. Each task sorts its output rows by target partition and writes them to local disk.
2. Rows are turned into bytes (**serialized**) and compressed.
3. Each task of the next stage fetches its part from *every* earlier task.
4. It unpacks, and then joins, groups or sorts.

So the same data costs CPU, disk, network, and CPU again. With 1,000 tasks on each side, there are a million small transfers.

### Partial aggregation
For `sum`, `count`, `min`, `max` and `avg`, each task first makes one row per key from its own data. Only these rows are sent. `collect_list` can't do that: it has to send every value.

### Spill
If a task's data doesn't fit in its memory, it writes sorted pieces to disk and merges them later. That's called **spill**. SP-02 covers it. It's a symptom of too much data per task.

## Trap
"Shuffle is slow, so tune the shuffle."

More partitions make the pieces smaller. They don't make the total smaller. The first question is **why this data moves at all**.

## Solution
{{table:DE-04:shuffles}}

**Pair 1: let Spark add up first.** `sum(ms)` sends one row per page and task. `collect_list` sends every value.

**Pair 2: group before the join.** The join needs the page, and so does the first group by. After grouping, the join has {{note:DE-04:Pages}} rows per side and not 12 million:

```sql
select section, sum(s)
from (select page, sum(ms) as s from click group by page) join page using (page)
group by section
```

This is only allowed because each page appears **once** in the page table, and because sums can be added again. An average couldn't: keep sum and count.

**Pair 3: leave columns behind.** The session text is random, so it doesn't compress well. Carrying it makes up most of the bytes. Spark removes unused columns by itself in simple queries. It can't if you ask for `*`, use a function it can't look into, or cache the wide table.

### The order of questions
1. Can the shuffle disappear? A broadcast join, or tables already laid out by the key
2. Can it carry fewer rows? Filter and group earlier
3. Can the rows be smaller? Fewer columns, smaller types
4. Is it balanced? See skew, SP-01 and DE-06
5. Only now: how many partitions? Aim for 100 to 200 MB each

### 60–90 second answer
"I'd reduce what moves before I tune how it moves. In the first job, collect_list sends every value, but a sum can be added up on each side first, so only one row per page and task is sent. In the second, I'd group by page before the join. That's safe because the page table has one row per page and sums can be added again. In the third, I'd select only the columns that are used, since the session text is most of the volume. In our test, each change cut the shuffle to a small fraction. After that I'd check the balance, and only then the number of partitions. More memory hides the problem, and the bill shows it."

## Followups
1. Q: Can Spark move the aggregation below the join by itself?
   A: Spark's optimizer does so only in limited cases, so I'd write it myself and check the plan. Many warehouses do it more often. The condition is always the same: the join mustn't multiply rows, and the function must be possible in two steps.
2. Q: Fetch wait time is high. What does that tell you?
   A: Tasks are waiting for data from other machines. Either the network or the disks on the sending side are busy, or executors were lost. If there are very many tiny blocks, reduce the number of partitions. First check whether the volume makes sense.
3. Q: What happens to shuffle files when an executor is removed?
   A: They're lost with it, and the tasks that wrote them run again. That's a problem with cheap machines that can disappear. An external or remote shuffle service keeps the files elsewhere. Managed platforms often have one.
4. Q: When does `distinct` before a join help?
   A: When the right side has duplicate keys and you only need to know if there's a match. Better still is a semi join, which never multiplies rows. If there are no duplicates, distinct only adds a shuffle.
5. Q: Two queries join the same two large tables on the same key each hour. What do you do?
   A: Lay both out by that key, for example as bucketed tables or with storage-partitioned joins in Iceberg, so the join needs no shuffle. It pays off if they're read much more often than written. Or store the joined result once, if both queries want the same.
6. Q: Does a faster serializer matter with DataFrames?
   A: Hardly. DataFrames use Spark's own binary format. Kryo or Java serialization matters for RDDs with your own objects, and for some broadcast data. It's a typical answer from 2015. In Python, the cost to look at is the way between the JVM and Python (PY-23).

## Cards
- Q: [Method] First question about a slow shuffle? | A: Why does this data move at all? Then fewer rows, fewer columns, balance, and last the number of partitions.
- Q: [Mechanism] Why does sum shuffle less than collect_list? | A: Each task sends one partial sum per key. collect_list has to send every value.
- Q: [Technique] When may you group before a join? | A: If the other side has one row per key, and the function can be computed in two steps.
- Q: [Trap] Can you average partial averages after the join? | A: No. Carry sum and count, and divide at the end.
- Q: [Definition] What is spill? | A: A task's data doesn't fit in its memory, so it writes pieces to disk and merges them later.
- Q: [Mechanism] What does a shuffle cost besides network? | A: Sorting, turning rows into bytes, compressing, writing to disk, and all of it back.
- Q: [Trap] Do more shuffle partitions reduce the volume? | A: No. They make the pieces smaller, not the total.
- Q: [Diagnosis] What does high fetch wait mean? | A: Tasks wait for data from other machines: busy network or disks, lost executors, or too many tiny blocks.
- Q: [Rule] Reasonable size of a shuffle partition? | A: About 100 to 200 MB.
- Q: [Architecture] How can a join of two large tables avoid a shuffle? | A: Both are already laid out by the join key, with the same number of buckets or partitions.

## References
- [Spark: performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Spark: RDD guide, shuffle operations](https://spark.apache.org/docs/latest/rdd-programming-guide.html#shuffle-operations)
- [Spark: tuning guide](https://spark.apache.org/docs/latest/tuning.html)
