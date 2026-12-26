---
id: SQL-15
title: Cardinality: the planner expected 20 rows and got 1,000
area: Analytical SQL
minutes: 45
visual: sql15
labs: postgres/stats.py
evidence: EXECUTED on PostgreSQL 16 with EXPLAIN ANALYZE; Spark and Snowflake from documentation
summary: Most bad plans start with a wrong estimate. Where estimates go wrong, how to see it, and what repairs them.
---
## Candidate
A query joins a filtered `orders` table with `customer`. Yesterday it was fast. Today the engine chose a nested loop, and it takes many times as long. The query hasn't changed.

In the plan you see: `rows expected: 1`, `rows: 1,000,000`.

1. Where does the planner get its expectation from?
2. The filter is `city = 'city 7' and country = 'country 7'`. Each condition alone is estimated well. Why is the combination wrong?
3. What do you do, today and permanently?

## Learn
### How a planner estimates
It keeps **statistics** per column, from a sample: number of distinct values, most frequent values, a histogram, share of NULLs.

- `city = 'x'` with 1,000 cities: 1/1,000 of the rows
- Two conditions: **multiply** both shares. That assumes that the columns have nothing to do with each other
- Something it can't look into, like a function: a fixed guess

**Selectivity** is the share of rows that pass. **Cardinality** is their number.

### Why it matters
The estimate decides which join is used, which table comes first, which side is copied, and how much memory is reserved. Errors **multiply** with each join. After four joins, an error of 5 per step can be 600.

### What each engine does about it
| Engine | |
|---|---|
| PostgreSQL | statistics from `analyze`; extended statistics on several columns |
| Spark | file sizes always; column statistics only after `analyze table … for columns`; adaptive execution corrects while running |
| Snowflake, BigQuery | maintained automatically |

## Trap
"The planner is stupid, so I force the join with a hint."

{{table:SQL-15:estimates}}

The third row is the point: the city *determines* the country. The planner multiplies 1/1,000 × 1/50 and expects 20 rows. In fact, the second condition removes nothing.

A hint repairs this one query. The wrong estimate remains, and also misleads every other query on these columns. And when the data grows, the hint is wrong, and nobody remembers why it's there.

## Solution
**1. Look for the first large error.** Read the plan from the scans upwards, and compare expected with actual rows. The first place where they differ by more than about ten times is the cause. What comes above it only follows.

**2. What a wrong estimate costs.** We gave PostgreSQL a filter that it can't estimate. All rows pass, and it expects one:

{{table:SQL-15:join}}

For one row, a nested loop would be perfect. For a million, the hash join is clearly faster. This data lies in memory, on one machine; with a disk or a network in between, the gap grows a lot.

**3. Repair the estimate:**
- `analyze` after large loads. The commonest cause of "fast yesterday" is statistics from before the load.
- Tell the planner about the relationship: `create statistics … (dependencies) on city, country from orders`. The last column of the first table shows the effect.
- For a function: statistics on the expression, or write the filter as a range on the plain column: `created >= … and created < …`.
- Store an uncertain intermediate result in a table and analyze it. This also works in Spark.

**Check that it helped.** Adding `mcv`, a list of frequent *pairs*, sounds like even more help:

{{table:SQL-15:kinds}}

There are 1,000 pairs, and the list holds 100 by default. As soon as such a list exists, PostgreSQL uses it for this filter instead of the dependency, and a pair that isn't in it is estimated badly again.

**4. Only then a hint,** with a comment and a date for checking it again.

### Physical cost
Statistics are cheap: a sample, not a full read. Without them, each plan is a guess.

### 60–90 second answer
"The planner estimates from statistics about each column. For two conditions it multiplies the shares, as if they were independent. But the city determines the country, so it expects 20 rows instead of 1,000. In the plan, I compare expected with actual rows, starting at the scans, and look for the first big difference. Then I repair the estimate: refresh the statistics, which is the usual reason after a big load, or create extended statistics for both columns, or rewrite a function as a range. A wrong estimate also picks the wrong join: a nested loop is great for one row and bad for a million. A hint would be my last choice, because it only helps this query, and gets old."

## Followups
1. Q: How do you see this in Spark, where the plan shows no estimates?
   A: `explain cost` shows the expected size per step, and the SQL tab shows the real rows. Adaptive execution then changes the join if a stage turns out to be small. But it can't undo a bad join *order*, because that was decided before.
2. Q: One customer has 40% of all orders. The estimate for the others is fine. For that one?
   A: If the value is in the list of most frequent values, also fine. That's what the list is for. If the query has a parameter and its plan is reused, it may have been made for a small customer. Then the large one suffers.
3. Q: How does the planner estimate the result of a join?
   A: Roughly: rows of A × rows of B ÷ the larger number of distinct keys. For a foreign key, that's exactly the rows of the fact. It goes wrong with skewed keys, and if the filter on the dimension hits popular products more than others.
4. Q: Distinct counts from a sample are inaccurate. Why?
   A: A sample shows how often values repeat *in it*. If nearly all are different, one can't tell if the table has a million or a hundred million values. Such estimates are often too low. In PostgreSQL you can set the number yourself with `n_distinct`.
5. Q: Statistics are fresh, and the estimate is still wrong. What else?
   A: Conditions that connect two tables, such as "ordered within the first week after registration". No column statistics know that. Calculate the condition when loading, as a column of its own: `days_since_signup`. That can be estimated, and it makes the query simpler.
6. Q: A plan changed on Monday without any change in the code. How do you find out why?
   A: Compare the two plans, if they were stored. Then ask what changed: volume, statistics, engine version, or a parameter. Without stored plans, I'd turn on logging of slow plans now, for next time.

## Cards
- Q: [Definition] Selectivity against cardinality? | A: The share of rows that pass, against the number of rows.
- Q: [Mechanism] How does a planner estimate two conditions joined with AND? | A: It multiplies their shares, as if they were independent.
- Q: [Trap] Filter on city and country gives a much too low estimate. Why? | A: The city determines the country, so the second condition removes nothing.
- Q: [Method] Where in a plan do you look for the cause of a bad join? | A: At the first step, from the scans upwards, where expected and actual rows differ widely.
- Q: [Diagnosis] The query was fast yesterday, and there was a big load at night. First suspicion? | A: Old statistics. Run analyze.
- Q: [Repair] What helps PostgreSQL with related columns? | A: Extended statistics: create statistics … on a, b.
- Q: [Trade-off] What's wrong with a join hint? | A: It repairs one query, hides the wrong estimate, and gets old as the data grows.
- Q: [Mechanism] Why are estimates after many joins so bad? | A: Errors multiply at each join.
- Q: [Limit] What can Spark's adaptive execution not repair? | A: A bad join order. That's decided before the query runs.
- Q: [Technique] A condition compares columns of two tables. How do you make it estimable? | A: Calculate it when loading and store it as a column.

## References
- [PostgreSQL: row estimation examples](https://www.postgresql.org/docs/current/row-estimation-examples.html)
- [PostgreSQL: extended statistics](https://www.postgresql.org/docs/current/planner-stats.html#PLANNER-STATS-EXTENDED)
- [Spark: ANALYZE TABLE](https://spark.apache.org/docs/latest/sql-ref-syntax-aux-analyze-table.html)
