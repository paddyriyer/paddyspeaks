---
id: CASE-08
title: Logistics: 95% on time, and the lost parcels aren't counted
area: Logistics
minutes: 75
visual: case08
labs: sql/72_case_logistics.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-08/EVIDENCE.md
summary: The on-time rate looks better the more parcels disappear. Milestones, working days and a denominator that nobody can hide in.
---
## Phase 1
A parcel service promises delivery within two working days. Its own report says 95% on time. The largest customer measures 81% and threatens to leave. (Invented numbers.) The head of operations asks you to "find the mistake in the customer's data".

Every parcel is scanned at pickup, in hubs, at the attempt and at delivery: 5 million scans a day. Some are missing, some come twice. What do you clarify?

### Answer
**First, I don't assume that the customer is wrong.** Two definitions can both be calculated correctly.

| Question | Why |
|---|---|
| Which parcels are in the denominator: delivered ones or all that were due? | A lost parcel is never "delivered late" |
| Does the clock start with the order, the pickup or the first scan? | The customer probably counts from the order |
| Working days or calendar days? Which holidays, in which region? | A parcel from Friday |
| Is a failed attempt, with nobody at home, on time? | Contract question |
| What's the cut-off time on the day of pickup? | 16:00 or midnight |
| In which time zone? | Border regions |

**Assumptions for now:** from pickup, two working days, all parcels that were due; first attempt as a second number.

**Then:** I'd read the contract. It contains a definition that costs money. That one is official, and all others get different names.

**Freshness:** operations needs hours, the contract report a day. **Reconciliation:** parcels in our table equal parcels on the invoice.

## Phase 2
Design the model. Then handle this: **a parcel is delivered to the wrong address, collected, and delivered again two days later.**

### Answer
| Table | One row is | Type |
|---|---|---|
| `fact_scan` | one scan | Transaction. Everything stays, including repeats |
| `fact_parcel` | one parcel | Accumulating snapshot: one column per milestone, and the due date |
| `dim_depot`, `dim_customer`, `dim_service` | | Service level with validity dates |
| `dim_calendar` | one day per region | Working day yes or no, running number |

The snapshot has several dates: picked, due, first try, delivered. Each is a role of the same date dimension.

**The due date is calculated once and stored.** If the contract changes in June, parcels from May keep their promise.

**The complication:** "delivered" isn't final. With the first `delivered` scan, the parcel was on time, but it wasn't there. So a correction is needed as an event of its own: `delivery revoked`. The milestone is then the first delivery *after* the last revocation. All scans stay, so both readings can be explained.

What I'd avoid is one column per attempt (`attempt_1`, `attempt_2`…). The number of attempts belongs in the scans, and the snapshot has a count.

## Phase 3
Write the on-time rate as of 11 March. The data has a parcel from a Friday, one that was never delivered, one with a double scan, one without a pickup scan, and one that isn't due yet. Show two wrong versions on the way.

### Answer
**Version 1: delivered parcels, plus two calendar days.**

{{table:72_case_logistics:wrong_calendar_days}}

P4 was picked up on a Friday. Two days later it's Sunday. So it counts as late, and it isn't.

**The working days come from a calendar table with a running number:**

{{sql:72_case_logistics:milestones}}

{{table:72_case_logistics:milestones}}

"Two working days later" is `n + 2`. No loops, no weekday formula, and holidays are simply rows that are missing.

**Version 2: correct days, but only delivered parcels.**

{{table:72_case_logistics:wrong_delivered_only}}

Better, and still wrong. P3 has disappeared. The more parcels are lost, the better this number gets.

**Correct: everything that was due.**

{{sql:72_case_logistics:rate}}

{{table:72_case_logistics:rate}}

And where each parcel is:

{{table:72_case_logistics:on_time}}

P5 isn't due until the 12th, so it isn't counted yet. P6 has no pickup scan, so no due date either. It's shown separately, and not silently left out.

## Phase 4
Scans come from handheld devices that are sometimes offline for hours. So they arrive late, in bundles and twice. Write the step from scans to one row per parcel.

### Answer
{{py:python/cases/rules_2.py:milestones}}

`min` per kind makes it independent of order and of repeats: the same scan twice changes nothing. A late pickup scan calculates the parcel again, with a new due date.

**Two times per scan:** when it happened on the device, and when it arrived. Milestones use the first. The second shows which device is offline.

**Clocks:** a device with a wrong clock can deliver before the pickup. Check `delivered >= picked`, and put such parcels aside with a reason. Correcting the times automatically would hide the broken device.

**Cancelled scans** come as a new version with `deleted`; the runtime ignores the old one, even if it arrives later.

**A parcel without news:** no scan means no event, so this step will never notice a lost parcel. That needs a second job that runs by the *clock*: every hour, all parcels that are past due without delivery. Event-driven systems can't see what doesn't happen.

## Phase 5
The snapshot of a million parcels is built with one subquery per milestone and four joins. It works, but the job reads the scan table five times. Restructure it, and say what you'd look for in the plan.

### Answer
In the plan, the same table stands under `Scan parquet` five times. Each branch filters another kind, groups and is joined.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| One join per milestone | {{CASE-08:1_one_join_per_milestone:median}} | {{CASE-08:1_one_join_per_milestone:task_s}} | {{CASE-08:1_one_join_per_milestone:input_bytes}} | {{CASE-08:1_one_join_per_milestone:shuffle_write}} |
| One pass with filters | {{CASE-08:2_one_pass:median}} | {{CASE-08:2_one_pass:task_s}} | {{CASE-08:2_one_pass:input_bytes}} | {{CASE-08:2_one_pass:shuffle_write}} |

`min(ts) filter (where kind = 'hub')` calculates all milestones in one grouping. The table is read once and shuffled once. A sixth milestone costs one more line, and no further join.

There's also a trap for correctness. The first version starts with `pickup` and joins the rest to it. A parcel *without* a pickup scan is missing completely. The one-pass version has it. In our test data every parcel has a pickup, so both agree. In reality they wouldn't.

**When would joins be better?** If the milestones are in *different* tables, or if one kind is a tiny share and the table is clustered by it.

For daily operation, don't build all parcels again. Take those that got a scan since the last run, and merge them (SQL-19).

## Phase 6
Design two pages: one for the head of operations, every morning, and one for the large customer. They must not contradict each other.

### Answer
**Operations:** first what can still be saved: parcels due today that aren't on a van yet, by depot. Then what's overdue, by the *last scan*, since that's where to look. The rate comes last; nobody can act on yesterday's percentage.

**Customer:** the on-time rate by the contract's definition, per week, with the number of parcels. Below it, all late parcels with the reason. Next to it: "not delivered and overdue", as a number of its own, not hidden in the rate.

**Both** use the same measure from the semantic layer. A second definition, such as "first attempt on time", has its own name and is explained.

A rate from 12 parcels isn't shown as a percentage. And the page says up to when all devices have reported, because this morning's rate will still change.

## Phase 7
On Monday morning, the rate in one region falls from 96% to 61%. The depot manager swears that everything went out on Saturday. The pipeline is green. What do you do?

### Answer
1. **Believe both, and look at the scans.** How many arrived from this depot on Saturday, compared with other Saturdays? If there are nearly none, scans are missing, not parcels.
2. **Check the arrival times.** If devices were offline, the scans will come in a bundle. The rate then repairs itself, since milestones are calculated again.
3. **If the scans are there:** was Friday a regional holiday, missing in the calendar? Then due dates are a day too early. That would hit the entire region and no other.
4. **Tell people at once:** "Region North is incomplete, devices offline since Saturday, 08:00." The page shows this next to the number.
5. **Don't correct by hand.** An invented delivery scan would be in a contract report.
6. **Prevent:** an alarm when a depot is silent for longer than usual; the calendar has an owner and is checked for the next year each December; the rate is only final after 48 hours.

## Phase 8
Defend it. "The customer's definition starts at the order. Ours starts at pickup. Why shouldn't we just show our better number? And why not everything in real time?"

### Answer
- **Two definitions, both shown, with names.** We're responsible from the pickup. The customer's customer waits from the order. If the gap between order and pickup is large, that's news that helps both.
- **Showing only the better number** works until the customer measures for themselves. They already do.
- **Real time:** useful for "where's my parcel" and for operations. The rate itself needs complete scans, and those come up to two days later. So: a stream for the state, and a daily calculation for the rate, both from the same scans.
- **Limits:** we only know what's scanned. "Delivered" means that somebody pressed a button. Complaints about parcels that weren't received are a second source, and belong beside the rate.
- **Danger:** once the rate decides on bonuses, people start to scan "attempted" without ringing. Watch the share of attempts per driver, and talk to people before blaming them.
- **Scaling:** 5 million scans a day are easy. The table of parcels is partitioned by pickup date, and only the last 30 days still change.

## Cards
- Q: [Trap] On-time rate over delivered parcels. What's missing? | A: Parcels that never arrived. The rate improves the more are lost.
- Q: [Correctness] What belongs in the denominator of an on-time rate? | A: All parcels that were due by the reporting date.
- Q: [Technique] How do you add two working days in SQL? | A: A calendar with a running number for working days, then join on n + 2.
- Q: [Model] What kind of fact has one row per parcel with several dates? | A: An accumulating snapshot.
- Q: [Performance] Five milestones from one event table: how many joins? | A: None. One group by with filtered aggregates.
- Q: [Concept] Why can't an event-driven job find lost parcels? | A: Nothing happens, so there's no event. A job by the clock is needed.
- Q: [Incident] One region's rate collapses on Monday. First check? | A: The number of scans from there, compared with a normal Saturday.

## References
- [Kimball Group: accumulating snapshot fact tables](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/accumulating-snapshot-fact-table/)
- [PostgreSQL: aggregate expressions, FILTER](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-AGGREGATES)
- [Survivorship bias (Wikipedia)](https://en.wikipedia.org/wiki/Survivorship_bias)
