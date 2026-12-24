---
id: DE-12
title: Compaction and clustering: how many files must a filter open?
area: Distributed data engineering
minutes: 45
visual: de12
labs: spark/lakehouse.py, spark/lake_tables.py
evidence: EXECUTED on Delta Lake 4.5.0 (Spark 4.3), local disk; four million rows, 2 MB target files
summary: Five layouts of the same rows. Compaction alone skips nothing. Sorting helps one column, clustering helps both.
---
## Candidate
A Delta table of orders is written by a stream and has 400 small files. Two kinds of queries matter:

- everything about one **customer**
- everything about one **product**

Both are slow. A colleague has run `OPTIMIZE`, and scans got faster, but these two queries still open every file.

Explain why. Then compare: sorting, Z-order, liquid clustering and partitioning by customer.

## Learn
### Skipping needs narrow ranges
For each file, the table keeps the smallest and largest value of a column. For `customer_id = 4242`, a file whose range is 1 to 2,000 can be skipped without opening it.

If rows arrive in random order, **every** file has customers from almost 0 to almost 100,000. All ranges contain 4242, and nothing can be skipped. So statistics are useful only if the layout makes the ranges narrow.

### Three different things
| Name | What it does |
|---|---|
| Compaction | Fewer, larger files. Order inside doesn't change |
| Sorting or clustering | Similar values into the same file |
| Partitioning | A folder per value. Only for few values, such as days |

### Two columns at once
Sorting by customer, then product gives narrow customer ranges and wide product ranges. A **space-filling curve** (Z-order, Hilbert) mixes both, so each file covers a small rectangle: medium ranges for both columns. You give up some precision in the first to gain a lot in the second.

## Trap
"`OPTIMIZE` makes queries skip files."

{{table:DE-12:layouts}}

Look at the second row. Compaction turned {{cell:DE-12:layouts:0:1}} files into {{cell:DE-12:layouts:1:1}}, and both filters still read all of them. It helped the full scan, because opening files costs time. It did nothing for skipping.

## Solution
Compare the last three rows:

- **Sorted by customer:** perfect for one customer, one single file. For a product, still every file.
- **Z-order:** {{cell:DE-12:layouts:3:3}} files for a customer and {{cell:DE-12:layouts:3:4}} for a product.
- **Liquid clustering:** {{cell:DE-12:layouts:4:3}} and {{cell:DE-12:layouts:4:4}}.

These files are far too small for production. The small target was chosen so that the effect is visible with four million rows. Look at the share of files, not the number.

**The decision**

| Situation | Layout |
|---|---|
| Every query filters by date | Partition by day, if a day has at least about a gigabyte |
| One other column in nearly all filters | Sort or cluster by it |
| Two or three columns, in different queries | Liquid clustering or Z-order |
| Many columns, a few queries each | Don't. Each extra column makes all ranges wider |

**Liquid clustering or Z-order?** Z-order is a command that you repeat, and it's combined with partitions. Liquid clustering is a property of the table: `OPTIMIZE` then works on what isn't clustered yet, and the columns can be changed later. It can't be combined with partitions or Z-order, and it takes up to four columns. (Delta documentation.) For new Delta tables I'd begin with it.

**Partitioning by customer** would create 100,000 folders with tiny files. That's the most expensive way to be fast for one query.

### Cost
Clustering reads and rewrites data. It pays off when the table is read much more often than written. Check how many bytes maintenance rewrites per day against how many the queries save.

### 60–90 second answer
"File skipping uses the minimum and maximum per file. With random arrival, every file covers all customers, so nothing is skipped, and compaction doesn't change that: it only makes fewer files. I need similar values together. Sorting by customer would solve the first query and not the second. With two filter columns, I'd use liquid clustering on customer and product: each file covers a small range of both. In a test that cut the files read from all of them to about a fifth, for either filter. I wouldn't partition by customer, there are too many. And I'd check files read against files total in the scan before and after."

## Followups
1. Q: After clustering, a query with `where upper(customer_code) = 'X1'` still reads everything.
   A: The statistics are for `customer_code`, not for the function's result. Compare the plain column, or store the normalised value as its own column and cluster by that. A cast on the column has the same effect in many engines, and so does a filter value of another type.
2. Q: What's the right file size?
   A: Large enough that opening isn't the main cost, and small enough to skip and rewrite. Typical targets lie between 128 MB and 1 GB. Tables with frequent merges do better with smaller ones, since each change rewrites a file. Measure with your own queries.
3. Q: How do you avoid small files in the first place?
   A: Write less often, and with fewer tasks per partition: shuffle by the partition column before writing. Many formats and platforms can combine files while writing. Compaction then only has to correct the rest.
4. Q: The clustered column has only three values.
   A: Then it hardly helps: each value fills a third of the table. Use it as a partition if at all, or in front of a more selective column when they're always filtered together. Clustering needs many different values and filters that select few of them.
5. Q: Statistics exist only for the first 32 columns. So what?
   A: That's Delta's default. A filter on column 40 can't skip, whatever the layout. Move the column to the front, or name the statistics columns in the table property. And long text in front costs space without helping.
6. Q: How do you prove that a new layout is better?
   A: Take the real queries of a week, not one example. For each, compare files and bytes read before and after, weighted by how often it runs. Subtract the cost of rewriting. Then check it again after a month, since new data arrives unclustered.

## Cards
- Q: [Mechanism] What does a table need to skip a file for a filter? | A: A minimum and maximum of that column that exclude the value. So the range in each file must be narrow.
- Q: [Trap] Does compaction alone improve file skipping? | A: No. Files get larger, their ranges stay wide. It helps full scans and metadata.
- Q: [Comparison] Sort by A, then B. Which filter benefits? | A: A filter on A. A filter on B alone still reads nearly everything.
- Q: [Mechanism] What does Z-order do for two columns? | A: It interleaves them, so each file covers a small range of both.
- Q: [Trade-off] Why not cluster by eight columns? | A: Every extra column widens the ranges of all others, until nothing is skipped well.
- Q: [Definition] Three limits of Delta liquid clustering? | A: Up to four columns, and no combination with partitions or with Z-order.
- Q: [Scenario] Partition a table by customer_id with 100,000 values? | A: No. It creates a huge number of folders and tiny files. Cluster by it.
- Q: [Trap] A filter on upper(code) reads all files although code is clustered. Why? | A: Statistics describe the column, not the function's result.
- Q: [Diagnosis] Which two numbers show whether a layout works? | A: Files read and files in the table, for the real queries.
- Q: [Performance] When is clustering not worth it? | A: When the table is written more than it is read with selective filters, since each write causes more rewriting.

## References
- [Delta Lake: liquid clustering](https://docs.delta.io/latest/delta-clustering.html)
- [Delta Lake: optimizations, compaction and Z-order](https://docs.delta.io/latest/optimizations-oss.html)
- [Apache Iceberg: maintenance](https://iceberg.apache.org/docs/latest/maintenance/)
