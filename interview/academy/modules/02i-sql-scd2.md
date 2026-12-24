---
id: SQL-11
title: Type 2 dimensions in SQL: one change needs two writes
area: Analytical SQL
minutes: 50
visual: sql11
labs: sql/15_scd2.sql
evidence: EXECUTED on DuckDB (one engine; other engines from their documentation)
summary: One MERGE can close the old row or insert the new one, not both. Then a change arrives late, and appending is no longer enough.
---
## Candidate
`dim_customer` keeps history: `customer_id, region, valid_from, valid_to, deleted`. The current row has `valid_to = 9999-12-31`. Three customers exist: C1 West, C2 North and C3 South, all from 1 January.

On 10 March these changes arrive:

| Customer | Region | Seq | Operation |
|---|---|---:|---|
| C1 | East | 10 | update |
| C2 | North | 11 | update |
| C3 | | 12 | delete |
| C4 | West | 13 | insert |
| C4 | East | 14 | update |

Load them. Then run your load a second time. After that I'll give you a change for C1 that happened on **15 February**.

## Learn
### What a Type 2 row promises
- Exactly one row per customer is valid at any moment.
- Intervals are half-open: `valid_from <= t < valid_to`. The end of one row is the start of the next.
- History isn't changed, except when we learn that it was wrong.

### Why one simple MERGE fails
For each source row, MERGE takes **one** action. C1 needs two: close the West row and insert an East row. So the source must contain C1 twice: once with a key that matches, and once with a key that never matches.

### Not every message is a change
C2 "changed" from North to North. A new version for that makes the table grow and cuts the history into pieces that mean nothing. Compare the tracked columns, and compare them with `is distinct from`, because NULL = NULL isn't true.

## Trap
One MERGE that closes the match and inserts what doesn't match:

{{table:15_scd2:wrong_single_merge}}

C1, C2 and C3 are closed, and nothing replaces them. Three customers have no current row, so an inner join to the current dimension loses their sales. C2 is the worst: nothing had changed.

## Solution
**1. Prepare the source.** One row per customer and day, and a second copy with an empty key for each real change:

{{sql:15_scd2:staged}}

{{table:15_scd2:staged}}

**2. One MERGE.** Rows with a key close the old version. Rows without one are inserted:

{{sql:15_scd2:type2}}

{{table:15_scd2:type2}}

C2 is untouched. C3 has a row that says "deleted from 10 March", so old sales still find the South row. C4 starts as East: two changes on the same day become one, because our grain is a day.

**3. Run it again.** The table still has {{cell:15_scd2:rerun_staged:0:0}} rows and no empty intervals, because an unchanged region creates no copy.

**4. The late change.** C1 was in North from 15 February. Now a row in the *middle* must be split, and the MERGE above only looks at current rows. The simplest correct way is to rebuild that customer from all their changes:

{{sql:15_scd2:late_change}}

{{table:15_scd2:late_change}}

**5. Four assertions** after every load: overlaps, gaps, customers with more than one current row, and empty intervals. All must be 0.

### Physical cost
The MERGE joins the changes with the current rows. Cluster the table so that current rows lie together, and most history files are never opened. A late change means rebuilding only the customers affected: delete and insert their rows in one transaction.

### 60–90 second answer
"A Type 2 change needs two writes: close the old row and insert the new one. A MERGE does one action per source row, so I double the changed rows: one copy with the key, which closes, and one with a NULL key, which inserts. Before that I reduce the source to the last change per customer and day, and remove rows where nothing tracked has changed. Deletes close the row and leave a deleted version. A second run changes nothing. For late changes, I rebuild the affected customers from the change history, since the interval in the middle has to be split. After each load I test overlaps, gaps, and that every customer has at most one current row."

## Followups
1. Q: Facts from 20 February already point to C1's West row by a surrogate key. What now?
   A: After the correction, West ended on 15 February, so those facts belong to the North row. Find facts of the affected customers with a date in the changed interval and look the key up again. That's the price of surrogate keys. Some teams store the natural key too, for exactly this.
2. Q: You get only a full snapshot every day, no change feed.
   A: Compare today's snapshot with the current rows. New keys are inserts, different values are updates, and missing keys are deletes. But first check that the snapshot is complete: half a file looks like a mass delete. I'd stop the load if the row count falls more than usual.
3. Q: Which columns should create a new version?
   A: Only those where history changes a report, such as region or segment. A corrected spelling is an overwrite, Type 1. A column that changes daily, like a score, doesn't belong here: it creates a row per customer per day. Put it in its own small dimension or in a fact.
4. Q: Why 9999-12-31 and not NULL for the current row?
   A: The range condition then works without a special case, and file statistics can use it for skipping. NULL is more honest, but each query needs an extra OR. Choose one and test for it. Never mix them.
5. Q: Several changes a day matter to us now.
   A: Then the grain is a timestamp, not a day, and the source must keep all changes. My staging step takes only the last per day, so it must change. A MERGE can close only the current row, so with several new versions per customer I'd use the rebuild with `lead()`.
6. Q: Must the fact join use `valid_from` and `valid_to` each time?
   A: Look the version up once while loading the fact, and store the surrogate key. Queries then use a plain equality join, which is faster and can't be written wrongly. Join on dates only during loading and for corrections.

## Cards
- Q: [Mechanism] Why can't a plain MERGE load a Type 2 change? | A: It takes one action per source row, but a change needs two: close the old row and insert the new one.
- Q: [Technique] How do you make one MERGE do both? | A: Put each changed row in the source twice: once with its key, which closes, and once with a NULL key, which inserts.
- Q: [Correctness] Which four checks belong after every Type 2 load? | A: No overlaps, no gaps, at most one current row per key, no empty intervals.
- Q: [Trap] A change message has the same values as the current row. What should happen? | A: Nothing. A new version would add rows without meaning.
- Q: [Syntax] How do you compare tracked columns that can be NULL? | A: With IS DISTINCT FROM. A plain <> returns unknown when one side is NULL.
- Q: [Scenario] A change arrives dated three weeks ago. What must the load do? | A: Split an interval in the middle. Rebuild that key from all its changes.
- Q: [Recovery] After a late correction, which facts need work? | A: Facts of that key dated inside the changed interval. Their surrogate key must be looked up again.
- Q: [Data quality] A daily snapshot has half its usual rows. Load it? | A: No. Missing rows look like deletes. Check completeness before comparing.
- Q: [Modeling] Which attributes should not be Type 2? | A: Those where history changes no report, and those that change daily.
- Q: [Definition] What does a half-open interval prevent? | A: A moment at a boundary matching two versions. The end of one row is the start of the next.

## References
- [Delta Lake: Type 2 with MERGE](https://docs.delta.io/latest/delta-update.html)
- [dbt: snapshots](https://docs.getdbt.com/docs/build/snapshots)
- [Kimball Group: Type 2](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/type-2/)
