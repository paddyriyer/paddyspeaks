---
id: CASE-20
title: Finance: the budget that grew with every receipt
area: Corporate finance
minutes: 75
visual: case20
labs: sql/77_case_finance.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-20/EVIDENCE.md
summary: Budget per month and department, costs per receipt. Join them directly and each receipt brings a new budget along.
---
## Phase 1
The CFO wants one report: budget against actual costs, by department and month, open to 300 managers. Today it's a spreadsheet that takes eight days after the end of the month. In the last one, Sales had a budget of 3,600, although 1,200 was planned.

Sources: the general ledger (5 million lines a month), a budget from a planning tool, and an organisation chart that changes twice a year. What do you clarify?

### Answer
| Question | Why |
|---|---|
| At which level is the budget: department, cost centre, account, month? | It decides the lowest level of comparison |
| Is there one budget, or original, revised and forecast? | Three numbers with the same name |
| When does a cost count: invoice date, posting date, service period? | An annual licence in January |
| Which exchange rate: planned or actual? | Otherwise currency looks like overspending |
| After a reorganisation: old or new structure? | Both, but not mixed |
| Who may see salaries? | A department with three people |

**KPIs:** actual, budget, variance absolute and in percent, forecast for the year.

**Freshness:** daily while the month is open; the closed month on the third working day.

**Reconciliation:** the total of actual costs equals the general ledger, for each month and company. If not, the report isn't published.

**Security:** managers see their own area, including those below it. Personnel costs are only shown as a sum for groups above a minimum size.

**A word on "eight days":** I'd ask how many of those are data work and how many are waiting for postings. A pipeline doesn't speed up the second.

## Phase 2
Design the model. Then handle this: **in July, the team Lab moves from Research to Operations, along with its remaining budget.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_gl_line` | one line of a journal entry | Amount in local currency and group currency |
| `fact_budget` | month, department, account group, **version** | Original, revised, forecast |
| `dim_org` | one version of a department | Type 2, with its parent |
| `dim_account` | one account | With its group: the level of the budget |
| `dim_month`, `dim_date` | | A month belongs to each day |

**Two facts with a different grain.** They're never joined line by line. Both are brought to the shared level (month, department, account group), and are compared there. The dimensions are shared, so both use the same department.

**The complication** needs two views:
- *As it was:* January to June under Research. It agrees with what was reported.
- *Today's structure:* the whole year under Operations. Only this makes a trend readable.

Both come from the same facts, with a different version of the organisation. The budget's move is a posting: −X for Research and +X for Operations in July, in a new budget version. The original stays.

Amounts can be added. The variance in percent can't: calculate it from the sums.

## Phase 3
Write budget against actual for March. Sales has three receipts. HR has a budget and spent nothing. Lab spent something and has no budget. First show how 1,200 became 3,600.

### Answer
**Joined directly:**

{{sql:77_case_finance:wrong_join_lines}}

{{table:77_case_finance:wrong_join_lines}}

Two errors in six rows of data. Sales has three receipts, so its budget is there three times. HR and Lab are missing, since the inner join needs both sides.

**Correct: first the same grain, then a full join.**

{{sql:77_case_finance:budget_vs_actual}}

{{table:77_case_finance:budget_vs_actual}}

- **HR:** nothing booked. Perhaps saved, perhaps an invoice is missing. Worth a question.
- **Lab:** costs without a budget. These are the most interesting rows, and the ones that an inner join hides.

**The check against the ledger:**

{{table:77_case_finance:totals}}

`actual` and `ledger` are equal: no receipt was lost or doubled.

**Currency:** part of the variance isn't anybody's decision.

{{table:77_case_finance:currency}}

At the planned rate it's 190, at the actual one 180. The 10 are the exchange rate. Show them on their own line. Otherwise a department is praised for the dollar.

## Phase 4
Ledger lines arrive in several deliveries. An entry has at least two lines, and debits and credits must add up to 0. Sometimes only half of an entry arrives. Write the step that posts it.

### Answer
{{py:python/cases/rules_2.py:post}}

**An entry is all or nothing.** Its key is the entry number, and each line says how many there must be. If a line is missing or the sum isn't 0, the whole entry goes into *suspense*. When the missing line arrives, the entry is calculated again and posted.

If you checked each line alone, all would be valid. The mistake only shows in the group. Checks need the right grain, just like measures.

**Suspense is visible.** It appears in the report as a line of its own, with an amount and a count. At the end of the month it must be empty, or somebody signs for it.

**Closed months:** a line for March that arrives in May is posted in May, with a reference to March. The ledger does it in the same way. Changing March would mean that a signed report no longer agrees.

**Reload:** the source delivers a month completely and again, if needed. Versions decide which line is valid. Lines that are missing in the new delivery are deleted, but only if the number of lines agrees with the control total.

## Phase 5
5 million ledger lines, 4,800 budget rows. A developer solved the multiplied budget like this: join the lines, number them per department and month, and count the budget only on line 1. The result is right. Why is it still a bad idea?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Join, then ignore copies | {{CASE-20:1_join_lines_then_remove_copies:median}} | {{CASE-20:1_join_lines_then_remove_copies:task_s}} | {{CASE-20:1_join_lines_then_remove_copies:input_bytes}} | {{CASE-20:1_join_lines_then_remove_copies:shuffle_write}} |
| Same grain first | {{CASE-20:2_same_grain_first:median}} | {{CASE-20:2_same_grain_first:task_s}} | {{CASE-20:2_same_grain_first:input_bytes}} | {{CASE-20:2_same_grain_first:shuffle_write}} |

**Cost:** the numbering needs each ledger line in a shuffle and a sort. Aggregating first reduces 5 million lines to 4,800 per task, *before* anything is sent. The shuffle falls from about 100 MB to a quarter of a megabyte.

**Correctness is fragile.** The next person adds a filter on an account, *after* the numbering. If line 1 isn't in it, the budget is gone. Or they add another join, and there's more than one line 1. The first version creates a mistake and then hides it. The second doesn't create it.

**In general:** `row_number() … = 1`, `distinct`, or `max(budget)` after a join are signs that a grain is wrong somewhere. Ask where the copies come from.

How do you recognise it in the plan? A `Window` above a `Join`, with nearly as many rows as the fact table.

Aggregation before the join isn't always possible. If the join decides *which* group a line belongs to, it must come first.

## Phase 6
Design the page for 300 managers. Most of them open it once a month, and all of them ask the same thing: "Is that my fault, and what do I have to do?"

### Answer
**At the top:** budget, actual, difference, forecast for the year. The sign is explained in words: "200 less than planned". Whether a plus is good depends on whether it's costs or income, and colour alone misleads.

**Below:** a bridge from budget to actual: volume, price, currency, one-off items, "moved in time". The last is the most common explanation: an invoice came a month later.

**Then the five largest differences,** each with the receipts behind it.

**Rules:**
- A 50% deviation on 200 isn't shown in red. A limit in percent *and* in euros.
- Costs without a budget have their own section.
- Status of the month: open, provisional or closed, with the date.
- Structure: "as it was" or "today's", in the title.

**Access:** by the organisation chart, in the semantic layer, so that it also applies to exports. And somebody who changes department loses the old view the same day.

## Phase 7
On the third working day, the total is 1.2 million lower than the general ledger. (An invented number.) The report should be published at noon. The job is green. How do you find the difference?

### Answer
1. **Not publish,** and say so at once: "Difference to the ledger, next news at 11:00."
2. **Halve the search:** ledger against report by company. Then by month, account group, day. After three or four steps, it's a small group.
3. **Typical causes, by what it looks like:**
   - *One company is missing completely:* its delivery didn't come.
   - *One account:* new, and not in the account dimension. An inner join drops it.
   - *One department:* new since July, not yet in the organisation chart.
   - *Spread everywhere:* postings after our last load. Compare the times.
   - *Exactly the suspense amount:* half entries.
4. **Repair at the cause:** add the account to the dimension, calculate again. No manual correction line without a name and a reason.
5. **Prevent:** facts are joined with a left join, and unknown ones land under "not assigned" and are *visible*. New accounts are reported on the day they're first used. The comparison with the ledger runs daily and not only on day three.

If it can't be done by noon: publish, with the difference as its own line and an explanation, if the CFO agrees. That's their decision and not mine.

## Phase 8
Defend it. "The planning tool can compare budget and actual by itself. Why a warehouse? Why not one wide table for everything? And why can't managers simply download the data?"

### Answer
- **The planning tool** is right for planning. For actual costs it needs a copy of the ledger, and then there are two. As soon as other data is needed, such as headcount or revenue, it ends there.
- **One wide table** with budget and actual: possible, at the *shared* grain, as a result. As the only table, it's a trap, because receipts and budget have different levels.
- **Downloading:** allowed, with date, status and structure in the file. People will calculate on their own in any case. But the official number is on the page.
- **Allocation down to single receipts?** One can divide a monthly budget by days. It looks precise, and it's invented. I'd only do so for a forecast, and label it.
- **Limits:** the report shows *that* somebody is over budget, not whether that was right. A good department can be over budget because it grew.
- **Scaling:** 60 million lines a year are small. What grows is the number of views and rights. So definitions belong in one place, the semantic layer, and not into 40 reports.

## Cards
- Q: [Trap] Monthly budget joined to daily receipts. What happens? | A: The budget is counted once per receipt. Aggregate the receipts to the budget's grain first.
- Q: [Correctness] Which join do you use for budget against actual? | A: A full join. Costs without a budget and budgets without costs are both important.
- Q: [Model] A team changes department in July. Which views do you need? | A: As it was, and by today's structure. From the same facts, with different versions of the organisation.
- Q: [Warning sign] row_number() = 1 after a join. What does it tell you? | A: A grain is wrong, and the copies are being hidden.
- Q: [Validation] Every ledger line is valid, and the entry is still wrong. How do you find it? | A: Check the group: debits and credits must add up to 0, and all lines must be there.
- Q: [Analysis] A department is under budget because the dollar fell. How do you show it? | A: Compare at the planned rate, with the effect of the rate on its own line.
- Q: [Control] When must a finance report not be published? | A: When its total doesn't equal the general ledger.

## References
- [Kimball Group: drilling across](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/drilling-across/)
- [Microsoft: row-level security in Power BI](https://learn.microsoft.com/en-us/fabric/security/service-admin-row-level-security)
- [Spark: performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html)
