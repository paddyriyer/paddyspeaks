---
id: CASE-23
title: HR: who left, who moved, and who came back?
area: HR analytics
minutes: 75
visual: case23
labs: sql/87_case_hr.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-23/EVIDENCE.md
summary: A contract that ends isn't a person who leaves. Attrition needs history, a fair denominator, and a lot of care with small teams.
---
## Phase 1
The head of HR has to tell the board how many people leave. Three reports show 9%, 14% and 22% for the same year. The board asks: "Can't you even count your own people?"

You have the job history from the HR system and payroll. What do you clarify?

### Answer
**The three reports probably answer three questions.** So definitions first:

| Question | Effect |
|---|---|
| Who counts: also interns, temporary staff, people on parental leave? | The denominator |
| People or full-time equivalents? | Someone at 50% is 1 person and 0.5 FTE |
| Is a move to another department a departure? | For the department yes, for the company no |
| Is somebody who comes back after three months a leaver? | A rule is needed |
| Voluntary, dismissed, retired, end of contract? | Four different problems |
| Divided by which number: start of year, end, average? | With growth, a great difference |
| Is the last working day or the day after the "end"? | A year boundary |

**Assumption:** a leaver is someone whose last job ends and who has no new one directly after it. Denominator: average of the month ends.

**Reconciliation:** headcount equals payroll for each month. Payroll is the better truth, since people complain if it's wrong.

**Protection:** this is about colleagues. Salaries, reasons for leaving and illness are especially sensitive. No evaluation of groups below 5 people. In many countries, the works council has to agree *before* the report is built.

## Phase 2
Design the model. Then handle this: **a person has two jobs at the same time, 60% in Sales and 40% in Operations.** And HR enters changes with effect from last month.

### Answer
| Table | One row is | Type |
|---|---|---|
| `job_history` | one job of one person, from–to | Department, share of full time, manager |
| `fact_headcount_month` | person, department, month end | Snapshot: 1 person, share of full time |
| `fact_exit` | one ending of a job | Left, moved, came back; reason |
| `dim_person` | one person | A key without a name. Names are elsewhere |
| `dim_org` | one version of a department | Reorganisations |

**The complication:** with two jobs, the person has two rows on a month end. FTE can be added: 0.6 + 0.4. *People can't*: Sales has one, Operations has one, the company also has one. So for the company, count persons distinctly, or mark one job as the main one. I'd do both: the main job for the count, all for the FTE.

**Changes with retroactive effect:** two time axes. From when does it apply, and when was it entered? Last month's report should stay reproducible. And "today's knowledge" should be available as well (DM-14).

**The end is exclusive:** `valid_to` is the first day *after*. Then the next job starts on the same date, and no day is counted twice or missing.

## Phase 3
Write headcount per month end and attrition for 2025. E2 changed department, E6 left and came back three months later, E3 and E4 really left. Show the first report's mistake.

### Answer
**Each ended job is a leaver, divided by today's people:**

{{table:87_case_hr:wrong_leavers}}

Sales: 2 leavers of 1 person, so 200%. E2 only moved. And at the end of the year, the people who left aren't in the denominator any more.

**Headcount from history:**

{{sql:87_case_hr:headcount}}

{{table:87_case_hr:headcount}}

**What did each ending mean?** Look at the next job.

{{sql:87_case_hr:exits}}

{{table:87_case_hr:exits}}

**Attrition:**

{{table:87_case_hr:attrition}}

Two people left the company: 2 ÷ 4.46.

**Three things to notice:**
- The average uses 13 month ends, from December to December. With 12, the start of the year would be missing.
- The company's rate isn't the sum or average of the departments.
- For Sales with an average of 1.85 people, 54.2% is a silly number. Say "1 of 2". And it would be a group too small to be shown.

## Phase 4
The HR system delivers each night all jobs of people with a change. Write the step that interprets endings. What do you do with overlapping jobs?

### Answer
{{py:python/cases/rules_3.py:exits}}

All jobs of one person go in. The next job decides what the ending means. If E6's new job is entered in June, "left" becomes "came back" for March, by itself.

**That means past numbers change.** Attrition for March falls in June. That's right in terms of content, and surprising for the reader. So the published quarter is frozen, and the report states corrections separately.

**An overlap isn't automatically an error** (two part-time jobs), but it's also the most common typing error. The function marks it "check" and doesn't guess.

**Checks:** end after start, FTE above 0 and up to 1. A person with a *sum* above 1.0 is reported.

**Test data:** invented, always. HR data in a development environment is a data breach, even without names: "the only head of department in Kiel" is enough.

**Rights in the pipeline:** the technical account may read jobs, but not salaries. The team that runs the pipeline doesn't need to be able to look at its content. Errors contain the person's key only.

## Phase 5
For 24 month ends, a report runs 24 queries and puts them together with `UNION ALL`. Each reads all 3 million jobs. (This is group data over many years, invented.) Rewrite it. Is it worth it?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| One query per month end | {{CASE-23:1_one_query_per_month:median}} | {{CASE-23:1_one_query_per_month:task_s}} | {{CASE-23:1_one_query_per_month:input_bytes}} | {{CASE-23:1_one_query_per_month:shuffle_write}} |
| All month ends in one query | {{CASE-23:2_one_query_with_all_months:median}} | {{CASE-23:2_one_query_with_all_months:task_s}} | {{CASE-23:2_one_query_with_all_months:input_bytes}} | {{CASE-23:2_one_query_with_all_months:shuffle_write}} |

**First version:** 24 branches in the plan, each with its own scan. The table is read 24 times. It's visible under "read": about 285 MB against 11.

**Second version:** a small table of month ends, joined with `a <= day and b > day`. Spark distributes the small table and tests each job against 24 days. That's a nested loop join, and it creates 24 million rows. It's still seven times as fast, since they're counted directly after, without a shuffle.

"BroadcastNestedLoopJoin" is considered a warning sign. With 24 rows on one side, it's exactly right. **Look at the size and not at the name.**

**Is it worth it?** Honestly: a real company with 30,000 people has perhaps 100,000 jobs. Then both take a moment, and Spark is the wrong tool. A normal database is enough. The main gain is a different one: one query instead of 24 copies, in which someone adjusts a filter in 23 places.

**For many days** (ten years, daily), changes are better: +1 at the start, −1 at the end, then a running total, as in CASE-06.

## Phase 6
Design the page for the board and the one for a team leader with six people. What may the team leader not see?

### Answer
**Board:**
- Headcount as a bridge: start of year, + hired, − left, = today. Moves are 0 in the total.
- Attrition over 12 months rolling, split into *voluntary* and other. Voluntary is what can be influenced.
- By length of service. If a third leave in the first year, the problem is hiring or the first weeks, not pay.
- Compared with the previous year, by the same definition. The definition is on the page.

**Team leader with six people:** their own headcount, open positions. **Not** attrition as a percentage, no reasons for leaving, no comparison of individuals. With six people, each number is a person. Someone who gave "conflict with the manager" as a reason would be recognised at once.

**Differences between two reports** also reveal something: "company" and "company without Lab" show what Lab has. So small groups are also hidden by filters, not only in the table (CASE-07).

**No predictions about individuals** ("will resign with a probability of 80%"). It's possible, and I'd advise against it: it changes how people are treated, and in many countries it isn't allowed without strict conditions.

## Phase 7
The morning after a reorganisation, the dashboard shows 1,900 departures and 1,900 hires in one day. The board has already seen it. What do you do?

### Answer
1. **Call the board's office:** "It's a technical effect of the reorganisation. Nobody has left. Corrected numbers at 14:00." A rumour about 1,900 dismissals travels faster than any correction.
2. **Take the page offline,** or show the last correct state.
3. **Cause:** the HR system probably ended all jobs on 31 March and created new ones from 1 April. If the new job starts on the *next* day, and the old end is stored as inclusive, there's a gap of a day between them. The rule says "came back" or "left".
4. **Or:** people got new staff numbers with the new company. Then the old person has no next job.
5. **Repair:** for the first, make the end date uniform when loading. For the second, a mapping from old to new number, delivered by HR.
6. **Check** against payroll: did the number of people paid change?
7. **Prevent:** an alarm if departures in one day exceed 1% of the company. Then nothing is published until somebody has looked. And HR tells us about reorganisations in advance; we test with a copy.

## Phase 8
Defend it. "The HR system has standard reports. Why isn't 9% simply right? And why can't managers see more? They're responsible for their people."

### Answer
- **9%, 14%, 22%:** I'd show how each came about. For example, 9% is voluntary only, 14% all departures, 22% including moves. Nobody was careless. They answered different questions. From now on there's one main number with a definition, and two with their own names.
- **Standard reports** are right for daily work. They usually show today's structure, and lack payroll and applications.
- **More for managers?** They need to act, and for this, conversations are better than data. I'd show what they can influence, and give everything on individuals only to HR. This isn't distrust; it's what allows employees to answer honestly when leaving.
- **Law:** the works council and data protection are on board from the first week. A finished report that then may not be used is the most expensive outcome.
- **Technology:** small data, high sensitivity. A database with strict rights and a log of access. No lake that 200 people can read.
- **Limits:** attrition isn't bad in itself. 0% can also mean that nobody finds another job. Together with hiring time and satisfaction, it says more.

## Cards
- Q: [Definition] A job ends, and the next one starts the same day in another department. Is that a leaver? | A: For the department it's a move. For the company, no.
- Q: [Metric] Which denominator does an attrition rate need? | A: The average headcount of the period, for example from month ends including the start.
- Q: [Trap] Attrition divided by today's headcount. What's wrong? | A: Those who left are missing from it, so the rate is too high.
- Q: [Model] One person works 60% in one department and 40% in another. How do you count? | A: Add FTE. Count people by their main job, or distinctly.
- Q: [Performance] A BroadcastNestedLoopJoin appears in the plan. Always bad? | A: No. With 24 rows on one side, it can be the best plan.
- Q: [Privacy] A team of six. Which HR measures do you show its leader? | A: Headcount, but no rates or reasons. Each number would be a person.
- Q: [Dates] Why store the end of a job as the first day after it? | A: The next job starts on the same date, so no day is missing or counted twice.

## References
- [Kimball Group: slowly changing dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/type-2/)
- [PostgreSQL: range types](https://www.postgresql.org/docs/current/rangetypes.html)
- [Turnover (Wikipedia)](https://en.wikipedia.org/wiki/Turnover_%28employment%29)
