---
id: SQL-14
title: Distributed joins: the condition decides the algorithm
area: Analytical SQL
minutes: 45
visual: sql14
labs: spark/sql_tuning.py
evidence: EXECUTED on Spark 4.3.0, local[4]; data volumes calculated with the formula shown
summary: An IP lookup compares every visit with every range. One extra column with "=" does the same work with a hundredth of the effort.
---
## Candidate
`visit` has 400,000 rows with an IP address as a number. `block` has 20,000 rows: address ranges with their country. Find the block of each visit:

```sql
select v.id, b.block_id
from visit v join block b on v.ip between b.low and b.high
```

Both tables are tiny. The query is slow, and with ten times the data it would take a hundred times as long.

1. Why? Which algorithm does the engine use?
2. Make it fast, with the same result.
3. In general: when is a table copied to all machines, and when are both sides redistributed?

## Learn
### Three algorithms
| Algorithm | Needs | Work |
|---|---|---|
| **Hash join** | `=` in the condition; one side fits in memory | read both once |
| **Sort-merge join** | `=`; any size | sort both, walk through once |
| **Nested loop** | nothing | every row with every row |

Without an `=`, only the nested loop is left (some engines have special range joins).

### Two ways to bring rows together
| | Sent over the network |
|---|---|
| **Broadcast** the small side | small × number of machines |
| **Shuffle** both sides | (small + large) × (machines − 1) ÷ machines |

{{table:SQL-14:moved}}

Look at the third row. With 200 machines, copying 10 GB to each sends **more** than redistributing both tables. And each machine needs memory for it. So "small" depends on the number of machines.

## Trap
"The tables are small, so the join is fast."

400,000 × 20,000 is **8 billion** comparisons. Size in megabytes says nothing here. In the plan it's called `{{cell:SQL-14:ranges:0:1}}`, and that's the word to look for.

The same happens without a range:
- `on a.x = b.x or a.y = b.y`. Write two joins and combine them (DE-02)
- `on lower(a.name) like '%' || b.word || '%'`
- a forgotten condition

## Solution
**Give the engine an `=`.** Divide the numbers into buckets of 1,000,000. A visit belongs to one bucket. A range belongs to each bucket that it touches:

```sql
select v.id, b.block_id
from (select *, ip div 1000000 as bucket from visit) v
join (select *, explode(sequence(low div 1000000, high div 1000000)) as bucket from block) b
  on v.bucket = b.bucket and v.ip between b.low and b.high
```

The bucket finds the candidates, and `between` decides exactly. So the result stays the same.

{{table:SQL-14:ranges}}

**How wide is a bucket?**
- Too narrow: long ranges are copied into very many buckets.
- Too wide: many ranges share a bucket, and each visit is compared with all of them.
- Start with a width a little larger than the typical range. A few huge ranges can be treated separately.

**No row twice:** the visit is in exactly one bucket, so it meets each range at most once. If *both* sides were ranges, a pair could meet in several buckets, and you'd have to remove duplicates.

If the ranges don't overlap, there's another way: find the last `low` before the address, and then check `high`. That's an as-of join (SQL-10).

### 60–90 second answer
"The condition has no equality, so neither a hash join nor a sort-merge join is possible. The engine compares each visit with each block: 8 billion comparisons. I'd add a bucket: the address divided by a million, and the ranges expanded to every bucket they touch. Then I join on the bucket with equality, and keep the BETWEEN for the exact check. In our test, the work fell from 31 task seconds to less than one. On the general question: broadcasting costs the small table times the number of machines, and shuffling costs about both tables once. So 10 GB is fine with 20 machines and a bad idea with 200, and it also has to fit in each one's memory."

## Followups
1. Q: Can you broadcast the left table in a left join?
   A: No, only the right one. Each machine has a part of the right side, and couldn't know if a left row found a match elsewhere. For a left join, the preserved side must not be copied. If the left table is the small one, engines have to shuffle, or do a second pass.
2. Q: When is a sort-merge join better than a hash join?
   A: If both sides are too large for memory, because sorting can use the disk without trouble. And if both are already sorted or bucketed by the key. The hash join is usually faster if one side per partition fits in memory.
3. Q: Three tables: which do you join first?
   A: The one that removes the most rows, so that everything after it is smaller. Usually that's the fact with the most strictly filtered dimension. The optimizer decides it from its estimates, and if those are wrong, so is the order (SQL-15).
4. Q: Both tables have 5 TB. The join runs every hour. What do you do?
   A: Don't join them every hour. Join only the new rows (SQL-19), or store both by the join key, bucketed in the same way, so that no shuffle is needed. And ask if all columns and all history are necessary.
5. Q: The keys have different types: text on one side and number on the other.
   A: The engine converts one side for each row. That can prevent skipping and bucketed joins, and it can go wrong: '007' equals 7 as a number, but not as text. Fix the type when loading. In the query, convert explicitly.
6. Q: What is a runtime filter, or Bloom filter join?
   A: The engine first collects the keys of the small, filtered side, and uses them to drop rows of the large side during the scan, before the shuffle. It helps when few of the large side's rows find a partner. In Spark's plan, look for `might_contain`.

## Cards
- Q: [Mechanism] A join condition has only BETWEEN. Which algorithm? | A: A nested loop: every row with every row.
- Q: [Technique] How do you speed up a range join? | A: Add buckets, join on the bucket with =, and keep the range as an exact check.
- Q: [Formula] What does a broadcast send over the network? | A: The small table times the number of machines.
- Q: [Trap] A 10 GB table and 200 machines: broadcast? | A: No. That's 2 TB on the network, and 10 GB in each one's memory.
- Q: [Reading a plan] Which node warns of a comparison of all with all? | A: BroadcastNestedLoopJoin or CartesianProduct.
- Q: [Rule] Which side of a left join can be broadcast? | A: The right one. The preserved side can't be copied.
- Q: [Decision] When is sort-merge the right choice? | A: When both sides are too large for memory, or already sorted by the key.
- Q: [Trap] Text key joined with a number key. Two problems? | A: Conversion per row, and '007' equals 7 only as a number.
- Q: [Correctness] When can bucketing produce duplicates? | A: When both sides are ranges and meet in several buckets.
- Q: [Definition] What does a runtime Bloom filter do in a join? | A: It drops rows of the large side during the scan if their key isn't on the small side.

## References
- [Spark: join hints and strategies](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-hints.html)
- [Databricks: range join optimization](https://docs.databricks.com/aws/en/optimizations/range-join)
- [The Internals of PostgreSQL: join operations](https://www.interdb.jp/pg/pgsql03/05.html)
