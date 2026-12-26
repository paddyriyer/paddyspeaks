---
id: PY-22
title: Bulk loading: 2,000 rows per second, or several hundred thousand
area: Production Python
minutes: 45
visual: py22
labs: postgres/load.py, postgres/lab.py
evidence: EXECUTED on PostgreSQL 16 through a local socket, so without network delay
summary: Five ways to write the same rows, three ways to read them, and pages that skip rows while someone deletes.
---
## Candidate
Two jobs work with a PostgreSQL database.

**Writing:** 200,000 orders, one `insert` each, with a `commit` after every row. It takes over a minute, and far longer from another data centre.

**Reading:** the job loads a large table in pages:

```python
while page := query(f"select * from orders order by id limit 10000 offset {n}"):
    n += 10000
```

Since then, single rows have been missing in the copy.

1. How do you write faster? What's the fastest way, and how can it be repeated safely?
2. Why are rows missing?
3. A colleague uses `fetchmany(2000)`, and the process still runs out of memory. Why?

## Learn
### Why single inserts are slow
Each row pays for: a message to the server and back, reading the statement, and with each `commit`, waiting for the disk. Over a network with 1 ms delay, 200,000 round trips alone take over three minutes.

### Bulk ways
| Database | |
|---|---|
| PostgreSQL | `COPY` |
| Snowflake, Redshift, BigQuery | files in object storage, then `copy into` or a load job |
| Any, over JDBC | batches; size a few thousand |

### Reading from Spark over JDBC
One connection by default, so one task. For more: `partitionColumn`, `lowerBound`, `upperBound`, `numPartitions`. The bounds don't filter; they only divide. And eight parallel queries mean eight times the load on a database that others need.

## Trap
**The connection as a speed-up:** 50 threads that write single rows. Faster, and the application's users wait for a free connection.

**`offset`:**

{{table:PY-22:pages}}

The first page has 1 to 4. Then somebody deletes 1 and 2. The remaining rows move up by two, and `offset 4` starts at 7. 5 and 6 were never read. And if somebody *inserts*, rows are read twice.

`offset` is also slow at the end: for page 1,000, the database counts through all rows before it.

## Solution
**Writing:**

{{table:PY-22:speed}}

One commit instead of many: about 5 times as fast. `executemany`, which sends the rows together: again about 10 times. `COPY`: several times more.

**Safe to repeat:** `COPY` only appends, so after a crash the rows could be there twice. Load into a temporary table, then into the target with one statement:

```sql
create temp table stage (like orders) on commit drop;
copy stage from stdin;
insert into orders select * from stage
on conflict (id) do update set …;
```

All in one transaction. It costs some speed, and you can run it as often as you like. With changes from CDC, add `where excluded.version > orders.version` (PY-18).

**Reading in pages:** continue after the last key: `where id > :last order by id limit 10000`. It uses the index, so each page is equally fast. For a consistent state of the *whole* table, read everything in one snapshot: a transaction with `repeatable read`.

**Memory:**

{{table:PY-22:read}}

A normal cursor gets the **whole** result from the server on `execute`. `fetchmany` only divides what's already there: the Python objects stay small, but the process grows anyway. A **server-side cursor** (in psycopg, one with a name) really fetches in pieces.

### Where to draw the line to CDC
Pages by key find new rows. Changes and deletes need something else: `updated_at` with its gaps, or the log (DE-14). A good plan: first copy with a snapshot, then follow the log from that position.

### 60–90 second answer
"Each insert is a round trip, and each commit waits for the disk. I'd use COPY into a temporary table, and then one insert on conflict into the target, in one transaction. That's more than a hundred times as fast here, and safe to repeat. Rows are missing because of offset: if earlier rows are deleted between two pages, everything moves up and some are skipped. I'd continue from the last key, which is also faster, or read in one snapshot. The memory problem: a normal cursor receives the complete result at execute, and fetchmany only slices it. A server-side cursor fetches in pieces. And I'd watch the source: few connections, off-peak, and a replica if there is one. For updates and deletes, I'd use the log."

## Followups
1. Q: The key is a UUID. Does "after the last key" still work?
   A: For reading a fixed table, yes: any unique, sorted column will do. For finding *new* rows, no, since a new UUID can lie anywhere. For that you need a rising value, and even then, late transactions can be missed (DE-14).
2. Q: One of 200,000 rows breaks a rule, and COPY fails. What now?
   A: Nothing was loaded, which is good. Load into a staging table with text columns and no rules, check there with SQL, move the good rows on and the bad ones to quarantine with a reason. Don't search by cutting the batch in half.
3. Q: How large should a batch be?
   A: Large enough that the round trip no longer matters, usually 1,000 to 10,000 rows. Larger ones bring little, hold locks longer and must be repeated completely after an error. I'd measure with three sizes, over the real network.
4. Q: A Spark job reads with `numPartitions = 100`, and the database is overloaded. What do you do?
   A: Reduce it, to 4 to 8, and agree on it with the owners. Read from a replica, at a quiet time, only new rows. If the full table is needed each day, ask for an export to object storage. The source's users come first.
5. Q: All partitions of the JDBC read have the same number of ids, and one takes ten times as long.
   A: `lowerBound` and `upperBound` divide the range of ids evenly, not the rows. If most rows have high ids, one partition gets them all. Give your own conditions with `predicates`, or divide by `id % 8`, which costs an index but is even.
6. Q: Do you need an ORM such as SQLAlchemy for this?
   A: For an application, it's useful. For bulk loading, objects per row are the slow part. SQLAlchemy's Core or the driver itself is better. In any case, values go in as parameters and never into the text of the statement: against SQL injection, and against names like O'Brien.

## Cards
- Q: [Performance] Why is one insert per row slow? | A: A round trip per row, and with each commit a wait for the disk.
- Q: [Technique] Fastest way to load rows into PostgreSQL? | A: COPY.
- Q: [Pattern] How do you make COPY safe to repeat? | A: COPY into a temporary table, then insert … on conflict, in one transaction.
- Q: [Trap] Pages with limit and offset while rows are deleted. Effect? | A: Rows move up, and some are never read.
- Q: [Pattern] Better way to read pages? | A: where id > last id order by id limit n.
- Q: [Trap] fetchmany() with a normal cursor, and memory grows. Why? | A: The driver has already received the whole result. Use a server-side cursor.
- Q: [Technique] How do you read a whole table in one consistent state? | A: In one transaction with repeatable read, so in one snapshot.
- Q: [Spark] What do lowerBound and upperBound do in a JDBC read? | A: They divide the range into tasks. They don't filter.
- Q: [Trap] JDBC partitions are uneven. Why? | A: The range of ids is divided evenly, not the rows.
- Q: [Responsibility] What do you agree on before reading from a production database in parallel? | A: Number of connections, time of day, and whether there's a replica.

## References
- [PostgreSQL: populating a database](https://www.postgresql.org/docs/current/populate.html)
- [psycopg: COPY](https://www.psycopg.org/psycopg3/docs/basic/copy.html)
- [psycopg: server-side cursors](https://www.psycopg.org/psycopg3/docs/advanced/cursors.html#server-side-cursors)
- [Spark: JDBC to other databases](https://spark.apache.org/docs/latest/sql-data-sources-jdbc.html)
