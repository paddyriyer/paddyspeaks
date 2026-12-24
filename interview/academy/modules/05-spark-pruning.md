---
id: SP-03
title: One day requested, ninety days read: pruning that is not there
area: Spark forensics
minutes: 50
visual: sp03
labs: spark/sp03_pruning.py, evidence/SP-03/EVIDENCE.md, evidence/SP-03/1_timestamp_only.final_plan.txt, evidence/SP-03/5_join_equality_filter_dpp.final_plan.txt
evidence: EXECUTED on Spark 4.3.0, local[4], Parquet
summary: A filter listed in the plan is an intention. Files, bytes and scan output rows are the proof.
---
## Candidate
`events` is Parquet, partitioned by `event_date`, 90 days. This query asks for one day:

```sql
select user_id % 10, count(*), sum(amount) from events
where event_ts >= timestamp'2026-02-14 00:00:00'
  and event_ts <  timestamp'2026-02-15 00:00:00'
group by 1;
```
```
Scan parquet
PushedFilters: [IsNotNull(event_ts), GreaterThanOrEqual(event_ts,2026-02-14 00:00:00.0), LessThan(event_ts,2026-02-15 00:00:00.0)]
ReadSchema: struct<event_ts:timestamp,user_id:bigint,amount:decimal(10,2)>
```
The scan reports {{SP-03:1_timestamp_only:scan_files}} files and {{SP-03:1_timestamp_only:scan_rows}} output rows. "But the filter was pushed down!" says your colleague. Explain, and fix it.

## Learn
### Three separate mechanisms
| Mechanism | Decided by | Evidence |
|---|---|---|
| Partition pruning | Directory or metadata values, before opening files | `PartitionFilters`, *number of partitions read*, *number of files read* |
| Predicate pushdown | The Parquet reader, using row-group and page statistics | `PushedFilters` **and** scan output rows well below the table's rows |
| Projection | Columns the query needs | `ReadSchema`, input bytes |

Plain Spark over Parquet directories doesn't know that `event_date` is derived from `event_ts`. The relation exists only in the head of whoever wrote the pipeline.

### Measured, all returning identical results
| Query | Partitions | Files | Selected files | Bytes read | Rows out of scan | Median (s) |
|---|---:|---:|---:|---:|---:|---:|
| Timestamp only | {{SP-03:1_timestamp_only:scan_partitions}} | {{SP-03:1_timestamp_only:scan_files}} | {{SP-03:1_timestamp_only:scan_size}} | {{SP-03:1_timestamp_only:input_bytes}} MB | {{SP-03:1_timestamp_only:scan_rows}} | {{SP-03:1_timestamp_only:median}} |
| Function on timestamp | {{SP-03:2_function_on_timestamp:scan_partitions}} | {{SP-03:2_function_on_timestamp:scan_files}} | {{SP-03:2_function_on_timestamp:scan_size}} | {{SP-03:2_function_on_timestamp:input_bytes}} MB | {{SP-03:2_function_on_timestamp:scan_rows}} | {{SP-03:2_function_on_timestamp:median}} |
| Plus `event_date =` | {{SP-03:3_with_partition_predicate:scan_partitions}} | {{SP-03:3_with_partition_predicate:scan_files}} | {{SP-03:3_with_partition_predicate:scan_size}} | {{SP-03:3_with_partition_predicate:input_bytes}} MB | {{SP-03:3_with_partition_predicate:scan_rows}} | {{SP-03:3_with_partition_predicate:median}} |
| Timestamp only, INT64 file | {{SP-03:7_timestamp_only_int64:scan_partitions}} | {{SP-03:7_timestamp_only_int64:scan_files}} | {{SP-03:7_timestamp_only_int64:scan_size}} | {{SP-03:7_timestamp_only_int64:input_bytes}} MB | {{SP-03:7_timestamp_only_int64:scan_rows}} | {{SP-03:7_timestamp_only_int64:median}} |
| Join, boolean filter | {{SP-03:4_join_boolean_filter_no_dpp:scan_partitions}} | {{SP-03:4_join_boolean_filter_no_dpp:scan_files}} | {{SP-03:4_join_boolean_filter_no_dpp:scan_size}} | {{SP-03:4_join_boolean_filter_no_dpp:input_bytes}} MB | {{SP-03:4_join_boolean_filter_no_dpp:scan_rows}} | {{SP-03:4_join_boolean_filter_no_dpp:median}} |
| Join, equality filter | {{SP-03:5_join_equality_filter_dpp:scan_partitions}} | {{SP-03:5_join_equality_filter_dpp:scan_files}} | {{SP-03:5_join_equality_filter_dpp:scan_size}} | {{SP-03:5_join_equality_filter_dpp:input_bytes}} MB | {{SP-03:5_join_equality_filter_dpp:scan_rows}} | {{SP-03:5_join_equality_filter_dpp:median}} |

### Finding 1: pushed isn't the same as effective
Each file holds one day, so its timestamp range should exclude it at once. Yet every row came out of the scan. The files store the timestamp as Parquet `INT96`, Spark's default output type for timestamps. That type is deprecated and its statistics aren't used for filtering. The same rows written with `spark.sql.parquet.outputTimestampType=TIMESTAMP_MICROS` returned {{SP-03:7_timestamp_only_int64:scan_rows}} rows from the scan, with the same `PushedFilters` line. All 90 files are still *selected* and their footers opened, because only partition pruning avoids that.

### Finding 2: dynamic pruning needs a filter Spark thinks is selective
Joining to a date dimension and filtering on `d.is_promo_day` pruned nothing. Filtering the same single day with `d.promo_code = 'VALENTINE'` pruned to one partition, with this in the plan:

```
PartitionFilters: [isnotnull(event_date), dynamicpruningexpression(event_date IN dynamicpruning#…)]
```
Dynamic partition pruning runs the dimension filter first and hands the resulting dates to the fact scan. Spark adds it only if the dimension side has a predicate it considers selective, and in this version the bare boolean column didn't qualify. The result is identical, the cost isn't, and nothing warns you.

### Finding 3: selected size isn't bytes read
{{SP-03:1_timestamp_only:scan_size}} of files were selected but only {{SP-03:1_timestamp_only:input_bytes}} MB read, because the wide `payload` column was never touched. Quoting the first number as I/O would overstate it several times over.

### Finding 4: 90 times less data isn't 90 times faster
Partitions fell from 90 to 1, while runtime went from {{SP-03:1_timestamp_only:median}} s to {{SP-03:3_with_partition_predicate:median}} s. Planning, scheduling and aggregation don't shrink with the input. If a query spends 20% of its time scanning, perfect pruning saves at most 20%.

### Other engines
| Engine | How the timestamp filter finds the partition |
|---|---|
| Iceberg | Hidden partitioning: `day(event_ts)` is table metadata, so a timestamp predicate prunes with no extra column. Partition specs can evolve |
| Delta Lake | File statistics allow skipping on `event_ts` itself. With a generated column, supported expressions derive the partition filter |
| Snowflake | Min/max per micro-partition; no user partitions. Depends on how well the data is clustered |
| BigQuery | A filter on the partitioning column prunes partitions; clustering prunes blocks. `require_partition_filter` rejects queries without one |

This table comes from documentation, not from runs here.

## Trap
`where date_format(event_ts, 'yyyy-MM-dd') = '2026-02-14'`. Same answer, but the function hides the column from the reader, so no range filter can be pushed at all, *and* it formats a string for every row.

## Solution
```sql
where event_ts >= timestamp'2026-02-14 00:00:00' and event_ts < timestamp'2026-02-15 00:00:00'
  and event_date = date'2026-02-14'
```
Keep both. The date prunes; the timestamp remains the business rule. **They're equivalent only if** `event_date` is derived from `event_ts` in the same time zone as the query. If the partition is a Los Angeles date and the filter is UTC, this silently loses hours of data. Test it: count rows where `event_date <> to_date(event_ts)`.

People forget the second predicate, so the durable fix is in the table: Iceberg's hidden partitioning, a Delta generated column, or a view that adds it.

### 60–90 second answer
"The table is partitioned by event date, but the query filters on event timestamp, and Spark doesn't know they're related, so there's no partition filter and all ninety partitions are selected. The pushed filter could still have skipped row groups, but rows out of the scan equals the whole table, so it skipped nothing. I'd look at the Parquet type: INT96 timestamps have no usable statistics. The fix is to add the partition predicate, after confirming both use the same time zone. Longer term I'd put the relation into the table format, so nobody has to remember. I'd prove it with partitions, files and bytes read, and identical results, and I wouldn't promise a ninety-times speed-up, because only the scan part shrinks."

## Limits
Local disk and a warm page cache make scanning cheap here, so runtime gains understate what you'd see on object storage, where each file also costs requests. Bytes read uses Parquet's non-vectored path: with vectored I/O on the local filesystem, Spark's input-bytes metric reported almost nothing, which was a measurement error and not an optimisation.

## Followups
1. Q: Pruning works, bytes fell by 95%, and runtime didn't change. Why?
   A: The scan wasn't the bottleneck. The time is in a shuffle, a skewed join, the write or the driver. Or the cluster had spare I/O capacity. I'd find the longest stage first. The cost may still have dropped if the engine bills by bytes scanned.
2. Q: Should we partition by event_date and customer_id?
   A: Not with millions of customers: it creates huge numbers of tiny files and slow planning. Partition by something with low cardinality that most queries filter on, and cluster or Z-order by customer. A common guide is at least about a gigabyte per partition.
3. Q: A MERGE of one day's changes scans the entire target.
   A: The ON clause has only the key, so any file could match. I'd add the target's partition column to the condition, but only if a key can never change partition; otherwise an update becomes a duplicate insert.
4. Q: Does the order of predicates in WHERE matter?
   A: Not for pruning; the optimiser separates them. What matters is whether a predicate is on a partition column, is deterministic, and can be evaluated without wrapping the column in an unsupported function.
5. Q: Dynamic pruning worked yesterday and not today; the SQL is unchanged.
   A: The plan changed. Perhaps the dimension grew and is no longer broadcast, since by default DPP reuses the broadcast result. Or the filter became a boolean or a UDF. I'd compare the PartitionFilters lines in both final plans.

## Cards
- Q: [Plan] PushedFilters lists your predicate. Are row groups being skipped? | A: Not proven. Compare scan output rows with the table's rows. Statistics can be missing or unusable, as with INT96.
- Q: [Plan] Which line proves partition pruning? | A: PartitionFilters containing your value, backed by the number of partitions and files read.
- Q: [Trap] Selected files total 480 MB. Did Spark read 480 MB? | A: No. Projection and row-group skipping reduce that. Use input bytes.
- Q: [Mechanism] Why can't Spark prune event_date from a filter on event_ts in plain Parquet? | A: Nothing in the metadata says one is derived from the other. Iceberg transforms and Delta generated columns do record it.
- Q: [Mechanism] How does dynamic partition pruning work? | A: The filtered dimension's join keys are collected at run time, usually from the broadcast, and used as a partition filter on the fact scan.
- Q: [Trap] DPP doesn't appear with WHERE d.is_promo_day. What do you try? | A: An explicit equality on a dimension attribute. In our Spark 4.3.0 run, a bare boolean did not count as a selective predicate.
- Q: [Correctness] When does adding event_date = X change the result? | A: When the partition date was derived in a different time zone, or is a load date rather than an event date.
- Q: [Performance] Scan is 20% of runtime. What is the best case from perfect pruning? | A: 20% off, or 1.25 times faster. The rest is untouched.
- Q: [Trade-off] Why not partition by a high-cardinality column? | A: Many tiny files: planning and listing dominate, and compression gets worse. Cluster instead.
- Q: [Architecture] Which design stops analysts from forgetting the partition filter? | A: Hidden partitioning, generated columns, a view, or an engine option that rejects unfiltered queries.
- Q: [Diagnosis] Input bytes read almost zero, but six million rows came out. What do you suspect? | A: The metric. Some read paths bypass the counter. Cross-check with rows, file sizes and elapsed time.

## References
- [Spark: Parquet files](https://spark.apache.org/docs/latest/sql-data-sources-parquet.html)
- [Apache Iceberg: partitioning](https://iceberg.apache.org/docs/latest/partitioning/)
- [Delta Lake: generated columns](https://docs.delta.io/latest/delta-batch.html#use-generated-columns)
- [Snowflake: micro-partitions and clustering](https://docs.snowflake.com/en/user-guide/tables-clustering-micropartitions.html)
- [Pruning in Snowflake: Working Smarter, Not Harder (arXiv)](https://arxiv.org/abs/2504.11540)
- [BigQuery: query partitioned tables](https://cloud.google.com/bigquery/docs/querying-partitioned-tables)
