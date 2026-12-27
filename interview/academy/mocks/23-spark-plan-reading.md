---
id: MOCK-23
title: Spark plans under time pressure
level: Senior
minutes: 45
summary: Five measurements from executed labs. Two minutes each: what happened, why, and what would you change?
---
## Q: Execution-plan interpretation and performance
Two versions give the same result. The first writes {{CASE-20:1_join_lines_then_remove_copies:shuffle_write}} MB of shuffle, the second {{CASE-20:2_same_grain_first:shuffle_write}} MB. The first has a `Window` above a `SortMergeJoin` or broadcast join. The task: budget per month against 5 million ledger lines. What did the author of the first one do?
### Checks
- Joined the budget to each line and removed copies afterwards
- Recognised row_number() = 1 as a repair
- Aggregate to the shared grain first
- Partial aggregation before the shuffle explains the small number
- Named the risk with later filters
### Probe
Why is the second shuffle so small?
### Probe answer
Each task first adds up its lines per department and month. At most 4,800 rows leave each task, and not more than a million.
### Hard
The author says: "It's right, and 2 seconds don't matter." When does it become wrong?
### Hard answer
As soon as somebody filters after the numbering. If line 1 is filtered out, the budget is gone. A structure that creates copies and hides them breaks with the next change.
### Strong
"The window numbers the copies which the join created, so that the budget is only counted once. That's a repair of a wrong grain. I add up the ledger per department and month and then join 4,800 rows to 4,800 rows. Less shuffle, but above all nothing left that has to be hidden."
### Revise
CASE-20, DE-04, SQL-03

## Q: Execution-plan interpretation and performance
One row per sensor and minute takes {{CASE-22:1_one_row_per_minute:median}} seconds, with only {{CASE-22:1_one_row_per_minute:shuffle_write}} MB of shuffle. The other version takes {{CASE-22:2_time_until_the_next_reading:median}} seconds, with *more* shuffle: {{CASE-22:2_time_until_the_next_reading:shuffle_write}} MB. Doesn't that contradict everything one learns about shuffle?
### Checks
- Shuffle isn't always the bottleneck
- 50 million rows are generated and pass through a window
- Looks at rows per operator and task time
- Explains the duration-based alternative
- Knows where the generated rows appear in the plan
### Probe
Where in the plan would you see the 50 million?
### Probe answer
In `Generate`: "number of output rows". If a small table comes out of the scan and a hundred times as much out of the next node, that's the place.
### Hard
When would you accept the grid of minutes all the same?
### Hard answer
If several sensors have to be compared minute by minute, or a model needs equal steps. Then as coarse as possible, for a short period, and as the last step.
### Strong
"Shuffle is one possible cost. Here it's the number of rows: 500,000 readings become 50 million, and each goes through sort and window. The second version asks for each reading how long it was valid, with `lead()`. It moves a few megabytes and processes a hundredth of the rows. I look at rows and task time first, and don't follow a rule of thumb."
### Revise
CASE-22, DE-02, DE-03

## Q: Execution-plan interpretation and performance
A left join has 60% NULL in the key. One task runs longer than the others. Somebody proposes salting. You have this measurement: with NULLs in the join {{CASE-21:1_untagged_lines_in_the_join:shuffle_write}} MB of shuffle, around the join {{CASE-21:2_untagged_lines_around_the_join:shuffle_write}} MB.
### Checks
- NULLs never find a partner but are shuffled
- All in one partition
- Split: NULLs past the join with UNION ALL
- Why salting is unnecessary here
- What an inner join would do
### Probe
Why not simply filter the NULLs out?
### Probe answer
With a left join they belong in the result. Here they're more than half of the bill. Filtering makes it fast and wrong.
### Hard
The time only fell from {{CASE-21:1_untagged_lines_in_the_join:median}} to {{CASE-21:2_untagged_lines_around_the_join:median}} seconds. Why not more?
### Hard answer
The table is now read twice, with a wide text column, and that costs. In a cluster, where shuffle crosses the network, I'd expect a larger difference. I'd measure it there before promising anything.
### Strong
"Before salting, I ask what the hot key *is*. Here it's NULL, and that never matches. So these rows don't have to be joined at all. I split the query and put both parts together again. Salting would distribute the useless work evenly, and copy the other side. If the owner table is small enough, a broadcast solves it more simply."
### Revise
CASE-21, DE-06, SP-01

## Q: Execution-plan interpretation and performance
You see `BroadcastNestedLoopJoin` in a plan, with {{CASE-23:2_one_query_with_all_months:rows_BroadcastNestedLoopJoin}} output rows. A colleague wants to "get rid of it at any price". It takes {{CASE-23:2_one_query_with_all_months:median}} seconds. The alternative without it takes {{CASE-23:1_one_query_per_month:median}}.
### Checks
- The name alone is no reason
- One side has only 24 rows
- The alternative reads the table 24 times
- Rows are aggregated directly afterwards
- Says when it becomes dangerous
### Probe
When does this node become dangerous?
### Probe answer
When both sides are large, or grow. A million times 24 is fine; a million times 100,000 isn't. And when it's there because an equality is missing by mistake.
### Hard
Now it's 3,650 days and not 24 months. Still good?
### Hard answer
3 million × 3,650 are 11 billion comparisons. No. Then turn jobs into changes: +1 at the start, −1 at the end, add per day, running total. No range join at all.
### Strong
"I look at the size of the smaller side. With 24 month ends, each row is tested 24 times, in memory, and counted right away. The 'clean' version has 24 scans and is several times slower. A rule such as 'never a nested loop' saves thinking and costs time here. For daily data over ten years, I'd choose a different method."
### Revise
CASE-23, DE-05, SQL-14

## Q: Execution-plan interpretation and performance
Finally, a trap. A colleague replaced a join by a bitmap per player. Simple join: {{CASE-11:1_join_all_events_per_day_n:median}} seconds. Bitmap: {{CASE-11:2_one_bitmap_per_player:median}}. They say: "On production it'll be faster." How do you decide?
### Checks
- The difference is small and not in the bitmap's favour
- Explains why: the join filters while reading
- The bitmap shuffles all events
- Asks for a measurement with production size
- Names the case in which it pays off: stored and reused
### Probe
What would have to change for the bitmap to win?
### Probe answer
It's calculated once a day and stored, and then answers many questions. Or there are so many players that their table can't be broadcast any more.
### Hard
They've worked on it for a week. How do you say no?
### Hard answer
"The idea is good, the place isn't. Let's store it as a table, then all retention questions become quick." If nobody needs that, I'd thank them for the measurement, because it saved us from introducing it.
### Strong
"As it is, I'd take the simple join: just as fast, and everybody can read it. The table of players is small and is broadcast, so most events drop out while being read. The bitmap has to bring all events together per player first. I'd ask for a measurement on a tenth of production before we believe in 'later'. Clever isn't an argument, and a number is."
### Revise
CASE-11, DE-08, DE-02
