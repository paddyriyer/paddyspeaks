---
id: CASE-25
title: Migration: both systems say 210.35, and three rows are wrong
area: Platform modernization
minutes: 75
visual: case25
labs: sql/89_case_migration.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-25/EVIDENCE.md
summary: Move a 15-year-old warehouse to a lakehouse. Proving that the new one is right takes longer than building it.
---
## Phase 1
A bank wants to move its warehouse, 15 years old, to a lakehouse. 1,400 jobs, 6,000 tables, 900 reports. (Invented numbers.) The licence ends in 18 months. The last attempt was stopped after two years: "95% done", and not one report had been switched over.

What do you ask, and what will you do differently?

### Answer
**What went wrong last time?** Probably everything was built first, and then tested. "95% done" meant: 0% used.

| Question | Why |
|---|---|
| Which reports are really opened? | Often half haven't been for a year. Nobody has to move those |
| Which are *required*, by a regulator or for the annual accounts? | These have fixed dates |
| Who can say if a number is right? | Each area needs a person |
| What may be different afterwards? | "Exactly the same" includes all old errors |
| When may nothing be changed? | End of year |
| What does it cost if we aren't ready in 18 months? | An extension of the licence is a plan B |

**My principle:** one area at a time, complete: from the source to the report, tested, switched over, *old one turned off*. The first in 10 weeks. After that, we know our real speed.

**First deliverable: the list.** From query logs: which table is used by whom? I'd bet that a third can be deleted.

**KPIs:** number of reports switched over; number of old jobs *turned off*. Not "jobs migrated".

**Reconciliation is the project itself** and not a phase at the end.

## Phase 2
Design the target and the way there. Then handle this: **the first area needs a customer table which 200 other old jobs also use.** You can't move it alone.

### Answer
**Target:** raw data, unchanged; cleaned and conformed; finished models for reports. Open table format, one catalogue, rights in the catalogue.

**What's *not* copied one to one:** table structures that only existed because of the old database. But not everything is redesigned either. The rule: *first move, with the same results, then improve*. If both happen at once, nobody can say whether a difference is a mistake or an improvement.

**The complication** is the normal case. Shared tables can't be cut out. Three ways:

1. **Old one leads, copy to the new one.** Good at the beginning.
2. **New one leads, copy back to the old one.** The 200 jobs don't notice anything.
3. **Both calculate it.** Never. Two truths that drift apart.

So there's always exactly *one* leading system per table, and the direction is written in a list. The order: customer first with way 1, then when it's right, turn to way 2, then move the 200 users step by step.

**The copy back is temporary** and gets an end date. Otherwise it's still running in five years.

**History:** 15 years of data are moved as they are and compared by year, with sums. They aren't recalculated with new logic, since that would change reports already published.

## Phase 3
Compare the old and the new sales table. The totals agree. Six rows on each side. Write a comparison that finds the real differences and explains the harmless ones.

### Answer
**Rows and sum:**

{{table:89_case_migration:wrong_totals}}

Everything's the same, so done? Row 4 is 4 too high, row 6 is missing, and row 7 exists only in the new one, with exactly 4 less. It cancels out.

**The other extreme: every field must be identical.**

{{table:89_case_migration:wrong_strict}}

*All* are different. This is just as useless, and it's how many projects get stuck. The reasons:
- The new one stores UTC, the old one local time.
- The old database can't tell an empty text from NULL.
- The old one calculated with floating-point numbers.

**So classify each row:**

{{sql:89_case_migration:classified}}

{{table:89_case_migration:classified}}

Four are explained and three aren't. "Explained" is a written rule that the business has agreed to. And real differences are checked *first*, so that an explanation can't hide them.

**Even harmless differences have consequences:**

{{table:89_case_migration:day_shift}}

If somebody groups by day in the new system without converting the time zone, a sale from 00:30 falls into the day before. The report is then wrong, though each row was "explained".

## Phase 4
Write the comparison as a reusable step for 400 tables. How do you treat a moving target: both systems receive new data while you're comparing?

### Answer
{{py:python/cases/rules_3.py:compare}}

**Per table, only a description is needed:** key, columns, type of comparison (exact, amount with a limit, text with empty = NULL, time with offset). The code is the same for all 400.

**A moving target:** compare only what's *finished* in both. For example all rows with a change date up to yesterday, 18:00. Or both take a snapshot at the same agreed point. Without this, you'll find thousands of differences every day that are gone an hour later, and after a week nobody looks any more.

**In stages, from cheap to exact:**
1. Rows and sums per day. Most days agree.
2. Checksums per bucket for the days that don't (CASE-14).
3. Rows, only for bad buckets.

**Each finding is stored** with date, table and class. The curve of unexplained rows over time shows whether a table is ready.

**Rounding:** a limit of half a cent *per row*. But also check the *sum*: a million times 0.4 cents is 4,000 euros. If the sum drifts, it isn't rounding, but a rule.

**Parallel run:** both systems run for at least one month end, better two. Month ends have special cases.

## Phase 5
An old database function calculates a fee. The team copied it line by line into Python and calls it for each row. It's correct, but slow. There are 300 such functions. What do you recommend?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Function copied as Python | {{CASE-25:1_function_copied_as_python:median}} | {{CASE-25:1_function_copied_as_python:task_s}} | {{CASE-25:1_function_copied_as_python:input_bytes}} | {{CASE-25:1_function_copied_as_python:shuffle_write}} |
| Written as SQL | {{CASE-25:2_written_as_sql:median}} | {{CASE-25:2_written_as_sql:task_s}} | {{CASE-25:2_written_as_sql:input_bytes}} | {{CASE-25:2_written_as_sql:shuffle_write}} |

**Why slow:** for each row, values are converted, sent to a Python process, calculated and sent back. In addition, Spark can't look into the function: no filter can be moved past it, and no part of it can be compiled together with the rest.

As SQL (`CASE WHEN …`), it's part of the plan. Between three and four times as fast here, with a tiny function. If data has to be sent to Python anyway, use a vectorised version that takes whole blocks.

**But I wouldn't rewrite all 300.** Measure first:
- 200 are probably called for a few thousand rows. Copy, test, done.
- 60 aren't used any more.
- 40 run over large tables. Those are worth it.

**The copied version is useful all the same:** it's the reference. The new SQL version is compared with it on millions of rows, including NULL, empty text, negative and very large amounts. Both must agree.

**Watch out for details:** rounding of 0.5, integer division with negative numbers, sorting of NULLs, comparison of text with trailing spaces. Databases differ in all of these, and none gives an error.

## Phase 6
Design the page on which the steering committee follows the migration. Last time, everything was "green" until the project was stopped.

### Answer
**A burn-down chart of old things:** reports and jobs still on the old system. It only falls if something is *turned off*. That can't be painted green.

**One row per area:**

| Area | Built | Compared, unexplained rows | Switched over | Old one off |
|---|---|---|---|---|
| Payments | yes | 0 for 30 days | 1 March | 1 April |
| Credit | yes | 212, falling | | |
| Risk | begun | | | |

**Three more things:**
- *Forecast from the actual speed*, not from the plan. "At this speed: finished in 23 months. The licence ends in 18."
- *Decisions needed*, with a name and a date.
- *Costs of both systems.* For as long as both run, it's more expensive. That's the reason to turn things off.

**No percentages of "done".** If the last 5% are the regulator's reports, they're half of the work.

For the users: a list of what's different after the switch, with an example. "Times are now in your local time zone. Report 14 shows 0.3% less, because an old error was corrected."

## Phase 7
Switchover weekend. On Sunday at 15:00, the risk report in the new system differs by 0.8% from the old one. It must be with the regulator on Monday at 08:00. What do you decide?

### Answer
1. **The decision point was fixed in advance:** Sunday, 16:00: go or back. That was agreed on Friday, with names. So now there's an hour, and no argument about who decides.
2. **In this hour: is it explained?** Which portfolio, which class of difference? If it's a known one (such as a corrected error) and the business has confirmed it: go.
3. **If it isn't explained by 16:00: back.** The old system has run in parallel and has all the data. The report comes from there. That isn't a failure; it's what the parallel run is for.
4. **What must not happen:** "It's only 0.8%, we'll correct it later." In a report to a regulator, an unexplained difference is an error.
5. **Way back:** tested *before*, with a time: 40 minutes. A way back that hasn't been tried is a hope.
6. **On Monday:** search in peace. Likely: a time zone at the month end, a table that was copied before the last correction, or rounding before instead of after adding up.
7. **Afterwards:** why was it only found on Sunday? The comparison for this report should have been at 0 for two weeks before. If not, it shouldn't have been scheduled.

**Point of no return:** as soon as the new system writes data that the old one doesn't have, going back becomes difficult. So the copy back stays on until all is confirmed.

## Phase 8
Defend it. "Why not one big weekend, then it's over? Why not simply extend the licence? And AI can translate the code now, can't it?"

### Answer
- **A big weekend:** possible for a small system. With 1,400 jobs, one of them will go wrong, and then all must go back. In pieces, one goes back.
- **Extending the licence:** a real option, and I'd calculate it honestly. If the old system does what's needed and only the price is annoying, negotiate. A migration that has been prepared is the best argument in the negotiation.
- **AI for translating code:** yes, it saves a lot of work, and I'd use it. But translating was never the bottleneck. *Proving* that the result is right was. With the comparison in place, generated code can be tested like any other. Without it, it's just faster to be unsure.
- **Same or better?** First the same, then better. Exceptions are errors that are known and agreed.
- **Limits:** the comparison shows whether the new one equals the old one, not whether the old one was right.
- **Team:** those who know the old system are the most important people in the project. They must have a place in the new one, or they'll leave in the middle of it, along with the knowledge.
- **When would I stop?** If after two areas the real speed means three times the time. Then change the scope, openly.

## Cards
- Q: [Trap] Old and new have the same number of rows and the same sum. Are they equal? | A: Not necessarily. A missing row and an extra row can cancel out with a wrong amount.
- Q: [Method] Every row differs in a strict comparison. What do you do? | A: Classify: explained differences by agreed rules, and real ones. Check for the real ones first.
- Q: [Migration] A table is needed in both systems. Which rule applies? | A: Exactly one leads, and the other gets a copy. Never calculate it in both.
- Q: [Progress] Which number shows honest progress of a migration? | A: Old jobs and reports that have been turned off.
- Q: [Performance] A database function was copied as a Python UDF. Why is it slow? | A: Each row is sent to a Python process, and Spark can't optimise inside it.
- Q: [Cutover] What has to be fixed before the switchover weekend? | A: The time of the decision, who decides, and a tested way back.
- Q: [Comparison] Both systems receive new data all the time. How do you compare them? | A: Only up to an agreed point that's finished in both.

## References
- [Martin Fowler: strangler fig application](https://martinfowler.com/bliki/StranglerFigApplication.html)
- [Spark: Python UDFs and Arrow](https://spark.apache.org/docs/latest/api/python/tutorial/sql/arrow_pandas.html)
- [Delta Lake: documentation](https://docs.delta.io/latest/index.html)
