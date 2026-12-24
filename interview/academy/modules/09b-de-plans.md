---
id: DE-02
title: Reading a physical plan: find the operator that explains the bill
area: Distributed data engineering
minutes: 40
visual: de02
labs: spark/topics.py, evidence/DE-02/EVIDENCE.md
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Read from the bottom, mark every exchange, compare rows in and out. Then one OR explains the whole runtime.
---
## Candidate
Sales wants to match 20,000 leads to 60,000 people, by e-mail **or** phone. Both tables are under 1 MB. The query takes many seconds with all cores busy:

```sql
select lead_id, person_id
from lead l join person p on l.email = p.email or l.phone = p.phone
```

Part of the final plan:

{{plan:DE-02:1_or_join:8:16}}

1. Read the plan aloud. Why is this slow with such small tables?
2. Rewrite the query. Prove that the result is the same.

## Learn
### From SQL to tasks
Parsed plan → analysed (names and types resolved) → optimised (filters pushed down, columns removed) → physical (algorithms chosen) → adaptive changes while running.

`EXPLAIN FORMATTED` shows the physical plan *before* running. With adaptive execution, the final plan can differ, so look at it after the run, in the SQL tab of the UI. It also shows actual row counts.

### How to read one
1. Begin at the **bottom**: the scans. Are the partition filters, pushed filters and columns what you expect?
2. Mark every **`Exchange`**. Each is a shuffle or a broadcast, and a stage boundary.
3. At every **join**, note the algorithm and compare rows in with rows out.
4. Look for operators that run in one task: `SinglePartition`, a window without partitions.
5. Only then look at time.

| Operator | Question to ask |
|---|---|
| `Exchange hashpartitioning(k, 200)` | Is the key skewed? Is every column needed? |
| `BroadcastExchange` | How large in memory? |
| `SortMergeJoin` | Could one side be broadcast? |
| `BroadcastNestedLoopJoin`, `CartesianProduct` | Where's the equality condition? |
| `AQEShuffleRead coalesced` | Small partitions were combined: fine |
| `*` before an operator | Compiled as part of one generated function: good |

### What a plan can't tell you
Skew, waiting, garbage collection and spill are properties of tasks. The plan says *what* is done, and the stage metrics say *how it went*. You need both.

## Trap
"There's no shuffle, so the join is cheap." The plan has a broadcast and no shuffle of the tables. But a nested loop compares every lead with every person: 20,000 × 60,000 is {{note:DE-02:Pairs compared by the OR join}} comparisons. The input was tiny. The work wasn't.

## Solution
A hash table needs one key. `email = email OR phone = phone` has none: a row can match through either column. So Spark falls back to comparing all pairs.

Give each condition its own join, and remove pairs found twice:

```sql
select lead_id, person_id from lead l join person p on l.email = p.email
union
select lead_id, person_id from lead l join person p on l.phone = p.phone
```

| Version | Median (s) | Task time (s) |
|---|---:|---:|
| One join with `OR` | {{DE-02:1_or_join:median}} | {{DE-02:1_or_join:task_s}} |
| Two equality joins and `UNION` | {{DE-02:2_union_of_two_equality_joins:median}} | {{DE-02:2_union_of_two_equality_joins:task_s}} |

{{plan:DE-02:2_union_of_two_equality_joins:14:26}}

**Why `UNION` and not `UNION ALL`:** a pair that matches on both e-mail and phone is found by both joins.

**When isn't it equivalent?** `UNION` also removes duplicates that the original would keep. Here `(lead_id, person_id)` is unique, so nothing is lost. If you select only names, two different pairs could look equal and be merged. Select the keys, deduplicate, and then add the other columns.

**Proof:** both versions return the same count and the same checksum over all pairs. A count alone isn't enough.

### 60–90 second answer
"I read from the bottom: two small scans, one side broadcast, then a BroadcastNestedLoopJoin. That operator means there's no equality key, so every lead is compared with every person, more than a billion comparisons. The reason is the OR: a hash join needs one key. I'd split it into two equality joins, by e-mail and by phone, and UNION them, which also removes pairs found twice. I select the two ids, because they make a pair unique. Then I compare count and checksum with the original, and look at the new plan for two hash joins."

## Followups
1. Q: `EXPLAIN` shows a sort-merge join, but the UI shows a broadcast. Which is right?
   A: Both, at different times. Adaptive execution changes the plan after it has seen the real size of a shuffle. The UI shows what ran.
2. Q: Now the condition is `l.country = p.country AND (email OR phone)`.
   A: There's an equality, so Spark can hash on country and check the rest per pair. But if country has few values, each bucket is a large cross product. An equality key that doesn't separate rows hardly helps.
3. Q: Many e-mails are NULL or `n/a`. What happens to your rewrite?
   A: NULL never matches with `=`. But `n/a` equals `n/a`, so all such leads match all such people, and the join explodes. Filter placeholder values first, and check the most frequent keys on both sides.
4. Q: The scan node shows `PushedFilters`, and still reads all rows.
   A: Pushed means offered to the reader. Rows are skipped only if file statistics allow it. Compare the rows out of the scan with the table size; see SP-03.
5. Q: Where does Spark get its row estimates, and when are they wrong?
   A: From file sizes and optional column statistics. After several joins and filters the errors multiply. UDFs and correlated columns make it worse. Adaptive execution corrects at shuffle boundaries, but can't reorder joins that have already run.
6. Q: How would you teach a junior to read plans?
   A: Before opening it, write down what you expect: which scans, how many shuffles, which join, how many rows. Then search for the first difference. Without an expectation, a plan is only a wall of text.

## Cards
- Q: [Diagnosis] What does BroadcastNestedLoopJoin tell you? | A: Every pair is compared, usually because the join has no equality condition. Check for OR, ranges or a missing key.
- Q: [Code] Rewrite a join on email = email OR phone = phone. | A: Two equality joins with UNION, selecting the unique ids so that pairs found twice are removed.
- Q: [Trap] No shuffle in the plan: is the join cheap? | A: Not necessarily. A nested loop over broadcast data can do billions of comparisons without a shuffle.
- Q: [Definition] What does Exchange mean in a Spark plan? | A: Data is redistributed by a shuffle or broadcast. It's a stage boundary.
- Q: [Definition] Why can the final plan differ from EXPLAIN? | A: Adaptive execution changes joins and partitions after measuring real shuffle sizes.
- Q: [Correctness] UNION or UNION ALL when splitting an OR join? | A: UNION, because a pair may match both conditions. Make sure the selected columns identify a pair.
- Q: [Diagnosis] Where do you begin to read a physical plan? | A: At the scans at the bottom: partitions, filters, columns, rows. Then every exchange, then joins.
- Q: [Trap] Join on e-mail where many rows hold "n/a". Result? | A: All n/a rows on one side match all on the other. Filter placeholders first.
- Q: [Correctness] How do you prove that two queries are equivalent on data? | A: Same count and a checksum over keys, or EXCEPT ALL in both directions. A count alone can match by chance.
- Q: [Definition] What can't you see in a plan? | A: Skew, GC, waiting and spill. These are in the stage and task metrics.

## References
- [Spark: performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Spark: EXPLAIN](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-explain.html)
- [Spark: web UI](https://spark.apache.org/docs/latest/web-ui.html)
