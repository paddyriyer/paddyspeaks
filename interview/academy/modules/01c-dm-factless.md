---
id: DM-04
title: Factless facts: what did not sell
area: Dimensional modeling
minutes: 45
visual: dm04
labs: sql/32_dm_factless.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: A sales table can't show what never happened. Record what was offered, compare, and separate "nobody wanted it" from "the shelf was empty".
---
## Candidate
A retailer runs a promotion for three days in two stores. The report says that **all promoted products sold**. A store manager says that one promoted product didn't sell a single unit.

You have `sale` (date, store, product, quantity), a daily `stock` table, and a spreadsheet with the products on promotion in each store. One product, P3 in store S2, was promoted on the first day only.

Which promoted products didn't sell? And was it the customers or the shelf?

## Learn
### Facts record what happened
No sale means no row. So you can't find a product that didn't sell by looking at sales. You need a second list: what **could** have happened.

### Two kinds of fact without a measure
| Kind | One row is | Example |
|---|---|---|
| Coverage | something that was possible | product on promotion in a store |
| Activity | something that happened, with no number attached | student attended a class |

People call them **factless**: they hold only keys. You count rows. The interesting question is usually the difference between the two: possible, but didn't happen.

### Range or one row per day
| Form | Rows here | Good for |
|---|---:|---|
| `valid_from`, `valid_to` | {{cell:32_dm_factless:sizes:0:0}} | small, easy to correct |
| one row per day | {{cell:32_dm_factless:sizes:0:1}} | simple equality joins, daily counts |

With 50,000 products in 1,000 stores for a year, one row per day would be 18 billion rows. Keep the range, and expand it in the query for the days you need.

## Trap
Count promoted products from the sales table:

{{table:32_dm_factless:wrong_from_sales}}

3 of 3, so 100%. But the second 3 was counted from the same sales. A product that never sold is in neither number. The 16 units also include sales of P3 after its promotion had ended.

## Solution
**1. Start from coverage,** and left join the sales inside the promotion dates:

{{sql:32_dm_factless:coverage_result}}

{{table:32_dm_factless:coverage_result}}

Two of the five offers sold nothing.

**2. Ask why.** Add the stock snapshot, day by day:

{{table:32_dm_factless:why_no_sale}}

- **S1, P2** was never in stock. The promotion couldn't work, and that's a supply problem.
- **S2, P2** was on the shelf for three days and nobody bought it. That's a product or price problem.

The first report hid both. A simpler second report would have blamed the customers for both.

### The model
| Table | One row is | Key |
|---|---|---|
| `fact_promotion_coverage` | one product, promoted in one store, for one period | promotion, store, product, `valid_from` |
| `fact_sale` | one line of a receipt | receipt, line |
| `fact_stock_day` | one product, one store, one day | date, store, product |

All three share store, product and date. Without shared keys, the comparison isn't possible.

**Lineage:** promotion planning → coverage; tills → sales; stock system → snapshot. They meet only in the report, after each has been brought to the grain "offer".

### 60–90 second answer
"A sales fact holds only what sold, so a product with no sales isn't in it, and the 100% was counted against itself. I'd add a coverage fact: one row per product, store and promotion period. It has no measures, only keys. The report starts from coverage and left joins sales within the promotion dates, so offers with zero show up. Then I'd join the daily stock snapshot, because 'no sale' has two very different causes: nobody wanted it, or it wasn't there. I'd store coverage as a date range, since one row per day is many times larger, and test that ranges don't overlap."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| Two promotions on the same product | Each sale is counted for both | Report it as "touched by", or agree which promotion wins |
| The promotion ends early in one store | Sales after the end are counted | Close the range for that store only |
| "Whole category is on promotion" | New products are added later | Expand the category to products on each day |
| Stock is counted once a week | "In stock" is a guess between counts | Show the age of the last count |

## Followups
1. Q: Why not add rows with quantity zero to the sales fact?
   A: Then a row no longer means a receipt line, and counts of sales and averages break. The number of possible zeros is also much larger than the number of sales. Keep possible and actual apart.
2. Q: Marketing says that the promotion raised sales by 20%. Can this model prove it?
   A: No. It shows what was offered and what sold. To claim an effect, you need a comparison: similar stores without the promotion, or the same store before it. Coverage helps with that, since it also tells you which stores were *not* covered.
3. Q: Give another example of coverage.
   A: Students enrolled in a course against students who attended. Patients due for a check-up against those who came. Machines planned to run against those that did. In each, the missing rows are the message.
4. Q: How do you count the days on which a product was offered, from ranges?
   A: Expand the range against a calendar, or subtract the dates. Clip it to the reporting period first. If ranges overlap, days are counted twice, so test for overlaps.
5. Q: The left join gives sales for a promotion with dates in the WHERE clause. What happens?
   A: Offers without a sale have NULL there, the condition isn't true, and the rows disappear. The left join has become an inner join. The dates belong in the ON clause.
6. Q: Is a factless fact the same as a bridge table?
   A: They look alike, since both hold keys only. A bridge resolves a many-to-many relationship between a fact and a dimension. A coverage fact is a business process of its own: somebody decided on that offer, on a date. You'd count its rows in a report.

## Cards
- Q: [Definition] What is a factless fact table? | A: A fact with keys and no measures. It records that something happened or was possible, and you count its rows.
- Q: [Trap] Why can't a sales fact show which products didn't sell? | A: No sale means no row. You need a list of what was offered.
- Q: [Pattern] How do you find "offered but not sold"? | A: Start from coverage, left join the sales, and keep the offers without a match.
- Q: [Trap] A left join with the sales date in WHERE loses the zeros. Why? | A: The date is NULL for them, so the condition isn't true. Put it in the ON clause.
- Q: [Scenario] A promoted product sold nothing. What do you check before blaming demand? | A: Whether it was in stock on those days.
- Q: [Trade-off] Coverage as a date range or one row per day? | A: The range is much smaller and easier to correct. Daily rows make joins and counts simpler.
- Q: [Data quality] Which test do coverage ranges need? | A: No overlap for the same promotion, store and product.
- Q: [Trap] What's wrong with adding zero-quantity rows to the sales fact? | A: A row no longer means a sale, so counts and averages break.
- Q: [Example] Name a coverage and activity pair outside retail. | A: Students enrolled and students who attended.
- Q: [Limit] Does coverage prove that a promotion worked? | A: No. That needs a comparison group. Coverage only tells you who was offered what.

## References
- [Kimball Group: factless fact tables](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/factless-fact-table/)
