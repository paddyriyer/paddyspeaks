---
id: WS-05
title: What if it fails here?
kind: Design
minutes: 20
summary: Walk through a pipeline step by step, and pull the plug at every one of them.
---
**How to use it:** draw the pipeline first. Then go through it from left to right and stop it in your mind after each step.

[field: Pipeline | Date]
### Draw it
[box: 45]
### Pull the plug
[grid: It stops after | What readers see | What a restart does | Lost or doubled? | Repair ; 6]
### What may arrive wrong
[grid: Problem | How I notice | What happens to these rows ; 6 : Twice / Late / In the wrong order / Broken / Not at all / Same name, new meaning]
### The promise
Delivery is [blank]. The effect happens once within [blank], because [blank]. Outside of that I promise [blank].
### Check yourself
- [ ] Every write can be repeated without harm
- [ ] The checkpoint is stored with the result, or after it with a key
- [ ] Nobody sees a half-finished result
- [ ] Rows read = written + rejected
- [ ] A backfill uses the same code with other dates
- [ ] Every alarm has a name and an action
