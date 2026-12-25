---
id: DM-07
title: Type 0, 1, 2, 3 or 6: choose by the question
area: Dimensional modeling
minutes: 50
visual: dm07
labs: sql/35_dm_scd_types.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: The same four sales give three correct regional reports. Which one is wanted decides the type, and Type 2 brings two traps of its own.
---
## Candidate
Customer C1 was in West, moved to North on 10 February and to East on 10 March. C2 has always been in West.

| Sale | Date | Customer | Amount |
|---|---|---|---:|
| 1 | 20 January | C1 | 100 |
| 2 | 20 February | C1 | 40 |
| 3 | 15 March | C1 | 60 |
| 4 | 16 March | C2 | 70 |

Three people ask for sales by region:
- **Finance** wants the numbers they've already published.
- **The head of East** wants all sales of the customers East looks after now.
- **Marketing** wants to know which region won the customer in the first place.

Design one customer dimension for all three.

## Learn
### The types
| Type | What happens to the old value | Question it answers |
|---|---|---|
| 0 | It's never changed | What was it at the start? |
| 1 | It's overwritten | What is it now? |
| 2 | It stays, and a new row is added | What was it at that time? |
| 3 | It moves to a "previous" column | What was it before the last change? |
| 6 | Type 2 rows that also carry the current value | Then **and** now |

People say that Type 6 is 1 + 2 + 3. The type belongs to a **column**, not to a table: one dimension can have a Type 0 region, a Type 1 e-mail and a Type 2 segment.

### How to choose
For each column, ask: "If this changes, should last year's report change?"
- **No** → Type 2.
- **Yes** → Type 1.
- **Both, for different readers** → Type 6.

If nobody can say, keep Type 2. You can always get Type 1 from it, but never the other way round.

## Trap
You've built Type 2. Two mistakes follow.

**"Only current customers"** as a harmless filter:

{{table:35_dm_scd_types:wrong_current_filter}}

The filter on the current row removes each sale that points to an older version. More than half of the money is gone.

**Counting keys instead of customers:**

{{table:35_dm_scd_types:wrong_count}}

A customer who moved twice counts three times. Count the durable `customer_id`.

## Solution
Type 2 rows, with the first and the current region on each row:

{{table:35_dm_scd_types:dim}}

Three reports from one join:

{{table:35_dm_scd_types:three_answers}}

Each column adds up to 270. All three are right.

**Why not Type 3?** The previous column gives North {{cell:35_dm_scd_types:previous:0:1}} and West {{cell:35_dm_scd_types:previous:1:1}}. That's one step back only. After the second move, nobody can tell from that column that C1 was ever in West. Type 3 fits one planned change for everybody at once, such as "before and after the reorganisation".

### Physical cost
A change of the current region updates **all** rows of that customer. For a large dimension, keep the current values in a separate table with one row per customer and join it by `customer_id`. You get the same result, and one row to update.

### The model
| Table | One row is | Key |
|---|---|---|
| `fact_sale` | one sale | `sale_id`; holds `customer_sk` |
| `dim_customer` | one version of one customer | `customer_sk`; unique: `customer_id, valid_from` |

`customer_id` 1 → many versions 1 → many sales. Intervals are half-open and don't overlap.

**Lineage:** customer system → change detected per column → new version or overwrite → key looked up by sale date → three reports.

### 60–90 second answer
"The three reports ask for region at the time, region now and the first region. That's Type 2, Type 1 and Type 0 on the same attribute. I'd build Type 2 rows and add current and first region to each, which is called Type 6. The fact stores the key of the version that was valid at the sale, so the published numbers don't move. The other two are just different columns. Two traps: filtering on the current row removes sales that point to old versions, so I'd never use it to filter a fact. And counts must use the customer id, not the version key. Which type an attribute gets is a business decision per column."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| The whole company is reorganised | A new version for every customer | A Type 3 column for "old structure", or a hierarchy with dates (DM-11) |
| A score changes every day | A version per customer per day | Move it to its own small dimension of score bands, or to a fact |
| A typo is corrected | History shows a move that never happened | Type 1: correct all versions |
| Privacy: a person must be erased | Old versions still hold the name | Overwrite personal columns in **all** versions; keep the keys |

## Followups
1. Q: How do you tell a correction from a real change?
   A: The source has to say so, and it often can't. A workable rule: changes with an effective date are real, and edits without one are corrections. For the few columns where it matters, ask the source team to add a reason code.
2. Q: A Type 2 dimension has 5 million customers and 400 million rows. What do you do?
   A: Find the column that causes the versions. It's usually one: a score, a last-login date or a technical timestamp. Move it out, or stop tracking it. Then rebuild the versions without it, and look up the keys in the facts again.
3. Q: Finance's published numbers use region at the time. The head of East sees other totals. How do you prevent an argument?
   A: Two names in the semantic layer: "Region at sale" and "Current region". Both in the field list, with one sentence of explanation. And the grand totals are equal, which I'd show.
4. Q: Can the fact store `customer_id` and not the version key?
   A: Yes, then each report chooses the version by date with a range join. That's flexible for corrections, but it's slower and easy to get wrong. I'd store both: the version key for daily use, the durable id for restating.
5. Q: What does dbt give you when you use snapshots?
   A: Type 2 rows with valid-from and valid-to, based on comparing the source with the last run. Changes between two runs aren't seen, and the dates are when the change was detected, unless the source has a reliable timestamp.
6. Q: Does Type 2 answer "what did we believe in March"?
   A: No. It says what was true at a time, as we know it today. If a value was corrected later, the old belief is gone. For that you need a second time axis (DM-14).

## Cards
- Q: [Definition] Type 1 against Type 2? | A: Type 1 overwrites, so history shows today's value. Type 2 adds a row, so history shows the value at that time.
- Q: [Definition] What is Type 6? | A: Type 2 rows that also carry the current value, so one join answers "then" and "now".
- Q: [Decision] Which question decides the type of a column? | A: If this changes, should last year's report change?
- Q: [Trap] A report filters the dimension to current rows and joins the fact. Result? | A: Sales that point to older versions are lost.
- Q: [Trap] Why is counting customer_sk wrong in a Type 2 dimension? | A: It counts versions. Count the durable customer id.
- Q: [Limit] When does Type 3 fail? | A: At the second change. It remembers only one step back.
- Q: [Decision] When is Type 3 right? | A: One planned change for everybody, such as reports before and after a reorganisation.
- Q: [Modeling] Does the type belong to the table or the column? | A: The column. One dimension can mix them.
- Q: [Performance] A Type 2 dimension grows very fast. First suspect? | A: One column that changes all the time, such as a score or a timestamp.
- Q: [Compliance] A person must be erased. What about old versions? | A: Overwrite the personal columns in all versions. Keep the keys so that totals stay right.

## References
- [Kimball Group: slowly changing dimension types](https://www.kimballgroup.com/2013/02/design-tip-152-slowly-changing-dimension-types-0-4-5-6-7/)
- [dbt: snapshots](https://docs.getdbt.com/docs/build/snapshots)
