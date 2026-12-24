---
id: DM-01
title: Omnichannel retail: one sale, many shipments, many refunds
area: Dimensional modeling
minutes: 60
visual: dm01
labs: sql/01_retail_model.sql, sql/07_retail_star_ddl.sql, sql/06_dashboard_validation.sql
evidence: EXECUTED on DuckDB (relational correctness only)
summary: Declare the grain, keep each process in its own fact, and survive ten changes to the requirements.
---
## Candidate
A retailer sells online and in stores. An order can ship in several parcels, and a line can be refunded more than once, months later. The CFO wants **net sales by customer region and month**. The commerce team wants **fulfilment speed**. Both say today's dashboard is wrong and that the two teams' numbers never agree.

Sources: `orders`, `order_lines`, `shipments`, `shipment_lines`, `refunds`, `customers` (overwritten in place), `products`. Scenario volume: 40M order lines a day, data usable by 06:00, seven years of history.

Design the analytical model. Say what you would ask first.

## Learn
### What the interviewer is testing
Whether you **declare grain before drawing tables**. Everything else in the discussion (keys, history, additivity, performance) follows from one sentence per fact table: "one row is …".

### Questions worth asking first
| Question | Why the answer changes the model |
|---|---|
| Is a refund reported in the month of the sale or the month of the refund? | Two valid numbers. Finance usually closes on refund date; merchandising wants the sale cohort |
| Region of the customer then, or now? | Decides whether Type 2 history is needed, and which key a report joins on |
| Is region the customer's, the store's or the ship-to address's? | Three different dimensions share the word "region" |
| Is a sale recognised at order, shipment or delivery? | Changes which date role drives revenue |
| Can a closed month change? | Decides between restating and posting an adjustment |

### Bus matrix
| Business process | Grain: one row is | Date | Customer | Product | Store | Carrier |
|---|---|---|---|---|---|---|
| Sales | one order line | order | ✔ | ✔ | ✔ | |
| Shipping | one order line in one shipment | ship, delivery | ✔ | ✔ | ✔ | ✔ |
| Refunds | one refund of one order line | refund, original sale | ✔ | ✔ | ✔ | |
| Fulfilment | one order line, **updated** as milestones pass | order, ship, deliver | ✔ | ✔ | ✔ | ✔ |
| Inventory | one product, one location, one day | snapshot | | ✔ | ✔ | |

A tick means the *same* dimension with the same keys and meanings. That is what conformed means, and it is what allows two facts to be compared at all.

### Logical model
| Table | Key | Important columns |
|---|---|---|
| `fact_sales_line` | `order_line_id` | `order_id` (degenerate), `order_date_key`, `customer_sk`, `product_sk`, `store_sk`, `gross_amount` |
| `fact_shipment_line` | `shipment_id, order_line_id` | `ship_date_key`, `carrier_sk`, `shipped_qty` |
| `fact_refund_line` | `refund_id` | `order_line_id`, `refund_date_key`, `sale_customer_sk`, `refund_amount` |
| `fact_fulfilment` | `order_line_id` | milestone date keys, lag days (accumulating snapshot) |
| `dim_customer` | `customer_sk` | `customer_id` (business key), `region`, `valid_from`, `valid_to`, `is_inferred` |
| `dim_date` | `date_key` | calendar and versioned fiscal attributes; plays the order, ship and refund roles |

Cardinality: `dim_customer` 1 → many `fact_sales_line`; `fact_sales_line` 1 → many shipments; `fact_sales_line` 1 → many refunds. **No arrow connects shipments to refunds**, because the business has no such relationship. The wrong model invents it.

### Measures
| Measure | Additivity | Consequence |
|---|---|---|
| `gross_amount`, `refund_amount` | Additive | Sum over any dimension |
| On-hand inventory | Semi-additive | Sum over products, never over days |
| Refund rate, average order value | Nonadditive | Store numerator and denominator; divide last |
| Distinct customers | Nonadditive | Recompute at the requested level, or use a mergeable sketch |

### Logical versus physical
The star is the contract. On a lakehouse the physical layout is a separate decision: partition or cluster facts by event date, add `customer_sk` as a clustering column only if queries filter on it, and keep `order_date` on the fact beside the surrogate key so that a plain date filter prunes files without waiting for a join.

## Trap
One wide table at "order line × shipment × refund", because "analysts dislike joins".

- It has no nameable grain. Try finishing the sentence "one row is …".
- L1 (a $100 line, two shipments, two refunds) appears four times, so sales read $400.
- `SUM(DISTINCT)` seems to repair sales, and then collapses two genuine $10 refunds into one.
- Lines that never shipped or were never refunded vanish if the joins are inner joins.

## Solution
Keep three facts and **drill across**: aggregate each fact to the report's grain on conformed dimensions, then join the small results.

```sql
with s as (select region, sum(gross_amount) v
           from fact_sales_line join dim_customer using (customer_sk) group by 1),
     r as (select region, sum(refund_amount) v
           from fact_refund_line join dim_customer on customer_sk = sale_customer_sk group by 1)
select region, coalesce(s.v, 0) sales, coalesce(r.v, 0) refunds
from s full join r using (region);
```

The full join matters: a region can have refunds this month and no sales.

`fact_refund_line` carries `sale_customer_sk`, copied from the sale. The refund is then attributed to the region that got the revenue, even if the customer has moved since.

### 60–90 second answer
"I'd start with the processes, not the tables: selling, shipping and refunding are three events with three grains. I'd declare one fact for each: order line, shipment line, refund line. They share conformed date, customer, product and store dimensions. Customer is Type 2 because the CFO needs region as it was at the sale, and I'd confirm that. I would not join the facts row to row, because a line with two shipments and two refunds becomes four rows and $100 turns into $400. I'd aggregate each fact to the report grain and then join. Refund timing is a definition I need from Finance; the model supports both answers because the refund row carries both dates. To prove it, I'd reconcile each fact to its source by key, and test that adding shipments never changes sales."

## Complications
| Change | What breaks | Minimal correct change |
|---|---|---|
| Customer moves West → East | A Type 1 dimension rewrites past months | Type 2 row with half-open `[valid_from, valid_to)`; facts keep the old key |
| Report also wants current region | Type 2 alone gives only history | Join current row by durable `customer_id`, or carry `current_region` (Type 6) |
| Product in several categories | A direct join multiplies sales | Bridge with weights that sum to 1 per line; also offer an unweighted "impact" view, labelled |
| Several shipments | Sales repeat | Already safe: shipping is its own fact |
| Repeated returns | Single `refund_date` column overwritten | One row per refund; cumulative refund ≤ sale enforced as a test |
| Customer has many accounts | "Customer" is ambiguous | Account and customer dimensions plus a time-bounded account–customer bridge |
| Inventory missing on some dates | "Last date" drops products | Last known snapshot per product and location, with a visible staleness age |
| Finance changes the fiscal calendar | History silently regroups | Versioned fiscal columns in `dim_date`; facts untouched |
| Retroactive correction | Closed month changes | Reversal plus replacement rows with a posting date; add system time if "as reported" must be reproducible |
| Sales hierarchy reorganised | Old org and new org reports conflict | Hierarchy bridge with validity dates; the report states which it uses |

The lab executes the customer move, inferred member, category bridge, fiscal calendar and repeated returns. The others are design answers, not executed.

## Followups
1. Q: How do you know your grain statement is right?
   A: I can state it in one sentence, name the key that enforces it, and run a uniqueness test on that key. If I need the word "or" in the sentence, I have two facts.
2. Q: A refund arrives for an order whose line hasn't loaded. What do you do?
   A: Load the refund: it is a real financial event. I look up the sale; if it's absent I use an inferred customer key, flag the row and reprocess when the sale arrives. Rejecting it would understate refunds and hide the problem. The number of unresolved rows goes on the quality dashboard with an age limit.
3. Q: Why not simply store `region` on the fact?
   A: For one immutable attribute that's reasonable, and columnar storage makes it cheap. It stops scaling when there are thirty attributes, when an attribute is corrected, or when another fact must agree with it. I'd keep the dimension as the source of truth and denormalise into a serving table if measurements justify it.
4. Q: When would you choose Data Vault here?
   A: When many source systems disagree about customers, change often, and auditors need every version with its origin. Hubs, links and satellites take that well in the integration layer. I would still publish stars, because analysts shouldn't query satellites. With one commerce system it is overhead.
5. Q: Finance asks what we reported on 5 April for March. Your Type 2 dimension can't answer. Why?
   A: Type 2 tracks when something was true in the business, not when we learned it. That question needs system time as well, so either bitemporal rows or an immutable close snapshot. For a monthly close I'd choose the snapshot: simpler, and it is exactly what was signed.
6. Q: Your bridge weights sum to 1, but the category totals now disagree with the category team's own report. Who is wrong?
   A: Possibly nobody. They may report impact, where a product counts fully in every category, while mine is allocated. Impact totals legitimately exceed company sales. I'd publish both as differently named metrics, and only the allocated one may be summed.

## Cards
- Q: [Definition] What is a grain declaration? | A: One sentence saying exactly what a single fact row represents, together with the key that enforces it. It comes before dimensions and measures.
- Q: [Trap] A $100 line has 2 shipments and 2 refunds. All three tables are joined on line id. What is SUM(amount)? | A: $400. The two one-to-many joins are independent, so the rows multiply: 2 × 2 × $100.
- Q: [Mechanism] Why do conformed dimensions make drill-across safe? | A: Each fact is aggregated separately to the same dimension values, so the results join one to one. No fact row ever meets another fact's rows.
- Q: [Architecture] Accumulating snapshot or transaction fact for order-to-delivery lag? | A: Accumulating snapshot: one row per line, updated at each milestone. Keep the transaction facts too, because the snapshot overwrites its own history.
- Q: [Scenario] A customer moves regions. Last quarter's regional sales change overnight. What happened? | A: The dimension is Type 1 (overwritten), or the report joins on the current row instead of the surrogate key stored at the time of sale.
- Q: [Mechanism] What is an inferred member? | A: A placeholder dimension row created when a fact arrives before its dimension. It is enriched in place later, so the facts do not have to be updated.
- Q: [Trap] Why carry sale_customer_sk on the refund fact? | A: So that the refund is attributed to the same customer version as the original sale. Looking up the version on the refund date can put the refund in a region that never had the revenue.
- Q: [Trade-off] When is a snowflaked dimension worth it? | A: When a large sub-dimension is shared or maintained separately. Usually the extra joins and weaker usability outweigh the small storage saving.
- Q: [Definition] Difference between a junk and a degenerate dimension? | A: Junk combines several low-cardinality flags into one small dimension. Degenerate is an identifier such as an order number, kept on the fact with no dimension table.
- Q: [Follow-up] Which historical question can Type 2 not answer? | A: "What did we believe on date X?" It records business validity. Answering that needs system time (bitemporal) or stored snapshots.
- Q: [Trap] Category sales add up to more than company sales. Name the likely cause. | A: A many-to-many product–category relationship joined without allocation weights.
- Q: [Architecture] Finance changes the fiscal calendar. What do you change in the facts? | A: Nothing. Facts hold a date key; add versioned fiscal attributes to the date dimension.

## References
- [Dimensional modeling overview (Wikipedia)](https://en.wikipedia.org/wiki/Dimensional_modeling)
- [Kimball Group: dimensional modeling techniques](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/)
- [Microsoft: star schema guidance for Power BI](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
