---
id: DE-26
title: Apache Hudi: a table format with a key
area: Distributed data engineering
minutes: 55
visual: de26
labs: spark/hudi_lab.py
evidence: EXECUTED on Apache Hudi 1.2.1 (Spark 4.1), local disk, two writers in one process. Other versions and engines may differ
summary: Hudi knows which row is which, so it can upsert, and order late events. Four defaults decide whether that works: insert, index, ordering and concurrency.
---
## Candidate
Order changes arrive every few minutes, some of them late. The team created this Hudi table and says: "It has a primary key, so we don't need to deduplicate."

```sql
create table orders (id int, status string, ts int, region string) using hudi
partitioned by (region)
tblproperties (type = 'mor', primaryKey = 'id', orderingFields = 'ts')
```

1. Two jobs run `insert into orders values (1, …)`. How many rows have id 1?
2. `paid` (ts 20) is stored. Then `placed` (ts 10) arrives late. What does the table show?
3. Order 1 is deleted between the two events. What does the table show now?
4. A second job starts while the first is still writing to another region. What happens to the first?

## Learn
### What Hudi adds
Delta and Iceberg track *files*. Hudi also tracks *records*: each row has a **record key**, and each key belongs to one **file group**. An **index** finds that file group, so an upsert doesn't have to join the whole table.

| Word | Meaning |
|---|---|
| Timeline | The ordered list of actions on the table: commits, compactions, cleanups, rollbacks |
| File group | One Parquet base file and the log files with its later changes |
| Ordering field | The column that decides which version of a row is newer |
| Table service | Compaction, clustering and cleaning, run by the writer or by a separate job |

### Two table types
- **Copy-on-write:** an update writes the affected Parquet files again.
- **Merge-on-read:** an update appends to a log file. Compaction merges it into the Parquet file later.

A merge-on-read table has **two views**. A *snapshot* query merges the logs and is current. A *read-optimized* query reads only the Parquet files: faster, and as old as the last compaction.

### Which version wins
Without an ordering field, the last write wins. With one, the highest value wins, whenever it arrives. That is what makes late events harmless.

## Trap
"It has a primary key, so it can't contain duplicates."

{{table:DE-26:keys}}

`insert` doesn't look for the key. It only adds rows. The key is used by `upsert` and `merge`, and by default only **within one partition**: an order that moved to another region existed twice.

So the primary key here is an instruction for upserts. It isn't a constraint as in a database.

## Solution
**1. Two rows.** Use `merge`, or set the insert operation to `upsert`. If a key can change its partition, choose a partition column that never changes, or a global index. The two global indexes behaved differently: one moved the row to the new region, the other updated it in the old one.

**2 and 3. It depends on what happened in between.**

{{table:DE-26:order}}

Read the first line: the ordering field does its job, and `paid` stays. Now read the last column:

- After a plain `delete`, the late `placed` brought back **`paid`**, a row that had been deleted. The delete had no event time. My reading: the late event replaced it in the log, and then lost against the old base file.
- With compaction in between, the same statements ended in `placed`. The result depends on when a maintenance job ran.
- A row with status `deleted` and its own time was right in both table types. Readers filter it out, and a job removes it when nothing can arrive late any more.

**4. The first job fails.** That's the default setting:

{{table:DE-26:races}}

By default Hudi expects **one writer**. The second job found an unfinished commit, took it for a crash, and rolled it back. The other region didn't matter. In our runs the first job always failed with an error, so nothing was lost silently, but its work was gone.

With several writers, set all three on **every** job:

```sql
set hoodie.write.concurrency.mode = optimistic_concurrency_control;
set hoodie.cleaner.policy.failed.writes = LAZY;
set hoodie.write.lock.provider = …;  -- storage, ZooKeeper, DynamoDB or Hive Metastore
```

Even then, two plain appends conflicted. Hudi fills up small files, so both jobs wanted the same one. Delta and Iceberg let both appends through in SQL-16.

**What it costs:** 100 rows change, spread over ten files.

{{table:DE-26:files}}

And what the two views show for these 100 rows:

{{table:DE-26:seen}}

### 60–90 second answer
"Hudi adds a record key and an index, so it can find the file of a row and upsert it cheaply. It fits constant changes by key. But I'd check four defaults. Insert doesn't enforce the key, so I'd use upsert or merge. The key is unique only per partition unless the index is global. Without an ordering field the last arrival wins, so I'd set one, and I'd keep deletes as rows with an event time, because a plain delete can be undone by a late event. And the default is one writer: a second job rolls back the first, so several writers need optimistic mode and a lock provider. On merge-on-read I'd tell every reader which view they use, and I'd watch compaction."

## Followups
1. Q: A dashboard on a merge-on-read table is hours behind, and the pipeline is green. Why?
   A: I'd check whether it uses the read-optimized view, often registered as a table ending in `_ro`. It shows only compacted data. If compaction is late or failing, that view stands still while commits continue. Use the snapshot view, or alert on the age of the last compaction.
2. Q: Compaction runs in the writer, and every fifth commit is slow.
   A: The writer pauses to merge logs. Move compaction out: the writer only schedules it, a separate job executes it. That job counts as a second process, so check the concurrency settings first. Then watch how many log files each file group has.
3. Q: Which column do you choose as the ordering field?
   A: One that rises with each change of the row at the source, such as a log sequence number. A timestamp from an application can be equal for two changes, or go backwards on another server. The load time is wrong: it says when we saw the change.
4. Q: How do you check an existing table for these problems?
   A: Count keys that occur more than once, over the whole table and not per partition. Look at the timeline for rollbacks, which show jobs that crashed or were cancelled by another. Compare snapshot and read-optimized counts. And compare the keys with the source to find deleted rows that came back.
5. Q: A downstream job wants only the rows changed since its last run.
   A: Hudi has incremental queries: give it a commit time, get the rows changed after it. By default you get the latest state per row, so a deleted row simply doesn't appear. The consumer needs the deletes separately: as rows with a status, or from change data capture, if that's switched on.
6. Q: When would you not choose Hudi?
   A: For append-only events, daily batches, or when several engines from different vendors must write. The key, the index and the table services are work that brings nothing there. I'd also ask who'll know the settings in two years. For minute-by-minute upserts by key, I'd test it against merge-on-read in the other formats with our own data.

## Cards
- Q: [Definition] What does Hudi track that Delta and Iceberg don't by default? | A: Records: each row has a key, and an index finds the file group that holds it.
- Q: [Trap] A Hudi table declares a primary key. Can INSERT create a duplicate? | A: Yes, by default. INSERT doesn't look for the key; upsert and merge do.
- Q: [Correctness] An order moves to another partition. Why can it exist twice in Hudi? | A: By default the key is looked up only within the partition. A global index searches all of them.
- Q: [Definition] What is the ordering field for? | A: It decides which version of a row is newer, so a late event with a lower value is ignored.
- Q: [Trap] Merge-on-read, ordering field set. A row is deleted with SQL, then an older event arrives. What did our run show? | A: The deleted row came back. The delete had no event time.
- Q: [Design] How do you make deletes safe against late events? | A: Keep a row with status deleted and its own event time. Remove it when nothing can arrive late any more.
- Q: [Diagnosis] A Hudi job fails because its commit file no longer exists. First suspect? | A: A second writer in default single-writer mode took it for a crash and rolled it back.
- Q: [Operations] Which three settings do several Hudi writers need? | A: Optimistic concurrency mode, a lock provider and lazy cleaning of failed writes. On every job.
- Q: [Comparison] Two plain appends at once in optimistic mode: Hudi, Delta, Iceberg? | A: In our runs one failed on Hudi, because both filled the same small file. Delta and Iceberg committed both.
- Q: [Definition] Snapshot or read-optimized query? | A: Snapshot merges the logs and is current. Read-optimized reads only Parquet and is as old as the last compaction.
- Q: [Performance] 100 changed rows are spread over ten files. What does each table type write? | A: Copy-on-write: all ten files again. Merge-on-read: ten small log files, and the full price at compaction.

## References
- [Apache Hudi: concurrency control](https://hudi.apache.org/docs/concurrency_control)
- [Apache Hudi: record merger and merge modes](https://hudi.apache.org/docs/record_merger)
- [Apache Hudi: indexes](https://hudi.apache.org/docs/indexes)
- [Apache Hudi: table and query types](https://hudi.apache.org/docs/table_types)
- [Apache Hudi: SQL DML](https://hudi.apache.org/docs/sql_dml)
