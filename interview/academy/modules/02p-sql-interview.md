---
id: SQL-25
title: The timed SQL interview: four questions in 45 minutes
area: Analytical SQL
minutes: 60
visual: sql25
labs: sql/67_sql_interview.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Set a clock. Three small tables, four questions, and the data holds a trap for each.
---
## Candidate
Set a timer to 45 minutes. A ride service has three tables:

- `rider(id, joined)`: one row per rider
- `ride(id, rider_id, requested, status, fare)`: one row per ride; `status` is `done` or `cancelled`
- `payment(id, ride_id, kind, amount)`: `kind` is `charge` or `refund`; a ride can have several

**1 (10 min).** Per month: completed rides, their fares, and the net amount paid.

**2 (10 min).** For each rider: the first completed ride, and the days until the second one.

**3 (12 min).** Per month: how many of the riders who had joined by then were active?

**4 (8 min).** Find rides where fare and payment don't agree, with a possible reason.

Use the last 5 minutes to check your work. Say your assumptions aloud before you write.

## Learn
### How to spend the time
| Per question | |
|---|---|
| 1 minute | Say the grain of the result: "one row per month" |
| 1 minute | Ask about one unclear thing |
| 5 minutes | Write, with CTEs, step by step |
| 1 minute | Test it in your head with one difficult row |

### What an interviewer listens for
- Do you name the **grain** before you join?
- Do you ask what "active" means?
- Do you find your own mistake before they do?
- If you get stuck: do you say where?

An unfinished query with a clear plan is better than a finished one that nobody can follow.

## Trap
Question 1, written quickly:

{{sql:67_sql_interview:wrong_q1}}

{{table:67_sql_interview:wrong_q1}}

In February, 5 rides were completed, not 7. Two rides have two payment rows each, so they're counted twice, and so are their fares. The refund was added and not subtracted. And money from cancelled rides is missing without a word.

In the January row, everything looks right. That's how such errors get through a review.

## Solution
**1. First payments to one row per ride, then join.**

{{sql:67_sql_interview:q1_month}}

{{table:67_sql_interview:q1_month}}

In January, more was paid than the fares: 3 for a cancelled ride. I'd ask: is that a cancellation fee, and does it belong in this report? Either answer is fine. Not noticing isn't.

**2. Number the completed rides, then turn rows into columns.**

{{sql:67_sql_interview:q2_second_ride}}

{{table:67_sql_interview:q2_second_ride}}

Rider 4 has no ride and stays in the list. Rider 2's cancelled ride doesn't count. Rider 3 had both on the same day: 0 days. NULL means "no second ride *yet*", so it isn't the same as a long time.

**3. Build the frame first: every month with every rider who had joined.**

{{sql:67_sql_interview:q3_active}}

{{table:67_sql_interview:q3_active}}

The mistake that most people make: they calculate the total from the rides, and riders without a ride are missing from the denominator. Then activity is always 100%.

**4. Start with all rides, and compare with what's expected.**

{{sql:67_sql_interview:q4_mismatch}}

{{table:67_sql_interview:q4_mismatch}}

A cancelled ride should cost 0, so it needs its own rule. Ride 14 was paid in two parts, and is correctly *not* in the list. Payments without a ride would need a second check in the other direction.

### Score yourself
| Points | |
|---|---|
| 2 per question | right result |
| 1 per question | grain said before writing |
| 1 per question | edge case named: refund, no ride, denominator, cancelled |

12 or more in 45 minutes: ready. 8 to 11: repeat the questions with gaps next week. Below 8: SQL-03, SQL-04 and SQL-09 first.

### 60–90 second answer
"Before I write, I'd like to agree on the grain and on two terms. The first result has one row per month. Payments can have several rows per ride, so I reduce them to one net amount per ride first, with refunds negative. Otherwise fares would be counted twice. I assume the month is that of the request, not of the payment. For activity, the denominator is all riders who had joined by the end of the month, also those without a ride, so I start with a frame of months and riders and join the rides to it. At the end, I check: the number of completed rides must be the same as in a simple count, and each total must fit the source."

## Followups
1. Q: The ride on 28 February at 23:50 was paid on 1 March. In which month does it count?
   A: The question decides. By ride for operations, by payment for the cash report. If both are in one row, they'd never agree at the month's end. I'd show both, clearly named, and explain the difference as "paid in another month".
2. Q: Make question 3 a rolling 30-day activity for every day.
   A: For each day, the riders with at least one ride in the 30 days before it. Not a sum over daily counts, since a rider would count several times. A join of days with rides over a range works. For large data: turn each ride into an interval of 30 days, merge them per rider, and count +1 and −1 (SQL-08).
3. Q: 5 billion rides. What changes in question 1?
   A: The logic stays. Filter both tables by the period, but payments with a margin, because they come later. Both are joined by ride, so a layout by ride id saves the shuffle. And calculate only the months that can still change.
4. Q: The interviewer says: "I think there's a mistake in your query." What do you do?
   A: Don't defend and don't guess. Take the smallest example that could break it and go through it aloud. Often you find it in 30 seconds. If you don't, ask for a hint. Both are better than silence.
5. Q: How would you test these four queries permanently?
   A: With small tables like these, one row for each trap, and the expected result beside it. That's what the lab does. In addition, checks on real data: completed rides in the report equal a plain count.
6. Q: You have 3 minutes left and question 4 isn't started. What do you say?
   A: The plan: "Net payment per ride as in question 1. Expected is the fare if it's done, otherwise 0. I return rides where they differ, and check separately for payments without a ride." This shows the interviewer nearly everything they wanted to see.

## Cards
- Q: [Method] What do you say before writing a query in an interview? | A: The grain of the result: "one row per …".
- Q: [Trap] A ride has two payment rows, and you join and sum the fares. Effect? | A: The fare is counted twice. Reduce payments to one row per ride first.
- Q: [Trap] Activity is 100% in every month. What's the likely mistake? | A: The denominator comes from the rides, so inactive riders are missing.
- Q: [Pattern] How do you get first and second event in one row? | A: row_number, then max(…) filter (where nr = 1) and nr = 2.
- Q: [Semantics] No second ride: is that 0, NULL or a large number? | A: NULL. It hasn't happened yet.
- Q: [Technique] How do you include months and riders without data? | A: Build a frame of all combinations first, then left join the data.
- Q: [Behaviour] The interviewer sees a mistake. Best reaction? | A: Go through a small example aloud.
- Q: [Behaviour] No time for the last question. What do you do? | A: Say the plan in three sentences.
- Q: [Check] Quickest check for a query with joins? | A: Compare its count with a plain count on the base table.
- Q: [Edge cases] Which rows do you test in your head? | A: No match, two matches, NULL, equal times, and the edge of the period.

## References
- [DuckDB: window functions](https://duckdb.org/docs/stable/sql/functions/window_functions)
- [PostgreSQL: aggregate expressions, FILTER](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-AGGREGATES)
- [Spark: SQL reference](https://spark.apache.org/docs/latest/sql-ref.html)
