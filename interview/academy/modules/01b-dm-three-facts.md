---
id: DM-03
title: Insurance claims: three fact tables for one process
area: Dimensional modeling
minutes: 55
visual: dm03
labs: sql/31_dm_three_facts.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Transaction, periodic and accumulating snapshots answer different questions. A reopened claim shows what goes wrong when one table has to answer all three.
---
## Candidate
An insurer has one table per claim: `opened_on, closed_on, paid`. It's updated as the claim moves on. Managers ask:

1. How much did we **pay** each month?
2. How many claims were **open** at the end of each month?
3. How **long** does a claim take?

The number of open claims for January was 1 when January was reported. In April the same report says 2. No January claim was added or removed.

| Claim | History |
|---|---|
| A | opened 5 January, paid 500, closed 20 January, **reopened 5 March**, paid 200 |
| B | opened 10 January, paid 300, closed 15 February |
| C | opened 1 February |

What happened? Which tables do you need?

## Learn
### Three kinds of fact
| Kind | One row is | Written | Good for |
|---|---|---|---|
| Transaction | one event | once, never changed | how much, how many, when |
| Periodic snapshot | one thing in one period | once per period | how much is there at the end of each month |
| Accumulating snapshot | one thing, its whole life | updated at each step | how long between steps |

### What each one can't do
- **Transactions** can answer everything, but "open at month end" means replaying each claim's history.
- **A periodic snapshot** doesn't show what happened between two month ends.
- **An accumulating snapshot** keeps only the present. Each update destroys the past.

### Quiet things need rows too
Claim C had no event in March, and yet it was open. A table of events has no March row for C. A periodic snapshot does, and that's its purpose.

## Trap
Compute open claims from the table with one row per claim:

{{table:31_dm_three_facts:wrong_open_from_accumulating}}

Claim A was closed on 31 January. When it was reopened in March, `closed_on` was set back to empty. Now it looks as if it had been open all the time, and January and February have changed.

## Solution
Keep the events, and derive both snapshots from them.

**1. Payments** come from the transactions:

{{table:31_dm_three_facts:transactions}}

**2. Open claims** come from a month-end snapshot. Its rows are never changed:

{{sql:31_dm_three_facts:periodic}}

{{table:31_dm_three_facts:periodic}}

**3. Durations** come from the accumulating snapshot. It needs two closing dates and a counter, because a claim can close twice:

{{table:31_dm_three_facts:accumulating}}

### Watch the paid column
`paid_to_date` in the snapshot is a running total. Summed over three months, it gives {{cell:31_dm_three_facts:wrong_sum_of_snapshots:0:0}} instead of {{cell:31_dm_three_facts:wrong_sum_of_snapshots:0:1}}. Add it over claims, never over months. For money paid in a month, use the transactions.

### The model
| Table | One row is | Key |
|---|---|---|
| `fact_claim_event` | one event of one claim | event id |
| `fact_claim_month` | one claim at one month end | `month_end, claim_id` |
| `fact_claim` | one claim | `claim_id` |

All three share the same claim, policy, customer and date dimensions. `fact_claim` uses the date dimension several times: opened, first closed, last closed.

**Lineage:** claim system → `fact_claim_event` → both snapshots → three reports. If a snapshot is wrong, it can be rebuilt from the events.

### 60–90 second answer
"The table is an accumulating snapshot: one row per claim, updated in place. When claim A was reopened, its closing date was cleared, and so January's open count changed. I'd use three facts. Events are the base: written once, and the source for payments. A month-end snapshot has one row per claim and month and is never changed, so it answers how many were open. The accumulating snapshot stays for durations, with a first and a last closing date and a counter for reopening. Both snapshots are derived from the events, so I can rebuild them. One warning: paid-to-date in the monthly snapshot can be added over claims, but not over months."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| A claim is reopened | One closing date isn't enough | First and last closing date, and a counter |
| An event for January arrives in April | The January snapshot is wrong | Decide: restate it, or post it in April and keep what was reported |
| Millions of old, closed claims | The snapshot grows each month | Stop writing a claim one period after it closes |
| Managers want a daily number | 30 times the rows | Daily for the last 90 days, month ends before that |
| A new step, "expert visit" | The accumulating table needs new columns | Add a date column; the events need no change |

## Followups
1. Q: Why store the snapshot at all? You can compute it from the events.
   A: For a small table I wouldn't. With years of events, "open at the end of each of 60 months" replays all of them each time. The other reason is trust: the stored row is what we reported. If an event arrives late, I can show both numbers.
2. Q: What's the average duration of a claim that was closed twice?
   A: That needs a definition. Time to the first closing measures our promise to the customer. Time to the last closing measures the real effort. I'd store both and name them clearly.
3. Q: The average duration for March looks wonderful. Why be careful?
   A: Only closed claims have a duration. In a young month, just the quick ones are closed. Compare groups by opening month, after the same number of days, and show the share that's still open.
4. Q: How do you load the accumulating snapshot safely twice?
   A: I don't add to it. I recompute the row for each claim that had an event, from all of its events, and merge it on the claim id. Running it again gives the same row.
5. Q: Could Type 2 history on the claim replace the periodic snapshot?
   A: Yes, and it's often smaller: one row per status change with valid dates. Then month-end counts are a range join to a calendar. I'd choose it when claims rarely change. The snapshot wins when something changes in nearly every period, such as a balance.
6. Q: The job for the end of February didn't run. Can you create the snapshot in March?
   A: From the events, yes: take everything up to 28 February. From the current table, no, since it no longer knows how February ended. That's the best argument for keeping the events.

## Cards
- Q: [Definition] What does one row mean in each of the three kinds of fact? | A: Transaction: one event. Periodic snapshot: one thing in one period. Accumulating snapshot: one thing over its whole life.
- Q: [Trap] Why can last January's open count change by itself? | A: It's computed from a table that's updated in place. Reopening a claim cleared its closing date.
- Q: [Decision] Which fact answers "how many were open at month end"? | A: A periodic snapshot, or Type 2 history with a calendar.
- Q: [Decision] Which fact answers "how long between two steps"? | A: An accumulating snapshot with one date per step.
- Q: [Trap] Can you add paid-to-date over months? | A: No. It's a running total. Add it over claims within one month end.
- Q: [Modeling] A process can go back a step. What does the accumulating snapshot need? | A: First and last date for that step, and a counter.
- Q: [Mechanism] Why does a periodic snapshot have rows when nothing happened? | A: Because a quiet item still has a state. A table of events has no row for it.
- Q: [Recovery] A month-end job was missed. When can you still make it up? | A: If the events were kept. A table that's updated in place has lost that state.
- Q: [Trap] Average duration of claims opened this month is very low. Why? | A: Only the quick ones have closed so far. The slow ones have no duration yet.
- Q: [Architecture] Which of the three should be the source of the others? | A: The transactions. Both snapshots can be rebuilt from them.

## References
- [Kimball Group: periodic snapshot](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/periodic-snapshot-fact-table/)
- [Kimball Group: accumulating snapshot](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/accumulating-snapshot-fact-table/)
- [Kimball Group: transaction fact](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/transaction-fact-table/)
