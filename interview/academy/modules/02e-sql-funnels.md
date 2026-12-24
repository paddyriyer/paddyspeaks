---
id: SQL-09
title: Funnels and cohorts: conversion that flatters you
area: Analytical SQL
minutes: 45
visual: sql09
labs: sql/11_funnel_cohort.sql
evidence: EXECUTED on DuckDB
summary: Counting steps separately turns one conversion into four. Young cohorts turn retention into a drop that never happened.
---
## Candidate
`event(user_id, step, ts)` has the steps `view`, `cart` and `buy`. `signup(user_id, signed_up)` and `activity(user_id, active_on)` are for retention.

1. Product wants the funnel view → cart → buy. A dashboard shows 5, 4 and 4: 80% of viewers buy. Do you believe it?
2. Leadership says that retention falls to 40% after the first month. The product is three months old. Check the claim.

What do you ask before you write anything?

## Learn
### Questions that change the number
| Question | Effect |
|---|---|
| Must the steps happen in order? | Someone who arrives by e-mail may buy without a view |
| Within what time? | "Ever" makes old cohorts look better |
| Per user, per session or per product? | A user who views A and buys B: converted? |
| First attempt, or any attempt? | Affects repeat visitors |
| Which date does a conversion belong to? | The view date keeps a cohort together; the buy date follows revenue |

### A ratio needs one population
A conversion rate is a share only if everyone in the numerator is also in the denominator. If each step is counted alone, that isn't guaranteed. The rate can even exceed 100%.

### Not yet is not no
A user who signed up in March can't have a second month in March. Counting this user as lost is an error called **right censoring**. Every cohort chart has a triangle of cells that don't exist yet. They must be empty, not zero.

## Trap
{{sql:11_funnel_cohort:wrong_independent_counts}}

{{table:11_funnel_cohort:wrong_independent_counts}}

Look at the people behind it: U5 bought without viewing. U3 put something in the cart *before* the view. U4 bought 19 days later. The counts are true, but they aren't a funnel.

The retention version of the same mistake divides by all signups:

{{table:11_funnel_cohort:wrong_retention}}

In month two, only January's two users could have been active. Dividing by five declares three people lost whose month two hasn't happened.

## Solution
Follow each user from step to step. Each step must come after the previous one and within seven days of the view:

{{table:11_funnel_cohort:per_user}}

{{sql:11_funnel_cohort:ordered_funnel}}

{{table:11_funnel_cohort:ordered_funnel}}

One in five, not four in five. I'd still show U5's direct purchase and U4's late one as separate lines, because the money is real.

**Retention.** Build the grid of cohort and month that *can* exist, then attach activity:

{{sql:11_funnel_cohort:retention}}

{{table:11_funnel_cohort:retention}}

Month one is 50% in both cohorts that reached it, and January is at 100% in month two. With two users per cohort this proves nothing about the product. But it shows that the reported drop came from the denominator.

### Cost
The step-by-step version joins the event table to itself, so on large data it reads and shuffles several times. A single pass per user is cheaper: sort each user's events once and carry the time of the last valid step forward. Some engines have built-in functions, such as `windowFunnel` in ClickHouse and `MATCH_RECOGNIZE` in Snowflake and Trino.

### 60–90 second answer
"I don't believe 80%, because each step was counted alone. I'd define the funnel first: per user, in order, within seven days of the first view. Then I follow each user, and only one of five converts. One bought without a view, and I'd show that separately. For retention, I look at the denominator. March users can't have a month two yet, so they shouldn't be counted as lost. I build a grid of the cohort months that exist, and leave the others empty. Then I'd say how small the cohorts are, because a rate from two users isn't a finding."

## Followups
1. Q: You take the first view. What if a user views in January and again in March, and then buys?
   A: With only the first view, that user counts as not converted. Alternatives: start a new attempt after the window has closed, or work per session. I'd choose with the product team, and state the choice next to the chart.
2. Q: Yesterday's conversion rate is always the lowest. Why?
   A: Those users have had one day of a seven-day window. Show only complete cohorts, or compare "conversion within one day" for all dates, so each has had the same time.
3. Q: Users are anonymous before login. What happens to the funnel?
   A: Views belong to a device and purchases to an account, so conversions are lost unless identities are linked. Linking later changes past numbers. Decide whether history is restated, and respect consent.
4. Q: Overall conversion fell, but it rose on both mobile and desktop. Possible?
   A: Yes, if the mix moved toward the segment with the lower rate. That's Simpson's paradox. Show the segments and the mix, and separate the rate effect from the mix effect.
5. Q: Four billion events a day. How do you run it?
   A: Filter to funnel steps and the needed columns first, aggregate to one row per user and day with the time of each step, and process only cohorts whose window is still open. A bot with millions of events is a hot key and doesn't belong in a funnel.
6. Q: How would you test this query?
   A: With one invented user per rule: out of order, step skipped, exactly at the time limit, repeated step, same timestamp. Then two invariants: each step is no larger than the one before, and month zero is 100%.

## Cards
- Q: [Trap] Distinct users per step are 5, 4, 4. Is conversion 80%? | A: Not proven. Buyers may not be viewers. Follow each user through the steps in order.
- Q: [Definition] What is right censoring in a cohort chart? | A: The period hasn't finished or begun for young cohorts. Those cells are unknown, not zero.
- Q: [Trap] Why does the latest day always convert worst? | A: Its users haven't had the full window. Show complete cohorts, or use the same short window for all.
- Q: [Correctness] What must be true of numerator and denominator in a conversion rate? | A: The numerator is a subset of the denominator. Otherwise the rate can exceed 100%.
- Q: [Code] How do you show a cohort month with no active users? | A: Build a grid of cohorts and possible months, then left join activity. Missing activity gives 0; impossible months aren't in the grid.
- Q: [Diagnosis] Conversion falls overall but rises in every segment. How? | A: The mix moved toward a low-converting segment: Simpson's paradox.
- Q: [Performance] Cheaper than joining events to themselves per step? | A: One pass per user over sorted events, carrying the last valid step forward.
- Q: [Trade-off] Report a conversion by view date or by purchase date? | A: View date keeps cohorts intact and changes later. Purchase date matches revenue but mixes cohorts.
- Q: [Correctness] Two invariants for a funnel test? | A: No step is larger than the previous one, and every counted buyer is among the viewers.
- Q: [Scenario] A user buys without a view. Drop them? | A: Not silently. They aren't part of this funnel, but report the direct purchases separately.

## References
- [Trino: MATCH_RECOGNIZE](https://trino.io/docs/current/sql/match-recognize.html)
- [ClickHouse: windowFunnel](https://clickhouse.com/docs/sql-reference/aggregate-functions/parametric-functions)
