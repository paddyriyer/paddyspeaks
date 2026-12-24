---
id: PY-18
title: CDC, tombstones and the crash window
area: Production Python
minutes: 50
visual: py18
labs: python/cdc.py, python/checkpoint.py, sql/04_cdc_latest.sql, python/tests/test_labs.py
evidence: EXECUTED (CPython, pytest; 200 random orderings; 5 crash points)
summary: Order by the source's clock, remember deletes, and make the replay harmless.
---
## Candidate
A change feed delivers inserts, updates and deletes. Events can repeat, arrive out of order and span batches. The target is a lakehouse table; the checkpoint is a file in object storage, so **they can't share a transaction**.

1. Write the apply step.
2. The process can die at any line. For each point, say what is lost or duplicated, and prove it.

## Learn
### Which "latest"?
| Ordering column | Problem |
|---|---|
| Arrival time | Measures your network, not the source. A replayed old update looks new |
| `updated_at` | Ties, clock skew between writers, and updates that forget to set it |
| Source commit position (LSN, binlog offset, SCN) | Total order per source. Use this |

### Why deletes need a tombstone
| Event | LSN | Arrives in batch |
|---|---:|---:|
| Insert `a` | 10 | 1 |
| Update `b` | 20 | 1 |
| Delete | 30 | 1 |
| Update `b` (replay) | 20 | **2** |

If batch 1 physically deletes the row, batch 2 finds nothing to compare with, treats key 1 as new and inserts it. The customer you were legally required to erase is back. Keep `key, lsn, deleted = true`, and LSN 20 loses to LSN 30.

How long must tombstones live? Longer than the longest possible replay. That's a policy decision, written down. For erasure requests, null the payload and keep only the key (or its hash) and the position.

### Crash table
Order used: write the batch, then advance the checkpoint.

| Crash point | Target | Checkpoint | After restart |
|---|---|---|---|
| Before writing | unchanged | old | Batch repeated, correct |
| During transform | unchanged | old | Batch repeated, correct |
| Before target commit | rolled back | old | Batch repeated, correct |
| **After commit, before checkpoint** | **new** | **old** | **Batch arrives twice. Only idempotence saves you** |
| After checkpoint | new | new | Continues, correct |

Swap the order (checkpoint first) and that window loses data instead. Duplicates can be made harmless; missing data can't be recreated. So: **data first, checkpoint second, idempotent write.**

## Trap
"We use MERGE, so it's idempotent."

MERGE is idempotent only if the match key is right, the source has one row per key, and there's a version guard. Without the guard, replaying an old batch rolls rows back. With two source rows for one key, Delta Lake raises an error for ambiguous matches. An insert-only MERGE on a generated key duplicates everything.

## Solution
```sql
merge into target t
using (select * from (
         select *, row_number() over (partition by key order by lsn desc) rn from batch) where rn = 1) s
on t.key = s.key
when matched and s.lsn > t.lsn then update set lsn = s.lsn, deleted = (s.op = 'D'), value = s.value
when not matched then insert (key, lsn, deleted, value) values (s.key, s.lsn, s.op = 'D', s.value);
```
Three details carry the weight: one row per key in the source, `s.lsn > t.lsn`, and inserting a tombstone even when the key was never seen.

The lakehouse MERGE above wasn't run here. The same logic in `cdc.py` was, on SQLite: 200 random shuffles of a duplicated feed, cut into random batches, all converge to `{2: z, 3: k}`.

### What the crash lab proves
Source values 1–8, batches of three, crash in the second batch:

| Design | Result after recovery |
|---|---|
| Data first, idempotent | 10 … 80, exact, for all five crash points |
| Data first, plain insert | 40, 50, 60 appear twice |
| Checkpoint first | 40, 50, 60 never appear |

### 60–90 second answer
"I'd key on the primary key and order on the source's commit position, never arrival time. Within a batch I keep the highest position per key, and the MERGE updates only if the incoming position is greater. Deletes become tombstones, because otherwise a late update in the next batch looks like a new row. For recovery I write the data first and move the checkpoint second. That leaves one window, committed but not checkpointed, where the batch is replayed, and the version guard makes the replay a no-op. I wouldn't call that exactly-once processing. It's at-least-once delivery with an idempotent effect on this one table; an email sent in the same step would still go out twice."

## Followups
1. Q: Two events share a key and LSN but have different values.
   A: That breaks the assumption I order by, so I raise an error. Usually a transaction updated the row twice and the connector exposes a sequence within the transaction; I'd add that to the ordering.
2. Q: The table was re-sharded and LSNs restarted from zero.
   A: Now every new change loses to the old positions and updates stop silently. I'd order by (source epoch, LSN) and alert when events are received but no rows change.
3. Q: MERGE rewrites half the table for 0.1% of rows. Why?
   A: With copy-on-write, touching one row rewrites its file, and random keys touch most files. Options: add a pruning predicate on the target, cluster by the key, use deletion vectors or merge-on-read, or apply changes less often. Each moves cost to readers, storage or freshness.
4. Q: How do you know the target equals the source?
   A: Compare per-key hashes at a consistent source position, in buckets, then go into the buckets that differ. Row counts alone would miss one missing plus one extra.
5. Q: Is the initial snapshot plus streaming safe?
   A: Only if the snapshot is tied to a log position and streaming starts at or before it. Overlap is fine because the version guard absorbs it. A gap is not.

## Cards
- Q: [Trap] Why is ordering CDC by arrival time wrong? | A: Replays and network delays make old changes arrive last. An old update can overwrite a newer update or a delete.
- Q: [Mechanism] What does a tombstone protect against? | A: A late, older event in a later batch. Without a stored delete position there is nothing for it to lose to.
- Q: [Failure] Crash after target commit and before checkpoint: what happens on restart? | A: The batch is processed again. With idempotent writes nothing changes; with plain appends it is duplicated.
- Q: [Architecture] Data first or checkpoint first? | A: Data first. It risks a repeat, which idempotence absorbs. Checkpoint first risks loss, which nothing repairs.
- Q: [Trap] When is MERGE not idempotent? | A: No version guard, a match key that isn't stable or unique, or an insert branch that uses generated keys.
- Q: [Definition] What does "exactly once" honestly mean in most pipelines? | A: At-least-once delivery with an idempotent or transactional effect on a specific sink. Other side effects are not covered.
- Q: [Mechanism] Why write a checkpoint file via a temp file and rename? | A: On a POSIX filesystem the rename is atomic, so a reader sees the old or the new file, never half. Object stores behave differently: a single PUT is atomic, a rename is a copy.
- Q: [Scenario] Events are flowing but the target stopped changing. Hypothesis? | A: Source positions were reset, so every event loses the version comparison. Compare events received with rows changed.
- Q: [Trade-off] Deletion vectors versus copy-on-write for frequent small updates? | A: Vectors make writes cheap and add work to reads until compaction. Copy-on-write does the reverse.
- Q: [Recovery] A bad batch was applied yesterday. How do you repair it? | A: Pause, restore or time-travel the affected keys to the version before, replay from that checkpoint, then reconcile by key.

## References
- [Delta Lake: upsert with MERGE](https://docs.delta.io/latest/delta-update.html)
- [Delta Lake: deletion vectors](https://docs.delta.io/latest/delta-deletion-vectors.html)
- [Debezium: PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
- [Apache Kafka: message delivery semantics](https://kafka.apache.org/documentation/#semantics)
