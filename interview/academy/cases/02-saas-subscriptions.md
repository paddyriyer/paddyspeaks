---
id: CASE-02
title: SaaS subscriptions: where did the recurring revenue go?
area: Subscriptions and finance
minutes: 75
visual: case02
labs: sql/20_saas_mrr.sql, python/cases/rules.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-02/EVIDENCE.md
summary: An upgrade that looks like a lost customer, an annual invoice that looks like growth, and a bridge that must close.
---
## Phase 1
A software company with 250,000 business customers sells monthly and annual plans. The CFO opens the board pack and sees March churn double. Sales says no large customer left. Finance says revenue is up.

They ask you for one trusted view of **monthly recurring revenue (MRR), churn and net retention**. Sources: a billing system (invoices), a subscription service (plan changes, sometimes days late), and a CRM. The board pack closes on the third working day.

What do you ask before you design anything?

### Answer
The word "churn" is the problem, so the first questions are definitions, and each one changes the numbers:

| Question | Why it matters |
|---|---|
| Churn of what: a subscription, a customer, or a parent account? | An upgrade that opens a new subscription is churn at one grain and expansion at another |
| Is MRR contracted value or cash invoiced? | An annual invoice is twelve months of MRR |
| When does a change count: contract date, effective date, or month end? | Decides which month moves |
| Are discounts, usage fees, one-off fees and tax in MRR? | Usually recurring items only, net of discount |
| Which currency rate? | A constant rate stops currency moves from looking like expansion |
| May a closed month change when a late event arrives? | Restate, or post the change to the current month |

**Assumptions I'd state and proceed with:** customer grain, contracted recurring value net of discounts, measured at month end, constant currency, late changes restate until day three and are then reported separately. **Reconciliation:** opening MRR plus movements equals closing MRR, for every month, to the cent. **Security:** contract values are commercially sensitive, so the customer level is restricted and the totals are not.

## Phase 2
Design the model. State the grain of every table, how you keep history, and which measures are additive. Then handle this: **a customer cancels one plan and starts another on the same day.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `sub_version` | one subscription, for one period with constant MRR | Half-open `[valid_from, valid_to)`; late changes create corrected versions |
| `fact_customer_month` | one customer at one month end | Periodic snapshot. MRR is **semi-additive**: add over customers, never over months |
| `fact_mrr_movement` | one customer, one month | Movement type and signed amount. **Additive** over both |
| `fact_invoice_line` | one invoice line | Cash and revenue recognition. Never the source of MRR |
| `dim_customer` | one customer version | Type 2 segment and region, plus parent account |

ARR is MRR × 12, a derived measure and not another table. Retention percentages are nonadditive: store numerator and denominator.

**The complication.** Plan switches break any model that classifies movements per subscription. The classification must happen *after* summing to the customer. Keep the subscription key for drill-down, but don't let it decide the category.

## Phase 3
Using `sub_version(subscription_id, customer_id, valid_from, valid_to, mrr)`, produce the MRR movements by month: new, expansion, contraction, churn and reactivation. Customer C1 moved from a $100 plan to a $250 plan on 10 March, as a new subscription.

Say which plausible query would give the CFO's doubled churn.

### Answer
**Wrong answer 1: invoiced cash as MRR.**

{{sql:20_saas_mrr:wrong_invoiced_cash}}

{{table:20_saas_mrr:wrong_invoiced_cash}}

C2's $2,400 annual invoice is $200 of MRR.

**Wrong answer 2: classify per subscription.** March becomes:

{{table:20_saas_mrr:wrong_subscription_grain_march}}

The net is the same as the right answer, so a check of the total passes. That's how this error reached the board: C1's upgrade is shown as $100 of churn and $250 of new business.

**Correct: sum to the customer first, then classify.** `customer_month` holds one row per customer and month end, *including zeros*; without the zero rows a churned customer simply disappears and is never classified.

{{sql:20_saas_mrr:movements}}

{{table:20_saas_mrr:movements}}

C3 left in February and returned in April. `best_before` separates that reactivation from new business.

**Retention, February to March:**

{{table:20_saas_mrr:retention_feb_to_mar}}

Net retention includes upgrades. Gross retention caps each customer at their opening value with `least()`, so it can never exceed 100%. New customers belong in neither.

**Assertion:** the bridge closes in every month.

{{table:20_saas_mrr:bridge_closes}}

## Phase 4
Build the pipeline that maintains the movements. Plan changes arrive late, twice, and corrected. A change dated February can arrive in April. How do you process it without rebuilding every customer, and how do you prove it?

### Answer
**A late record isn't a special case. It means one thing: this customer must be recomputed.** The pipeline stores versions idempotently, collects the affected customers, rebuilds only those, and commits facts, output and batch marker together.

{{py:python/cases/rules.py:movements}}

The rule is a pure function of one customer's versions, so it needs no database to test. The generic part does the dangerous work:

{{py:python/cases/runtime.py:Pipeline.run}}

- **Replay:** the batch id is skipped, and an equal or older version changes nothing.
- **Correction that moves a subscription to another customer:** both customers are rebuilt.
- **Crash:** one transaction, so either everything is there or nothing is.
- **Bad record:** quarantined with a reason. It doesn't stop the batch.
- **Fetching, paging and retries** belong to the stage before, covered in module PY-11.

**Proof.** The tests load the same records 40 times in random order, random batches and with repeats; every run ends in the same output as one clean load, and that output equals the SQL result.

**Production limits.** SQLite stands in for a transactional table. On a lakehouse, use MERGE on the version, then replace the output rows of affected customers in one commit. Two writers for the same customers need optimistic concurrency.

## Phase 5
The month spine is joined with `valid_from <= m and valid_to > m`. At 400,000 subscriptions and 36 months the plan contains a `BroadcastNestedLoopJoin`. What does that mean, will it scale, and what's the alternative?

### Answer
There's no equality in the condition, so Spark can't hash or sort-merge. It broadcasts the 36 months and compares **every subscription with every month**: 14.4 million comparisons, most of them useless. It's linear in subscriptions, so it isn't a disaster, but cost also grows with the spine. A *daily* spine over three years would be thirty times as much work.

The alternative generates only the months in which a subscription was active, with no join.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|
| Range join to month spine | {{CASE-02:1_range_join_to_month_spine:median}} | {{CASE-02:1_range_join_to_month_spine:task_s}} | {{CASE-02:1_range_join_to_month_spine:shuffle_write}} |
| Explode only active months | {{CASE-02:2_explode_only_the_active_months:median}} | {{CASE-02:2_explode_only_the_active_months:task_s}} | {{CASE-02:2_explode_only_the_active_months:shuffle_write}} |

Both return the same 36 rows, and **the rewrite gained nothing**. Either way, {{CASE-02:1_range_join_to_month_spine:rows_BroadcastNestedLoopJoin}} active customer-months come out and have to be aggregated, and that work dominates. Comparing against 36 broadcast rows in memory is cheap.

So the scary operator name was a hypothesis, and the measurement rejected it at this size. I'd keep the simpler join, and rewrite when the spine becomes daily.

Note that `count(distinct customer_id)` with `sum` adds a second aggregation and shuffles one row per customer and month. That is almost the entire shuffle in both variants, and a `customer_month` table with one row per customer would remove it.

## Phase 6
Design the board view. One page. Which visuals, which definitions, and what must a reader *not* be able to do?

### Answer
| Element | Content |
|---|---|
| Header | Closing MRR, change on last month, "data through" date, and whether the month is final |
| Main visual | A waterfall: opening, new, expansion, reactivation, contraction, churn, closing |
| Second | Net and gross retention, 12-month trend, labelled with the cohort they compare |
| Detail | Largest ten movements with customer name, for permitted roles |

Governance: one measure per term in the semantic layer, with its definition visible in a tooltip. Nobody can sum MRR over months, because the measure uses the last month in the selection. Percentages are computed from summed numerators and denominators, so a filter on region gives the right ratio and not an average of ratios.

## Phase 7
On 2 April, an engineer reruns the March job after a timeout. On 3 April, the board pack shows March MRR $41,000 above Finance's figure. Closing MRR no longer equals opening plus movements. Diagnose and recover.

### Answer
1. **Contain.** Mark March as provisional and tell the CFO now. The pack closes today, so offer the last reconciled version.
2. **Read the symptom.** If the bridge doesn't close, the snapshot and the movements come from different runs. A duplicate source load would inflate both and the bridge would still close. So suspect a partial write: the first run wrote the snapshot, timed out, and the rerun appended.
3. **Confirm** with a count per customer and month in the snapshot. Anything above one is the duplicate. Compare the sum of the extra rows with $41,000; if it's not equal, there's a second cause.
4. **Recover** by replacing the March partition from versions, not by deleting rows by hand. Run the bridge check, then compare with Finance per customer.
5. **Prevent.** One commit for both tables, replace instead of append, a uniqueness test on customer and month, and the bridge as a *blocking* check before publication.

## Phase 8
Defend it. "Why not calculate this in the BI tool from invoices? Why keep a snapshot *and* movements? What changes at 50 million customers?"

### Answer
- **BI tool on invoices:** invoices carry cash timing, credits and tax, and can't show a free downgrade next month. The logic would also live in one report.
- **Snapshot and movements:** movements answer "why did it change", the snapshot answers "how much was it". Either can be derived from the other, which is why the bridge is a real test. If I could keep only one, it'd be the versions, since both rebuild from them.
- **At 50 million customers:** store the interval, not a row per month, and expand on read for the months requested. Movements stay small, because most customers don't change. Partition by month, cluster by customer.
- **What I'd give up:** daily MRR. Nobody has asked for it, and it multiplies the snapshot by thirty.
- **What would change my mind:** usage-based pricing. Then recurring revenue is an estimate, and I'd model committed and variable revenue separately.

## Cards
- Q: [Trap] A customer moves from a $100 to a $250 plan through a new subscription. What does subscription-level churn show? | A: $100 churn and $250 new. The net matches the truth, so checking the total doesn't reveal it. At customer level it is $150 expansion.
- Q: [Definition] Is MRR additive? | A: Semi-additive. Add it over customers, never over months. MRR movements are additive over both.
- Q: [Correctness] Why must the customer-month table contain zero rows? | A: Without a zero row, a churned customer has no row in the month of leaving, so lag() never sees the drop and churn is missed.
- Q: [Definition] Net versus gross retention? | A: Both start from last period's customers. Net includes upgrades and can exceed 100%. Gross caps each customer at the opening value and can't.
- Q: [Diagnosis] Opening plus movements no longer equals closing. Duplicate source data or partial write? | A: Partial write is more likely. Duplicate source data inflates snapshot and movements alike, so the bridge would still close.
- Q: [Plan] What causes a BroadcastNestedLoopJoin here? | A: A join with only range conditions. Without an equality key, Spark can't hash or sort-merge, so it compares every pair.

## References
- [Spark: join strategy hints](https://spark.apache.org/docs/latest/sql-performance-tuning.html#join-strategy-hints)
- [Kimball Group: dimensional modeling techniques](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/)
