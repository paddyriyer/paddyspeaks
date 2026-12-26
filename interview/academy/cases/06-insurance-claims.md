---
id: CASE-06
title: Insurance: the reserve isn't a payment
area: Insurance
minutes: 75
visual: case06
labs: sql/71_case_insurance.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-06/EVIDENCE.md
summary: A reserve says what a claim may still cost. Added up over its changes, it becomes fiction. Build a claims triangle that doesn't lie.
---
## Phase 1
An insurer wants to know what its accidents of 2024 and 2025 will cost in the end. The claims department says 1.5 million, finance says 4 million. Both use the same system. (Invented numbers.)

A claim is reported, gets a *reserve* (the expected remaining cost), and payments follow, sometimes over ten years. It can be closed and opened again. What do you ask, and which dates do you need?

### Answer
**Four dates, and each answers another question:**

| Date | For |
|---|---|
| Accident | Which policy and which premium year? |
| Report | How late do we hear of accidents? |
| Posting | What did we know at a certain time? |
| Closing | How long does a claim take? |

**Questions:**
- Is "cost" what's been *paid*, or paid plus reserve (**incurred**)? That's probably the entire difference between the two departments.
- Is a reserve entry the *new amount* or a *change*?
- Do we need today's view only, or each past year end as it was reported? The supervisor will ask for the second.
- What about accidents that have happened but aren't reported yet? Actuaries estimate those (**IBNR**). We deliver the data and not the estimate.

**Assumptions:** the reserve entry is the new amount; year ends must be reproducible for ever.

**Reconciliation:** payments equal the general ledger. Reserves equal the balance sheet at each year end.

**Privacy:** claims contain health data. The analytical tables have amounts, dates and categories, but no medical text and no names.

## Phase 2
Design the model. Then handle this: **a claim from 2024 is closed with 0 reserve, and opened again in 2026 with a new reserve of 9,000.**

### Answer
| Table | One row is | Type |
|---|---|---|
| `fact_claim_event` | one posting: payment or reserve | Transaction |
| `fact_claim_month` | one claim at one month end | Periodic snapshot: paid so far, reserve now |
| `dim_claim` | one claim | Accident date, report date, cause, policy |
| `dim_policy` | one version of a policy | Type 2: cover at the accident date |

**Measures:**
- *Payment:* can be added over everything.
- *Reserve:* can be added over claims, but **not over time**. It's a level, like a bank balance.

**The complication** breaks every design with a "closed" flag on the claim. A claim can be closed several times. The status belongs in the events, and the snapshot shows it for each month end. The accident year stays 2024, so the *old* year gets more expensive in 2026. That's right, and it's exactly what the triangle has to show.

The policy version is chosen by the **accident** date, not by the report date.

## Phase 3
Write paid and reserve per accident year, as of three dates. Then the triangle: cost of each accident year after one year and after two. First show how the wrong number of finance comes about.

### Answer
**Adding up the reserve entries:**

{{sql:71_case_insurance:wrong_sum_reserves}}

{{table:71_case_insurance:wrong_sum_reserves}}

Claim C2 had a reserve of 5,000, then of 8,000. That isn't 13,000. The second entry *replaces* the first.

**Correct: for each valuation date, all payments until then and the last reserve.**

{{sql:71_case_insurance:at_valuation}}

{{table:71_case_insurance:at_valuation}}

`max_by(amount, seq)` takes the entry with the highest sequence number. Not the latest date: payment and reserve are often posted on the same day.

**The triangle:**

{{table:71_case_insurance:triangle}}

- 2024 looked harmless after one year: 1,000. C2 had already happened, but was only reported in February 2025.
- 2025 after year 2 is **empty, not 0**. That time hasn't come yet. A 0 there would end up in a forecast.

**One more trap: "average cost of a claim".**

{{table:71_case_insurance:wrong_closed_only}}

Closed claims are the quick and cheap ones. The expensive ones are still open.

## Phase 4
Postings arrive from three systems, some late, some corrected afterwards. Write the step that gives a claim's position at each valuation date, and say how a late posting is handled for a year end that was already reported.

### Answer
{{py:python/cases/rules_2.py:valuations}}

The claim is the key. Each new or corrected posting calculates the claim again for all dates. Tests shuffle and repeat the postings, and the result always equals the SQL.

**Validation:** a reserve can't be negative, amounts are whole cents, an unknown kind goes to quarantine. A new kind, such as "recovery from the other party's insurer", has to be modelled and must not be ignored.

**Late postings for a reported year end.** There are two truths, and both are needed:
- *As reported:* what was known on 31 December
- *As now known:* with everything that came later

So each posting has two dates: the business date, and the day it was loaded. The report from January is reproduced with `loaded_at <= report date`. This is the bitemporal model from DM-14, and in insurance it's a duty and not a luxury.

**Recovery:** if a load fails, nothing is visible. The batch is committed completely or not at all.

## Phase 5
200,000 claims, 1 million postings, 84 month ends. The query for reserve per accident year at each month end takes far too long. Read the plan: a join on `month <= as_of` produces tens of millions of rows. Find a better way.

### Answer
Each posting is joined with *every later* month end, on average with about half of the 84. Then the last one is chosen per claim and month. Nearly all rows are thrown away.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Latest entry per claim and month end | {{CASE-06:1_latest_event_per_claim_and_date:median}} | {{CASE-06:1_latest_event_per_claim_and_date:task_s}} | {{CASE-06:1_latest_event_per_claim_and_date:input_bytes}} | {{CASE-06:1_latest_event_per_claim_and_date:shuffle_write}} |
| Changes, then a running total | {{CASE-06:2_changes_then_running_total:median}} | {{CASE-06:2_changes_then_running_total:task_s}} | {{CASE-06:2_changes_then_running_total:input_bytes}} | {{CASE-06:2_changes_then_running_total:shuffle_write}} |

**The idea:** turn the level into **changes**. If a reserve goes from 5,000 to 8,000, that's +3,000. Changes can be added. So:
1. `reserve − lag(reserve)` per claim: one pass
2. Sum the changes per accident year and month: from a million rows to a few hundred
3. A running total over the months

No step multiplies rows. The first version produced {{CASE-06:1_latest_event_per_claim_and_date:rows_BroadcastNestedLoopJoin}} rows in the join.

**When does it fail?** If one posting is missing, all later months are wrong. And an entry with a corrected date moves two changes. So compare the last month with the levels in the source, every time.

It also works only for sums. "Number of claims with a reserve above 10,000" needs a different change: +1 and −1 when the limit is crossed.

## Phase 6
Design the page for the board. They want to see if 2025 is getting better or worse than 2024. The danger is a comparison between years of a different age.

### Answer
- **Main chart:** cost by *age* in months, one line per accident year. All lines start at 0, and the youngest is short. 2025 after 9 months is compared with 2024 after 9 months, and never with 2024 today.
- **Beside it:** paid and reserve, stacked. A year with much reserve is still uncertain.
- **As a ratio:** cost divided by earned premium, so that growth isn't mistaken for deterioration.
- **Selectable:** as reported or as now known, with the name in the title.
- **A note** that reported claims are shown, without the actuaries' estimate for claims not yet reported.

An empty cell stays empty and says "not yet", so nobody reads it as nothing.

## Phase 7
On the first working day of January, the total reserve falls by 30% overnight. Payments are normal. The pipeline is green, and the year-end report is due in two days. How do you proceed?

### Answer
1. **Real or technical?** A business event would be a decision to release reserves. Call the claims department; it takes five minutes.
2. **Look at the structure:** is the fall spread over all claims or in one group? By source system, cause, office, accident year. If one system is at 0, it's technical.
3. **Likely causes:**
   - One system didn't deliver, and missing claims count as 0. Missing isn't zero.
   - The source now sends *changes* instead of new amounts. An entry of −500 then replaces a reserve of 10,000.
   - A migration closed old claims and will open them again.
4. **Until it's clear:** the last confirmed state stays published, with its date. Tell finance today and not in two days.
5. **Repair:** load the missing delivery, or fix the meaning of the field, and calculate the affected claims again from the raw postings.
6. **Prevent:** number of claims per system compared with yesterday; share of claims whose reserve goes to 0 without a closing entry; a limit for the change of the total per day.

## Phase 8
Defend it. "Why keep every posting for ten years? A monthly snapshot is enough. And why don't you calculate the final cost yourself?"

### Answer
- **Only snapshots:** they're easy to read, and I have them. But if a snapshot was wrong, it can only be corrected from the postings. Also, a snapshot can't tell if a reserve went up and down within the month.
- **Only postings:** then each report would have to calculate levels itself, and each would do it differently.
- **Final cost:** that's an estimate with a method and a responsible person. Actuaries do it. I deliver triangles that can be reproduced, and store their result with version and date.
- **Limits:** large single claims distort everything. A year with one claim of 5 million isn't "getting worse". Show large claims separately.
- **Volume is small, and correctness is everything.** I'd rather spend on tests and lineage than on a faster cluster. A normal relational database would do.
- **Deletion:** health data has retention periods. Amounts remain, the link to the person goes (DE-22).

## Cards
- Q: [Definition] What does "incurred" mean for a claim? | A: Paid so far plus the current reserve.
- Q: [Trap] Reserve entries of 5,000 and then 8,000. What's the reserve? | A: 8,000. The new entry replaces the old one.
- Q: [Trap] Why isn't the future part of a claims triangle 0? | A: That time hasn't come. 0 would mean that nothing was spent.
- Q: [Bias] Average cost of closed claims: what's wrong? | A: Quick and cheap claims close first, so the average is too low.
- Q: [Performance] A level per month end from events: how do you avoid the range join? | A: Turn levels into changes, sum by month, then a running total.
- Q: [Model] Which date decides the version of the policy? | A: The accident date.
- Q: [Comparison] How do you compare two accident years fairly? | A: At the same age, for example both after nine months.

## References
- [Spark: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- [DuckDB: aggregate functions, max_by](https://duckdb.org/docs/stable/sql/functions/aggregates)
- [Chain-ladder method (Wikipedia)](https://en.wikipedia.org/wiki/Chain-ladder_method)
