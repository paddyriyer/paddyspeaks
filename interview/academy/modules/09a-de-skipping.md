---
id: DE-01
title: Reading less: the filter that Spark didn't use
area: Distributed data engineering
minutes: 45
visual: de01
labs: spark/engine.py, spark/sp03_pruning.py
evidence: EXECUTED on Spark 4.3.0, local[4]; other engines from documentation
summary: The same three days, selected in two ways. One reads 3 files, the other 90, and the difference is one column's type.
---
## Candidate
A sales table has {{note:DE-01:Rows}} rows, partitioned by `sale_date`: 90 days, one file each. A small `calendar` table says which days had a promotion. Two people write the same report:

```sql
-- A
select count(*), sum(amount) from sale join calendar on sale_date = day where promo
-- B
select count(*), sum(amount) from sale join calendar on sale_date = day where season = 'spring'
```

`promo` is true on exactly the days on which `season` is `'spring'`. The results are identical. B is much faster.

1. What can an engine skip before it reads any data, and how?
2. How can B skip partitions, although the filter is on *another* table?
3. Why might A not do so? How would you check?

## Learn
### Four chances to skip
| Level | Skipped by | Needs |
|---|---|---|
| Partition (folder) | a filter on the partition column | the engine can compute the days before reading |
| File | smallest and largest value per file (Delta, Iceberg) | similar values lie together |
| Row group and page | the same statistics inside Parquet | sorted data |
| Column | only the columns that the query uses | a columnar format |

### Names
- **Partition pruning:** folders aren't opened.
- **Predicate pushdown:** the filter is handed to the file reader. It's a request. Whether anything is skipped depends on the layout.
- **Dynamic partition pruning:** the values come from the other side of a join, while the query is running.

### Filters that can't be used
A condition on a *changed* column often can't be compared with the statistics: `cast(store_id as string) = '4242'`, or your own Python function. Change the constant, not the column.

## Trap
"The plan shows the filter as pushed, so it reads little."

{{table:DE-01:scans}}

Look at the last three rows. All ask for store 4242:
- The first two read a table sorted by store within each day. With the plain filter, pages were skipped, and {{cell:DE-01:scans:4:2}} rows left the scan. With the cast, none were skipped.
- In the last row the filter **was** pushed, and skipped nothing. The job had sorted by store, but writing with `partitionBy` sorted the rows again, by date only. The order was gone.

And skipping isn't always faster: here the query with skipping took {{cell:DE-01:scans:4:4}} s and the one without {{cell:DE-01:scans:6:4}} s. On a local disk, jumping around cost more than it saved. On object storage, bytes and requests matter more.

## Solution
**1. A reads 90 files, B reads 3.** B's plan contains `dynamicpruning`. Spark first reads the calendar, collects the matching days, and hands them to the scan of `sale`.

**2. Why not for A?** Spark applies this only if it expects the filter on the small table to be selective. In our runs with Spark 4.3, `season = 'spring'` counted as selective, and the bare true/false column `promo` didn't. Nothing in the result tells you.

**3. How to check:**
- `EXPLAIN FORMATTED`: is there a `dynamicpruning` under `PartitionFilters`?
- In the UI: **number of files read** and **number of partitions read** on the scan. That's the proof.

**4. What to do:**
- Put a plain date range into the query if you know it. It works in every engine.
- Or give the *small* table a plain filter that Spark counts as selective. In our runs, `promo and day > date'2026-01-01'` was enough. `promo = true` wasn't: the optimizer shortens it to `promo` again.
- Check the plan again after each upgrade.
- To keep an order inside partitions: `sortWithinPartitions("sale_date", "store_id")`, partition column first.

### Physical cost
Files read decide the size of the scan. Rows out of the scan decide the work after it. Look at both.

### 60–90 second answer
"An engine can skip partitions by the folder name, files and row groups by their smallest and largest values, and columns it doesn't need. In query B the filter is on the calendar, so Spark uses dynamic partition pruning: it runs the small side first and passes the matching days to the scan. That's why it reads 3 files and not 90. It only does so if it thinks that the filter is selective. In our test, a comparison with a text counted and a Boolean flag didn't. I wouldn't guess, I'd look at the number of files read in the UI. And a pushed filter is only a request: if the data isn't sorted, every row group contains store 4242 and nothing is skipped."

## Followups
1. Q: `where date_format(sale_date, 'yyyyMMdd') = '20260302'`: does it prune partitions?
   A: In Spark, yes: there's one value per folder, so it can compute the function for each folder name. In our run it read 3 files, like the plain filter. On a normal column, the same function stops skipping. I'd still write the plain form, because the next engine may be stricter.
2. Q: When is partitioning by date wrong?
   A: When a day holds little data. A thousand folders with a few megabytes each mean small files and slow planning. As a rule of thumb, I'd want about a gigabyte per partition. Below that, clustering or sorting is better.
3. Q: How do Snowflake and BigQuery do it?
   A: The same idea with other names. Snowflake keeps statistics for its micro-partitions and skips them. BigQuery has partitions and clustered blocks. In both, check the scanned partitions or bytes in the query profile.
4. Q: How do Iceberg and Delta skip files without folders?
   A: Their metadata holds the smallest and largest values per file, so the planner drops files without opening them. Iceberg can also partition by a function of the column, such as the day of a timestamp, so users filter on the timestamp and don't need to know.
5. Q: Statistics exist, the filter is simple, and everything is still read. Why?
   A: The values are spread over all files. Each file has customers from 1 to 50,000, so 4242 could be in any of them. Sort or cluster by that column, and rewrite the data. DE-12 measures it.
6. Q: Could a Bloom filter help?
   A: For equality on a column with many different values, such as an order id, yes. It says "surely not here" for a row group. It costs space and time to write, and it's useless for ranges. Spark can also build one at run time from the small side of a join.

## Cards
- Q: [Definition] What is dynamic partition pruning? | A: The values for skipping partitions come from the other side of a join, while the query is running.
- Q: [Verification] How do you prove that partitions were skipped? | A: Compare the number of files or partitions read on the scan with the total. The filter in the plan isn't enough.
- Q: [Trap] A filter is pushed down, and all rows are still read. Why? | A: The values are spread over all files or row groups, so no smallest and largest value rules any out.
- Q: [Trap] Why can cast(store_id as string) = '4242' stop skipping? | A: The statistics are for the original column. Change the constant, not the column.
- Q: [Mechanism] A join filter is a bare Boolean column and no pruning happens. What may be the reason? | A: Spark prunes dynamically only if it expects the filter to be selective.
- Q: [Trap] You sorted by store before a partitioned write, and the files aren't sorted. Why? | A: The write sorts by the partition column again. Sort by the partition column first, then by store.
- Q: [Concept] At which levels can data be skipped? | A: Partition, file, row group and page, and column.
- Q: [Decision] Partitions of a few megabytes each. What's wrong? | A: Too many small files and slow planning. Use larger partitions, or clustering.
- Q: [Technique] When does a Bloom filter help? | A: Equality on a column with many distinct values. Not for ranges.
- Q: [Trade-off] Can skipping pages make a query slower? | A: Yes, on fast local storage, when jumping costs more than reading. Measure it.

## References
- [Spark: performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
- [Parquet: page index](https://parquet.apache.org/docs/file-format/pageindex/)
- [Snowflake: micro-partitions and clustering](https://docs.snowflake.com/en/user-guide/tables-clustering-micropartitions)
