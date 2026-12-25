---
id: DM-15
title: The semantic model: three of four totals are wrong
area: Dimensional modeling
minutes: 55
visual: dm15
labs: sql/43_dm_semantic.sql
evidence: EXECUTED on DuckDB (SQL macros stand in for a semantic layer)
summary: The chart is beautiful and the numbers are wrong. Define each metric once, compute totals from the detail, and mind security and freshness.
---
## Candidate
The sales dashboard shows this for 1 to 3 March:

{{table:43_dm_semantic:wrong_dashboard}}

You know about the data:
- One row of the fact is one **order line**. O2 has two lines.
- Customer C1 moved from West to East and appears in both regions.
- One sale has no known customer.

The CFO trusts only the revenue. Find the other errors. Then define the metrics so that all dashboards agree, and so that a regional manager sees only their own region.

## Learn
### What a semantic model is
It's one place that says what tables mean: which joins are allowed, what each metric is called and how it's computed. Dashboards ask it for "margin by region" and don't write the formula themselves.

### Measures aren't columns
A column has one value per row. A measure is a **formula that runs again at each level**: per region, and once more for the total. That's why a total isn't the sum of the rows above it.

### How filters travel
A filter goes from the dimension to the fact: region → customers → sales. It doesn't go from one fact to another. "Refunds of orders placed in March" needs a measure that says so.

## Trap
All of these look right on the screen:

| Number | Why it's wrong |
|---|---|
| Margin, West: 48.8% | An average over four lines. The sale of 1,000 at 10% weighs as much as a line of 100 at 80% |
| Margin, total: 29.6% | An average of averages |
| Customers, total: 4 | C1 counts in West and in East, and "unknown" counts as a person |
| Orders, West: 4 | Counts lines, not orders |

## Solution
**1. Define each metric once.** Here they're SQL macros. In a real tool, they'd be measures in dbt, LookML or DAX:

{{sql:43_dm_semantic:semantic}}

{{table:43_dm_semantic:semantic}}

The total for customers is 2 and not 1 + 2, because it's counted again. That will confuse people, so write it next to the number: "A customer can be in several regions".

**2. The contract for each number:**

| Metric | Definition | Adds up over regions? |
|---|---|---|
| Revenue | sum of line revenue, by sale date | yes |
| Margin % | (revenue − cost) / revenue, from sums | no |
| Customers | distinct known customer ids | no |
| Orders | distinct order ids | only if an order lies in one region |

**3. Security through the dimension.** A table says which login may see which region. It filters the dimension, and that filters the fact:

{{table:43_dm_semantic:security}}

Two dangers:
- If the login filter is missing, the CFO's three rows and everyone else's multiply the sales. Revenue becomes {{cell:43_dm_semantic:wrong_security:0:2}} instead of {{cell:43_dm_semantic:wrong_security:0:3}}.
- "Unknown" belongs to a region too. Only the CFO sees it here. Someone must be able to, or 50 is missing and nobody notices.

**4. Show how fresh the data are:**

{{table:43_dm_semantic:freshness}}

East has no data for 3 March yet. A chart would show a drop for East. Compare regions only up to the day that **all** of them have loaded, and show that date on the dashboard.

**5. Reconcile after each refresh:**

{{table:43_dm_semantic:reconcile}}

### Which chart
- Revenue by region: bars that start at zero.
- Margin: a dot or a number, **with** the revenue next to it. A high margin on 50 isn't important.
- No pie for customers: the parts don't add up to the total.

### The model
| Table | One row is | Role |
|---|---|---|
| `fact_sales` | one order line | revenue, cost, `order_id` |
| `dim_customer` | one version of one customer | region; includes "unknown" |
| `region_user` | one login and one region | security |

**Lineage:** orders → `fact_sales` → semantic model (joins, metrics, security) → every dashboard, notebook and AI assistant.

### 60–90 second answer
"Revenue is right because it's additive. The others aren't. Margin was averaged over lines, and then averaged again. Customers were added over regions, although one customer moved and one is unknown. Orders counted lines. I'd put the metrics into a semantic model: margin is profit over revenue from sums, customers are distinct known ids, orders are distinct order ids. The total row runs the formula again and doesn't add the rows. Security filters the region dimension through a login table, and I'd test it with real logins. I'd also show until which day all regions are loaded, since a missing day looks like a drop. And after each refresh, revenue is compared with the fact."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| Refunds are added | Two facts in one report | Drill across: each fact has its own measures, joined on shared dimensions |
| Marketing wants "customers" with trials | One name, two meanings | A second metric with its own name |
| Users export to Excel and add up | Wrong totals outside your model | Export the totals as well, and mark metrics that don't add up |
| A summary table is added for speed | Distinct counts and margins break | Store sums and sketches in it, never rates (DM-12) |

## Followups
1. Q: Why not do it all in SQL views?
   A: A view fixes the level. "Margin by region" and "margin by region and month" would be two views, and the total row a third. A measure is computed at whatever level the user asks for. Views are fine as the layer below: clean facts and dimensions.
2. Q: An AI assistant should answer questions about sales. What changes?
   A: It should ask the semantic model, not write SQL on raw tables. Then the joins and formulas are the approved ones, and security applies. It still can pick the wrong metric, so it should show the metric's name, the filters and the date range with each answer.
3. Q: How do you test row-level security?
   A: As a test in the pipeline. For each role, log in as that user, and compare the sum with the expected regions. Then a user without a region: they must see nothing, and not everything. Also check exports, totals and summary tables, since they're often forgotten.
4. Q: The CFO's Excel says 21.7% and the dashboard 21.5%. What do you do first?
   A: Compare numerator and denominator, not the percentages. Then filters: dates, cancelled orders, unknown customers. Usually one of the sums differs by a group of rows you can name. And I'd make that a permanent check.
5. Q: Should filters go in both directions between tables?
   A: By default, no. One direction, from dimension to fact, is easy to predict. Both directions can create two paths between tables, and the result depends on which one is used. Use it in a single measure when a bridge needs it.
6. Q: Who may change a metric's definition?
   A: The business owner approves it, and the change goes through review like code. The new version gets a date and a note on the dashboard. If old numbers change, say so before people find out. A quiet change costs more trust than a wrong number.

## Cards
- Q: [Definition] What does a semantic model contain? | A: Allowed joins, named metrics with one formula each, date roles and security rules.
- Q: [Definition] Measure against column? | A: A column has a value per row. A measure is a formula computed again at each level, including the total.
- Q: [Trap] Why isn't the total of distinct customers the sum of the regions? | A: A customer can be in several regions.
- Q: [Trap] A margin is averaged over order lines. What's wrong? | A: A tiny line weighs as much as a huge one. Divide total profit by total revenue.
- Q: [Mechanism] Which way do filters travel in a star? | A: From the dimension to the fact, not from one fact to another.
- Q: [Security] How does row-level security work in a star? | A: A table of logins filters a dimension, and that filters the facts.
- Q: [Trap] A security table is joined without a login filter. Result? | A: Sales are repeated once for each user who may see them.
- Q: [Freshness] One region hasn't loaded today. What will a chart suggest? | A: That its sales fell. Compare only up to the day all regions are loaded.
- Q: [Test] Which security case is often forgotten? | A: A user with no region at all. They must see nothing.
- Q: [Architecture] Why should an AI assistant query the semantic model? | A: It then uses the approved joins, formulas and security, and doesn't invent its own.

## References
- [dbt: about MetricFlow](https://docs.getdbt.com/docs/build/about-metricflow)
- [Microsoft: star schema guidance](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
- [Microsoft: row-level security guidance](https://learn.microsoft.com/en-us/power-bi/guidance/rls-guidance)
