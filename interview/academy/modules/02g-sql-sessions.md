---
id: SQL-08
title: Gaps, islands and sessions: compare with the furthest end so far
area: Analytical SQL
minutes: 45
visual: sql08
labs: sql/13_sessions_islands.sql
evidence: EXECUTED on DuckDB (one engine), checked minute by minute
summary: Mark where a group starts, then add up the marks. One contained interval and one session over midnight break the usual version.
---
## Candidate
Two requests from the same team:

1. **Sessions.** Table `click(user_id, click_id, ts)`, one row per click. A session ends after more than 30 minutes without a click. Return each session with its start, clicks and length.
2. **Downtime.** Table `outage(service, started, ended)`, one row per alarm. Alarms overlap. How many minutes was the service down?

| Alarm | From | To |
|---|---|---|
| 1 | 10:00 | 12:00 |
| 2 | 10:30 | 10:45 |
| 3 | 11:30 | 11:50 |
| 4 | 14:00 | 14:10 |
| 5 | 14:10 | 14:30 |

Write both. Ask me about any rule that isn't clear.

## Learn
### One pattern, two steps
1. **Mark** each row that starts a new group: 1, otherwise 0.
2. **Add up** the marks in order. The running total is the group number.

Then group by that number. Sessions, downtime, streaks and "how long was the price unchanged" are all this pattern. Only the test in step 1 changes.

### Rules to agree on first
| Question | Why it matters |
|---|---|
| Is exactly 30 minutes the same session? | `>` or `>=` |
| Two clicks at the same time? | The order needs a second, unique column |
| Do touching intervals join? | 14:00–14:10 and 14:10–14:30 |
| May a session cross midnight? | Decides how a daily job must read its input |

### Dates without a gap
For a list of dates there's a shorter way: subtract a running number from each date. Consecutive dates give the same result. Use `dense_rank()`, not `row_number()`, if a date can appear twice.

## Trap
"A new island starts when an alarm begins after the **previous** alarm's end." `lag(ended)` does this:

{{table:13_sessions_islands:wrong_previous_end}}

The second row lies inside the first. Alarm 2 ended at 10:45, alarm 3 began at 11:30, and so the query sees a gap. Alarm 1 was still active. The downtime is counted twice.

The previous row in start order isn't the one that ends last.

## Solution
**Downtime:** compare with the latest end of *all* earlier rows.

{{sql:13_sessions_islands:islands}}

{{table:13_sessions_islands:islands}}

**Proof:** a separate query looks at every minute of the day and counts those inside any alarm: {{cell:13_sessions_islands:check_every_minute:0:0}} minutes, the same as 120 + 30.

**Sessions:** here only the gap to the previous click matters, so `lag` is right.

{{sql:13_sessions_islands:sessions}}

{{table:13_sessions_islands:sessions}}

U1's gap of exactly 30 minutes stays in the session, and 31 starts a new one. U2's session crosses midnight. A single click has length 0: the data doesn't say how long somebody read the last page.

### Physical cost
One shuffle by `user_id` and one sort. Both windows have the same partition and order, so an engine can sort once. The risk is one user with millions of clicks, often a bot: a window can't split one key over tasks.

### 60–90 second answer
"Both are gaps and islands. I mark the rows that start a group, then a running sum gives the group number. For sessions, a row starts a group if the gap to the previous click is more than 30 minutes; I'd confirm that exactly 30 belongs together. For downtime, the previous end isn't enough, because a long alarm can contain short ones. I compare the start with the maximum end over all earlier rows. I'd test a contained interval, touching intervals, equal timestamps and a session over midnight. And I'd check the downtime against a count of single minutes."

## Followups
1. Q: The job runs daily and reads one day of clicks. What goes wrong?
   A: Each session over midnight is cut in two, so the number of sessions is too high; for U2 it gives 2 instead of 1. Read from earlier: include the sessions still open at the end of yesterday, and rewrite those. Or read one extra day and replace two days of output.
2. Q: Give every session an id that stays the same when the job runs again.
   A: Not the running number, since a late click can shift every number after it. Use a hash of user and the session's first click id. If a late click arrives before the start, the id changes, and that's correct: the old session must be deleted and replaced.
3. Q: Late clicks arrive two hours later and connect two sessions.
   A: The two become one. An append-only table can't express that. Recompute the affected users from their last quiet period before the late click, delete their old sessions and insert the new ones in one transaction.
4. Q: How many alarms were active at the same time, at most?
   A: Turn each alarm into two rows: +1 at the start and −1 at the end. A running sum over time gives the active count, and I take its maximum. At equal times I put the −1 first if an end is not part of the interval.
5. Q: Do this for a stream.
   A: Use a session window with a gap of 30 minutes on event time. The engine keeps state per user and joins windows when an event connects them. It needs a watermark to close them, so a session is final only after the gap plus the allowed delay.
6. Q: An alarm has no end yet.
   A: It's still active, so its end is unknown and not zero. For a report I use the report's own time as a temporary end and label the row as open. If NULL goes into `max(ended)`, it is ignored, and the open alarm disappears without an error.

## Cards
- Q: [Definition] What are the two steps of gaps and islands? | A: Mark each row that starts a new group, then take a running sum of the marks as the group number.
- Q: [Trap] Merging overlapping intervals with lag(ended). What breaks it? | A: An interval contained in an earlier, longer one. Compare with the maximum end of all earlier rows.
- Q: [Syntax] Which frame gives the latest end before the current row? | A: max(ended) over (… rows between unbounded preceding and 1 preceding).
- Q: [Scenario] A daily job counts sessions per day partition. Which sessions are wrong? | A: Those that cross midnight. They are cut in two and counted twice.
- Q: [Correctness] Two clicks have the same timestamp. What does the window need? | A: A unique column as second sort key, otherwise the result can change between runs.
- Q: [Technique] How do you find runs of consecutive dates with duplicates? | A: Subtract dense_rank from the date and group by the result. row_number breaks on repeated dates.
- Q: [Trade-off] Why is a running session number a bad key? | A: One late click shifts all later numbers. Hash the user and the first click instead.
- Q: [Technique] How do you find the highest number of intervals active at once? | A: +1 at each start, −1 at each end, running sum over time, then the maximum.
- Q: [Data quality] How can you check merged downtime independently? | A: Count the single minutes that lie inside any interval. The totals must be equal.
- Q: [Performance] Which data makes a sessionization job slow? | A: One user with a huge number of events, such as a bot. A window cannot split a key over tasks.

## References
- [DuckDB: window functions](https://duckdb.org/docs/stable/sql/functions/window_functions)
- [PostgreSQL: window functions](https://www.postgresql.org/docs/current/tutorial-window.html)
- [Spark: window syntax](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
