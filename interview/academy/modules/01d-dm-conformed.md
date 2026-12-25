---
id: DM-05
title: Conformed dimensions: sales against a budget that has no Asia
area: Dimensional modeling
minutes: 50
visual: dm05
labs: sql/33_dm_conformed.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Two teams, two spellings and two levels of detail. How to compare them without repeating one or dropping the other.
---
## Candidate
Sales are recorded per receipt, with a city. The budget comes from Finance as a file: one row per **month and region**. The first comparison shows this for January:

| Region | Sales | Budget |
|---|---:|---:|
| West | 300 | 960 |

Finance planned 320 for West, 100 for Asia-Pacific and 40 for North. The company sold 380 in total, 80 of it in Asia.

Find each error. Then design the model so that the next team can add its own numbers without repeating them.

## Learn
### What conformed means
Two facts share a **conformed dimension** if the same key means the same thing in both, with the same names. Then their results can stand side by side. The same column name isn't enough: here "region" is `Asia` in one system and `APAC` in the other.

### Different levels can still conform
Budget knows months and regions. Sales know days and cities. They fit if the smaller dimension is a **clean summary** of the bigger one: each day is in exactly one month, and each city in exactly one region. Kimball calls this a *shrunken* dimension.

### Drill across
Compare two facts in three steps:
1. Group each fact to the shared level, alone.
2. Join the small results with a **full** join.
3. Check both totals against their sources.

### Bus matrix
| Process | One row is | Day | Month | City | Region | Product |
|---|---|---|---|---|---|---|
| Sales | one receipt line | ✔ | ✔ | ✔ | ✔ | ✔ |
| Budget | one region in one month | | ✔ | | ✔ | |

Sales against budget is possible by month and region. "By product" isn't, and the matrix says so before anybody builds it.

## Trap
Join the budget to the receipts:

{{table:33_dm_conformed:wrong_join_detail}}

Two errors in one query:
- **Repeated:** West has three receipts, so its budget is added three times.
- **Lost:** `ASIA` isn't `APAC`, and North has a budget but no sales. The inner join drops both without a word. 80 of sales and 140 of budget are missing.

A left join from sales would bring Asia back and still lose North.

## Solution
**1. Find members that don't match, before you compare:**

{{table:33_dm_conformed:conformance_check}}

**2. Write the match down once,** in a `region` table with one row per region and the code of each source. Its owner is a person, not a CASE expression in three reports.

**3. Group first, then full join:**

{{sql:33_dm_conformed:correct}}

{{table:33_dm_conformed:correct}}

**4. Compare with the sources:**

{{table:33_dm_conformed:totals}}

### The model
| Table | One row is | Key |
|---|---|---|
| `fact_sales` | one receipt line | receipt, line |
| `fact_budget` | one region in one month, one budget version | month, region, version |
| `dim_city` | one city, with its region | `city_key` |
| `dim_region` | one region, with the code of each source | `region_key` |

`dim_region` is built **from** the same source as `dim_city`, so the two can't disagree.

**Lineage:** tills → `fact_sales` → by region and month ↘ comparison ↙ `fact_budget` ← code mapping ← Finance file.

### 60–90 second answer
"There are two errors. The budget is per month and region, but it was joined to receipts, so each receipt repeats it. And the region codes don't match, so an inner join drops Asia, and North has no sales at all. I'd group sales to month and region first, map the budget codes through one region table, and full join the two small results. Then I'd check both totals against their sources, which catches lost and repeated rows at once. For the long term, region becomes a conformed dimension with an owner. New codes that aren't mapped stop the load or go to an 'unmapped' row, and they're never dropped."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| Finance sends a revised budget in June | Two budgets are added up | A version in the key, and one version chosen per report |
| A city moves to another region | Old sales move too | Decide for this report: region then, or region now |
| Someone wants budget by day | It doesn't exist | Divide by working days as an agreed rule, labelled as an estimate |
| A team adds its own region list | Two truths | Map it to the shared dimension, or give it another name |

## Followups
1. Q: Two departments define "active customer" differently. Do you force one definition?
   A: Not always. If both definitions have a use, they get two names, such as "active buyers" and "active subscribers". What can't stay is one name with two meanings. Conformed also means that measures with the same name use the same formula.
2. Q: Who decides on conformed dimensions?
   A: A named business owner for each, usually the department that creates the data. The data team runs the matching and reports what doesn't match. Without an owner, the mapping is outdated in months.
3. Q: We have forty teams with their own data products. Is one shared dimension realistic?
   A: For a few, yes: customer, product, date, organisation. Share those as published tables with an owner and a contract. Everything else can stay local. If a team can't adopt the shared key, ask for a mapping to it.
4. Q: An unknown budget code arrives on the closing day. Stop the load?
   A: I'd load it to an "unmapped" region, so totals stay right, and raise an alert. Stopping would hold back the whole report for one code. Dropping it is the only wrong choice.
5. Q: Why a full join and not a left join from the bigger table?
   A: Because either side can be missing. A region can have a budget and no sales yet, or sales and no budget. Both are exactly what a comparison should show.
6. Q: How is a shrunken dimension different from a snowflake?
   A: A snowflake splits one dimension into linked tables, and the fact joins through them. A shrunken dimension serves another fact with less detail directly. Both may contain the same region table.

## Cards
- Q: [Definition] When is a dimension conformed? | A: When the same key and the same names mean the same thing in every fact that uses it.
- Q: [Pattern] What are the steps of drilling across? | A: Group each fact to the shared level alone, full join the results, compare both totals with their sources.
- Q: [Trap] A monthly budget is joined to daily sales. What happens? | A: The budget is repeated for each sales row of that month and region.
- Q: [Trap] Region codes differ between two sources. How does an inner join show it? | A: It doesn't. The rows vanish without an error.
- Q: [Definition] What is a shrunken dimension? | A: A summary of a bigger dimension for a fact with less detail, such as month instead of day. Each detail belongs to exactly one summary row.
- Q: [Decision] Why a full join between budget and sales? | A: Either side can be missing, and both cases matter in the comparison.
- Q: [Data quality] An unmapped code arrives. What should the load do? | A: Assign it to an "unmapped" member and alert. Totals stay right.
- Q: [Architecture] What does a bus matrix show about sales against budget? | A: The dimensions they share. Only those can be used for the comparison.
- Q: [Modeling] What must be in the key of a budget fact besides month and region? | A: The budget version. Otherwise a revision is added to the original.
- Q: [Governance] Two teams use one metric name for two formulas. What do you do? | A: Agree on one formula, or give them two names.

## References
- [Kimball Group: conformed dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/conformed-dimension/)
- [Kimball Group: drilling across](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/drilling-across/)
- [Kimball Group: shrunken dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/shrunken-rollup-dimension/)
