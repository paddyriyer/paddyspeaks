---
id: CASE-16
title: B2B sales: the forecast that changes the past
area: Sales analytics
minutes: 75
visual: case16
labs: sql/75_case_b2b.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-16/EVIDENCE.md
summary: The pipeline of last quarter, calculated from today's data, is too small. Deals that were lost since then have vanished from it.
---
## Phase 1
The sales director asks: "At the end of March we had a pipeline of 550,000. Why did so little of it become revenue?" An analyst looks at the CRM and says that on 31 March there was only 390,000 of pipeline. Both are sure. (The amounts are from the lab, in thousands.)

The CRM shows each opportunity as it is **today**. What do you ask, and what do you suspect?

### Answer
**Suspicion:** the CRM overwrites. A deal that was open in March and lost in April isn't open any more, so it's missing from "open deals created before 31 March". And amounts are today's. The past is being calculated from the present.

| Question | Why |
|---|---|
| Does the CRM keep a history of field changes? Which fields, since when? | Without it, the past can't be recovered |
| What counts as pipeline: every open deal, or only from a certain stage? | Two people, two numbers |
| Does the amount mean annual value, total value or first year? | A factor of three |
| By which date does a deal belong to a quarter? | The planned closing date moves |
| Which territory counts when somebody leaves? | Then or today |

**KPIs:** pipeline, coverage (pipeline ÷ target), win rate, length of the sales cycle, pushed deals.

**Freshness:** daily is enough. **History:** at least eight quarters, for seasonal comparison. **Reconciliation:** won deals equal signed contracts in the billing system.

**Access:** people see their own team. Commission data isn't in here.

## Phase 2
Design the model. Then handle this: **a deal is split in two in May: 100 for software, 50 for services, with different owners.**

### Answer
| Table | One row is | Type |
|---|---|---|
| `fact_opp_change` | one change of one opportunity | Stage, amount, planned closing date, with valid from and to |
| `fact_opp_snapshot` | one opportunity at one week end or month end | Periodic snapshot, derived |
| `fact_opp` | one opportunity | Accumulating: date of each stage, for the cycle length |
| `dim_owner`, `dim_account`, `dim_stage` | | Owner as Type 2, by territory |

`fact_opp_change` is the truth. The others can be built from it at any time.

If the CRM has no history: **start storing a daily copy today.** Each day without it is lost for ever. That's the first thing I'd do, before any model.

**The complication:** the old opportunity ends, and two new ones begin. Counted naively, that's one lost deal and two new ones, a bad week for win rate and a great one for new pipeline. So the new ones need a reference to their origin (`split_from`), and the bridge gets a movement "split" with a sum of 0. In general, each change without a business event needs its own type. Otherwise reorganisations look like sales work.

Pipeline can be added over deals and teams, not over weeks.

## Phase 3
Show the pipeline on 31 March and 30 June, and a bridge that explains the difference to the last euro. O2 was won before the quarter, O3 was lost in it, O7 was created and lost within it. Start with the analyst's version.

### Answer
**From today's state:**

{{sql:75_case_b2b:wrong_from_current}}

{{table:75_case_b2b:wrong_from_current}}

O3 and O6 are missing, since they've been closed. O1 is counted with 150, though it was 100 in March.

**From history: each version has a period, and exactly one is valid on each day.**

{{sql:75_case_b2b:as_of}}

{{table:75_case_b2b:as_of}}

**The bridge:** both dates, a full join, and a name for each change.

{{sql:75_case_b2b:movements}}

{{table:75_case_b2b:movements}}

{{table:75_case_b2b:bridge_check}}

It adds up. That's the test to ship.

**What a bridge between two dates doesn't show:**

{{table:75_case_b2b:created_and_closed}}

O7 came and went within the quarter. It's in neither snapshot. For the pipeline that's right, but it belongs in the win rate.

**Win rate, twice:**

{{table:75_case_b2b:win_rate}}

2 of 4 closed deals, or 2 of 7 created ones? The second makes each young quarter look bad, because most deals are still open.

## Phase 4
The CRM delivers changes through an API, up to two days late and sometimes in the wrong order. Write the step that names the movement of an opportunity, and explain how you deal with a month that has already been reported.

### Answer
{{py:python/cases/rules_2.py:pipeline_movement}}

The opportunity is the key. The function looks at both dates and names the difference. "Created and lost" is returned with an amount of 0, so it isn't lost.

**Late changes:** a change from 30 March that arrives on 2 April alters the state of 31 March. There are two clocks again: when it was changed in the CRM, and when we learned of it. The published report uses what was known on 1 April at 06:00. A second view uses everything. The difference between the two gets its own line in the bridge: "corrected later".

**Changes in retrospect:** salespeople sometimes change the closing date of old deals. That isn't an error in the data, but it's worth counting.

**Checks:** the stage must be in the list; amounts are whole cents; each opportunity has at most one version per time. When times are equal, the id decides, so the result is always the same.

**API:** read by change date, with an overlap of a few hours. Repeats don't matter, since versions have fixed ids. Deleted deals don't come through the API of changes, so compare the list of ids once a week.

## Phase 5
There's a table with a copy of all opportunities for each day: 100,000 deals × 100 days. The query for stage changes sorts all rows with `lag()`. What's the cheaper source, and when would you keep the daily table all the same?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Daily copies | {{CASE-16:1_daily_snapshots:median}} | {{CASE-16:1_daily_snapshots:task_s}} | {{CASE-16:1_daily_snapshots:input_bytes}} | {{CASE-16:1_daily_snapshots:shuffle_write}} |
| Changes only | {{CASE-16:2_changes:median}} | {{CASE-16:2_changes:task_s}} | {{CASE-16:2_changes:input_bytes}} | {{CASE-16:2_changes:shuffle_write}} |

The daily table has {{note:CASE-16:Rows in the daily table}} rows, and the table of changes 400,000. On most days nothing happens to a deal. `lag()` compares each day with the one before, and finds in more than 95% of cases: the same.

The stored size of both is similar, since Parquet compresses repeated values very well. But the *shuffle* has to move each row. **A table that's small on disk can be expensive in a query.**

**When I'd keep the daily table:**
- For BI tools: "pipeline on day X" is a simple filter, with no range condition.
- If the source only delivers complete states, it's the raw data. Then derive changes from it once, each night, by comparing with yesterday only.

**A mistake to avoid:** if a day is missing in the daily table, `lag()` compares over the gap. The change is found, but with the wrong day. In the table of changes, the date comes from the CRM.

## Phase 6
Design the page for the weekly forecast meeting. Up to now, everyone brings their own spreadsheet and the first half hour is spent on whose number is right.

### Answer
1. **Bridge, this week:** pipeline last Monday, + new, + increased, − decreased, − won, − lost, ± pushed to another quarter, = today. Each bar opens the list of deals.
2. **Coverage:** pipeline for this quarter ÷ what's missing to the target. Compared with the *same week* of earlier quarters, not with their end.
3. **Pushed deals:** those whose closing date has been moved more than twice. That's the most honest list in the room.

**The snapshot is from Monday, 06:00, and doesn't change during the meeting.** Who corrects a deal at 09:55 will see it next week. That ends the discussion on numbers.

A weighted pipeline (amount × probability) helps as a trend. The probability should come from our own history and not from the default values of the CRM.

What I'd leave out: a ranking of people by pipeline. It gets you inflated pipelines.

## Phase 7
On Tuesday the pipeline has doubled overnight. New deals and won deals are normal. The pipeline job is green, and the director wants to present the number to the board at 14:00. What do you do?

### Answer
1. **Use the bridge.** Doubled without new deals: so it's in "increased", or in the count of deals.
2. **Count:** does an opportunity appear twice on this day? If yes, two versions are valid at the same time. Usually a change was loaded a second time with a new id.
3. **If the count is normal:** which deals grew? If all did, and by the same factor, it's the currency or the meaning of the field: annual value became total value.
4. **If only one region grew:** a data import in the CRM. Ask the CRM team what happened yesterday evening.
5. **Before 14:00:** give the director Monday's figure, with its date. A right number from yesterday is better than an exciting one from today.
6. **Repair:** correct the source or mapping, load the day again. Snapshots are rebuilt from the changes.
7. **Prevent:** a test for overlapping periods per opportunity; an alarm if the total changes by more than 15% without new deals; the bridge must add up, or the page isn't published.

## Phase 8
Defend it. "The CRM has its own reports. Why a warehouse? Why not one snapshot a day and nothing else? And can't you simply tell us which deals we'll win?"

### Answer
- **CRM reports** are good for today's work: "which deals are due this week?" For comparing with the past they lack history, and they don't know contracts and invoices.
- **Only snapshots:** simple, and better than nothing. But two changes on one day become one, and the time of a change isn't known. With both, I can answer more and check one against the other.
- **Forecasting deals:** possible with enough history, and a simple model on stage, age and number of pushes is a good start. But it must learn from the state *at the time*. If it's trained on today's data, then "closing date moved to the past" gives away the result (CASE-13).
- **Limits:** the data shows what people *enter*. If deals are only entered once they're nearly won, the win rate is high and useless. Measure how much is entered less than a week before closing.
- **People:** each number on this page changes behaviour. I'd discuss with sales management what's rewarded before publishing it.
- **Scaling:** a hundred thousand deals are small. The difficult part is the definitions, and those don't get easier with a bigger cluster.

## Cards
- Q: [Trap] You calculate last quarter's pipeline from today's CRM data. What's missing? | A: Deals that were open then and have been closed since. Amounts are also today's.
- Q: [Technique] How do you find the version valid on a date? | A: changed_on <= date and valid_to > date, one version per opportunity.
- Q: [Test] What must a pipeline bridge fulfil? | A: Start plus all movements equals the end, exactly.
- Q: [Definition] Win rate: divide by which deals? | A: By those closed in the period. With created ones, young quarters always look bad.
- Q: [Performance] Daily copies compress to nearly nothing. Why is a query on them still slow? | A: The shuffle and sort work on each row, not on compressed values.
- Q: [First step] The CRM keeps no history. What do you do on day one? | A: Store a daily copy. Lost history can't be recovered.
- Q: [Trap] A deal is created and lost within the quarter. Where does it appear? | A: In neither snapshot. Report it separately, and count it in the win rate.

## References
- [Kimball Group: periodic snapshot fact tables](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/periodic-snapshot-fact-table/)
- [dbt: snapshots](https://docs.getdbt.com/docs/build/snapshots)
- [Martin Fowler: temporal patterns](https://martinfowler.com/eaaDev/timeNarrative.html)
