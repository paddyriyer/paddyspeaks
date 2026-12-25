---
id: DE-14
title: Change data capture: the order that polling never saw
area: Distributed data engineering
minutes: 50
visual: de14
labs: postgres/lab.py
evidence: EXECUTED on PostgreSQL 16 with a logical replication slot
summary: Polling by updated_at loses an order for good and keeps a deleted one. The database's log gets both right, and can fill the disk.
---
## Candidate
You copy `orders` from PostgreSQL to the lakehouse every minute:

```sql
select * from orders where updated_at > :highest_value_from_last_run
```

After some weeks the copy has orders that no longer exist in the source, and lacks others that do. There were no errors.

1. How can each happen?
2. Someone suggests "read the last 5 minutes again each time". Does that solve it?
3. Design the alternative. What new risk does it bring to the *source* database?

## Learn
### Two ways to find changes
| | Ask the table (polling) | Read the log |
|---|---|---|
| Source | `updated_at` or a rising id | the write-ahead log, where the database records each change |
| Deletes | invisible | included |
| Steps in between | only the last state | every one |
| Order | by timestamp | by **commit** |
| Load on the source | a query each time | reads the log; needs special rights |

### Timestamps and commits
`updated_at` is set when the row is written. Others can see the row only after the **commit**. In between, seconds or minutes can pass. So rows can become visible in another order than their timestamps.

### Replication slot
A bookmark in PostgreSQL's log. The database keeps all log from that point on, until the reader confirms it. So nothing is lost if the reader is down for an hour. And nothing is deleted either.

## Trap
We ran it. Order 1 is written first, but its transaction stays open. Order 2 is written later and commits at once:

{{table:DE-14:polls}}

- **Order 1 is never copied.** When it became visible, the bookmark had already moved past its timestamp.
- **Order 2 stays for ever.** It was deleted, and a deleted row can't be found by a query.
- Order 3 was paid and then shipped. The copy knows only "shipped".

Reading 5 minutes twice catches order 1 if its transaction was shorter than 5 minutes. It never finds deletes. It makes the error rarer, and so harder to notice.

## Solution
**Read the log.** The same minutes, as recorded by the database:

{{table:DE-14:log}}

Order 2 comes first, because it **committed** first. The delete is there, and so is the "paid" step.

{{table:DE-14:result}}

**The design:**
1. Create the slot, then take a **snapshot** of the whole table that belongs to exactly that position. From there, follow the log. No gap and no overlap.
2. Send each change with its key and its position in the log (LSN). A tool such as Debezium does this, usually into Kafka, with one key per order so that the sequence stays.
3. In the lakehouse, append the changes to a raw table. Then merge the **latest position per key** (SQL-05, SQL-18). Repeats do no harm, because an older position never overwrites a newer one.
4. Compare counts and sums with the source every day. Log-based copies can drift too, for example after an error in a mapping.

**The new risk: the source's disk.** Our reader stopped, and *another* table was written:

{{table:DE-14:wal}}

The log grew, although nothing in `orders` had changed. If this goes on, the disk fills up and the **production database stops**. So:
- alert on how far each slot lags behind
- set `max_slot_wal_keep_size`, so that the database gives up the slot before it gives up itself. Then you need a new snapshot
- remove slots that nobody uses

### 60–90 second answer
"Polling by updated_at has two holes. A transaction that commits late has an old timestamp, so the bookmark has already passed it, and the row is never read. And deletes leave nothing to find. Reading an overlap only makes the first case rarer. I'd read the database's log: it has every change, including deletes, in commit order. I'd start with a snapshot tied to a log position, and then stream with key and position. The merge takes the highest position per key, so repeats are harmless. The new risk is on the source: a replication slot keeps the log until it's read, so if my reader stops, the disk of the production database fills. I'd monitor that lag, and set a limit."

## Followups
1. Q: You're not allowed to read the log. What do you do then?
   A: Polling with an overlap that's longer than the longest transaction, plus a regular comparison of all keys to find deletes and misses. Or ask for soft deletes. Or an outbox table that the application writes in the same transaction. I'd say clearly what the copy can't guarantee.
2. Q: What is an outbox, and when is it better than CDC on the tables?
   A: The application writes an event, such as "order shipped", to its own table in the same transaction as the change. You then read only this table. The consumer gets a business event and not internal columns, so the team can change its tables freely. It needs work by the application team.
3. Q: A column is added to the source table. What happens to your stream?
   A: Changes arrive with the new column from that moment. The reader has to pass on the schema, and the target must be able to add columns. A renamed or dropped column breaks consumers. Agree with the source team that changes are announced (DE-19).
4. Q: How do you see the old values of an updated row?
   A: By default, PostgreSQL's log holds the new row, and of the old one only the key. With `REPLICA IDENTITY FULL` it writes the whole old row. That makes the log bigger, so only do it for tables that need it. A table without a primary key needs a decision here in any case.
5. Q: The database fails over to its replica. Is the slot still there?
   A: Before PostgreSQL 17, a logical slot wasn't copied to the standby, so it was gone after a failover, and you needed a new snapshot or a tool that handles it. From version 17 on, slots can be synchronised. Test the failover together with the pipeline.
6. Q: A transaction changes the order and three of its lines. Your lakehouse merges two tables. Is it consistent?
   A: Not automatically. The changes go to two tables that are merged at different times, so a reader may see the order without its lines. If that matters, use the transaction id from the log and publish both tables up to the same position.

## Cards
- Q: [Trap] How can polling by updated_at miss a row for ever? | A: Its transaction committed after the bookmark had already passed its timestamp.
- Q: [Trap] Which change can polling never see? | A: A delete. Also the steps between two polls.
- Q: [Mechanism] In which order does the log show changes? | A: By commit, not by when each statement ran.
- Q: [Definition] What is a replication slot? | A: A bookmark in the database's log. The log is kept from there until the reader confirms it.
- Q: [Risk] The CDC reader is down for two days. What's in danger? | A: The source. Its log grows until the disk is full.
- Q: [Technique] How do you start a CDC copy of a big table without a gap? | A: With a snapshot that belongs to a known log position, then the log from there.
- Q: [Correctness] How does a merge stay right when changes arrive twice or late? | A: It keeps the highest log position per key.
- Q: [Definition] What is the outbox pattern? | A: The application writes an event to its own table in the same transaction. Consumers read only that table.
- Q: [Limit] Does reading a 5-minute overlap fix polling? | A: No. It catches short late commits, but not longer ones and never deletes.
- Q: [Control] What do you run daily even with log-based CDC? | A: A comparison of counts and sums with the source.
- Q: [Protection] How do you keep a stopped CDC reader from filling the source's disk? | A: Alert on the slot's lag, and set max_slot_wal_keep_size. After it's exceeded, you need a new snapshot.

## References
- [PostgreSQL: logical decoding](https://www.postgresql.org/docs/current/logicaldecoding.html)
- [PostgreSQL: replication settings](https://www.postgresql.org/docs/current/runtime-config-replication.html)
- [Debezium: PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
