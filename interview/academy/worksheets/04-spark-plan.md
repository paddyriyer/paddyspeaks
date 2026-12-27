---
id: WS-04
title: Reading a Spark plan
kind: During a performance round
minutes: 15
summary: From the symptom to one cause and one change, with a number that proves it.
---
**How to use it:** take a plan from an SP module, a case or your own job. Fill in the numbers before you name a cause.

[field: Job | Spark version | Date]
### What I see
[grid: Stage | Tasks | Median time | Longest task | Read | Shuffle | Spill ; 5]
### The plan, from the scan upwards
[grid: Step | What it tells me ; 6 : Scan: files, partitions, columns / Pushed filters / Joins: type and side / Exchanges: how many, on which key / Rows out of each step / Python or row-by-row functions]
### One cause
The longest time is in [blank], because [blank]. If that's true, I should also see [blank].
### Not the cause
I ruled out [blank], because [blank].
### One change
[grid: Change | Expected effect | Before | After | Result identical? ; 2]
### Check yourself
- [ ] I compared the longest task with the median before I said "skew"
- [ ] I know what the hot key *is*
- [ ] I changed one thing at a time
- [ ] A larger cluster is my last proposal and has a price
- [ ] The two results were compared, not only the run times
