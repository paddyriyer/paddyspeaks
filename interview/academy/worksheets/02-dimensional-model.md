---
id: WS-02
title: Dimensional model on one sheet
kind: Design
minutes: 25
summary: Bus matrix, facts, history and the change that breaks your first design.
---
**How to use it:** fill in the matrix first. A tick means the *same* dimension with the same keys and meaning, not one with the same name.

[field: Business | Date]
### Bus matrix
[grid: Process | One row is | Date | Customer | Product | Place |   |   ; 5]
### Facts
[grid: Fact | Type (event, snapshot, process) | Key | Measures | Additive? ; 4]
### Dimensions and history
[grid: Dimension | Business key | Attribute that changes | Overwrite, new version or both? | Who needs the past? ; 4]
### Many to many
Between [blank] and [blank]. The weight is [blank], and the total stays right because [blank].
### The interviewer changes the business. What breaks?
[grid: Change | Tables affected | History recalculated? ; 3]
### Check yourself
- [ ] No fact mixes two grains
- [ ] Facts meet through shared dimensions and are never joined directly
- [ ] Balances aren't added over time
- [ ] Unknown and late members have a row of their own
- [ ] I can say how each total is compared with the source
