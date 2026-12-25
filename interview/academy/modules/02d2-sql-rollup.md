---
id: SQL-07
title: ROLLUP and CUBE: two rows called "all"
area: Analytical SQL
minutes: 40
visual: sql07
labs: sql/61_sql_rollup.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Totals in the same query are easy. Telling a total from a missing value isn't, and three of the numbers must not be added up.
---
## Candidate
`sale(country, city, customer, amount, cost)` has five rows. In one of them, the city is unknown (NULL). The report needs, in one table: each city, a total per country, and a grand total. With revenue, number of customers, and margin in percent.

A colleague writes `group by rollup(country, city)` and replaces NULL with "all". Now Austria has **two** rows called "all".

1. What are they?
2. Fix it.
3. Finance adds up the customers per country and gets 4. The report says 3. Who's right?

## Learn
### Several groupings in one query
| Clause | Groupings for `a, b` |
|---|---|
| `rollup(a, b)` | (a, b), (a), () |
| `cube(a, b)` | (a, b), (a), (b), () |
| `grouping sets ((a), (b))` | exactly those that you list |

{{table:61_sql_rollup:how_many_sets}}

`cube` grows fast: ten columns give 1,024 groupings. Use `rollup` for a hierarchy, and list the sets if you need particular ones.

### `grouping()`
In a total row, the column that's added over is NULL. `grouping(city)` returns 1 for such a row, and 0 for a real value, *including a real NULL*. That's the only safe way to tell them apart.

### What adds up
- **Sums and counts of rows:** yes
- **Distinct counts:** no. A person can be in two groups
- **Ratios and averages:** no. Calculate them again from their parts

## Trap
{{table:61_sql_rollup:wrong_rollup}}

30 is the sale without a city, and 180 is the total. `coalesce` made both of them "all".

The second trap follows as soon as somebody uses the result as a table:

{{table:61_sql_rollup:wrong_sum_of_rollup}}

Each sale is in there three times: in its city, its country and the grand total. A BI tool that sums the column shows 900.

## Solution
{{sql:61_sql_rollup:rollup}}

{{table:61_sql_rollup:rollup}}

- "unknown" and "all cities" are now two different things.
- **Customers:** 2 in Austria and 2 in Brazil, but 3 in total, because customer 1 bought in both. The query calculated the distinct count anew at each level. Finance added them up and got {{cell:61_sql_rollup:wrong_added_up:0:0}}.
- **Margin:** 46.7% for everything. The average of both countries' margins would be {{cell:61_sql_rollup:wrong_added_up:0:1}}%, since it ignores that Austria is larger.

If the result is stored, add a column for the level (`grouping(country, city)`), so that a reader can choose one. Or don't store totals at all, and let the report calculate them.

### Physical cost
Engines usually multiply each input row, once per grouping, and then group in one go. In Spark, you see an `Expand` node. For `rollup` with three columns, that's four times the rows. If the measures can be added, group finely first and roll up the small result. `count(distinct)` prevents that.

### 60–90 second answer
"One of the two rows is the sale without a city, the other is the total. In a rollup, the total also has NULL in that column, so I'd use grouping(), which is 1 only for totals. On the 4 and the 3: both are correct answers to different questions. Customer 1 bought in both countries, so the sum of the countries counts them twice. Distinct counts don't add up, and neither do ratios: the margin has to be calculated from revenue and cost at each level. And I wouldn't store rollup rows in a table without a level column, since somebody will add them up and get three times the revenue."

## Followups
1. Q: Write the same without `rollup`.
   A: Three queries with `union all`: by city, by country, and total. It reads the table three times, unless the engine shares the scan. It's more to maintain, but clear, and it works everywhere. With `grouping sets`, it's one pass.
2. Q: The report also needs each city's share of its country.
   A: With a window over the grouped result: `amount / sum(amount) over (partition by country)`. Do this on city rows only. If the total rows are still in there, the denominator is doubled.
3. Q: Distinct customers for every combination of ten columns. How?
   A: Not with `cube`. That's 1,024 groupings, and each row is multiplied. Ask which combinations people really use. For the others, sketches (HyperLogLog) can be stored per fine group and merged. That gives approximate distinct counts that *can* be combined.
4. Q: How do you test such a report?
   A: Each level must give the same total for sums: cities = countries = grand total. The grand total must equal an independent query on the source. And at least one test row should have a NULL in a grouping column.
5. Q: Should the unknown city be shown?
   A: Yes, with its own name. If you filter it out, cities no longer add up to the country, and somebody will notice in a meeting. Better, give it an "unknown" row in the dimension, so that NULL doesn't appear at all (DM-06).
6. Q: The BI tool can calculate subtotals itself. Do you still need `rollup`?
   A: Then not, if the tool knows how each measure is combined. For sums, it does. For distinct counts and ratios it needs the detail or a definition (DM-15). `rollup` is useful for exports, e-mails and fixed reports.

## Cards
- Q: [Syntax] Which groupings does rollup(a, b) produce? | A: (a, b), (a) and the grand total.
- Q: [Syntax] How many groupings does cube over n columns give? | A: 2 to the power of n.
- Q: [Trap] A NULL in a rollup result: total or missing value? | A: Ask grouping(column). It's 1 only for a total.
- Q: [Trap] What happens if a BI tool sums a stored rollup? | A: Each amount is counted once per level.
- Q: [Concept] Why don't distinct customers per country add up to the total? | A: A customer can be in several countries.
- Q: [Rule] How do you get the margin of a total? | A: From total revenue and total cost, not from the average of the margins.
- Q: [Performance] What does an Expand node in Spark mean? | A: Each row is copied once per grouping.
- Q: [Technique] How can distinct counts be combined later? | A: Store HyperLogLog sketches and merge them. The result is approximate.
- Q: [Test] Which check fits every rollup? | A: Each level has the same sum, and it equals a query on the source.
- Q: [Decision] rollup or cube? | A: rollup for a hierarchy. cube only for few, independent columns.

## References
- [PostgreSQL: GROUPING SETS, CUBE and ROLLUP](https://www.postgresql.org/docs/current/queries-table-expressions.html#QUERIES-GROUPING-SETS)
- [DuckDB: grouping sets](https://duckdb.org/docs/stable/sql/query_syntax/grouping_sets)
- [Spark: GROUP BY](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-groupby.html)
