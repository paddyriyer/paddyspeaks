---
id: SQL-18
title: MERGE: run it twice and nothing should change
area: Analytical SQL
minutes: 45
visual: sql18
labs: sql/12_merge_idempotent.sql
evidence: EXECUTED on DuckDB (one engine; other engines from their documentation)
summary: Two source rows for one key, an old batch replayed, a late insert after a delete. A MERGE is only as safe as its source and its guard.
---
## Candidate
Target table, one row per id: A is `new` at version 1, and B is `paid` at version 5.

A batch arrives with columns `id, status, version, op`:

- A: `paid` (version 2) and `shipped` (version 3)
- B: `new`, version 4
- C: insert, version 1
- D: delete, version 2, although we've never seen D

Write the MERGE. Then I run your statement a second time, and after that I send D's original insert, version 1. What does the table contain?

## Learn
### What MERGE promises
Atomicity: all of its changes become visible together. It does **not** promise that the source has one row per key, that the source is newer, or that a second run is harmless. Those three are your job.

### Two source rows match one target row
| Engine | Behaviour |
|---|---|
| PostgreSQL | Error if a row would be changed a second time |
| Delta Lake | Error when several source rows match and try to change the same target row |
| Snowflake | Error by default for ambiguous updates; a setting makes it choose one |
| DuckDB 2.0.1 (our run) | **No error. It used one row and dropped the other** |

In our run, the newest version was the one lost. An engine that raises an error is doing you a favour.

### Three properties of a safe merge
1. **One row per key** in the source, chosen by a total order.
2. **A version guard**: change only if the source is newer.
3. **Deletes leave a trace** (a tombstone), so a late older event can't bring the row back.

## Trap
Reducing the source to one row per key, but merging without a guard:

{{table:12_merge_idempotent:wrong_no_version_guard}}

B went from `paid` at version 5 back to `new` at version 4. It happens whenever a batch is late or replayed, and the job reports success.

## Solution
{{sql:12_merge_idempotent:merge_once}}

{{table:12_merge_idempotent:merge_once}}

- **A** takes version 3. Version 2 is skipped, which is right for a current-state table. If you need history, store the events too.
- **B** stays at version 5.
- **D** is inserted *as deleted*. It looks odd, and it's what protects the next step.

**Second run:** the same four rows, since no version is greater than the stored one. **Late insert of D, version 1:**

{{table:12_merge_idempotent:late_insert_after_delete}}

D stays deleted. Without the tombstone there would be no row to compare with, so the insert would succeed and a deleted record would return.

Readers use a view with `where not deleted`. Tombstones can be removed once no older event can still arrive.

### Physical cost
A MERGE is a join, followed by a rewrite of data files. On a lakehouse table with copy-on-write, changing one row rewrites the whole file that contains it. So:

- Add the partition or clustering column to the `ON` condition, so that files can be skipped.
- Merge-on-read, or deletion vectors, writes small change files instead. Writes become cheaper, and reads pay until compaction.
- Insert-only data doesn't need a MERGE. An append with a duplicate check is cheaper.

### 60–90 second answer
"MERGE is atomic, but not automatically idempotent. I first reduce the batch to one row per key by version, because several matches either fail or, in some engines, silently pick one. Then I update only when the source version is greater than the target's, so a replay or a late batch changes nothing. Deletes become tombstones, even for a key I've never seen, so an older insert can't bring it back. I'd prove it by running the batch twice and by shuffling the order of batches: the final table must be the same. For performance, I'd make sure the join condition lets the engine skip files."

## Followups
1. Q: There's no version column, only `updated_at`. What do you do?
   A: Use it with care. Equal timestamps with different content are a conflict, and `>` would drop the second, while `>=` lets a replay overwrite. I'd ask for a commit position from the source, or add a deterministic tie-breaker and count the ties.
2. Q: The merge condition on a customer's row includes `status <> s.status`. Is that a guard?
   A: No. It avoids unnecessary writes, but an old status also differs from the current one, so it would still go backwards.
3. Q: Two jobs merge into the same table at the same time.
   A: With optimistic concurrency, the second one to commit is checked against what changed. If both touched the same files, it fails and must retry on the new state. Separate them by partition, or use one writer. With the version guard, the retry is safe.
4. Q: How do you handle a moved partition key, such as an order whose date changes?
   A: If the date is in the `ON` condition for pruning, the old row isn't found, and a second one is inserted. Either partition by a value that never changes, or search the old partition too, using the previous value from the change event.
5. Q: MERGE takes 50 minutes for 1% changed rows. Where do you look?
   A: At how many files were scanned and rewritten, compared with rows changed. If the changes are spread over all files, clustering by key or merge-on-read helps. If the scan is the problem, the `ON` condition doesn't prune.
6. Q: Why not delete and insert the affected partition?
   A: That's often simpler, and naturally idempotent, if the source can deliver the *complete* partition. With only changes, I'd lose the rows that didn't change.

## Cards
- Q: [Definition] What does MERGE guarantee, and what not? | A: It's atomic. It doesn't guarantee one source row per key, newer data or a harmless second run.
- Q: [Trap] A batch holds versions 2 and 3 of one key. What may happen? | A: Many engines raise an error; some pick one silently. Reduce to one row per key first.
- Q: [Code] Which condition makes a MERGE safe against replay? | A: WHEN MATCHED AND s.version > t.version.
- Q: [Correctness] A delete arrives for a key you've never seen. Ignore it? | A: No. Store a tombstone, or a late insert with a lower version will create the deleted record.
- Q: [Trap] Is "status differs" a version guard? | A: No. An old value also differs, so the row can go back in time.
- Q: [Trade-off] Copy-on-write or merge-on-read? | A: Copy-on-write rewrites files: slow writes, fast reads. Merge-on-read writes small changes: fast writes, slower reads until compaction.
- Q: [Performance] A 1% change rewrites half the table. Why? | A: The changed keys are spread over many files. Cluster by key, use merge-on-read, or batch changes.
- Q: [Correctness] How do you test idempotency? | A: Run the batch twice, and apply batches in random order. The final table must be equal.
- Q: [Trap] The partition date is in ON, and an order's date changes. Result? | A: The old row isn't found and a duplicate is inserted. Use a stable key, or also search the old partition.
- Q: [Architecture] When is overwriting a partition better than MERGE? | A: When the source can supply the complete partition. It's simpler, and repeating it is safe.

## References
- [Delta Lake: upsert using MERGE](https://docs.delta.io/latest/delta-update.html)
- [PostgreSQL: MERGE](https://www.postgresql.org/docs/current/sql-merge.html)
- [Snowflake: MERGE](https://docs.snowflake.com/en/sql-reference/sql/merge)
