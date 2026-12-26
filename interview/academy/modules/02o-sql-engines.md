---
id: SQL-23
title: Same SQL, other answer: moving queries between engines
area: Analytical SQL
minutes: 45
visual: sql23
labs: sql/cross_engine.py
evidence: EXECUTED on PostgreSQL 16, DuckDB, Spark 4.3 and SQLite; Snowflake and BigQuery from documentation
summary: Fourteen small expressions on four engines. Several run everywhere without an error, and return different values.
---
## Candidate
Your company moves 800 queries from one warehouse to another. A tool translates the syntax. After that, all 800 run without an error.

The project lead says: "So we're finished."

1. What's missing?
2. Name differences that give no error but another number.
3. How do you prove that 800 queries return the same?

## Learn
### Three kinds of difference
| Kind | Example | Who finds it |
|---|---|---|
| Syntax | `date_add` with other arguments | an error message |
| **Meaning** | `7 / 2` | nobody, unless you compare |
| Performance | another layout, another optimizer | the bill |

Translation tools are good at the first kind. The second needs data.

### Typical places
Division of whole numbers, rounding, order of NULLs, conversion of text, decimal types, comparison of upper and lower case, time zones, first day of the week.

## Trap
"It runs, so it's right."

{{table:SQL-23:answers}}

The versions:

{{table:SQL-23:versions}}

- **`7 / 2`** is 3 in two of the engines and 3.5 in the others. A ratio such as `orders / visits` becomes 0.
- **NULLs first or last:** with `order by x limit 10`, one engine shows ten NULLs. With `row_number() … = 1`, a *different row* is the latest.
- **`cast(2.5 as integer)`** rounds in two engines and cuts off in two.
- **`cast('12x' as integer)`** stops with an error in three of them. SQLite returns 12.

## Solution
**1. Write what you mean.** Then it's the same everywhere:

| Instead of | Write |
|---|---|
| `a / b` | `1.0 * a / b`, or cast to decimal |
| `order by x desc` | `order by x desc nulls last` |
| `cast(x as int)` | `floor(x)` or `round(x)`, then cast |
| `a = b` on names | `lower(a) = lower(b)`, if case shouldn't matter |
| `current_date` | the date as a parameter, with a time zone |

`nulls last` alone removes a whole class of differences.

**2. Compare results, not queries:**
- Run old and new on the **same data**, frozen at one point in time.
- For each query: number of rows, sums per column, and then `except all` in both directions (SQL-22).
- For floats, allow a small tolerance. For decimals and counts, none.
- Fix the clock: a query with `now()` can't be compared.

**3. Go by cause, not by query.** 800 differences usually have ten causes. Group them: division, NULL order, time zone. Fix the rule in the translator, and run everything again.

**4. Decide what to do with old mistakes.** You'll find queries that were wrong *before*. Keep the old result for the migration, and correct them afterwards, with an announcement. Otherwise you can't tell a migration error from a correction.

### Reading an unknown profile
Each engine calls things differently, and the questions remain the same:

| Question | Spark | Snowflake | BigQuery |
|---|---|---|---|
| How much was read? | files and bytes of the scan | partitions scanned / total | bytes processed |
| How much was moved? | shuffle read and write | bytes sent over the network | bytes shuffled |
| Did memory run out? | spill | bytes spilled, local and remote | bytes spilled to disk |
| Is it uneven? | max against median task | — | max against average per stage |
| Did it wait? | scheduler delay | queued time | slot contention |

### 60–90 second answer
"They run, but nobody has compared the answers. Engines differ in meaning, not only in syntax. Seven divided by two is 3 in PostgreSQL and 3.5 in Spark. NULLs come first in one and last in another, so a row_number can pick a different row. Casting 2.5 to integer rounds here and cuts off there. I'd run old and new on the same frozen data, and compare counts, sums, and then all rows with except all. I'd group the differences by cause, since hundreds usually come from about ten, and fix the rule rather than the query. And I'd write queries so that they don't depend on defaults: nulls last, explicit casts, explicit rounding. Old errors that we find get corrected after the migration."

## Followups
1. Q: How long does the parallel run last?
   A: At least one month end, as many reports and corrections exist only there. And a change of the clocks, if hours matter. I'd set a condition instead of a date: no unexplained difference for 14 days.
2. Q: Text comparison: 'Müller' and 'müller', or a space at the end?
   A: The four engines we tested treat them as different. Others don't: SQL Server and MySQL ignore case by default, and many ignore spaces at the end. When migrating from there, joins on names suddenly find fewer partners. Look at the collation of the source.
3. Q: Time stamps: where are the traps?
   A: Types with the same name mean different things: with or without a time zone, or in the zone of the session. A daily total then shifts by some hours, while the sum over the month is nearly right. Compare per *hour*, not per month (PY-09).
4. Q: What do you do with stored procedures and functions of your own?
   A: They're the expensive part. List them, look at which are still called, and usually half can go. Rewrite the rest as plain SQL or as models in dbt. Estimate this first, since it decides the duration of the project.
5. Q: Do you write SQL that runs on every engine?
   A: Not at any price. If you use nothing special, you pay for features and don't get them. I'd keep business logic in simple, portable SQL, and put engine-specific parts, such as clustering or MERGE variants, in few places.
6. Q: The new queries are correct, but three times as expensive. What now?
   A: The layout was copied from the old system. Sort keys, distribution and partitions work differently in the new one. Take the ten most expensive queries, look at what they filter and join on, and organise the tables for that. This is planned work, not a surprise.

## Cards
- Q: [Trap] 7 / 2 in SQL: what comes out? | A: 3 or 3.5, depending on the engine. Cast before dividing.
- Q: [Trap] Where do NULLs stand in ORDER BY? | A: It depends on the engine. Always write nulls first or nulls last.
- Q: [Trap] cast(2.5 as integer)? | A: Some engines round, others cut off. Write round or floor.
- Q: [Method] All migrated queries run without an error. What's missing? | A: The comparison of results on the same data.
- Q: [Method] How do you work through hundreds of differences? | A: Group them by cause, and fix the rule.
- Q: [Decision] During a migration you find an old error. Correct it at once? | A: No. Migrate with the same result first, and correct afterwards with an announcement.
- Q: [Technique] How do you compare queries that contain now()? | A: Replace it with a fixed time for both.
- Q: [Risk] Migrating from SQL Server: joins on names find less. Why? | A: Its default collation ignores case, the new engine's doesn't.
- Q: [Reading profiles] Which questions fit every engine? | A: How much was read, moved, spilled, how even was it, and did it wait?
- Q: [Decision] When is the parallel run over? | A: After a month end and a period without unexplained differences.

## References
- [Spark: ANSI compliance](https://spark.apache.org/docs/latest/sql-ref-ansi-compliance.html)
- [SQLite: quirks](https://www.sqlite.org/quirks.html)
- [PostgreSQL: sorting rows](https://www.postgresql.org/docs/current/queries-order.html)
- [SQLGlot: SQL translator](https://sqlglot.com/sqlglot.html)
