---
id: SQL-17
title: Materialized views: adding is easy, taking away is the test
area: Analytical SQL
minutes: 45
visual: sql17
labs: sql/63_sql_matview.sql
evidence: EXECUTED on DuckDB (correctness only); engine limits from documentation
summary: A daily total is kept up to date with the new rows only. Then an order is corrected, another deleted, and the stored maximum can't be repaired.
---
## Candidate
A table with revenue per product is read thousands of times a day. Calculating it from all sales takes an hour. So it's stored, and updated with the changes only:

```sql
stored total + sum of the new rows
```

It works for months. Then sale 2 is corrected from 30 to 25, and sale 3 is deleted.

1. What's in the stored table now, and what should be?
2. Which measures can be updated from changes alone? Think of `sum`, `count`, `avg`, `max`, and distinct customers.
3. When would you rather recalculate everything?

## Learn
### Three words
- **View:** a stored *query*. Calculated each time it's read.
- **Materialized view:** a stored *result*. The engine keeps it up to date, or you do.
- **Refresh:** *full* recalculates. *Incremental* applies only the changes.

### Changes have a sign
Every change can be written with +1 or −1:

| What happened | Rows |
|---|---|
| New sale | +1 new |
| Deleted sale | −1 old |
| Corrected sale | −1 old, +1 new |

So you need the **old value** too. A CDC stream has it if the source is set up for it (DE-14).

### Which measures can be maintained?
| Measure | Add rows | Remove rows |
|---|---|---|
| `count`, `sum` | yes | yes |
| `avg` | from sum and count | same |
| `max`, `min` | yes | only if the removed value wasn't the maximum |
| `count(distinct)` | only with the list of values | same, with a counter per value |

## Trap
Only the new rows, all with a plus:

{{table:63_sql_matview:wrong_only_new_rows}}

The truth:

{{table:63_sql_matview:truth}}

- **pen:** 65 instead of 35. The correction was added, and the old value never removed.
- **pen's highest** is 30, a value that no longer exists. No change row tells you that the second highest is 25.
- **ink** is gone in the source, and still sells 20 here.

Every single run was "successful".

## Solution
**1. Summarise the changes, with their sign:**

{{sql:63_sql_matview:delta}}

{{table:63_sql_matview:delta}}

**2. Apply them:**

{{sql:63_sql_matview:apply}}

{{table:63_sql_matview:apply}}

`n` is stored as well, and isn't decoration: when it reaches 0, the product has no sales left, and the row must go. You can't use `amount = 0` for that, because a product with a sale of 20 and a refund of 20 still exists.

**3. `max`:** for the products concerned, and only those, recalculate from the sales. That's the usual compromise: mostly incremental, with a small full calculation where it's needed.

**4. Check against the truth,** and do it regularly:

{{table:63_sql_matview:check}}

**The same change twice** would be subtracted twice. So store the position of the last applied change in the same transaction (PY-18).

### When full is better
- It takes minutes and runs once a day. Simple wins.
- A large share of the groups changes in each run anyway.
- There's a join in it, and *both* sides change. Then the formula has three parts, and it's better to let an engine do that.

### Physical cost
Reading falls from all sales to the changes. Writing stays: if the changes touch every group, every file of the result is rewritten.

### 60–90 second answer
"It adds new rows and never takes away. After the correction, the pen has 65 instead of 35, and the deleted product is still there. I'd treat changes with a sign: minus one for the old row, plus one for the new one. Sum and count can then be updated exactly, and an average comes from both. I also keep the number of rows, so I know when a group is empty. The maximum can't be repaired from changes, so I'd recalculate it for the affected products. Each change must be applied exactly once, so the position is stored in the same transaction. And I'd compare with a full calculation each week. If the full one takes five minutes, I'd just do that."

## Followups
1. Q: The engine offers materialized views. Why build it yourself?
   A: I'd use the engine's if it supports the query. Most have limits: only some functions, only one table or certain joins. Then ask: is it refreshed in full or incrementally? How old may the result be? Does the optimizer use it by itself? And what does each refresh cost?
2. Q: A product changes its category, and the view has totals per category.
   A: One changed row in the dimension moves all of that product's sales from one category to another. That's many changes from one. Store the totals per product, and add up to the category when reading. Then nothing has to be moved.
3. Q: Distinct customers per day, with deletions. How?
   A: Keep a table of (day, customer, number of orders). The distinct count is the number of rows with a number above 0. It's exact, and larger. A HyperLogLog sketch is small, but you can't remove anybody from it.
4. Q: How do you update a view over `orders join customer` when both change?
   A: New orders with old customers, plus old orders with new customers, plus new with new. In practice: calculate which keys are affected on either side, and recalculate those completely. That's easier to understand, and rarely much slower.
5. Q: The result must never be older than 5 minutes. Options?
   A: A streaming aggregation, or a refresh every few minutes, or a mixed query: the stored total up to midnight, plus today's rows calculated live. The last is simple, exact and often enough.
6. Q: The weekly check finds a difference of 0.02. What do you do?
   A: Not ignore it. Find the group, then its changes. Usual causes: a change applied twice or skipped, rounding of floats, or an order that changed during the check. Then recalculate that group, and fix the cause. An error that grows slowly is the most expensive kind.

## Cards
- Q: [Definition] View against materialized view? | A: A view stores a query, a materialized view stores a result.
- Q: [Technique] How do you express a correction as changes? | A: −1 for the old row and +1 for the new one.
- Q: [Concept] Which aggregates can be updated exactly from signed changes? | A: sum and count, and avg from both.
- Q: [Trap] Why can't max be maintained when rows are deleted? | A: If the maximum is removed, the changes don't say what the second highest was.
- Q: [Technique] How do you know that a group must be deleted? | A: Store the number of rows and delete at 0. An amount of 0 isn't enough.
- Q: [Correctness] What protects against applying a change twice? | A: Storing the position of the last change in the same transaction as the result.
- Q: [Decision] When is a full refresh the better choice? | A: When it's quick enough, or most groups change anyway.
- Q: [Technique] Exact distinct counts with deletions? | A: Keep a counter per group and value, and count those above 0.
- Q: [Control] How do you notice slow drift? | A: Compare regularly with a full calculation.
- Q: [Architecture] Always-fresh totals without streaming? | A: Stored totals up to midnight plus today's rows calculated live.

## References
- [PostgreSQL: materialized views](https://www.postgresql.org/docs/current/rules-materializedviews.html)
- [Snowflake: dynamic tables](https://docs.snowflake.com/en/user-guide/dynamic-tables-about)
- [BigQuery: materialized views](https://docs.cloud.google.com/bigquery/docs/materialized-views-intro)
