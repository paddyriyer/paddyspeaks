---
id: DM-16
title: Star, snowflake or one wide table: we measured it
area: Dimensional modeling
minutes: 50
visual: dm16
labs: sql/bench_layouts.py
evidence: EXECUTED on DuckDB, one machine, local Parquet, warm cache; synthetic data
summary: One logical model in three physical shapes. The wide table reads fastest, until a department changes its division.
---
## Candidate
Your team argues about the shape of the sales model, with 20 million rows:

- **Star:** a fact, and one product table with category, department and division
- **Snowflake:** product, category and department as separate tables
- **One wide table:** everything joined in advance

"Joins are slow," says one. "Wide tables waste storage," says another. "The snowflake is the clean solution," says the third.

What do you recommend? How would you find out? And what has to be written again when one department moves to another division?

## Learn
### Logical and physical are two decisions
| Logical | Physical |
|---|---|
| Which processes, grains, dimensions | Tables or joined copies |
| Which history is kept | Sort order, partitions, file sizes |
| What users see | What the engine reads |

The star is a good **logical** model: users understand it, and each attribute has one home. That doesn't mean that it must be stored like that.

### What columnar storage changed
- Repeated text in a wide table compresses well, but it isn't free.
- A query reads only the columns it uses. 40 unused columns cost nothing to read.
- A join to a small dimension is a lookup in memory. It has a price per row, and no shuffle.

## Trap
"Normalised is better", so the snowflake. It saves {{cell:DM-16:sizes:0:2}} − {{cell:DM-16:sizes:1:2}} MB of product tables, out of {{cell:DM-16:sizes:0:1}} MB in total. Dimensions are tiny compared with the fact, so there's almost nothing to save. In return, users have to know two more joins.

## Solution
**1. Reading.** The same question on all three shapes, with the same results:

{{table:DM-16:speed}}

The wide table is fastest in each query. The star and the snowflake are about equal. With one more join, for the segment, the distance grows.

**2. Storage:**

{{table:DM-16:sizes}}

**3. One department moves to another division:**

{{table:DM-16:change}}

The star rewrites one small table. The wide table is written completely: {{cell:DM-16:change:2:1}} MB, because the division is stored in each sales row. Until that's done, it shows the old division, or a mixture.

**4. Find one month.** This matters more than the shape:

{{table:DM-16:month}}

A function on the column reads everything. Two notes:
- The fact is sorted by date here. Without that, no form could skip anything.
- The filter on the date **dimension** also skipped, because DuckDB passes the key range from the join to the scan. Spark and others can do similar things, but not always. A date column in the fact is the safe choice.

### The recommendation
1. **Star** as the model, and as the source of truth.
2. A **wide table on top** for the few heavy dashboards, built from the star and rebuilt by the pipeline. Never edited, never loaded from anywhere else.
3. **Snowflake** only where a part of a dimension is large or has another owner, or another fact needs that level.

### What this test doesn't show
One machine, no network, data in memory, and random values. On a cluster, a join with a *large* dimension needs a shuffle and costs much more. Don't quote the seconds. Repeat it with your own data and engine.

### 60–90 second answer
"I'd separate the logical model from the storage. The logical model is a star: clear grains, and each attribute in one place. In a test with 20 million rows, a wide table was clearly faster in every query, and the snowflake was neither faster nor much smaller than the star. But when a department changed its division, the star rewrote one small file, and the wide table had to be written again completely. So the star is the source of truth, and I'd add a wide table for the dashboards that need it, rebuilt from the star. Before that I'd check the simple things: a sorted fact, and a plain filter on a date column. That saves more than the shape does."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| The customer dimension has 500 million rows | Joins need a shuffle | Lay out both sides by customer, or copy the two columns that matter |
| Dashboards need region then and now | Two joins or two copies | Both columns in the wide table (DM-07) |
| The wide table and the star disagree | Two truths | Compare totals after each build; publish only if they're equal |
| 300 columns in the wide table | Nobody finds anything | One wide table per subject, not one for the company |

## Followups
1. Q: Why is the wide table bigger, if repeated values compress well?
   A: Within a block of rows, a column with random brands still needs an entry for each row: a small code and the dictionary. City, brand and customer name add up over 20 million rows. Sorting by one of them would shrink that column, but you can sort by one order only.
2. Q: When would you skip the star and build only the wide table?
   A: For one team, one source and one purpose, such as event analytics, where attributes are recorded with the event and never change later. As soon as a second fact needs the same customer, I'd want the dimension.
3. Q: Doesn't the engine make the wide table unnecessary with materialized views?
   A: Often, yes, and I'd try that first: the engine keeps it up to date and may use it by itself. Look at the limits: which joins are supported, how it's refreshed, and what it costs. It's still the same trade: faster reads for more writing.
4. Q: Your test says that the snowflake is as fast as the star. Is that always so?
   A: No. The extra tables here have 600 and 40 rows. With a large sub-dimension, the extra join costs something. The stronger argument is people: more joins, more ways to be wrong.
5. Q: How would you choose the sort order of the fact?
   A: By the filter that nearly all queries have, which is usually the date. If there's a second one, such as customer, use clustering on both. Then check how much the scan reads before and after, not only the time.
6. Q: A colleague shows a benchmark in which joins are free. What do you ask?
   A: How big were the dimensions, was the data in memory, how many ran at the same time, and did all variants return the same result? A test with one user on a warm cache says little about Monday at nine.

## Cards
- Q: [Definition] Logical against physical model? | A: Logical: processes, grains and dimensions that users see. Physical: how tables are stored, sorted and copied.
- Q: [Trade-off] What does a wide table buy, and what does it cost? | A: Faster reads without joins. More storage, and a full rewrite when an attribute changes.
- Q: [Trap] "A snowflake saves storage." How much? | A: Little. Dimensions are tiny compared with the fact.
- Q: [Decision] When is snowflaking reasonable? | A: When part of a dimension is large, has another owner, or is needed by another fact at that level.
- Q: [Architecture] Where should a wide table get its data? | A: From the star, by the pipeline. Never from a separate load.
- Q: [Performance] Why is a function on the date column bad? | A: The engine can't compare it with the minimum and maximum of a file, so it reads everything.
- Q: [Mechanism] Why do unused columns not slow down a wide table? | A: Columnar files are read column by column, and only the ones a query uses.
- Q: [Mechanism] How can a filter on a dimension skip fact data? | A: The engine passes the matching key range from the join to the scan. It works only if the fact is laid out by that key.
- Q: [Method] What must you check before comparing the speed of two models? | A: That they return the same result.
- Q: [Limit] What doesn't a single-machine test show? | A: Network and shuffle. Joins with large dimensions cost much more on a cluster.

## References
- [Kimball Group: snowflaked dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/snowflake-dimension/)
- [DuckDB: join filter pushdown](https://duckdb.org/2024/09/09/announcing-duckdb-110)
- [Databricks: star schema](https://www.databricks.com/glossary/star-schema)
