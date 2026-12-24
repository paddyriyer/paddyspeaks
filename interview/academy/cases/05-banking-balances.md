---
id: CASE-05
title: Banking: the balance that depends on when you ask
area: Finance and history
minutes: 75
visual: case05
labs: sql/22_bank_balances.sql, python/cases/rules.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-05/EVIDENCE.md
summary: Balances don't add up over days, quiet accounts disappear, and a back-dated posting changes a month you already reported.
---
## Phase 1
A bank wants one deposit balance for Finance, Risk and the branch dashboard. Today the three show different figures for 31 March. There are 100 million accounts and most have no activity on a given day.

The regulator requires that any reported figure can be reproduced exactly, years later. Balances must be ready by 07:00. What do you ask?

### Answer
| Question | Why it matters |
|---|---|
| Balance by booking date or value date? | A payment booked on Monday may count from Friday |
| Ledger, available or cleared balance? | Holds and pending items separate them |
| Which cut-off and time zone ends the day? | A few hours move millions between days |
| After a correction, which 31 March: as reported then, or as known now? | Both are correct. They're different questions |
| Average balance over calendar days or business days? | Interest and profitability differ |
| Which exchange rate and date? | Totals over currencies need one stated rule |

**Assumptions:** ledger balance by value date, bank's local calendar day, calendar-day averages, one currency here. **Reproducibility** is the requirement that shapes the design: we need *when it was true* and *when we knew it*.

**Reconciliation:** the sum of account balances equals the general ledger control account, daily. **Security:** account numbers are tokenised, and access to customers is limited by role and logged.

## Phase 2
Design it. Then handle this: **on 2 April a $100 debit is posted with value date 8 March. March has already been reported.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_posting` | one posting to one account | Append-only. `value_date`, `booked_at`, signed amount. **Additive.** The source of truth |
| `balance_interval` | one account, one period of constant balance | `[from, to)`. Compact: a row only when something changes |
| `fact_month_end_balance` | one account per month end, per reporting version | What was published. **Semi-additive**: add over accounts, never over time |
| `dim_account` | one account version | Type 2: product, branch, status |

An account can have several owners, and a customer several accounts, so ownership is a bridge. Totals per bank use the account and never go through that bridge.

**The complication** needs two time axes. `value_date` says when the money counts, and `booked_at` says when the bank knew. Nothing is updated:

- "As reported" filters `booked_at` before the reporting cut-off.
- "As known now" has no such filter.

Storing only the current balance per day would answer the second question and destroy the first.

## Phase 3
Write the 31 March balance by account, then the average daily balance for March. Account A3 has had no activity since February. Show at least two plausible wrong answers.

### Answer
A row exists only on a day with activity:

{{table:22_bank_balances:balance_rows}}

**Wrong 1: sum the balances in March.**

{{table:22_bank_balances:wrong_sum_over_days}}

This adds the same money on several days.

**Wrong 2: take the latest date in the table.** This is the usual "fix" for the first:

{{sql:22_bank_balances:wrong_last_date_only}}

{{table:22_bank_balances:wrong_last_date_only}}

Only A1 had activity on that date. A2 and A3 disappear.

**Correct: the latest row *per account*.**

{{sql:22_bank_balances:month_end_now}}

{{table:22_bank_balances:month_end_now}}

`arg_max` is DuckDB. Elsewhere use `max_by` or `row_number()`.

**The two valid totals for 31 March:**

{{sql:22_bank_balances:as_reported_vs_restated}}

{{table:22_bank_balances:as_reported_vs_restated}}

**Average daily balance.** Averaging the rows is wrong, since a balance held for 22 days gets the same weight as one held for two:

{{table:22_bank_balances:wrong_average_of_rows}}

Weight each balance by its days, clip the intervals to the month, and divide by 31:

{{sql:22_bank_balances:average_daily_balance}}

{{table:22_bank_balances:average_daily_balance}}

A1: 7 days at 1,000, 2 at 900 and 22 at 500. A3 appears with its February balance, although it has no row in March. A2 counts as zero before 5 March, because the account didn't exist; if the bank averages over *open* days only, the divisor changes. Ask.

## Phase 4
Build the pipeline that maintains the intervals. A back-dated posting changes every later balance of the account. How do you process that safely, and which checks run before publication?

### Answer
Postings are append-only facts. A back-dated posting affects one account, so rebuild that account:

{{py:python/cases/rules.py:balance_intervals}}

Money is integer cents. A float isn't acceptable in a ledger, and the validator rejects it with a reason.

{{py:python/cases/rules.py:check_posting}}

Tests prove that random order, repeats and crashes don't change the result, that a corrected account number rebuilds *both* accounts, and that a replayed old version can't restore a cancelled posting.

**Checks before publication:**

| Check | Catches |
|---|---|
| Debits equal credits per journal | A lost or doubled leg |
| Yesterday's total plus today's postings equals today's total | Partial loads |
| Total equals the ledger control account | A missing source file |
| Exactly one open interval per account | Broken rebuild |

**Production limits.** An account with millions of postings, such as a settlement account, is expensive to rebuild from the start. Keep a monthly closing balance and rebuild from the last one before the earliest affected value date.

## Phase 5
Risk asks for daily balances for all accounts for a year. The first version writes one row per account per day. In the lab that's 100,000 accounts × 365 days. What does the plan do, and is there another way?

### Answer
The `Generate` operator (`explode(sequence(...))`) turns intervals into {{CASE-05:1_one_row_per_account_per_day:rows_Generate}} rows (accounts begin at their first posting), and everything after it processes them. With 100 million accounts it'd be 36.5 *billion* rows a year, most of them saying "no change".

If the question is a monthly sum or average, the daily rows aren't needed. The interval already contains the number of days, so arithmetic replaces rows. Only intervals that cross a month end are split.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|
| One row per account per day | {{CASE-05:1_one_row_per_account_per_day:median}} | {{CASE-05:1_one_row_per_account_per_day:task_s}} | {{CASE-05:1_one_row_per_account_per_day:shuffle_write}} |
| Intervals split at month end | {{CASE-05:2_intervals_split_at_month_end:median}} | {{CASE-05:2_intervals_split_at_month_end:task_s}} | {{CASE-05:2_intervals_split_at_month_end:shuffle_write}} |

The interval version generates {{CASE-05:2_intervals_split_at_month_end:rows_Generate}} rows instead. Yet the time saved is modest: Spark produces and sums the daily rows inside one compiled stage, without shuffling them. Most of the time goes to computing the balances, which both variants share.

Both give the same totals. The bigger benefit isn't in this table: the interval version doesn't *store* the daily rows, so there's nothing to rewrite when a back-dated posting arrives.

Daily rows are still right when many users filter on arbitrary single days in a BI tool. Then write them once, partitioned by month.

## Phase 6
Design the balance dashboard for the CFO and the branches. How do you stop someone from adding balances over days?

### Answer
| Element | Content |
|---|---|
| Header | Balance at the selected date, basis ("as reported" or "as known now"), reconciliation status |
| Trend | Month-end balances as a line, never as a stacked total |
| Change | Opening, inflows, outflows, back-dated corrections, closing |
| Table | Branch and product, with drill-through only for permitted roles |

The semantic layer defines `balance` as "last value per account in the selected period, then summed over accounts". A user who selects a quarter gets the quarter's closing balance. The raw column is hidden, so nobody can build the wrong sum. Back-dated corrections are their own bar, since otherwise closing and opening don't match and people suspect an error.

## Phase 7
At 06:40, the total deposit balance is $2.1 billion below yesterday. No alert fired, because the job succeeded. Publication is at 07:00. What do you do in 20 minutes, and afterwards?

### Answer
**First 20 minutes.** Don't publish. Keep yesterday's figure with a visible "as of" date, and tell Finance and Risk. A late number is an inconvenience; a wrong regulatory number is an incident.

**Diagnosis, cheapest first:**
1. Number of accounts with a balance, today and yesterday. If it fell sharply, quiet accounts are missing: the "last date in the table" error, or a lost carry-forward.
2. If the count is stable, compare postings per source and region with the same weekday. A missing file usually shows as one source at zero.
3. If both are stable, find the largest movements per account. It may be true: a corporate client can move billions.

**Afterwards.** Load or rebuild the affected accounts, pass every check, publish, and record both versions. Then make the control-account comparison *block* publication, add an alert on the account count, and alert on missing files by expected count and not by job status.

## Phase 8
Defend it. "Why not just store the balance per day? It's simple." "Isn't bitemporal overkill?" "Why not read the core banking system directly?"

### Answer
- **Daily rows:** simple to read, and expensive to correct. One back-dated posting rewrites every later day. I'd offer them as a derived table for BI and not as the source.
- **Two time axes:** the regulator's requirement makes them necessary. The cheap version is what I propose: append-only postings with two dates. No row is ever updated, so there's no complex bitemporal update logic. For a team without that requirement, I'd keep only the published month-end figures.
- **The core system:** it holds the current balance, not the history by value date, and analytical queries compete with payments. Capture its changes instead.
- **Table-format time travel** isn't a substitute. Snapshots expire, and they show when *our table* changed, not when the bank booked something.
- **Weak point:** very active accounts. That's what the monthly closing balance is for, and it adds a second thing to reconcile.

## Cards
- Q: [Trap] The latest date in the balance table is 10 March. Is filtering on it a valid month-end balance? | A: No. Only accounts with activity that day have a row. Take the latest row on or before the date, per account.
- Q: [Definition] What makes a measure semi-additive? | A: It adds up over some dimensions but not over time. Balances add over accounts, not over days.
- Q: [Correctness] An account holds 1,000 for 7 days, 900 for 2 and 500 for 22. Average daily balance? | A: Weight by days: (7,000 + 1,800 + 11,000) / 31 = 638.71. The plain average of the three rows, 800, is wrong.
- Q: [Architecture] Which two dates let you reproduce a figure exactly as reported? | A: Value date (when it counts) and booking time (when it was known). Filter booking time by the reporting cut-off.
- Q: [Trade-off] Interval rows or daily rows for balances? | A: Intervals are compact and cheap to correct. Daily rows are easy to filter but large, and a back-dated posting rewrites all later days.
- Q: [Recovery] A total balance is far lower and the job was green. First check? | A: The number of accounts with a balance. A drop means missing carry-forward or a missing source, not customers withdrawing money.

## References
- [Kimball Group: dimensional modeling techniques](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/)
- [Microsoft: star schema guidance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
