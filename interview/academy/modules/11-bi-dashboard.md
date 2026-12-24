---
id: BI-01
title: The executive dashboard that is wrong and looks right
area: Semantic layer and BI
minutes: 40
visual: bi01
labs: sql/06_dashboard_validation.sql
evidence: EXECUTED on DuckDB (relational correctness only)
summary: Every KPI needs a definition, a grain, a date role and an expected value before it needs a chart.
---
## Candidate
An executive dashboard shows, for March: net sales, refund rate, average order value (AOV), active customers and sales by category. The CFO has found three things:

- Net sales is $195 here and $185 in the merchandising report.
- AOV by region averages to $63.33, but the headline says $68.75.
- Category sales add up to $345, while company sales are $275.

Which numbers are wrong? Define every KPI so that this can't happen again.

## Learn
### Metric contract
| KPI | Definition | Fact and date role | Additivity | Expected, March |
|---|---|---|---|---:|
| Gross sales | Sum of line amount | Sales, order date | Additive | 275 |
| Net sales (activity) | Gross sales in the month − refunds **issued** in the month | Sales on order date, refunds on refund date | Additive | 195 |
| Net sales (cohort) | Gross sales in the month − all refunds of **those** sales so far | Both on order date | Additive, but March keeps changing | 185 |
| Refund rate (cohort) | Refunds ÷ gross, sale cohort | Order date | Nonadditive | 32.7% |
| AOV | Gross ÷ distinct orders | Order date | Nonadditive | 68.75 |
| Active customers | Distinct customers with a line | Order date | Nonadditive | 3 |
| Category sales | Sum of amount × category weight | Order date | Additive with weights | 275 |

### Diagnosis
1. **$195 against $185: both right.** One $10 refund of a March sale was issued in April. They're two metrics sharing one name. Name them differently and show both definitions.
2. **$63.33 is wrong.** It averages three regional averages with equal weight, so one $25 order counts as much as two orders in West. Ratios are computed from summed parts at the level displayed.
3. **$345 is wrong.** L4 belongs to two categories and its $70 is counted twice. Allocated with weights, the categories add up to 275.

### Filter behaviour is part of the definition
| Interaction | Expected behaviour |
|---|---|
| Region filter | Applies to sales and refunds through the conformed customer dimension, at the sale's version |
| Refund-reason filter | Can't filter sales. Show sales unfiltered with a note, or blank; never silently unchanged |
| Drill from month to order | Refunds with no sale in the month appear in their own row |
| Row-level security | Applied on the dimension; test that a restricted user's total equals the sum of allowed regions |

### Layout that answers the question
Top: net sales against plan, with the as-of time and reconciliation status. Middle: monthly sales and refunds as bars around zero. Bottom: regions as sorted bars. Avoid dual axes, which let the reader see any correlation you like, and don't draw a pie for categories that aren't exclusive.

## Trap
"The numbers tie to the warehouse, so the dashboard is right." The warehouse can carry the same fan-out or the same definition. A dashboard needs tests against **values computed independently from a small known dataset**, not against its own upstream.

## Solution
Put the calculations in one governed layer (a semantic model, a metrics layer or a certified view) and test it:

| Test | Passes when |
|---|---|
| Golden dataset | Five lines and three refunds give exactly the values in the contract |
| Totals | Region and category breakdowns each add up to 275 |
| Bridge | Weights add up to 1 for every line |
| Ratio | Headline AOV = total sales ÷ total orders, for every filter |
| Security | Sum over permitted regions = what the restricted user sees |
| Freshness | Age and completeness are displayed, and turn the header amber past the SLA |

### 60–90 second answer
"Only two of the three are errors. The net sales gap is a definition: one report takes refunds when issued, the other assigns them to the original sale. A March sale refunded in April explains the $10. I'd publish both under different names. AOV by region was averaged again, giving small regions equal weight; it must be total sales over total orders at each level. Category sales are inflated because a product sits in two categories, so I'd allocate with weights that add up to one, and label any unallocated view. Then I'd move the definitions into one semantic layer with a golden dataset in CI, so that a change to a measure which moves a known answer fails the build."

## Followups
1. Q: Someone sums active customers across regions and gets 4. Fix it.
   A: Three is right: C1 bought in West and in East. Distinct counts can't be added. The total must be computed at total level, or from mergeable sketches such as HLL if approximation is acceptable, and labelled as approximate.
2. Q: The cohort refund rate for the latest month always looks excellent. Why?
   A: Recent sales haven't had time to be refunded. I'd compare cohorts at the same age, for example refunds within 30 days, and mark immature months.
3. Q: The CEO wants one number for net sales. Which?
   A: The one that matches the ledger, normally activity-based, because closed months don't move. The cohort version stays available for merchandising decisions.
4. Q: The dashboard is slow, so an analyst proposes a pre-aggregated table by day, region and category.
   A: Fine for additive measures. AOV needs both numerator and denominator stored, and distinct customers can't be rolled up from it at all. I'd also check that category weights were applied before the aggregation.
5. Q: A user filters to refunds in April and sees gross sales of zero. Bug?
   A: Correct for the activity view, since there were no April sales, but confusing. The tile should name its date role: "Sales by order date" and "Refunds by refund date".

## Cards
- Q: [Trap] Why is the average of regional AOVs wrong? | A: It weights regions equally regardless of order count. Divide total sales by total orders.
- Q: [Definition] Activity-based versus cohort-based net sales? | A: Activity subtracts refunds issued in the period. Cohort subtracts refunds belonging to the period's sales, whenever issued, so past periods keep changing.
- Q: [Trap] Customers by region add up to more than total customers. Error? | A: No. Distinct counts are nonadditive; one customer can buy in two regions. The total must be computed on its own.
- Q: [Scenario] Category totals exceed company sales by exactly one product's sales. Cause? | A: That product is in two categories and is counted fully in both.
- Q: [Architecture] What is a golden dataset? | A: A tiny input with hand-checked answers that runs in CI. A metric change that moves a known answer fails the build.
- Q: [Diagnosis] The latest month's refund rate looks unusually low. Why be careful? | A: The cohort is immature: refunds arrive later. Compare at equal age.
- Q: [Trade-off] Pre-aggregate distinct counts? | A: Exact counts don't roll up. Store a mergeable sketch and accept a known error, or compute from detail.
- Q: [Trap] A filter on refund reason leaves the sales tile unchanged. What must the page do? | A: Say so. Otherwise the reader divides filtered refunds by unfiltered sales.
- Q: [Follow-up] The dashboard equals the warehouse. Is it correct? | A: It is consistent. Correctness needs an independent expected value.
- Q: [Trap] What does a dual-axis chart risk? | A: The scales are arbitrary, so apparent correlation and crossings are created by the author. Use two aligned charts or an index.

## References
- [Microsoft: star schema guidance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
- [Microsoft: many-to-many relationship guidance](https://learn.microsoft.com/en-us/power-bi/guidance/relationships-many-to-many)
- [Apache DataSketches: HLL](https://datasketches.apache.org/docs/HLL/HllSketches.html)
