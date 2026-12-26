---
id: SQL-01
title: Optimising distributed SQL: ten seconds, then under one
area: Analytical SQL
minutes: 45
visual: sql01
labs: spark/sql_tuning.py
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: One slow report, four rewrites, each measured. No setting was changed and no machine was added.
---
## Candidate
`ord` has 12 million orders over 600 days, one per row, stored in folders by `month`. `order_id` is unique. `cust` has 300,000 customers. This report shows March 2026 by customer segment. It's slow:

```sql
select segment, count(distinct order_id) as orders, sum(amount) as amount
from (select *, row_number() over (partition by order_id order by day) as rn
      from ord join cust using (customer_id))
where rn = 1 and date_format(day, 'yyyy-MM') = '2026-03'
group by segment
```

1. Which parts cost the most? Say it before you look at a plan.
2. Rewrite it without changing the result.
3. How do you prove that the result is the same?

## Learn
### Four questions, in this order
| Question | Typical cause |
|---|---|
| Does it read too much? | no filter on the partition column, `select *` |
| Does it move too much? | joins and windows on the full table, no early grouping |
| Does it do the same work twice? | needless `distinct`, repeated subqueries |
| Is the work uneven? | one key with most of the rows |

The order matters. A row that's never read needs no shuffle, no sort and no memory.

### What each construct asks for
- `join`: both sides arranged by the key, or the small one copied everywhere
- `row_number() over (partition by k)`: a shuffle by `k` and a sort
- `count(distinct k)`: a shuffle by `k`, and then one more by the group
- `group by g`: a shuffle, but only of one partial row per group and task

## Trap
"Add memory" or "more shuffle partitions". The query reads 20 files for one month, and shuffles all orders twice before it throws most of them away. More machines would do the needless work faster, and you'd pay for it.

Another trap: starting with the join, because joins are famous for being slow. Here the first two mistakes stand *before* the join.

## Solution
{{table:SQL-01:steps}}

**Step 1, read one month.** `where month = '2026-03'` on the partition column, and inside, before the window. The filter on a formatted date said the same thing, but the engine couldn't connect it to the folders. This is allowed because each order has exactly one row, so the window can't lose anything (SQL-12 shows when it can).

**Step 2, remove the window.** `order_id` is unique, so `rn` is always 1. Somebody added it "to be safe". If you're not sure, test it once, or have a test on the table (DE-19).

**Step 3, `count(*)`.** For the same reason, `distinct` does nothing except shuffle.

```sql
select segment, count(*) as orders, sum(amount) as amount
from ord join cust using (customer_id)
where month = '2026-03'
group by segment
```

**Step 4, broadcast.** The shuffle disappears and the work is halved again. The *elapsed* time didn't get better: collecting and copying the customers takes time too, and the join was already cheap. I'd leave the choice to the optimizer here.

**The proof:** the lab compares all results row by row. In real life, run both versions for three different months and compare with `except all` in both directions (SQL-22).

### Physical cost
Files read fell from 20 to 1. The shuffle fell from {{cell:SQL-01:steps:0:2}} MB to {{cell:SQL-01:steps:3:2}} MB. Task seconds show what you pay for, and seconds show how long people wait.

### 60–90 second answer
"I ask in this order: does it read too much, move too much, or do work twice? Here the month filter is on a formatted date, after a window, so all 600 days are read, joined and sorted, and then most of it is thrown away. I'd filter on the partition column first. Then the row_number: if order_id is unique, it does nothing but costs a shuffle and a sort. The same goes for count distinct. In our test, that took the query from ten seconds to about half a second, and I hadn't touched a setting. Broadcasting the customers removed the last shuffle, but didn't make it faster. I'd prove equality by comparing both results for several months."

## Followups
1. Q: The uniqueness of `order_id` isn't guaranteed. What do you do?
   A: Then the duplicate removal belongs in the load, once, and not in each report. Until then I keep it in the query, but after the month filter. And I need to know if copies of an order can lie in different months: then the filter would change the result.
2. Q: The optimizer is good. Why doesn't it do these steps itself?
   A: It only does what's provably the same. It doesn't know that `order_id` is unique, unless there's a constraint that it trusts. And it doesn't know that `month` belongs to `day`, unless the table format records that, as Iceberg's partition transforms do.
3. Q: Which of the steps would matter in Snowflake or BigQuery?
   A: The same ones. Fewer partitions scanned, no needless window, no needless distinct. The names in the profile are different. What you don't choose there is the join method, usually.
4. Q: You can only change one thing. How do you choose?
   A: I take the operator with the largest share of task time in the profile, and ask why its input is so large. Often the cause is two steps before it. Here the window took the time, and the missing filter was the cause.
5. Q: It's fast now. How do you keep it that way?
   A: With a limit in monitoring: bytes read and task seconds for this report, compared with its own history. And a comment in the query on why the filter is on `month`. Without it, somebody will "simplify" it.
6. Q: When is an approximate count fine?
   A: If people look at a trend, `approx_count_distinct` needs one small sketch per task and no shuffle of the keys, with an error of about 2 to 5%. For money, for legal reports, or when two reports are compared, it's wrong. Here we don't need it, since `count(*)` is exact.

## Cards
- Q: [Method] In which order do you check a slow query? | A: Reads too much, moves too much, works twice, uneven work.
- Q: [Trap] The filter is on date_format(day, …), and the table has folders by month. Effect? | A: All folders are read. Filter on the partition column.
- Q: [Cost] What does row_number() over (partition by k) need? | A: A shuffle by k and a sort within each k.
- Q: [Trap] count(distinct order_id) on a table where order_id is unique. What does it cost? | A: An extra shuffle of all keys, for the same result as count(*).
- Q: [Concept] Why doesn't the optimizer drop a needless distinct? | A: It doesn't know that the column is unique.
- Q: [Correctness] When may you filter before a window? | A: When the filter can't remove rows that the window needs for the remaining ones.
- Q: [Metric] Task seconds against seconds? | A: Task seconds are what you pay for. Seconds are how long someone waits.
- Q: [Verification] How do you prove that a rewrite gives the same result? | A: Compare both with except all in both directions, for several periods.
- Q: [Trade-off] A broadcast removed the shuffle but the query isn't faster. Why? | A: Collecting and copying the small table takes time as well.
- Q: [Decision] When is approx_count_distinct acceptable? | A: For trends. Not for money, legal reports, or numbers that are compared.

## References
- [Spark: performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Spark: EXPLAIN](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-explain.html)
- [BigQuery: optimize query computation](https://docs.cloud.google.com/bigquery/docs/best-practices-performance-compute)
