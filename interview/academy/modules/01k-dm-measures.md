---
id: DM-12
title: Additive, semi-additive, nonadditive: every rate rose and the total fell
area: Dimensional modeling
minutes: 45
visual: dm12
labs: sql/40_dm_measures.sql, sql/03_inventory_semiadditive.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Conversion improved on every device, and overall it halved. Which numbers may be added, and what to store so that the rest still work.
---
## Candidate
A shop's weekly conversion rate:

| Device | Week 1 | Week 2 |
|---|---:|---:|
| Mobile | 10% | 12% |
| Desktop | 30% | 32% |
| **All** | **28%** | **14%** |

The product team celebrates, because both rates went up. The CEO sees that the total has halved, and says that your dashboard is broken.

1. Is it broken?
2. The team stores rates and daily customer counts in a summary table, to make the dashboard fast. What should it store?

## Learn
### Three kinds of measure
| Kind | May be added over | Examples |
|---|---|---|
| Additive | everything | revenue, orders, visits |
| Semi-additive | everything except time | account balance, stock, headcount |
| Nonadditive | nothing | rates, averages, distinct counts, medians |

### Store the parts, not the result
| You want | Store | Compute at the end |
|---|---|---|
| conversion | orders, visits | sum of orders / sum of visits |
| average order value | revenue, orders | sum / sum |
| distinct customers | the set of customers, or a **sketch** | size of the union |
| median | the distribution: a histogram or a sketch | from the merged distribution |

A sketch is a small summary that can be merged. HyperLogLog, for example, estimates distinct counts with an error of about 1 to 2%, depending on its size.

### Semi-additive
100 on Monday and 100 on Tuesday isn't 200 in the account. Over time, take the last value or the average. Lab 03 shows what happens when a product has no row on the last day.

## Trap
**Average the rates:**

{{table:40_dm_measures:wrong_average_of_rates}}

The average says that conversion rose from 20% to 22%. In fact it fell from 28% to 14%. An average of rates gives 100 visits the same weight as 900.

**Add up daily distinct customers:** that gives {{cell:40_dm_measures:distinct_customers:0:0}}, and there are {{cell:40_dm_measures:distinct_customers:0:1}}. Customer `a` came on three days.

## Solution
**1. The dashboard is right.** Compute the rate from sums, at each level:

{{sql:40_dm_measures:conversion}}

{{table:40_dm_measures:conversion}}

**2. Explain the change.** Split it into two parts:

{{table:40_dm_measures:mix}}

- **Rate effect:** customers on each device bought more often. That adds 2 points.
- **Mix effect:** visits moved from desktop, where people buy, to mobile, where they mostly look. That costs 16 points.

This is **Simpson's paradox**. Both groups improve, and the total falls, because the sizes of the groups changed. So the next question isn't "what's broken in the dashboard?", but "where did 800 mobile visits come from?" Perhaps a campaign, perhaps a bot.

**3. Store parts that can be merged.** One set of customers per day gives the right answer for any period:

{{sql:40_dm_measures:mergeable}}

The merged count is {{cell:40_dm_measures:mergeable:0:0}}. For millions of customers, store a sketch and not the set.

### The model
| Table | One row is | Measures |
|---|---|---|
| `fact_visit` | one visit | `ordered` (0 or 1), `revenue` |
| `agg_day_device` | one day and device | visits, orders, revenue, customer sketch |

No rate is stored anywhere. The semantic layer holds the formula once.

**Lineage:** web events → `fact_visit` → summary with sums and sketches → rate computed at the level the user asks for.

### 60–90 second answer
"The dashboard is right. Each device improved, but the traffic moved to mobile, which converts much less. The split shows plus 2 points from better rates and minus 16 from the mix. That's Simpson's paradox. For the summary table, I'd store only what can be added or merged: visits, orders and revenue. Rates are computed last, as a sum over a sum, at the level the user picks. Distinct customers can't be added across days, so I'd store a mergeable sketch per day, and say that it's an estimate. Balances and stock may be added over accounts and products, but not over time."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| A weekly average per customer | An average of averages again | Sum of values and number of customers; divide last |
| Finance needs exact distinct counts | A sketch is an estimate | Exact count from the detail for month end, sketch for exploring |
| Margin % in a total row | The tool averages the lines | A measure with its own formula for totals |
| Prices in several currencies | Revenue isn't additive any more | Add an amount in one reporting currency, with the rate used |

## Followups
1. Q: Which of the two effects should the product team be judged on?
   A: The rate effect, since they influence the page and not the traffic. Marketing owns the mix. But I'd check that the groups are comparable: the new mobile visitors may be different people, and then the rate has changed for that reason too.
2. Q: Does your split into two effects have only one correct form?
   A: No. I used the old shares for the rate and the new rates for the mix. The other way round gives slightly different parts and the same sum. Choose one, write it down, and keep it.
3. Q: How do you store a median in a summary table?
   A: You can't combine medians. Store a sketch of the distribution, such as a t-digest or KLL, or a histogram with fixed limits, and merge them. Or compute from the detail if it's fast enough.
4. Q: Is headcount additive over departments?
   A: On one day, yes, if each person belongs to one department. If someone is split between two, count full-time equivalents, which add up. Over months it's semi-additive: take the month end or the average.
5. Q: An HLL sketch says 1.02 million and Finance says 1.00 million. Who is right?
   A: Finance, if they counted exactly. The sketch is within its expected error. The mistake is showing it as an exact number. I'd label it as an estimate and never use it in a reconciliation.
6. Q: Can you always make a measure additive by going to the lowest grain?
   A: Sums, yes. A distinct count stays nonadditive at any grain: at the lowest one it's simply a column you can count. What changes is that you *can* compute it correctly, because the detail is there.

## Cards
- Q: [Definition] What does semi-additive mean? | A: It can be added over some dimensions but not over time. Balances, stock and headcount are examples.
- Q: [Trap] Conversion is 10% on 100 visits and 30% on 900. Overall? | A: 28%: 280 orders over 1,000 visits. The average of 20% is wrong.
- Q: [Mechanism] Every segment's rate rises and the total falls. How? | A: The mix moved towards segments with a low rate. That's Simpson's paradox.
- Q: [Rule] What do you store for a rate? | A: Its numerator and denominator. Divide last, at the level asked for.
- Q: [Trap] Why can't daily distinct customers be added to a month? | A: A customer who came on several days is counted several times.
- Q: [Technique] How do you store distinct counts that can be combined? | A: As a mergeable sketch such as HyperLogLog, or as the set itself if it's small.
- Q: [Limit] When is a sketch the wrong tool? | A: When the number must be exact, for example in a reconciliation or a contract.
- Q: [Technique] How do you explain a changed total rate? | A: Split it into a rate effect and a mix effect.
- Q: [Decision] How do you combine a balance over a month? | A: Last value or average, whichever the business defines. Never the sum.
- Q: [Modeling] Can medians per day be combined to a median per month? | A: No. Merge the distributions, or go back to the detail.

## References
- [Kimball Group: additive, semi-additive and nonadditive facts](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/additive-semi-additive-non-additive-fact/)
- [Simpson's paradox (Stanford Encyclopedia of Philosophy)](https://plato.stanford.edu/entries/paradox-simpson/)
- [Apache DataSketches](https://datasketches.apache.org/)
