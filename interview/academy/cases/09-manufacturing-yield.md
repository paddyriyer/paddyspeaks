---
id: CASE-09
title: Manufacturing: 57% or 80%? The yield depends on what you count
area: Manufacturing
minutes: 75
visual: case09
labs: sql/82_case_manufacturing.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-09/EVIDENCE.md
summary: Repaired units are tested again. Count tests, units or first attempts, and you get three different factories.
---
## Phase 1
A factory builds control units in several stations. After each station, the unit is tested. If it fails, it's repaired and tested again, or scrapped. The plant manager reports a yield of 98%. The controller calculates that a fifth of all work goes into repairs. Both use the same test data.

What do you ask, and which measures do you define?

### Answer
**The two of them count different things.** The manager counts what's good *in the end*. The controller sees what it took.

| Measure | Question it answers |
|---|---|
| **Final yield** | How many units are good in the end? |
| **First-pass yield** | How many were good at the first attempt? |
| **Clean yield of the line** | How many went through all stations without a repair? |
| **Rework rate** | How many attempts per unit? |
| **Scrap** | What was thrown away, and what had it cost by then? |

**Questions:**
- Is a unit that's still in repair good, bad, or open?
- Does the test measure correctly? A failed test followed by a pass *without* a repair points to the tester.
- How are units identified: serial number, or only the batch?
- By which day does a unit count: first test, last test, or completion?

**Volumes:** 1 million units a month, 5 tests each. **Freshness:** 15 minutes for the shift leader, daily for management.

**History:** at least as long as product liability, often ten years or more.

**Reconciliation:** started = finished + scrapped + still in the factory. For each day.

## Phase 2
Design the model. Then handle this: **a customer returns a unit with a burnt capacitor. Which other units contain capacitors from the same delivery?**

### Answer
| Table | One row is | Type |
|---|---|---|
| `fact_test` | one test of one unit at one station | Transaction, with attempt number |
| `fact_unit_station` | one unit at one station | Derived: first result, final result, attempts |
| `fact_unit` | one unit | Accumulating: started, finished, scrapped, cost |
| `fact_defect` | one defect found in one test | A test can have several |
| `bridge_component` | which component batch went into which unit, and when | For tracing |
| `dim_station`, `dim_product`, `dim_batch`, `dim_shift` | | |

**The complication** doesn't fit into any star with "units" in the middle. It needs the **bridge**: component batch → unit. And since components contain components, it has several levels. The question goes in both directions: from the returned unit to the batch, and from the batch to all units. The second is a recall.

**It must be recorded at assembly.** A unit whose batch wasn't scanned can't be excluded later, so it counts as affected. Missing data makes a recall larger.

**Repairs** can exchange a component. So the bridge has "from" and "to": installed, removed.

Counts of units, tests and defects can be added. Yields can't. Multiply yields of stations only if they're independent of each other, which they often aren't.

## Phase 3
Write yield per station and for the line. Five units; U2 was repaired once, U3 twice, U4 was scrapped at the first station. Show first how 57% comes about.

### Answer
**Counting tests:**

{{table:82_case_manufacturing:wrong_tests}}

A unit that's repaired three times is counted three times. The more somebody tries to save a unit, the worse this number gets. It isn't a yield, but the share of passed tests.

**One row per unit and station first:**

{{sql:82_case_manufacturing:station_yield}}

{{table:82_case_manufacturing:station_yield}}

Note the second station: 4 units and not 5. U4 never got there. It must not count as bad *there*.

**The whole line:**

{{table:82_case_manufacturing:line_yield}}

80% finished, and only 40% without any repair. The first number is what the customer sees, and the second is what the factory pays for.

**Another trap: joining tests with defects.**

{{table:82_case_manufacturing:wrong_defect_join}}

There were 13 tests. One had two defects, so it's there twice. Count defects by themselves:

{{table:82_case_manufacturing:defects}}

"Solder" was found twice, but at the same unit. For finding causes, *units* matter more than *findings*.

## Phase 4
Test stations send results over an unstable network. They arrive late, twice, and sometimes one is missing: attempt 1 and 3 are there, 2 isn't. Write the step per unit.

### Answer
{{py:python/cases/rules_3.py:unit_result}}

**The gap is reported.** If attempt 3 exists and only two rows are there, one is missing. If attempt 1 is missing, `first_ok` is empty and **not** false. Empty means "unknown", and the first-pass yield leaves it out and says how many there were.

**Where does the attempt number come from?** From the station, not from our counting. If we numbered rows by arrival, a missing test would shift all later ones, and a repeated one would be a new attempt.

**Time:** station clocks differ by minutes. So order by attempt and not by time. Time is used for the shift.

**Checks:** result is true or false, attempt at least 1. A unit that was tested at station 2 without a result from station 1 is reported.

**Offline operation:** the station must continue without a network. It stores results locally and sends them later, with a fixed id. A test result must never be a reason for stopping the line, so there's no waiting for our system.

## Phase 5
For 5 million tests, the job finds the first and last result per unit with two `row_number()` windows and a join. Make it simpler and quicker. What changes in the plan?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Two row numbers and a join | {{CASE-09:1_two_row_numbers:median}} | {{CASE-09:1_two_row_numbers:task_s}} | {{CASE-09:1_two_row_numbers:input_bytes}} | {{CASE-09:1_two_row_numbers:shuffle_write}} |
| min_by and max_by | {{CASE-09:2_min_by_and_max_by:median}} | {{CASE-09:2_min_by_and_max_by:task_s}} | {{CASE-09:2_min_by_and_max_by:input_bytes}} | {{CASE-09:2_min_by_and_max_by:shuffle_write}} |

**First version:** the table is read twice, sorted twice, once ascending and once descending, and then joined. Each unit's rows are only needed for two values.

**Second version:** `min_by(passed, attempt)` keeps the result with the smallest attempt while reading. One pass, no sort, no join. Partial results are combined before the shuffle.

It's twice as fast here. With wider rows, the gain would be larger, because the window carries all columns that are needed later.

**When row_number() is right:** if you need the *whole* row, with ten columns. Then either a struct, `max_by(struct(…), attempt)`, or the window.

**A trap:** if attempts are equal, both versions choose any row, and perhaps a different one each time. Here the attempt is unique per unit and station, and a test checks it. Without this guarantee, add a second criterion.

And NULL: `max_by` returns the result of the highest attempt, even if that result is NULL. That's right here. It means "tested, but the result is unknown".

## Phase 6
Design two views: a screen in the hall for the shift leader, and a page for the plant manager, who has reported 98% so far.

### Answer
**In the hall, readable from ten metres:**
- First-pass yield per station for the last hour, against the usual
- The station with the largest fall, in red
- The three most frequent defects of this shift, by units

Not final yield: it hides a problem until repairs can't keep up.

**Plant manager:** both yields side by side, with the difference as *cost of repairs* in euros. The 98% stay; they're right. Beside them it says "62% without repair". Then a chart by station: where do repairs arise? And the scrap by how far the unit had come. A unit scrapped at the last station has cost ten times as much.

**A Pareto chart** of defects: usually, three causes make up most of it.

**Uncertainty:** 5 failures of 20 isn't yet a trend. A control chart with limits shows if it's more than chance. It keeps people from changing the machine after each bad hour.

## Phase 7
Since 06:00, the first-pass yield of station 4 has been 30% instead of 92%. Production wants to stop the line. The machine operators say that nothing has changed. What do you check?

### Answer
1. **Is it the product, or the measurement?** The key question. Look at repeated tests: do failed units pass at the second attempt *without a repair*? Then it's the tester.
2. **Take five failed units** to another test station, or test a unit that's known to be good. Ten minutes, and better than any query.
3. **What changed at 06:00?** Shift change, new component batch, software update, calibration. Compare by batch: if only units with batch B are affected, it's the material.
4. **Is it our data?** Are there attempts without attempt 1? If the station restarted, it may have begun to count at 1 again.
5. **Recommendation:** hold back units from station 4 since 06:00, and let the other stations continue. That's reversible. Stopping everything is expensive, and shipping them is worse.
6. **If it was the tester:** mark its results since 06:00 as invalid, test again, and keep the old ones in the data.
7. **Prevent:** test a reference unit at each start of a shift. An alarm if the *retest pass rate without repair* rises. And store the tester's software version in each result.

## Phase 8
Defend it. "We have a manufacturing system with reports. Why more? Can't AI predict which unit will fail? And why do you want to keep each test for ten years?"

### Answer
- **The manufacturing system** controls the line, and stays. It knows its own plant. Comparing plants, suppliers and *customer returns* needs data from several systems.
- **Prediction:** possible once the basics are right. But first-pass results are the label for learning. If the model learns from "final result", it learns that nearly everything is good. And it must run at the station, in seconds.
- **Ten years:** for recalls. If we can say *which* 800 units contain the batch, we recall 800 and not 80,000. A few gigabytes a year are cheap insurance.
- **Raw measurement curves** are another matter: terabytes. Keep them for 90 days, and those of failed units for longer.
- **Limits:** data shows *where* it fails, seldom *why*. The engineer at the station does that.
- **Targets:** if first-pass yield decides on bonuses, people test "unofficially" first and record only the second attempt. Use it for improvement and not for judging people.
- **Real time:** 15 minutes are enough. The station itself reacts to one bad unit in seconds.

## Cards
- Q: [Definition] First-pass yield or final yield? | A: Good at the first attempt; good in the end after repairs.
- Q: [Trap] Passed tests divided by all tests. Is that the yield? | A: No. Repaired units count several times. Make one row per unit and station first.
- Q: [Correctness] A unit is scrapped at station 1. Does it count at station 2? | A: No. It never got there, so it isn't in that denominator.
- Q: [Data gap] Attempts 2 and 3 are there, 1 is missing. What's the first-pass result? | A: Unknown, not failed. Report how many are unknown.
- Q: [Performance] First and last value per group: which functions avoid two sorts and a join? | A: min_by and max_by.
- Q: [Model] Which table does a recall need? | A: A bridge from component batch to unit, with installed and removed dates.
- Q: [Incident] Yield collapses at one station. The first question? | A: Is it the product or the tester? Test a unit that's known to be good.

## References
- [Control chart (Wikipedia)](https://en.wikipedia.org/wiki/Control_chart)
- [First-pass yield (Wikipedia)](https://en.wikipedia.org/wiki/First-pass_yield)
- [Spark: aggregate functions, min_by and max_by](https://spark.apache.org/docs/latest/sql-ref-functions-builtin.html#aggregate-functions)
