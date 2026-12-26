---
id: SQL-13
title: Choosing a partition column: the day, the customer, and the wrong date
area: Analytical SQL
minutes: 40
visual: sql13
labs: sql/bench_partitions.py
evidence: EXECUTED on DuckDB with Parquet files on a local disk
summary: One table, four layouts. Partitioning by customer creates 3,000 files, and even the customer query gets slower.
---
## Candidate
A table of events: 6 million rows, 180 days, 3,000 customers. Stored as Parquet. Users ask three kinds of question: one day, one customer, one customer on one day.

Proposals for the folders:
- none
- `month`
- `event_day`
- `customer`, "because most questions are about a customer"

1. Which do you choose?
2. The table is partitioned by **load date**, and a user filters by **event date**. What can happen?
3. When does the answer change?

## Learn
### Partitioning and clustering
| | Partition | Cluster or sort |
|---|---|---|
| Is | a separate folder or segment per value | an order of the rows inside |
| Skips | whole partitions, before opening anything | files and row groups, by smallest and largest value |
| Good for | few values, such as days or months | many values, such as customers |
| Also useful for | replacing or deleting a day | |
| Too fine | thousands of tiny files | nothing dramatic |

### Three questions for a partition column
1. Is it in nearly every filter?
2. Does each partition hold **enough** data? As a rule of thumb, at least some hundred megabytes, better a gigabyte.
3. Do you load, replace and delete by it?

A date passes all three, most of the time.

## Trap
"Partition by what you filter on." So by customer:

{{table:SQL-13:layouts}}

3,000 folders, 3,000 files, and the total size has grown by 40%, because tiny files compress badly and each has its own footer. A question about one day now opens every file. Even the question about **one customer** is slower than without folders: listing 3,000 folders takes longer than reading one well-organised file.

On object storage, each file is at least one request, so the difference would be larger still.

## Solution
**At this size: no folders, or months.** All data fits in 28 MB. The file is sorted by day, so one day is found through the statistics.

**At 1,000 times the size:** 28 GB for 180 days is about 150 MB per day. Now days are right, and inside each day sort or cluster by `customer`. That serves all three questions.

| Data per day | Partition by | Inside |
|---|---|---|
| under about 100 MB | month, or not at all | sort by day, customer |
| 100 MB to some GB | day | cluster by customer |
| far more | day | cluster, or a hash bucket of the customer in addition |

**The wrong date.** 2% of the events arrive one to three days late. The partition is the load date:

{{table:SQL-13:late}}

- Filtering only by **event** date is correct, but reads all partitions.
- Filtering both by the same day is fast, and late events are missing.
- A margin of three days is fast and correct, as long as nothing comes later than three days.

So say clearly in the table's description which date the partition is, and how late data can be. Or partition by event date, and rewrite old days when late events come (SQL-19).

### Physical cost
Too many partitions cost on every side: planning, writing (each task keeps a file open per partition), metadata, and small files that someone has to merge.

### 60–90 second answer
"I'd ask how much data a day has. Here it's 28 MB in total, so I wouldn't partition, or at most by month, and sort by day and customer. With a hundred megabytes or more per day, I'd partition by day and cluster by customer. Never by customer: that's thousands of small files, and in our test even the customer query got slower. The load date is a trap. If a user filters event date and load date by the same day, late events are missing. They need a margin on the load date that covers the longest delay. I'd write that into the table's description, or partition by event date and rewrite days when late data comes."

## Followups
1. Q: How does Iceberg make this easier?
   A: With hidden partitioning. The table is partitioned by `day(event_time)`, and users filter on `event_time`. They don't need to know the partition. And the partitioning can be changed later: new data gets the new layout, and old files stay as they are.
2. Q: Hourly partitions for a stream?
   A: Only if an hour has enough data, or if you replace data by the hour. Otherwise the job writes many tiny files. I'd partition by day, and let a compaction job merge the files regularly (DE-07).
3. Q: One day has 50 times as much data as the others. Does it matter?
   A: For reading, hardly, since large files are split. For writing, yes: if one task writes one partition, that task takes 50 times as long. Spread each partition over several files with an extra number, or let the engine balance the write.
4. Q: You partition by day in UTC. Users in Tokyo ask for "yesterday".
   A: Their day overlaps two UTC days. They have to read both and filter exactly by timestamp. If nearly all users are in one time zone, partition by the local business day, and name the column so. What's bad is mixing both without a name.
5. Q: The table must be partitioned differently. How do you change it without stopping anyone?
   A: Build a second table with the new layout, fill it partition by partition, compare counts and sums, keep both up to date for a short time, then switch the view. With Iceberg, change the partition spec and rewrite old files gradually.
6. Q: BigQuery limits the number of partitions. Why is that good advice for others too?
   A: Because metadata isn't free. BigQuery allows thousands of partitions per table, not millions. Hive's metastore, too, becomes slow with very many. If you reach a limit, the column is usually too fine, and belongs in clustering.

## Cards
- Q: [Rule] Which columns are good for partitioning? | A: Those with few values, used in nearly every filter, with enough data per value. Usually a date.
- Q: [Trap] Why not partition by customer? | A: Thousands of tiny files. Planning takes longer than reading.
- Q: [Decision] Many customers, and queries for one of them. What instead? | A: Cluster or sort by customer inside the date partitions.
- Q: [Rule] How much data should a partition hold? | A: Some hundred megabytes at least, better around a gigabyte.
- Q: [Trap] Table partitioned by load date, user filters event date = load date. What's missing? | A: Events that arrived late.
- Q: [Correctness] How do you query events of one day in a table partitioned by load date? | A: Exact filter on the event date, plus a range of load dates that covers the longest delay.
- Q: [Feature] What is hidden partitioning in Iceberg? | A: The table derives the partition from a column, and users only filter on the column.
- Q: [Benefit] What are partitions good for besides reading? | A: Replacing or deleting a period as a whole.
- Q: [Time zone] A partition is a UTC day. How does a user get a local day? | A: Read both UTC days that overlap and filter by timestamp.
- Q: [Performance] Why do many small files grow the total size? | A: They compress worse, and each has its own footer.

## References
- [Iceberg: partitioning](https://iceberg.apache.org/docs/latest/partitioning/)
- [BigQuery: partitioned tables](https://docs.cloud.google.com/bigquery/docs/partitioned-tables)
- [DuckDB: Hive partitioning](https://duckdb.org/docs/stable/data/partitioning/hive_partitioning)
