---
id: DE-11
title: Table formats: what is on disk after you delete one row
area: Distributed data engineering
minutes: 50
visual: de11
labs: spark/lakehouse.py, spark/lake_tables.py
evidence: EXECUTED on Delta Lake 4.5.0 (Spark 4.3) and Apache Iceberg 1.12.0 (Spark 4.1), local disk. Hudi 1.2.1 EXECUTED in DE-26. Snowflake and BigQuery from their documentation
summary: Rewrite the whole file, or add less than one kilobyte. Every difference between the formats starts from this choice and from where the file list lives.
---
## Candidate
A table has one Parquet file with a million rows. Someone asks for one person's data to be deleted:

```sql
delete from orders where id = 500000
```

1. What's written to disk? Give me the two possible answers.
2. Is the person's data gone afterwards?
3. The team wants to choose between Delta Lake, Iceberg and Hudi. What do you ask them?

## Learn
### A table is a list of files
Parquet files never change. A table format adds the answer to one question: **which files belong to the table right now?**

| | Where the list lives | How a commit happens |
|---|---|---|
| Delta Lake | A log folder, one numbered JSON file per commit, plus checkpoints | Create the next number, if it doesn't exist yet |
| Iceberg | A metadata file → manifest list → manifests | The catalog swaps one pointer |
| Hudi | A timeline of actions and file groups by record key | The action is completed on the timeline |

From this list comes everything else: atomic commits, time travel, safe reading during writes, and skipping files by their statistics **before** opening them.

### Copy-on-write and merge-on-read
- **Copy-on-write:** read the file, leave the row out, write a new file. Writing is expensive, reading is free.
- **Merge-on-read:** write a small note "row 500000 of this file is gone". Writing is cheap, and every reader must apply the note until someone compacts.

### Warehouses
Snowflake and BigQuery do the same inside: files that never change, with metadata on top. You don't see the files, and you pay for the maintenance instead of planning it.

## Trap
"The formats all store Parquet, so it doesn't matter", or the opposite, "Iceberg files are smaller, look". In our run the same rows took {{cell:DE-11:cow:0:3}} MB in Delta and {{cell:DE-11:cow:3:3}} MB in Iceberg.

That isn't the format. The two had different default **compression**. Set the same codec before you compare anything.

## Solution
**Copy-on-write:**

{{table:DE-11:cow}}

One deleted row, and all the data is written again. (Delta's job read the file in two parts, so it wrote two files.) Renaming a column writes no data at all: both formats give columns an id. Delta needs column mapping switched on for this.

**Merge-on-read:**

{{table:DE-11:mor}}

The delete wrote no data, only a deletion vector: a compressed set of row numbers, far below one kilobyte. Compaction later pays the full price once, for all deletes together.

**Is the data gone?** No.

{{table:DE-11:log}}

The first version still shows a million rows, because the old file is still there. That's time travel, and for a deletion request it's a problem. The person's data is gone only after:

1. the row is removed by a rewrite, not just marked,
2. old versions have passed their retention, and
3. cleanup has run: `vacuum` in Delta, `expire_snapshots` in Iceberg.

Backups and downstream copies are separate again.

**How to choose**

| Question | Points to |
|---|---|
| Which engines must *write*? | Iceberg if there are several from different vendors; check each for real write support |
| Mostly Spark or Databricks? | Delta has the deepest integration there |
| Constant upserts by key, minute by minute? | Hudi was built for it, but check its defaults first (DE-26). Also test merge-on-read in the other two |
| Who runs compaction and cleanup? | If the answer is nobody, use a managed service |

### 60–90 second answer
"Either the format rewrites the file without the row, copy-on-write, or it writes a tiny deletion vector that readers apply, merge-on-read. The first makes writes expensive, the second makes reads and maintenance expensive. Neither removes the data at once: old files stay for time travel until the retention has passed and cleanup runs, and with merge-on-read the row has to be rewritten first. For a privacy deadline I'd plan those steps. Between formats, I'd ask which engines must write, how frequent updates are, and who does maintenance. The features are close by now; the catalog and the engines decide."

## Followups
1. Q: When do you choose merge-on-read?
   A: When changes are frequent, small and spread over many files, such as change data every few minutes. Readers pay until compaction, so compaction has to be planned. For a nightly batch that touches most files anyway, copy-on-write is simpler and faster to read.
2. Q: Queries got slower week by week on a merge-on-read table. Why?
   A: Delete notes and small files pile up. I'd look at the number of data files and delete files per partition, and at the planning time. Then compact, and schedule it by a limit, for instance when more than a tenth of the rows in a file are deleted.
3. Q: The table is partitioned by day, and now you need hours.
   A: In Iceberg the partitioning is part of the metadata, and it can change for new data. Old files keep the old layout, and queries still filter on the timestamp. In Delta, changing partition columns means rewriting the table, or using liquid clustering, where the keys can be changed.
4. Q: Someone deleted old Parquet files in the bucket "to save money".
   A: The table still lists them, so queries fail when they touch those files. Restore them from the bucket's versions, if that was on. Otherwise find which partitions are affected and reload them. Then take away the permission to delete directly; cleanup goes only through the format.
5. Q: A streaming job commits every ten seconds.
   A: That's more than 8,000 commits a day, each with small files and metadata. Planning gets slow. Commit less often if the business allows it, compact regularly, and expire old versions. In Delta, checkpoints of the log help the reader; in Iceberg, rewrite the manifests.
6. Q: Is one engine writing Delta and another reading it as Iceberg realistic?
   A: There are tools that produce the metadata of one format for the files of another, such as Delta's UniForm or Apache XTable. It works for reading. I'd check which features must be off, like deletion vectors, how late the second metadata is, and I'd allow only one writer.

## Cards
- Q: [Definition] What does a table format add to Parquet files? | A: A reliable list of which files belong to the table now, changed atomically.
- Q: [Mechanism] One row of a million is deleted with copy-on-write. What is written? | A: The complete file again, without that row.
- Q: [Mechanism] And with merge-on-read? | A: A small deletion vector or delete file. Readers skip the row until compaction.
- Q: [Trap] After DELETE commits, is the data gone from storage? | A: No. Old files stay for time travel until the retention passes and cleanup runs.
- Q: [Trap] The same rows are 40% smaller in another format. What do you check first? | A: The compression codec. The defaults differ.
- Q: [Mechanism] Why is renaming a column free in these formats? | A: Columns are identified by an id in the metadata. No data file changes.
- Q: [Comparison] Where is the current file list in Delta and in Iceberg? | A: Delta: numbered log files next to the data. Iceberg: metadata and manifest files, found through a catalog pointer.
- Q: [Diagnosis] A merge-on-read table slows down every week. Cause? | A: Delete files and small files pile up. Compact on a schedule or limit.
- Q: [Recovery] Files of a table were deleted directly in the bucket. What now? | A: Restore them from object versions or reload the affected partitions. Forbid direct deletes.
- Q: [Design] What is the first question when choosing a format? | A: Which engines must write to it, and through which catalog.

## References
- [Delta Lake: deletion vectors](https://docs.delta.io/latest/delta-deletion-vectors.html)
- [Apache Iceberg: table specification](https://iceberg.apache.org/spec/)
- [Apache Hudi: table types](https://hudi.apache.org/docs/table_types)
