---
id: DE-06
title: Skew beyond joins: missing keys and hot windows
area: Distributed data engineering
minutes: 45
visual: de06
labs: spark/topics.py
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Spark split the skewed join by itself and still moved three times the data. For a hot window, the clever fix balanced the tasks and lost.
---
## Candidate
Two slow jobs, {{note:DE-06:Rows}} rows each. SP-01 dealt with a hot customer in an inner join. These two are different.

**Job 1.** `visit left join member using (member_id)`. {{note:DE-06:Rows without a member}} visits come from people who aren't logged in, so `member_id` is NULL.

**Job 2.** A running balance:

```sql
select sum(amount) over (partition by account order by seq) from ledger
```

One account, the company's own, has {{note:DE-06:Rows of the hot account}} of the rows.

For each: does Spark's adaptive skew handling help? What would you change?

## Learn
### Which operation can be split?
| Operation | Can one key be spread over tasks? |
|---|---|
| Join | Yes: split one side, repeat the other. Adaptive execution can do it |
| `sum`, `count`, `min`, `max` | Hardly needed: partial results are tiny |
| `count(distinct)` on one column | Spark first groups by key *and* value, which spreads the key |
| `collect_list`, exact percentile | No |
| Window over a key | No: the order needs all rows in one place |

### What adaptive execution covers
It splits partitions of sort-merge and shuffled hash **joins**, if a partition is larger than 256 MB and more than five times the median (defaults). It doesn't split a window or an aggregation.

### NULL keys
In a left join, rows without a key must be kept and can't match anything. They still get shuffled, and all go to the same partition.

## Trap
"Adaptive execution fixed the skew, so job 1 is fine."

Look at job 1 in our run:

{{plan:DE-06:1_left_join_null_keys:9:15}}

`skew=true`: Spark did split it. The slowest task took {{DE-06:1_left_join_null_keys:dur_max}} ms and the median {{DE-06:1_left_join_null_keys:dur_p50}} ms. Perfectly balanced, and still wasteful: {{DE-06:1_left_join_null_keys:shuffle_write}} MB were written, sorted and read, although most of it could never match.

Balance is not the goal. Less work is.

## Solution
**Job 1: don't send rows to a join that can't match.**

```sql
select … from (select * from visit where member_id is not null) left join member using (member_id)
union all
select null as tier, … from visit where member_id is null
```

| Version | Median (s) | Shuffle written (MB) | Task time (s) |
|---|---:|---:|---:|
| Left join of everything | {{DE-06:1_left_join_null_keys:median}} | {{DE-06:1_left_join_null_keys:shuffle_write}} | {{DE-06:1_left_join_null_keys:task_s}} |
| NULL keys set aside | {{DE-06:2_null_keys_set_aside:median}} | {{DE-06:2_null_keys_set_aside:shuffle_write}} | {{DE-06:2_null_keys_set_aside:task_s}} |

The price is that `visit` is read twice. The same applies to other values that mean "nothing", such as −1 or an empty string. They're worse than NULL if the member table contains them too: then they match.

**Job 2: split the window by time.** The balance is the total of all earlier days plus the running sum within the day:

```sql
select before + sum(amount) over (partition by account, day order by seq)
from ledger join (
  select account, day,
         coalesce(sum(s) over (partition by account order by day
                  rows between unbounded preceding and 1 preceding), 0) as before
  from (select account, day, sum(amount) as s from ledger group by account, day)
) using (account, day)
```

| Version | Median (s) | Most records in one task | Slowest task (ms) | Task time (s) |
|---|---:|---:|---:|---:|
| One window | {{DE-06:3_window_hot_account:median}} | {{DE-06:3_window_hot_account:rec_max}} | {{DE-06:3_window_hot_account:dur_max}} | {{DE-06:3_window_hot_account:task_s}} |
| Two levels | {{DE-06:4_window_in_two_levels:median}} | {{DE-06:4_window_in_two_levels:rec_max}} | {{DE-06:4_window_in_two_levels:dur_max}} | {{DE-06:4_window_in_two_levels:task_s}} |

**In our run it lost.** The largest task shrank to about a third of the records, and the query took longer, since it reads the table twice and does about twice the work. On four cores the hot task wasn't the bottleneck.

When is it right? When that one task runs far longer than everything else together, spills to disk or fails. Then a bounded task size is worth double the work. Decide it from the stage page, not from the principle.

### 60–90 second answer
"In job 1 the NULL keys are the problem. Adaptive execution may split that partition, but the rows are still shuffled and sorted for nothing. I take them out before the join and add them back with a union. In job 2, adaptive execution can't help, because a window needs its whole key in order. I first check how long the hot task really runs. If it dominates or spills, I split by day: a small window over daily totals gives the opening balance, and the detailed window works within a day. That costs a second pass, and in a small test it was slower, so I'd only use it where one task holds up the stage."

## Followups
1. Q: Can you replace NULL with a random value to spread the rows?
   A: It spreads them, and they still get shuffled and sorted. There's also the risk that a random value matches a real member. If someone insists, use a value of another form that can't exist, such as a negative number. Taking them out of the join is simpler and cheaper.
2. Q: Why isn't `count(distinct user) group by country` a problem with one giant country?
   A: Spark groups by country and user first, so the giant country is spread by user. Only small partial counts meet per country. With several distinct counts in one query, rows are multiplied instead, and that can become the real cost.
3. Q: What about `collect_list` for the hot key?
   A: The result itself is one huge array in one row, and no plan changes that. It may exceed memory or the size limit of a row. I'd ask what it's for. Usually the last hundred values are enough, or the consumer should read rows.
4. Q: The skew changes from day to day.
   A: Then don't write key names into the code. Count per key in a cheap first step, or take a sample, and put keys above a limit into a small table. The job reads that table and treats those keys separately. And record the largest share as a metric, so that a new hot key is seen.
5. Q: Adaptive execution is on, the partition has 2 GB, and it isn't split. Why?
   A: Perhaps the operation is a window or an aggregation. Or the join type doesn't allow splitting that side: in a left join only the left. Or the split would need another shuffle later, and Spark avoids that. The final plan shows it: no `skew=true`.
6. Q: You process it as a stream, partitioned by account.
   A: The hot account has one partition, and so one consumer. More consumers don't help. Either split the key and combine later, if the calculation allows it, or give that account a pipeline of its own. An exact running balance in order needs one writer.

## Cards
- Q: [Mechanism] Where do rows with a NULL key go in a left join? | A: All to one partition. They are kept, shuffled and sorted, and can never match.
- Q: [Technique] What is the cleanest fix for NULL keys in an outer join? | A: Join only rows with a key, and add the others with UNION ALL.
- Q: [Trap] The plan says skew=true and tasks are even. Is the job efficient? | A: Not necessarily. The useless rows were still shuffled. Balance is not less work.
- Q: [Definition] Which operations does adaptive skew handling split? | A: Sort-merge and shuffled hash joins. Not windows and not aggregations.
- Q: [Mechanism] Why can't a window be split over tasks for one key? | A: The frame needs the rows of that key together and in order.
- Q: [Technique] How do you split a running sum for a hot key? | A: Total per day, a small window for the opening balance, and a detailed window within each day.
- Q: [Trade-off] When is the two-level window worth it? | A: When the hot task dominates the stage, spills or fails. It needs about double the work.
- Q: [Mechanism] Why does count(distinct) survive a hot group in Spark? | A: It first groups by the key and the value together, which spreads the hot key.
- Q: [Trap] Default keys like -1 on both sides of a join. What happens? | A: They match each other and multiply rows. That is worse than NULL.
- Q: [Operations] How do you treat hot keys that change daily? | A: Find them by count or sample in a first step, keep them in a small table, and record the largest share.

## References
- [Spark: optimizing skew join](https://spark.apache.org/docs/latest/sql-performance-tuning.html#optimizing-skew-join)
- [Spark: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- [Spark Debugging handbook on this site](/interview.app/spark/)
