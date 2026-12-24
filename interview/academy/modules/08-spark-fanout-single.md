---
id: SP-04
title: Fast, green and wrong: join fan-out at scale
area: Spark forensics
minutes: 45
visual: sp04
labs: spark/sp04_fanout.py, evidence/SP-04/EVIDENCE.md, evidence/SP-04/1_wrong_fanout.final_plan.txt
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Read cardinality on every join node. The correct query was slower than the wrong one, and that is fine.
---
## Candidate
One million order lines at $100 each. Every line has 2 shipments and 2 refunds of $10. The customer dimension is Type 2, and for 1% of customers the old version was never closed. The job finishes quickly, no task fails, and it reports:

| Measure | Reported |
|---|---:|
| Sales | {{SP-04:1_wrong_fanout:result0}} |
| Refunds | {{SP-04:1_wrong_fanout:result1}} |
| Shipped quantity | {{SP-04:1_wrong_fanout:result2}} |

The ticket says "slow, please tune". Predict the error factor before looking at any plan. Then tell me which numbers in the Spark UI prove it.

## Learn
### Predict it
`rows out = lines × shipments per line × refunds per line × matching customer versions`

= 1,000,000 × 2 × 2 × (0.99 × 1 + 0.01 × 2) = **4,040,000**. The factor for sales is 4.04.

But refunds are not 4.04 times too high. Their true total is $20M and the report says $40.4M, a factor of **2.02**: a refund is repeated by the *other* branch (2 shipments) and by the dimension, never by itself. Each measure has its own factor, so no single division repairs the report.

### What the plan's join nodes showed
| Join | Rows out | Factor |
|---|---:|---:|
| lines ⋈ shipments | 2,000,000 | 2 |
| ⋈ refunds | 4,000,000 | 2 |
| ⋈ customer (overlapping versions) | 4,040,000 | 1.01 |

*Number of output rows* on every join node is the most neglected metric in the SQL tab. An unexplained rise there is a correctness bug until proven otherwise.

### Measured
| Query | Sales | Median runtime (s) |
|---|---:|---:|
| Fan-out | {{SP-04:1_wrong_fanout:result0}} | {{SP-04:1_wrong_fanout:median}} |
| Fan-out, dimension broadcast by hint | {{SP-04:2_wrong_but_all_broadcast_dim:result0}} | {{SP-04:2_wrong_but_all_broadcast_dim:median}} |
| `SUM(DISTINCT)` | {{SP-04:3_sum_distinct:result0}} | {{SP-04:3_sum_distinct:median}} |
| Pre-aggregated, correct | {{SP-04:4_correct_preaggregated:result0}} | {{SP-04:4_correct_preaggregated:median}} |
| `UNION ALL`, correct | {{SP-04:5_correct_union_all:result0}} | {{SP-04:5_correct_union_all:median}} |

- `SUM(DISTINCT)` returned **$100** for a hundred-million-dollar company, since every line has the same price. On a tiny example it had looked like a fix.
- The correct pre-aggregated query was **slower** than the wrong one. It has two extra aggregations and a shuffle for each. Correctness isn't a performance optimisation, and speed proves nothing.
- `UNION ALL` is both correct and fast: it stacks the facts instead of joining them. It answers totals and conformed groupings. It carries no region here, so it isn't a drop-in replacement for the regional report.

### Why broadcast is irrelevant
A broadcast avoids a shuffle. The join predicate is the same, so the matching pairs are the same. All three joins here were already broadcast joins, even without the hint.

## Trap
Tuning first. Every optimisation of query 1 delivers $404 million sooner. A cluster twice the size turns a wrong number that people doubt into one that appears instantly.

## Solution
1. **Stop** and tell the owner the number is wrong, before tuning anything.
2. Write down the expected multiplicity of each join; compare it with the join nodes.
3. Repair the grain: aggregate each many-side to the line.
4. Repair the dimension: close the open version at the next `valid_from`.

```sql
with s as (select line_id, sum(qty) qty from ship group by line_id),
     r as (select line_id, sum(refund_amount) refund_amount from refund group by line_id)
select sum(l.amount), sum(r.refund_amount), sum(s.qty)
from line l left join s using (line_id) left join r using (line_id)
join customer_repaired c on c.customer_id = l.customer_id
 and l.order_date >= c.valid_from and l.order_date < c.valid_to;
```
5. Add the assertion: joined rows = distinct lines. Fail the pipeline on a violation.
6. *Now* tune, comparing correct with correct.

### 60–90 second answer
"Before tuning I'd check the number. Two shipments times two refunds is four rows per line, and one percent of customers match two dimension versions, so I expect 4.04 million rows from a million lines. The join nodes in the SQL tab show exactly that: two million, four million, 4.04 million. So sales are overstated 4.04 times, and refunds 2.02 times, because each measure is only repeated by the other joins. Broadcasting or a bigger cluster gives the same wrong rows faster. I'd aggregate shipments and refunds to the line, fix the overlapping versions, and assert that the row count equals the distinct line count. The correct query may well be slower; that's the first one worth tuning."

## Followups
1. Q: The counts are right but the monetary totals are wrong. How?
   A: COUNT(DISTINCT line_id) hides fan-out while SUM(amount) doesn't. Other causes are a join that changes the currency or rate row, or one lost line balanced by one duplicated line. I'd compare the sum per line with the source, by key.
2. Q: You don't own the dimension and can't fix the overlap today.
   A: I'd put a deterministic, documented rule in my own layer, such as the latest valid_from that covers the date, count the affected rows, publish that count, and raise it with the owner. An arbitrary dropDuplicates would hide the defect and might give another answer tomorrow.
3. Q: Pre-aggregation is slower. Can you make the correct query fast?
   A: If the facts are bucketed or clustered by line id, aggregation and join can reuse one distribution. Or maintain the per-line totals incrementally at load. Or use UNION ALL and aggregate once, if the report allows it. I'd measure each against the same expected totals.
4. Q: How would you catch this in production without knowing the right answer?
   A: Track the ratio of output to input rows for each join over time and alert on change. Keep uniqueness tests on dimension keys and overlap tests on validity. Reconcile sales with the source total every day.
5. Q: A join's output is smaller than its input. Good news?
   A: Only if it was meant to filter. An inner join losing rows means missing keys, and money disappearing without an error. I'd run the anti-join.

## Cards
- Q: [Mechanism] Formula for the output of a chain of joins on one key? | A: Multiply the number of matches per key on each side. Independent one-to-many branches multiply each other.
- Q: [Diagnosis] Where in the Spark UI do you see fan-out? | A: SQL tab, "number of output rows" on each join node, compared with its inputs.
- Q: [Trap] Sales are 4.04 times too high. Are refunds also 4.04 times too high? | A: No. Each measure is repeated only by the other joins. In this lab refunds were 2.02 times too high.
- Q: [Trap] Does a broadcast join avoid fan-out? | A: No. It avoids a shuffle. The matching rows are the same.
- Q: [Trap] SUM(DISTINCT amount) over a million lines priced $100 returns what? | A: $100. It removes equal values, not duplicated rows.
- Q: [Performance] The corrected query is slower than the wrong one. Problem? | A: No. A wrong query is not a baseline. Tune from the first correct version.
- Q: [Architecture] When can UNION ALL replace a join of facts? | A: When the report only needs totals at shared dimensions. Facts are stacked, so no row can multiply another.
- Q: [Recovery] First action when a published number is found to be wrong? | A: Tell the owner and flag or stop the output. Then diagnose, correct, restate and add a test.
- Q: [Diagnosis] Open-ended SCD2 rows for 1% of customers. Effect on sales? | A: Those customers' later sales match two versions, so about 1% extra. Small enough to look plausible.
- Q: [Architecture] A cheap production alarm for fan-out? | A: Monitor output rows divided by input rows for each join, plus a uniqueness assertion on the declared grain.

## References
- [Spark: join strategy hints](https://spark.apache.org/docs/latest/sql-performance-tuning.html#join-strategy-hints)
- [Spark: web UI, SQL tab](https://spark.apache.org/docs/latest/web-ui.html#sql-tab)
