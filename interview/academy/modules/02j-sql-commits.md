---
id: SQL-16
title: Two jobs commit at once: what the format lets through
area: Analytical SQL
minutes: 50
visual: sql16
labs: spark/lakehouse.py, spark/lake_tables.py
evidence: EXECUTED on Delta Lake 4.5.0 (Spark 4.3) and Apache Iceberg 1.12.0 (Spark 4.1), local disk, default settings
summary: The same races on Delta and Iceberg. They agree on updates. They disagree on inserts, and even a merge on a key can write it twice.
---
## Candidate
A lakehouse table `account(id, region, balance)` is partitioned by region. Rows 1 and 2 are in `EU`, in the same file. Row 3 is in `US`.

Two jobs overlap. The slow one reads the table, works for five seconds and commits. The quick one starts later and commits first.

What happens to the slow job in each case?

1. Both append rows
2. Both update row 1
3. The slow job updates row 1, the quick one row 2
4. The slow job updates row 1, the quick one row 3
5. Both run `insert into account select …, sum(balance) from account`

## Learn
### Optimistic concurrency
Nobody takes a lock while working. Each job:

1. reads one **snapshot**
2. writes new data files, which no reader sees yet
3. tries to commit: "make me the next version". Only one can win

The loser doesn't fail at once. It checks what the winner changed. If that can't affect its own work, it commits on top. Otherwise it fails, and its files are never visible.

### The unit of conflict is the file
Data files are never changed, so an update replaces a file. Two updates of *different rows* in the *same file* both want to replace it. That's why the table's layout decides how many jobs can write at the same time.

### Isolation in one table
| Level | Guarantee |
|---|---|
| Snapshot isolation | You read one version, and nobody overwrites a row you changed |
| Serializable | As if the jobs had run one after the other |

The difference is **write skew**: two jobs read the same data, write *different* rows, and each result is wrong because of the other.

## Trap
"The format is ACID, so concurrent jobs are safe."

Case 5 on both formats:

{{table:SQL-16:totals}}

The balances add up to 300. On Iceberg both jobs commit, and the table now holds two totals of 300, although whichever came second should have counted the first. Nobody's file was overwritten, so nothing was reported. On Delta the slow job failed.

ACID protects the table. It doesn't know your business rule.

## Solution
{{table:SQL-16:races}}

The quick job always commits. For the slow one:

- **Appends** don't read the table, so they never conflict.
- **Same row, same file:** both formats refuse. One update would be lost otherwise.
- **Other partition:** both are fine, because the `where` clause names the partition. If the condition had only the id, the job would have read both partitions.
- **An insert that reads the table:** Delta treats it as dependent on what it read. Iceberg's Spark `insert` is a plain append, and nothing records the read.
- Setting Delta's table to `Serializable` made no difference here: the default had already refused.

**What to do about it**

1. Put the partition in every `update`, `delete` and `merge` condition.
2. Retry the **whole job** after a conflict, from reading on. Trying only the commit again would write a result based on old data.
3. Don't build a rule across rows on isolation alone. Let one job own the table.
4. Run compaction where nobody writes, for instance on yesterday's partition.

**"Then use a merge on a key."** That's the usual advice, and it isn't always enough. Both jobs merge a total with id 9:

{{table:SQL-16:merges}}

On Iceberg, a merge that can only insert behaved like an append: both committed, and **key 9 exists twice**. With an update branch, the second job was refused. So test your own statement on your own version, and check for duplicate keys after the load. Table formats don't enforce a primary key.

### Physical cost
A failed job has done all of its work before it learns that it lost. Many small writers on one table can spend more on retries than on data. Collect them into one writer, or let them append and merge once.

### 60–90 second answer
"Both formats use optimistic concurrency: read a snapshot, write new files, then try to be the next version. Appends don't conflict. Two updates that touch the same file do, even for different rows, since files are replaced as a whole. Different partitions are fine if the condition names the partition. The dangerous case is the insert that depends on a read. In a test, Delta refused the second commit, and Iceberg accepted both, so a derived total was wrong without an error. I'd retry conflicts from the beginning, keep one writer per partition, and check for duplicate keys after each load, because even an insert-only merge can write a key twice."

## Followups
1. Q: After the conflict on row 1, you retry the slow job. It takes 80 from the balance. Is the result right?
   A: Technically. The quick job left 50, so the retry gives −30. The commit is clean, and the business rule is broken. The rule has to be in the statement: `where balance >= 80`, and then check how many rows changed.
2. Q: A streaming job merges every minute and compaction fails each hour with a conflict.
   A: Compaction rewrites files that the merge also replaces, and the long job loses. Compact only partitions the stream no longer touches, or in small groups of files. Some platforms detect conflicts per row; check the version and which operations it covers.
3. Q: How does the commit itself stay atomic on object storage?
   A: Something must let exactly one writer create the next version. Delta needs an atomic "create if absent" for the log file, which cloud stores offer now, or a coordinator. Iceberg's catalog swaps one pointer. Copying files into the table's folder bypasses this and makes nothing visible.
4. Q: Would a lock be simpler?
   A: For a nightly job, yes: the scheduler can guarantee that only one runs. For many writers a lock makes everybody wait, and a crashed owner blocks them. Optimistic is better when conflicts are rare.
5. Q: Can one transaction change two tables?
   A: In the open formats a commit normally belongs to one table. Warehouses such as Snowflake support several tables in a transaction, and some catalogs are adding it. Without that, write both with the same run id and publish the id last; readers use only published ids.
6. Q: Readers during all this?
   A: They read one snapshot and never see half a commit. A long query is safe as long as cleanup doesn't delete the old files. So the retention must be longer than the longest query.

7. Q: And Hudi?
   A: Its default is different: it expects one writer. In our test a second job rolled back the first, even in another partition. In optimistic mode, with a lock provider, updates behave as here, but two appends can conflict because both fill the same small file. The runs are in DE-26.

## Cards
- Q: [Definition] What are the three steps of an optimistic commit? | A: Read a snapshot, write new files, then try to become the next version. The loser checks for conflicts.
- Q: [Mechanism] Two jobs update different rows. Why can one fail? | A: The rows are in the same data file, and an update replaces the whole file.
- Q: [Scenario] Two jobs only append. Conflict? | A: No. A plain append does not depend on existing data.
- Q: [Definition] What is write skew? | A: Two jobs read the same data and write different rows. Each result is wrong because of the other, and no row was overwritten.
- Q: [Trap] INSERT … SELECT sum() from the same table, twice at once. What did Delta and Iceberg do? | A: With default settings Delta refused the slower one. Iceberg committed both.
- Q: [Recovery] A commit fails with a conflict. What do you retry? | A: The whole job from the read, not just the commit. Its input has changed.
- Q: [Performance] Why name the partition in the condition of a MERGE? | A: It limits what the job reads, so jobs on other partitions do not conflict, and fewer files are opened.
- Q: [Correctness] A retried withdrawal makes the balance negative. Whose fault? | A: The statement's. ACID does not know the rule. Put balance >= amount in the condition and check the row count.
- Q: [Trap] Two insert-only merges on the same key run at once on Iceberg. Result in our run? | A: Both committed, and the key existed twice. With an update branch, the second was refused.
- Q: [Operations] Compaction keeps losing against a stream. Fix? | A: Compact only partitions the stream no longer writes, or in small groups.
- Q: [Trade-off] When is a lock better than optimistic concurrency? | A: When conflicts are frequent or jobs are long, since the loser has already done all its work.

## References
- [Delta Lake: concurrency control](https://docs.delta.io/latest/concurrency-control.html)
- [Apache Iceberg: reliability](https://iceberg.apache.org/docs/latest/reliability/)
- [Apache Iceberg: Spark configuration, isolation levels](https://iceberg.apache.org/docs/latest/configuration/)
