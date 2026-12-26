---
id: MOCK-16
title: "Data quality: a test that never fails"
level: Senior to Staff
minutes: 45
summary: Everyone has tests. The interviewer asks which of yours has ever found anything.
---
## Q: Data quality and recovery
You take over a pipeline with 400 tests, all green. Last month there were three wrong reports. What does this tell you, and what do you do first?
### Checks
- The tests check the wrong things
- Takes the three incidents and asks which test would have found them
- Compares with the source instead of only checking form
- Removes tests that can't fail or that nobody reads
- Asks who gets an alarm and what they do
### Probe
300 of them are "column isn't NULL". Are they worthless?
### Probe answer
Not worthless, but cheap. They find a broken export. They don't find a doubled join or half of the data missing. A few that compare sums with the source are worth more.
### Hard
You can only have five tests for a sales table. Which?
### Hard answer
Key is unique. Row count and amount equal the source. Newest record is at most x hours old. Number of rows within the usual range for this weekday. Share of rows without a matching product below a limit.
### Strong
"400 green tests and three wrong reports: they check what's easy and not what goes wrong. For each of the three I write the test that would have found it. Then the five that every important table needs. After that I'd delete: a test which nobody can explain costs trust when it fails."
### Revise
DE-19, SQL-24, PY-15

## Q: Data quality and recovery
Should a failed test stop the pipeline or only warn? Give me a rule that a new colleague can apply.
### Checks
- Depends on the damage: wrong is usually worse than late
- Stop before publishing, so the old state remains visible
- Warnings need a person and a deadline
- Separates single bad rows from a bad batch
- Different for critical and other tables
### Probe
It stops at 04:00, and the report is empty at 08:00. Was that right?
### Probe answer
It shouldn't be empty. It should show yesterday's data with its date. "Write, check, then publish" ensures that the last good state remains.
### Hard
The CFO needs *a* number at 08:00, and the test is red. What do you do?
### Hard answer
Show what the test says: "312 of 90,000 orders have no product, 0.2% of the amount." They decide if it's enough, and it's written beside the number. I don't decide this for them, and I don't hide it.
### Strong
"Three questions. Would somebody make a wrong decision with it? Then stop. Are only single rows affected, below the agreed limit? Quarantine and continue. Does nobody have to do anything? Then it isn't an alarm but a chart. And stopping always means: the last good state stays visible, with its date."
### Revise
DE-19, DE-20, SQL-18

## Q: Advanced SQL correctness
Two systems have the same number of orders and the same total. Prove to me that they're equal, or that they aren't. The table has 200 million rows.
### Checks
- Equal totals can hide differences that cancel out
- Compares by key, not only by totals
- First buckets with count, sum and checksum
- Full join only for buckets that differ
- Same point in time for both sides
### Probe
Why a checksum if you already have count and sum?
### Probe answer
+5 in one row and −5 in another in the same bucket leave count and sum the same. The checksum over key *and* amount changes.
### Hard
In our lab, this clever method was *slower* than a full join, until a hint was added. How can that be?
### Hard answer
Both tables were in the same Spark. The planner didn't know that the list of bad buckets was tiny, and shuffled both large tables for the filter. With a broadcast, it paid off. The method shines above all when the two sides are in different systems.
### Strong
"I divide keys into 20,000 buckets and compare count, sum and checksum per bucket on both sides. Only 20,000 rows travel. Where they differ, I compare single rows and classify: missing, additional, different. And both sides are cut at the same time, or I'll be chasing orders that are only on their way."
### Revise
SQL-24, CASE-14, CASE-25

## Q: Python and pipeline engineering
The source changes "amount" from euros to cents. Name and type stay. Which code notices it on the first morning?
### Checks
- Knows that a schema check doesn't notice
- Compares the distribution with previous days
- A limit that depends on the weekday, or a robust range
- Stops before publishing
- Describes the way with the source: a new field name
### Probe
Your check compares the average with yesterday's. Black Friday comes. What happens?
### Probe answer
Possibly a false alarm. A factor of 100 is far from any Friday. So set limits for "impossible", such as 5 times the median order value, and not for "unusual".
### Hard
Only one of 40 countries changed. The average rises by 3%.
### Hard answer
Not visible in the total. The check has to run per country and per source. Checks need the grain at which errors occur.
### Strong
"I'd calculate the median of the amount per source and day, and compare it with the median of the last 28 days. More than a factor of 3 stops it. The median isn't moved by a few large orders. By country, because a change nearly never hits all at once. And the source gets a rule: a new meaning gets a new name."
### Revise
PY-20, DE-19, PY-12

## Q: Dashboard and communication
You send an alarm to a channel with 60 people, on average 25 times a day. Nobody reacts any more. What do you change this week?
### Checks
- Every alarm needs an owner and an action
- Counts which alarms led to something
- Deletes or combines the rest
- Different ways for "now" and "tomorrow"
- Checks a month later
### Probe
Somebody says: "We'd rather have too many than miss one." Your answer?
### Probe answer
At 25 a day, you've already missed them all. The important one looks like the 24 others. Fewer alarms is what makes sure that one is noticed.
### Hard
You delete 20 of 25 rules, and two weeks later something goes wrong that one of them would have reported. Was it a mistake?
### Hard answer
Ask if anybody would have reacted. The rule fired 80 times without a reaction. If it matters, it comes back, with an owner and a better limit. That's learning and not a failure.
### Strong
"I take the last 30 days: 750 alarms. For each rule: how often did somebody do something? What never led to an action goes or becomes a chart. The rest get a name and a sentence, 'if this comes, do that'. 'Now' goes to the person on call, 'tomorrow' into a list. Target: fewer than two a day, and each is real."
### Revise
DE-20, DE-18
