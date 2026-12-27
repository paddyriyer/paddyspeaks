---
id: WS-07
title: System design in 45 minutes
kind: During a design round
minutes: 45
summary: One sheet with a time for each part, so that failure and cost don't get lost at the end.
---
**How to use it:** practise with a real timer. If a part takes longer, stop anyway. Finding out where you lose time is the purpose.

[field: System | Date]
### 0 to 8 minutes: what for?
[grid: Who uses it | How fresh | How exact | What does an error cost? ; 3]
### 8 to 12 minutes: size
[grid: Events a second (average, peak) | GB a day | Years kept | Readers at once ; 1]
### 12 to 25 minutes: the design
[box: 60]
### 25 to 32 minutes: two decisions and what I gave up
[grid: Decision | Alternative | Why not | When I'd change my mind ; 2]
### 32 to 40 minutes: it breaks
[grid: What fails | How we notice | What users see | How it recovers ; 3]
### 40 to 45 minutes: cost, people, first step
Largest cost: [blank]. Who runs it: [blank]. What I'd build in the first two weeks: [blank].
### Check yourself
- [ ] I named a simpler design and said when it would be enough
- [ ] Every component has a reason that comes from the requirements
- [ ] I talked about failure without being asked
- [ ] I said which numbers were assumed
