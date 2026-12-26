---
id: MOCK-17
title: "Orchestration: green runs, wrong numbers"
level: Senior
minutes: 45
summary: Schedules, dependencies, backfills and the difference between "ran" and "is right".
---
## Q: Python and pipeline engineering
A daily job calculates yesterday's sales. In the code it says `date.today() - 1`. The scheduler was down from Friday to Sunday and catches up on Monday. What happens? How do you write it properly?
### Checks
- All three runs calculate Sunday
- Friday and Saturday are missing
- The date comes from the scheduler as a parameter
- Each run writes exactly its own day, replacing it
- Tests with a fixed date
### Probe
How would you have noticed the missing days?
### Probe answer
With a check on completeness: each day in the last 30 has a row and a count within the usual range. The scheduler was green, so it can't tell you.
### Hard
The source only delivers the *current* state, not the one from Friday.
### Hard answer
Then Friday can't be recovered. That's an argument for storing a raw copy each day, independent of the calculation. The gap is marked and not filled with invented data.
### Strong
"The run gets its day as an input and never asks the clock. Run for the 6th calculates the 6th, whether it's executed on the 7th or in a year. It replaces this day completely, so a repeat changes nothing. Then a backfill is the same code with other dates."
### Revise
DE-18, PY-14, SQL-18

## Q: Data quality and recovery
An error was found, and 400 days have to be recalculated. The normal job must keep running. Plan it.
### Checks
- Tests on a few days first and compares old and new
- Limits parallel runs
- Writes to a separate table, then switches
- Order when days depend on each other
- Informs users of what will change and when
### Probe
Why not simply start 400 runs?
### Probe answer
They compete with the daily job for machines, connections and the source. And users see a mixture of old and new days for hours.
### Hard
Each day builds on the closing balance of the day before. Now?
### Hard answer
Then it can't run in parallel. Either in order, or change the calculation: closing balance from all movements in one query. For a backfill, one large query is often better than 400 small ones.
### Strong
"Three days first, among them a month end, and I show the differences to the business. Then into a second table, with four runs at a time and lower priority. At the end I compare day by day, and switch in one step. The old table stays for a month. The message goes out *before*: these numbers will change, by about this much, for this reason."
### Revise
DE-18, SQL-19, DE-13

## Q: Data quality and recovery
Job B starts at 05:00, because A is "always finished by 04:30". One day A takes until 05:20. What happens, and what do you use in place of the time?
### Checks
- B calculates with old or partial data and is green
- B depends on A's data and not on the clock
- Checks that the needed day is complete
- A timeout with an alarm if it doesn't come
- Decides what B does without new data
### Probe
A was successful, but wrote 0 rows, because the source was empty. Does B start?
### Probe answer
With a dependency on A's *status*: yes. With a dependency on the *data*: no. So A checks at its end whether the number of rows is plausible, and fails otherwise.
### Hard
A belongs to another team, in another scheduler.
### Hard answer
Then agree on a signal in the data: a row in a status table, "day X complete, with 90,000 rows". B waits for it. That works across all tools.
### Strong
"A time is a guess. I'd let B wait for the *day*: a marker that A sets as the last step, after its own checks. If it isn't there by 07:00, there's an alarm, and B doesn't run with old data. A successful task only says that no error was thrown."
### Revise
DE-18, DE-19, DE-20

## Q: Execution-plan interpretation and performance
The nightly chain of 60 jobs takes 6 hours and has to be finished by 06:00. The team wants larger machines. What do you look at?
### Checks
- The critical path, not the sum
- Waiting times between jobs, caused by fixed start times
- Jobs that nobody needs
- The longest job on the path, then its plan
- Shows the gain before buying
### Probe
You make one job three times as fast, and the chain ends at the same time. Why?
### Probe answer
It wasn't on the critical path. Something else determines the end. Only what lies on the longest chain counts.
### Hard
You find that 2 of the 6 hours are pure waiting. How does that happen?
### Hard answer
Fixed start times with a safety margin, too few slots, or jobs that wait for a slot which another waiting job holds. Starting by dependency removes most of it, without any new hardware.
### Strong
"I draw the longest chain with start and end times. Usually a good part of it is waiting: start times with a reserve. I replace those with dependencies. Then I take the longest job on *this* chain and look at its plan. And I ask for each job if anyone reads the result. The cheapest job is the one that doesn't run."
### Revise
DE-18, DE-24, SP-05

## Q: Dashboard and communication
At 09:10 the head of sales writes: "The numbers from yesterday are missing!" You see that a job failed at 02:00, and nobody noticed. Write the answer, then tell me what you do.
### Checks
- Answers within minutes, with a time for the next message
- Says what's missing and what's still usable
- No technical details and no blame
- Then repairs and checks
- Afterwards: why did a customer find it before us?
### Probe
You don't know the cause yet. Do you wait with the answer?
### Probe answer
No. "We see it, and will report by 09:45" is an answer. Silence is what makes people angry.
### Hard
At 09:45 you still don't know. What do you write?
### Hard answer
Exactly that, with progress: "The cause isn't clear yet. Monday's numbers are right and can be used. Next message at 10:30." A broken promise about a *message* is worse than a late repair.
### Strong
"'You're right, yesterday is missing, sorry. All days until Monday are correct. We're working on it, and I'll write again by 09:45.' Then I repair, check the total against the source and only then say 'done'. In the afternoon: this table is important, and its alarm went nowhere. From now on, it calls somebody at 02:15."
### Revise
DE-20, BI-01
