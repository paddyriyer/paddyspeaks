---
id: SQL-04
title: Window frames: seven rows are not seven days
area: Analytical SQL
minutes: 40
visual: sql04
labs: sql/09_window_frames.sql
evidence: EXECUTED on DuckDB
summary: The default frame includes ties, LAST_VALUE stops at the current row, and a missing date silently stretches a rolling week.
---
## Candidate
`sale(sale_id, sold_on, amount)` has five sales: 100 on 1 March, 50 and 30 on 2 March, 20 on 5 March, 60 on 10 March.

1. Write a running total per sale. Two sales share a date.
2. Write a rolling seven-day total per day. Not every day has a sale.
3. A colleague's `last_value(...)` returns the current row each time. Explain.

## Learn
### Three parts of a window
| Part | Question it answers |
|---|---|
| `PARTITION BY` | Which rows belong together? |
| `ORDER BY` | In which order? |
| Frame | Which of those rows does *this* row see? |

The frame is the part that people leave out, and the default isn't neutral. With an `ORDER BY`, it's `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.

### ROWS, RANGE and GROUPS
| Unit | Counts | Ties |
|---|---|---|
| `ROWS` | Physical rows | Treated separately |
| `RANGE` | Distance in the sort value | All ties are included together |
| `GROUPS` | Groups of ties | Whole groups; not available everywhere |

### Three ways to rank
{{table:09_window_frames:three_ranks}}

"Top two" means different things: `row_number` gives exactly two rows and picks one of the tied reps, `rank` gives three here, and `dense_rank` gives everyone with one of the two highest values. Ask which is meant.

### What it costs
A window needs all rows of a partition together and sorted. In a distributed engine that's a shuffle on the `PARTITION BY` columns and a sort. Several windows with the same partitioning and compatible order can share both. No `PARTITION BY` means one task for everything; see SP-05.

## Trap
{{sql:09_window_frames:wrong_default_frame}}

{{table:09_window_frames:wrong_default_frame}}

Sale 2 shows 180, though only 150 had been sold by then. The default frame is `RANGE`, which includes every row with the same date. The final total is correct, so a quick check doesn't catch it.

## Solution
**Running total.** State the frame, and add a unique column to the order:

{{sql:09_window_frames:rows_frame}}

{{table:09_window_frames:rows_frame}}

**Rolling seven days.** Compare the two versions:

{{sql:09_window_frames:rows_or_days}}

{{table:09_window_frames:rows_or_days}}

On 10 March, seven *rows* reach back to 1 March and give 260. Seven *days* begin on 4 March and give 80. The `ROWS` version is correct only if every day has exactly one row.

If the engine doesn't support an interval in `RANGE`, join to a calendar first, so each day has a row, and then use `ROWS`. A calendar has another advantage: it also returns days without any sale, which `RANGE` doesn't.

**`LAST_VALUE`.** The default frame ends at the current row, so the last value *in the frame* is the row itself. Extend the frame to `UNBOUNDED FOLLOWING`, or use `first_value` with the order reversed.

### 60–90 second answer
"I always write the frame. For the running total I use ROWS from unbounded preceding to current row, ordered by date and sale id, so ties are handled one by one and reruns agree. For rolling seven days, ROWS would be wrong, because days without sales have no row; six rows back could be a month. I'd use RANGE with a six-day interval, or a calendar join, which also shows the empty days. LAST_VALUE returns the current row since the default frame stops there. For the check, I'd test a tie and a gap, because without them the wrong versions give the right answer."

## Followups
1. Q: How many days does `range between interval 7 day preceding and current row` cover?
   A: Eight calendar days: the current one and the seven before it. Seven days need six preceding. For timestamps, I'd say whether the window means "last 168 hours" or "today and the six previous dates".
2. Q: The rolling average for the first days looks unstable. What do you do?
   A: The window isn't full yet. Load six extra days before the report's start, and calculate before filtering. If history doesn't exist, return NULL or mark the value until seven days are available.
3. Q: Rolling 30-day *distinct* customers?
   A: Distinct counts can't be added or subtracted, and many engines don't allow `count(distinct)` in a moving frame. Join each report date to the previous 30 days and count, which multiplies rows by 30. For large data, keep a mergeable sketch per day, such as HyperLogLog, and accept a known error.
4. Q: You need only the latest row per customer from 5 billion. Is `row_number` a good choice?
   A: It's correct, and it shuffles and sorts all rows. `max_by(struct, order)` can reduce data before the shuffle. Spark can also add a `WindowGroupLimit` for `rn = 1` filters, which drops rows early. I'd look at the plan.
5. Q: The same query gives different `row_number` results each run. Bug?
   A: The order isn't total. With ties, any order is legal, and it depends on how tasks finish. Add a unique tie-breaker.
6. Q: Can you filter on the result in the same SELECT?
   A: Not in `WHERE`, since windows are evaluated later. Use a subquery, or `QUALIFY` in Snowflake, BigQuery, Databricks and DuckDB.

## Cards
- Q: [Definition] What's the default frame with an ORDER BY? | A: RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW. It includes all ties of the current row.
- Q: [Trap] A running total jumps by two sales on a tied date. Why? | A: The default RANGE frame includes both ties. Use ROWS and a unique tie-breaker.
- Q: [Trap] ROWS 6 PRECEDING for a rolling week: when is it wrong? | A: When a day is missing or has several rows. It counts rows, not days.
- Q: [Code] Seven calendar days ending today, as a RANGE frame? | A: RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW. Seven preceding would be eight days.
- Q: [Trap] LAST_VALUE returns the current row. Fix? | A: Extend the frame to UNBOUNDED FOLLOWING, or use FIRST_VALUE with the order reversed.
- Q: [Definition] Revenues 900, 700, 700, 500: rank and dense_rank of the last? | A: rank 4, dense_rank 3.
- Q: [Correctness] Which rows does a rolling RANGE window not return? | A: Days without data. Join to a calendar if empty days must appear.
- Q: [Performance] What does PARTITION BY cost in Spark? | A: A shuffle on those columns and a sort in each partition. Matching windows can share them.
- Q: [Trade-off] Why is a rolling distinct count hard? | A: Distinct counts can't be added or subtracted across days. Use a range join, or mergeable sketches with a known error.
- Q: [Recovery] A windowed result changes between reruns on the same data. First suspicion? | A: ORDER BY has ties. Add a unique column.

## References
- [PostgreSQL: window function calls and frames](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-WINDOW-FUNCTIONS)
- [Spark SQL: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
