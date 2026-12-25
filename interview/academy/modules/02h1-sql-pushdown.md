---
id: SQL-12
title: Moving a filter: when faster means different
area: Analytical SQL
minutes: 40
visual: sql12
labs: sql/62_sql_pushdown.sql, spark/engine.py
evidence: EXECUTED on DuckDB (correctness); read volumes from DE-01 on Spark
summary: Filter early is good advice until a window or an outer join stands in the way. Two filters that change the answer when you move them.
---
## Candidate
`price(product, day, price)` has one row per price change, over many years. The report shows February's changes with the difference from the price before.

```sql
select product, day, change
from (select product, day, price - lag(price) over (partition by product order by day) as change
      from price)
where day >= date '2026-02-01'
```

It reads all years. A colleague moves the filter inside, "because filters belong as early as possible". It's much faster.

1. Is the result the same?
2. How do you make it fast *and* correct?
3. For which operations may a filter be moved, in general?

## Learn
### Filter early: why it works
The earlier a row disappears, the less has to be read, sent and sorted. Optimizers therefore move filters down to the scan by themselves (**predicate pushdown**), as long as the result can't change.

### May the filter pass?
| Over this operation | Filter on | Allowed? |
|---|---|---|
| Projection, `union all` | any column that exists below | yes |
| Inner join | either side | yes |
| Left join | left side | yes |
| Left join | right side, in `where` | it turns into an inner join |
| `group by` | a grouping column | yes |
| `group by` | an aggregate (`having`) | no |
| Window | the `partition by` column | yes |
| Window | any other column | **no** |
| `limit` | anything | no |

The rule behind it: a filter may pass if the remaining rows get the same value without the removed ones.

## Trap
The fast version:

{{table:62_sql_pushdown:wrong_filter_before_window}}

And the correct one:

{{table:62_sql_pushdown:filter_after_window}}

The pen's price on 2 February was compared with the one from 30 January. If January is removed first, there's nothing to compare with. The first change of each month becomes NULL. No error, and no obviously wrong number: just a hole.

**The same with a left join.** "All customers, with their orders from this year":

{{sql:62_sql_pushdown:wrong_where_on_right_side}}

{{table:62_sql_pushdown:wrong_where_on_right_side}}

Ben and Cy are gone. For them, `o.day` is NULL, and `NULL >= …` isn't true.

## Solution
**Window:** filter twice. A wide filter inside, for speed, and the exact one outside, for correctness.

{{sql:62_sql_pushdown:bounded_read}}

{{table:62_sql_pushdown:bounded_read}}

31 days are a **business assumption**: "every product has a price change at least once a month". If it's wrong, the holes are back. Check it, or get the last price before February with a separate query for each product (SQL-10). That's always right.

A filter on `product` can go inside without a second thought, because it removes whole partitions of the window:

{{table:62_sql_pushdown:partition_key_is_safe}}

**Left join:** the condition on the right side belongs in `on`.

{{sql:62_sql_pushdown:filter_in_on}}

{{table:62_sql_pushdown:filter_in_on}}

### Physical cost
Whether a filter saves reading also depends on the layout. DE-01 shows filters that were pushed down and still skipped nothing. In the plan, look at where the filter stands: at the scan, or above the window?

### 60–90 second answer
"It isn't the same. The window looks at the previous row, and for the first change in February that's a January row. If I filter first, it's missing and the difference is NULL. I'd filter twice: inside with enough margin, outside exactly. The margin is an assumption about the data, so I'd check it, or fetch the last earlier price separately. In general, a filter may pass an operation if the remaining rows don't need the removed ones. Over a window, only the partition column is safe. For a left join, a condition on the right side goes into ON, because in WHERE it removes the customers without a match."

## Followups
1. Q: Why doesn't the optimizer push the date filter through the window itself?
   A: Because it would change the result. That's how you know: if a filter stays above the window in the plan, the optimizer has seen a reason. When you move it by hand, you take over the responsibility.
2. Q: And for a running total since the beginning of the year?
   A: It needs all rows since 1 January, so a filter on February inside is wrong. Read from 1 January and filter outside. For a running total since the start of the company, store the balance at each month end, and start from there.
3. Q: `where o.day >= … or o.day is null`: is that also right?
   A: Not in general. A customer whose only orders are old has a match, with an old date. They fail both conditions and disappear. In our data, that's Ben. The condition in `on` is the right way.
4. Q: Does `select *` in a subquery hurt?
   A: Usually not in a columnar engine, because unused columns are removed (**projection pushdown**). It hurts if something in between needs the full row, like `distinct`, `union`, a Python function or a cache. And it breaks when someone adds a column.
5. Q: You filter with `having country = 'AT'`. Problem?
   A: The result is right, and most optimizers move it into `where`. But write it in `where`, since the reader then sees that it's about rows and not about totals. `having` is for aggregates.
6. Q: A view contains the window. Users filter by date on the view. What do you tell them?
   A: That the view always calculates everything, however small their filter is. Options: a table function with a date as parameter, a stored result, or partitions in the window that fit the filter. It's a typical reason for "the view is slow".

## Cards
- Q: [Trap] You move a date filter inside a query with lag(). What changes? | A: The first row of each group loses its predecessor and becomes NULL.
- Q: [Rule] Which filter may pass a window function? | A: One on the partition by column.
- Q: [Pattern] How do you filter a window query fast and correctly? | A: A wide filter inside, the exact filter outside.
- Q: [Trap] Left join with a condition on the right table in WHERE. Effect? | A: It behaves like an inner join. Put the condition into ON.
- Q: [Rule] When may a filter move below an operation? | A: When the remaining rows get the same values without the removed ones.
- Q: [Trap] Does "or o.day is null" repair the WHERE after a left join? | A: No. Customers who have only old orders still disappear.
- Q: [Definition] What is projection pushdown? | A: Only the columns that are needed are read.
- Q: [Diagnosis] A filter stays above the window in the plan. Meaning? | A: The optimizer couldn't prove that moving it is safe.
- Q: [Trap] Why can a view with a window be slow for a small date range? | A: The window is calculated for all rows before the date filter applies.
- Q: [Syntax] where or having? | A: where for rows, having for aggregates.

## References
- [PostgreSQL: window functions tutorial](https://www.postgresql.org/docs/current/tutorial-window.html)
- [DuckDB: filter clause and QUALIFY](https://duckdb.org/docs/stable/sql/query_syntax/qualify)
- [Spark: performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
