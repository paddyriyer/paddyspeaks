---
id: WS-03
title: SQL pre-flight check
kind: During an SQL round
minutes: 10
summary: What to say before you write, and what to test before you say "done".
---
**How to use it:** print it and keep it next to you while you practise. After ten queries you won't need it any more.

[field: Question | Date]
### Before writing
One row of the result is [blank]. I expect about [blank] rows.
[grid: Table | One row is | Key is unique? | Can be missing or NULL ; 4]
### The query, in steps
[lines: 9]
### Test it with six awkward rows
[grid: Case | A row that shows it | Expected | Result ; 6 : Duplicate / NULL in the key / Two equal timestamps / No partner in the join / Late or corrected row / Empty input]
### Check yourself
- [ ] Row count and total are unchanged after each join
- [ ] No `distinct` that hides a problem I can't explain
- [ ] `not exists` and not `not in` where NULLs are possible
- [ ] The order in each window is complete, and I named the frame
- [ ] Dates are half-open: from included, to excluded
- [ ] Filters on the right side of a left join are in `on` and not in `where`
- [ ] Division by zero is handled
### If it's slow
I'd look first at [blank], because [blank]. I'd prove the improvement with [blank].
