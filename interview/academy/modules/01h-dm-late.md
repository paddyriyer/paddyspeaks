---
id: DM-09
title: Late facts, late dimensions, and the customer nobody knew
area: Dimensional modeling
minutes: 50
visual: dm09
labs: sql/37_dm_late.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Three kinds of late data need three different repairs. One of them must change rows that were already loaded.
---
## Candidate
Customer C1 lived in West and moved to East on 10 March. These sales arrive:

| Sale | Customer | Sale date | Arrived | Amount |
|---|---|---|---|---:|
| 1 | C1 | 2 March | 2 March | 100 |
| 2 | **C9** | 12 March | 12 March | 25 |
| 3 | C1 | **5 March** | 20 March | 40 |
| 4 | C9 | 16 March | 16 March | 15 |

- Nobody knows C9 on 12 March. On 14 March the customer system delivers it: region South.
- On 25 March the customer system says that C1 moved on **4 March**, not on 10 March.

The report shows 140. The tills say 180. Handle all three cases.

## Learn
### Three kinds of late
| What is late | Example | Repair |
|---|---|---|
| The dimension row | sale for an unknown customer | a placeholder now, filled in later |
| The fact | a sale from 5 March arrives on the 20th | look up the version that was valid **on 5 March** |
| A change in the dimension | the move was really on 4 March | move the boundary, then correct the facts in between |

The first two don't touch loaded facts. The third does.

### An inferred member
It's a dimension row that contains only the key and a flag that says "inferred". The fact can be loaded at once and points to a real row. Later the attributes are filled in **in the same row**, and the fact needs no change.

## Trap
**Drop what doesn't match:**

{{table:37_dm_late:wrong_inner_join}}

**Or add C9 as a new version from the day it was delivered:**

{{table:37_dm_late:wrong_new_version}}

The sale from 12 March stays in "Unknown" for ever. But C9 didn't move to South on 14 March. We just learned about it on that day.

## Solution
**1. Unknown customer: a placeholder, then fill it in.** Totals are right from the first day:

{{table:37_dm_late:inferred}}

When the real data arrive, update the row in place:

{{table:37_dm_late:enriched}}

After that, C9 is an ordinary Type 2 customer. The next change creates a version.

**2. Late fact: use the sale date, not today.**

{{table:37_dm_late:late_fact}}

If you look up the current row, a sale from 5 March goes to East, five days before C1 moved there.

**3. Late change: move the boundary, and find the facts it affects.**

{{sql:37_dm_late:late_dimension}}

{{table:37_dm_late:late_dimension}}

Sale 3, from 5 March, now lies after the move. Its key has to change:

{{table:37_dm_late:after_fix}}

Still 180 in total. If March is already closed, that's no longer a technical question. Finance decides whether to restate the month or to leave it.

### The model
| Table | One row is | Columns for late data |
|---|---|---|
| `fact_sale` | one sale | `sale_date`, `loaded_on`, `customer_id` next to `customer_sk` |
| `dim_customer` | one version of one customer | `valid_from`, `valid_to`, `inferred` |

The fact keeps `customer_id`. Without it, you couldn't look the version up again.

**Lineage:** tills → lookup by sale date → found, or placeholder → fact. Customer system → fill in or new version → list of facts to correct.

### 60–90 second answer
"I separate three cases. If the customer is unknown, I insert a placeholder row and load the sale, so totals are right at once. When the customer arrives, I fill in that same row; a new version would leave the first sale in Unknown. If a sale is late, I look up the version valid on the sale date, never the current one. If a change is late, I move the boundary between two versions and correct the facts between the old and the new date. That's the only case that changes loaded facts. For a closed month, Finance decides whether to restate. I'd watch the number and age of placeholders: they should go to zero."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| The customer never arrives | "Unknown" grows quietly | Alert on the age of placeholders, and send the list to the source |
| The key was a typo | A placeholder for nobody | Correct the sale; mark the placeholder as invalid, don't delete it |
| The late sale belongs to a closed month | Published numbers change | Post it in the open month with its real sale date, or restate officially |
| Two jobs create the same placeholder | Two rows for C9 | One insert per key: merge on `customer_id`, and a uniqueness test |

## Followups
1. Q: Why not send all unknown customers to one row, "Unknown", with key 0?
   A: Then you can't tell them apart. When C9 arrives, you don't know which of the sales on row 0 are C9's, unless the fact also keeps the source id. One placeholder per customer repairs itself.
2. Q: When is a single "Unknown" row right?
   A: When the source sends no customer at all, such as an anonymous cash sale. Nothing will arrive later. Keep that apart from "not known yet": one is final, the other is a job to do.
3. Q: How long do you accept late facts?
   A: I'd measure it: how many days after the sale do 99.9% arrive? The daily load goes back that far. Anything later goes through a separate path with an alert. The limit is agreed with Finance, since it decides when a month is final.
4. Q: Your correction changes keys in the fact table. How do you do it safely on a big table?
   A: First write the list of affected facts, like `to_fix`, and look at its size. Then merge by sale id, limited to the partitions of the dates concerned. Compare the totals before and after: the sum must be the same, and only the regions may move.
5. Q: How do you know which rows were corrected?
   A: Keep the list, with the old key, the new key, the date and the reason. When someone asks why West fell by 40, the answer is one query.
6. Q: Would streaming change this?
   A: The cases are the same, just more frequent. A stream joins with the customers it knows at that moment. So the placeholder is even more useful, and there's a regular batch job that fills in and corrects.

## Cards
- Q: [Definition] What is an inferred member? | A: A dimension row created from a fact's key before the real data arrive. It's flagged and filled in later.
- Q: [Trap] The real data for an inferred customer arrive. New version or same row? | A: Same row. A new version would leave the first facts in "Unknown".
- Q: [Correctness] A sale from 5 March arrives on 20 March. Which customer version? | A: The one valid on 5 March.
- Q: [Mechanism] Which kind of late data changes facts already loaded? | A: A late change in the dimension. Facts between the old and new boundary need another key.
- Q: [Modeling] Why keep the source id in the fact next to the surrogate key? | A: So the version can be looked up again after a correction.
- Q: [Decision] One Unknown row for all, or one placeholder per customer? | A: One per customer if data will arrive. One shared row if there was never a customer.
- Q: [Monitoring] What do you watch about placeholders? | A: Their number and age. They should be filled in within a known time.
- Q: [Verification] What must stay equal when facts get new keys? | A: The total. Only its split between members may change.
- Q: [Governance] A late sale belongs to a closed month. Who decides? | A: Finance: restate the month, or post it in the open one.
- Q: [Recovery] What should a correction leave behind? | A: The old key, the new key, the date and the reason for each fact.

## References
- [Kimball Group: late arriving dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/late-arriving-dimension/)
- [Kimball Group: late arriving facts](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/late-arriving-fact/)
