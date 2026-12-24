---
id: SQL-10
title: As-of joins: the last value that was valid at that moment
area: Analytical SQL
minutes: 45
visual: sql10
labs: sql/14_asof_joins.sql
evidence: EXECUTED on DuckDB (one engine; other engines from their documentation)
summary: Each payment needs one exchange rate. Joining on the date gives none, or two. And there are two honest answers: valid then, or known then.
---
## Candidate
Finance wants every payment in dollars, at the rate valid when it was paid.

- `payment(pay_id, ccy, paid_at, amount)`, one row per payment
- `rate(ccy, valid_from, published_at, usd)`, one row whenever a rate changes. A rate is valid until the next one

| Rate (EUR) | Valid from | Published |
|---|---|---|
| 1.10 | 1 March 00:00 | 1 March 00:01 |
| 1.15 | 2 March 09:00 | **2 March 18:00** |
| 1.20 | 2 March 12:00 | 2 March 12:01 |

P1 was paid in EUR on 2 March at 10:00, P2 at exactly 12:00, and P3 on 8 March. P4 is in GBP, before the first GBP rate. P5 is in JPY, and we have no JPY rate. All are for 100.

Write the query. How many rows must it return?

## Learn
### What the join means
For each payment, take the rate with the **latest** `valid_from` that isn't after `paid_at`. One row in, one row out: always five rows here.

### Three ways to write it
| Way | Notes |
|---|---|
| Join on `valid_from <= paid_at`, then `row_number()` | Works everywhere. It first creates every earlier rate for every payment |
| Give each rate a `valid_to` with `lead()`, then a range join | Easy to read and to test. Needs half-open intervals |
| `ASOF JOIN` | DuckDB and Snowflake have it. Spark SQL and PostgreSQL don't |

### Two clocks again
`valid_from` says when the rate applies. `published_at` says when we knew it. The 1.15 applied from 09:00, and we heard about it at 18:00. So at 10:00 the system could only use 1.10.

## Trap
Joining on currency and **date**, because "a rate is per day":

{{table:14_asof_joins:wrong_same_day}}

P1 and P2 match two rates each, and their value doubles. P3 finds none, because no rate was published on 8 March. And P4 gets a rate from an hour *after* the payment.

A second trap is `between valid_from and valid_to`. It includes both ends, so P2, paid at exactly 12:00, matches two rates.

## Solution
{{sql:14_asof_joins:asof_version}}

{{table:14_asof_joins:asof_version}}

The version with `row_number()` returns the same five rows.

- **P2** at exactly 12:00 takes the new rate: the start belongs to the interval.
- **P3** takes a rate that is almost six days old. Is that acceptable? The query can't know, so put a limit in the business rule.
- **P4 and P5** have no rate. A left join keeps them, and a report must show them as missing, not as zero.

{{sql:14_asof_joins:with_age_limit}}

{{table:14_asof_joins:with_age_limit}}

**Known then.** If the question is "which rate did we use at that moment", add `published_at <= paid_at`:

{{table:14_asof_joins:as_known_then}}

P1 and P2 change. Both tables are correct, and they answer different questions. Finance usually restates with the corrected rate. A fraud model must be trained on what was known.

### Physical cost
A join with only `<=` on time has no equality except the currency, so all rows of one currency meet in one place: every payment times every earlier rate. With few currencies that's a skewed, exploding join. Three remedies: broadcast a small rate table; add the date to the key, after filling one rate per day; or put both tables into one stream sorted by time and carry the last rate forward.

### 60–90 second answer
"I need exactly one rate per payment: the latest valid_from at or before paid_at. I'd ask whether they want the rate valid then, or the rate known then, because late publications make those differ. I'd write an as-of left join, or row_number over the earlier rates if the engine doesn't have one. The interval is half-open, so a payment at the exact change gets the new rate, once. I keep payments without a rate, set a maximum age, and report both cases. My check is that the number of rows equals the number of payments. For size, I'd watch the inequality join: it multiplies within a currency."

## Followups
1. Q: Spark SQL has no ASOF JOIN. One billion payments, 170 currencies, a rate every minute.
   A: Don't join on the inequality. Bring both sides to the same grain: cut the payment time to the minute and join on currency and minute, after filling missing minutes. The rate table is then a few million rows a month, and I'd check if a month fits in a broadcast. Otherwise I use a union of both, sorted by time, and `last_value` ignoring NULLs.
2. Q: With that union, what do you do when a rate and a payment have the same timestamp?
   A: The rate must come first. I add a sort column: 0 for rates and 1 for payments. Without it, the order is random, and P2 sometimes gets the old rate.
3. Q: Two rates have the same currency and the same `valid_from`.
   A: Then "latest" isn't unique and the result can change. Decide the rule, usually the last published wins, remove the others before the join, and test that currency and valid_from are unique.
4. Q: Why does this matter so much for machine learning?
   A: A feature joined by validity can contain facts that arrived later. The model looks excellent in training and fails in production, because those facts aren't there yet. For features, join on the time they became available.
5. Q: Finance corrects a rate from last month. What do you do with reports already sent?
   A: Keep both clocks in the rate table and never overwrite. The old report can be reproduced with `published_at <= report time`, and the new one uses the correction. The difference between the two is an adjustment that finance can book.
6. Q: Should a missing rate use the next one after the payment?
   A: Not silently. It uses the future, and the result changes when the data is loaded again. If the business accepts it, mark such rows with a status and count them.

## Cards
- Q: [Definition] What does an as-of join return? | A: For each left row, the one right row with the latest time at or before the left row's time.
- Q: [Correctness] What is the simplest test for an as-of left join? | A: The output has exactly as many rows as the left table.
- Q: [Trap] Why is BETWEEN wrong for validity intervals? | A: It includes both ends. A time exactly at a change matches the old and the new row.
- Q: [Trap] Joining rates on the calendar date gives which two errors? | A: Several rates on one day multiply rows, and days without a new rate find none.
- Q: [Definition] valid_from or published_at: what is the difference? | A: When the fact applies, and when we learned it. Late publications make them differ.
- Q: [Scenario] Which clock do you use for training features? | A: The time the value became available. Otherwise the model sees the future.
- Q: [Syntax] How do you write an as-of join without ASOF? | A: Join on key and valid_from <= time, then keep row_number() = 1 ordered by valid_from descending.
- Q: [Performance] Why can an as-of join explode? | A: The inequality matches every earlier row within a key. With few keys that is nearly a cross join.
- Q: [Technique] Name a way to do an as-of join without a join. | A: Union both tables, sort by key and time with the reference rows first, and carry the last value forward.
- Q: [Data quality] The latest rate is six days old. What should the query do? | A: Apply an agreed maximum age and return a status such as too old, instead of using it silently.

## References
- [DuckDB: AsOf join](https://duckdb.org/docs/stable/guides/sql_features/asof_join)
- [Snowflake: ASOF JOIN](https://docs.snowflake.com/en/sql-reference/constructs/asof-join)
- [pandas: merge_asof](https://pandas.pydata.org/docs/reference/api/pandas.merge_asof.html)
