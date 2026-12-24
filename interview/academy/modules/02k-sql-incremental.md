---
id: SQL-19
title: Incremental SQL: recompute what changed, not what is new
area: Analytical SQL
minutes: 45
visual: sql19
labs: sql/16_incremental.sql
evidence: EXECUTED on DuckDB (one engine), compared with a full refresh
summary: A high-water mark on the sales date misses late sales. Adding only new rows counts corrections twice. The unit of work is the affected day.
---
## Candidate
`daily_revenue(sold_on, revenue)` is rebuilt from scratch each night, and that takes too long. Make it incremental.

`sale(sale_id, sold_on, amount, loaded_at, version)`: a correction is a new row with the same `sale_id` and a higher version. The last run finished on 2 March at 20:00. Since then these rows are in the table:

| sale_id | sold_on | amount | loaded_at | version |
|---:|---|---:|---|---:|
| 3 | 3 March | 70 | 3 March 20:00 | 1 |
| 4 | **1 March** | 30 | 3 March 20:00 | 1 |
| 2 | 2 March | 40 (was 50) | 3 March 20:00 | **2** |
| 5 | 2 March | 25 | **2 March 20:00** | 1 |

Before the run the table says: 1 March 100, 2 March 50. What should it say afterwards, and how do you get there?

## Learn
### Two dates, two jobs
- `loaded_at` finds **what changed**.
- `sold_on` says **where the change belongs**.

Mixing them up causes most incremental bugs.

### Three strategies
| Strategy | Right when |
|---|---|
| Append new rows | Rows never change and never arrive late |
| Add the difference to totals | Every change says old value and new value |
| Rebuild affected partitions | Always, if you can find the affected partitions |

### The mark must not run ahead
Row 5 has the same timestamp as the last mark but became visible after the run. `loaded_at > last mark` skips it forever. A transaction that takes ten minutes does the same: its timestamp is older than its commit. So read with an **overlap**, and make reading a row twice harmless.

## Trap
The mark on the sales date, `where sold_on > (select max(sold_on) …)`:

{{table:16_incremental:wrong_event_time}}

3 March is right. The late sale on 1 March, the correction and row 5 are all missing, and nothing will ever bring them back.

The next idea is to add up everything loaded since the last run:

{{table:16_incremental:wrong_add_new_rows}}

1 March is right now. For 2 March, the correction was *added* to the old amount, 50 + 40, and row 5 is still missing.

## Solution
**1. Which days are affected?** Read from the mark minus an overlap of one hour.

{{sql:16_incremental:affected_days}}

{{table:16_incremental:affected_days}}

**2. Rebuild those days completely** from the latest version of each sale, and keep the others.

{{sql:16_incremental:rebuild_affected}}

{{table:16_incremental:rebuild_affected}}

**3. Prove it.** The comparison with a full refresh, in both directions, finds {{cell:16_incremental:equals_full_refresh:0:0}} differences. Run that check on a schedule, not just once.

**A sale that moves to another day** needs both days. Version 2 of sale 3 says 4 March, so 3 March must lose it as well:

{{table:16_incremental:moved_day}}

The rule: take *all* versions of the changed ids and rebuild every day they mention.

**Where to store the mark.** In the target, in the same transaction as the data. A mark saved separately can run ahead of the data after a crash.

### Physical cost
Finding changes must be cheap: cluster the source by `loaded_at`, or read the table format's change feed. Rebuilding must be cheap as well, so partition the target by `sold_on`. If late rows touch 300 days each night, the incremental job costs more than the full one. Measure how many days are affected before you decide.

### 60–90 second answer
"I separate two questions: what changed, which is the load time, and where it belongs, which is the sales date. A mark on the sales date loses late data. Adding only the new rows double counts corrections. So I read rows loaded since the last mark, with an overlap for ties and slow transactions, collect the affected days, and rebuild those days completely from the latest versions. If a sale can change its date, I include the old day too. Data and mark are committed together, and a rerun gives the same result. I'd compare with a full refresh weekly, and I'd keep the full refresh as the recovery path."

## Followups
1. Q: How long should the overlap be?
   A: Longer than the longest delay between a row's timestamp and its commit. Measure it: compare the load time with the time the row first appeared. Then add a margin. If the source has a change feed with commit versions, use the version and no overlap is needed.
2. Q: A sale is physically deleted in the source.
   A: No row says so, and an incremental load can't see it. You need a delete event, a soft-delete flag or a regular comparison of keys. If none exists, a rolling full rebuild of recent days is the honest answer.
3. Q: Now the metric is distinct customers per month.
   A: It can't be added up from days. Rebuild the affected month, or store a sketch per day, such as HyperLogLog, and combine them for an approximate number. Say that it's approximate.
4. Q: The formula for revenue changes. What about old days?
   A: The incremental job would mix two definitions in one table. Version the logic, build a second table with a full backfill, compare the two, and switch the view.
5. Q: Why not let a materialized view do this?
   A: If the platform supports your query, do that: it tracks changes for you. Check the limits, since joins, window functions or deletes often force a full refresh, and the bill shows it. Then read the refresh history to see which mode really ran.
6. Q: The nightly run failed for three nights.
   A: The mark hasn't moved, so the next run reads three days of changes, and the result is correct. That's the benefit of storing the mark with the data. I'd only check the amount: many affected days may be better done as a full refresh.

## Cards
- Q: [Definition] In an incremental load, what do load time and event time tell you? | A: Load time finds what changed. Event time says which partition it belongs to.
- Q: [Trap] where sold_on > max(sold_on) in the target. What is lost? | A: Every late row and every correction for days already loaded, forever.
- Q: [Trap] You add the sum of newly loaded rows to the old totals. What breaks? | A: Corrections. The new version is added to the old amount instead of replacing it.
- Q: [Technique] What is the safe unit of incremental work? | A: The affected partition, rebuilt completely from the latest versions.
- Q: [Correctness] Why read with an overlap before the mark? | A: Rows with the same timestamp or from slow transactions can become visible after the mark was taken.
- Q: [Scenario] A sale moves from 3 to 4 March. Which days do you rebuild? | A: Both. Take all versions of the changed id and every day they mention.
- Q: [Recovery] Where do you store the high-water mark? | A: In the target, in the same transaction as the data, so that they can't disagree after a crash.
- Q: [Data quality] How do you know that an incremental table is still right? | A: Compare it regularly with a full refresh, in both directions.
- Q: [Trade-off] When is a full refresh cheaper? | A: When late data touches most partitions, or the table is small.
- Q: [Mechanism] Which source change can't an incremental load see? | A: A physical delete. It needs a delete event, a flag or a comparison of keys.

## References
- [dbt: incremental models](https://docs.getdbt.com/docs/build/incremental-models)
- [Delta Lake: change data feed](https://docs.delta.io/latest/delta-change-data-feed.html)
- [Snowflake: dynamic tables](https://docs.snowflake.com/en/user-guide/dynamic-tables-about)
