---
id: CASE-10
title: Inventory: the best seller that nobody reorders
area: Retail supply chain
minutes: 75
visual: case10
labs: sql/73_case_inventory.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-10/EVIDENCE.md
summary: An empty shelf sells nothing, so the forecast says "no demand" and orders less. Break the circle.
---
## Phase 1
A chain with 400 stores and 30,000 products orders goods automatically. The purchasing manager says: "Our best products are always sold out, and the system suggests ordering *less* of them." The supplier of the software says that the algorithm is correct.

You have stock movements (sales, deliveries, counts) and want to explain it. What do you ask, and what's your suspicion?

### Answer
**The suspicion:** the forecast is based on *sales* and treats them as *demand*. On a day when the shelf is empty, sales are 0, but the demand isn't. Zeros pull the average down, less is ordered, and the shelf is empty more often. The algorithm may be right, and its input is wrong.

| Question | Why |
|---|---|
| How is a day without stock treated in the forecast? | The core of the matter |
| Is stock recorded per day, or only movements? | Empty days have no rows |
| How long does a delivery take, and how much does it vary? | Determines the reorder point |
| How reliable is the stock in the system? | Theft and damage: the system says 3, the shelf is empty |
| Which products are seasonal or on promotion? | The average misleads there |
| What does an empty shelf cost, and what does too much stock cost? | Fresh fish isn't toilet paper |

**KPIs:** availability (share of days with stock), lost sales (estimated), days of stock, write-offs.

**Freshness:** each night before the order is sent, 04:00 at the latest. **Reconciliation:** calculated stock equals counted stock at each inventory.

## Phase 2
Design the model. Then handle this: **the system says 5 pieces in stock, but the store finds none.** This has been so for weeks.

### Answer
| Table | One row is | Type |
|---|---|---|
| `fact_movement` | one movement: sale, delivery, count, correction | Transaction; quantities can be added |
| `fact_stock_day` | product, store, day | Periodic snapshot: opening, sold, closing, empty yes or no |
| `fact_order` | one line of an order to a supplier | Ordered, promised, delivered |
| `dim_product`, `dim_store`, `dim_date` | | Shared with sales |

12 million combinations of product and store per day give 4 billion rows a year. That's possible with compression. Cheaper: only store a row when stock *changes*, with "from" and "to" (DM-14 shows the pattern).

**The complication, phantom stock:** no movement shows it, because nobody knows. But it can be *suspected*: a product that normally sells 5 a day and has sold 0 for six days, with stock above 0. That's a derived signal, `suspected_empty`, with the reason. The store checks it, and the check creates a count. The count is a movement of its own: +0, −5, "missing". So the difference isn't hidden in the sales.

Stock can be added over stores and products, but not over days.

## Phase 3
Write the demand per day and a reorder point (demand over 5 days of delivery time). Product A sells 10 a day and was sold out from the 4th to the 7th. Product B sells slowly, on few days. Start with the version that has the mistake.

### Answer
**Mistake 1: looking for empty days in the movements.**

{{table:73_case_inventory:wrong_days_with_rows}}

For A it finds 2 empty days: those on which the last piece was sold. The really empty days have no movement, so they have no row.

**So first a row for every day:**

{{sql:73_case_inventory:daily_stock}}

{{table:73_case_inventory:daily_stock}}

{{table:73_case_inventory:stockout_days}}

**Mistake 2: dividing by all days.**

{{sql:73_case_inventory:demand}}

{{table:73_case_inventory:demand}}

- **A:** 6 a day is wrong, 10 is right. With a reorder point of 30, the shelf is empty after three days, and the delivery takes five. The system produces its own shortage.
- **B:** also has days without a sale, but with stock. Those are real zeros and must count. Otherwise a slow product would look fast.

This difference, "no sale with stock" against "no sale without stock", is the entire case.

**A limit:** on 3 March, 10 were sold and the shelf was then empty. Perhaps there would have been 14. Days on which stock ran out show a *minimum* of demand. A careful model leaves those out too, or estimates from the hours.

## Phase 4
Movements arrive late: a store without network sends its sales the next day. Write the step that calculates demand per product again, and say what protects the order at 04:00.

### Answer
{{py:python/cases/rules_2.py:demand}}

It walks through **all** days and not only those with movements. The key is the product (in production: product and store). A late sale calculates it again, from its first movement.

**Checks:** a sale must reduce stock. Quantities are whole numbers. An unknown kind goes to quarantine, because a new kind such as "transfer" would otherwise be missing from the stock.

**Negative stock** isn't an error to delete. It usually means that a delivery hasn't been booked yet. The function treats it as empty if nothing is sold. Report such cases to the store.

**What protects the order:**
1. At 03:30, a check: which stores have reported completely?
2. For missing stores, use the last known demand and mark it.
3. A limit for each line: not more than three times the usual order without a person's approval.
4. If the job fails, yesterday's order proposal is used. A slightly old order is better than none.

In production, don't start from the first movement each time. Start from the last count.

## Phase 5
Current stock is the sum of all movements of three years. Each night the job reads 36 months to calculate today's stock, though only yesterday was added. Change it. What do you have to watch out for?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Sum of all movements | {{CASE-10:1_all_movements:median}} | {{CASE-10:1_all_movements:task_s}} | {{CASE-10:1_all_movements:input_bytes}} | {{CASE-10:1_all_movements:shuffle_write}} |
| Closing stock plus this month | {{CASE-10:2_closing_stock_plus_this_month:median}} | {{CASE-10:2_closing_stock_plus_this_month:task_s}} | {{CASE-10:2_closing_stock_plus_this_month:input_bytes}} | {{CASE-10:2_closing_stock_plus_this_month:shuffle_write}} |

**Closing stock per month end is stored once.** Then: closing stock plus the movements since. It reads one of 36 partitions and a small table.

The elapsed time fell to less than half here, but the data read fell to a small fraction. In a warehouse that charges by the volume read, that second number is the bill.

**What to watch out for: late movements.** A sale from February that arrives in April is missing, if the closing stock of March is already stored. Three ways:
- Select by *arrival* and not by business date: closing stock contains everything that arrived until the 31st, and "since" means "arrived since".
- Calculate affected months again.
- Each week, the full sum as a check.

I'd take the first plus the check. It's exact for the current stock, and cheap.

The same idea is behind each bank statement and each compaction: a known state plus a short list of changes.

## Phase 6
Design the page for the purchasing manager. The table has 12 million combinations, and they have twenty minutes each morning.

### Answer
Show **decisions** and not data:
1. **At risk today:** products that will be sold out before the next delivery. Sorted by expected lost margin, not by quantity. The top 50.
2. **Suspected phantom stock:** stock in the system, but nothing sold for unusually long. A list to check for each store.
3. **Too much:** more than 60 days of stock, by value.

**At the top:** availability this week against last week, and lost sales *as an estimate*, drawn differently from real sales. Nobody should add them to revenue.

For a product: stock as a line, empty days shaded, orders and deliveries as marks. One look shows whether too little was ordered, or whether the delivery was late.

Average availability hides much. 97% on average can mean that the ten best products are empty each Saturday. So weight it by sales.

## Phase 7
Monday, 05:00. The automatic order was ten times as large as usual for 2,000 products. The lorries are being loaded. The pipeline is green. What do you do?

### Answer
1. **Stop it, before you search.** Call the supplier or warehouse: hold back orders above three times the usual amount. At this point minutes count.
2. **What do the 2,000 have in common?** Supplier, product group, unit? My first suspicion is a unit: pieces instead of boxes, and one box has ten.
3. **Check the data:** did sales suddenly rise by ten (then the source is wrong), or only the order (then the calculation is)?
4. **Another candidate:** very few days with stock. If a product had stock on one day of thirty and sold 10, the demand is "10 a day". Our own correction is unstable with little data.
5. **Repair:** correct the unit in the source or mapping, calculate again, send only the affected lines.
6. **Prevent:** a limit per line *in the sending step*. Compare the unit with the product master. Require at least 7 days with stock, otherwise use the group's average. And test with a product that's nearly always sold out.

## Phase 8
Defend it. "Why don't you use machine learning for the forecast? Why not simply keep more stock everywhere? And why calculate it only once a day?"

### Answer
- **Machine learning:** gladly, later. But a model that learns from sales on empty days learns the same mistake, only with more effort. The corrected history is the foundation for each method. And the simple average with stock is the measure that a model has to beat.
- **More stock:** costs capital and space, and fresh goods are thrown away. For toilet paper it's right, for fish it's wrong. So the reorder point needs a service level for each product group.
- **Once a day** is enough, as orders are sent once a day. Hourly calculation would change nothing about the lorry. For click-and-collect, current stock is needed, and that's a different system.
- **Limits:** when a product is empty, people buy the neighbour. Its demand looks too high. This substitution isn't in the model. For large categories, I'd check it with a test in some stores.
- **How do we know it works?** Change 40 stores, leave 40 similar ones, compare availability *and* write-offs after eight weeks. Availability alone can always be bought with more stock.

## Cards
- Q: [Trap] A forecast uses average sales per day. What goes wrong with products that are often sold out? | A: Empty days count as no demand, so less is ordered and the shelf is empty more often.
- Q: [Correctness] By which days do you divide sales to estimate demand? | A: Days on which there was stock, including those without a sale.
- Q: [Trap] Why don't you find empty days in the movements? | A: On an empty day nothing moves, so there's no row. Build a row per day first.
- Q: [Definition] What is phantom stock? | A: The system shows stock, but the shelf is empty. A long time without sales hints at it.
- Q: [Performance] Current stock from three years of movements each night. Better? | A: The last closing stock plus the movements that arrived since.
- Q: [Correctness] A sale from February arrives in April. How does closing stock stay right? | A: Cut by arrival time, not by business date.
- Q: [Safety] Which protection does an automatic order need? | A: A limit per line in the sending step, compared with the usual quantity.

## References
- [Kimball Group: periodic snapshot fact tables](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/periodic-snapshot-fact-table/)
- [Hyndman & Athanasopoulos: Forecasting, Principles and Practice](https://otexts.com/fpp3/)
- [Reorder point (Wikipedia)](https://en.wikipedia.org/wiki/Reorder_point)
