---
id: CASE-01
title: Omnichannel retail: ordered online, returned in the store
area: Retail
minutes: 75
visual: case01
labs: sql/80_case_retail.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-01/EVIDENCE.md
summary: One order line, two shipments, two refunds. A single joined table turns 350 of orders into 650.
---
## Phase 1
A retailer sells online, in an app and in 300 stores. Customers order online and return in the store. The head of stores complains: "My stores show negative sales, because I take back the web shop's shoes." The CEO wants one sales report "for everything".

Sources are the web shop's orders, the warehouse's shipments, and the tills. What do you clarify, and which words do you define?

### Answer
**"Sales" has at least three meanings here:**

| Term | Counted when | Used by |
|---|---|---|
| Ordered (demand) | The customer orders | Marketing |
| Shipped | Goods leave us, or are handed over | Finance: this is when revenue counts |
| Net sales | Shipped minus refunded | Management |

**Further questions:**
- Does a return belong to the channel where it was *bought*, or where it was *brought back*? That's the head of stores' argument.
- Does a refund count in its own month, or in the month of the sale?
- Where do shipping fees belong? They're per order and not per item.
- With or without VAT?
- What happens with pre-orders and gift cards?

**Assumptions:** revenue counts on shipping; a refund counts on its own day; both channels are stored, and each report says which one it uses.

**Freshness:** store managers need today's sales each hour. Finance needs the closed day. **Reconciliation:** shipped amount equals the ledger, till sales equal each store's cash report.

**Privacy:** till receipts have no name, unless a customer card was used.

## Phase 2
Design the model. Your first idea is one wide table per order line, with columns for shipped and refunded. Then this comes: **a customer orders two pairs, they're shipped on different days, and both are returned separately: one in the store, one by post.**

### Answer
**This breaks the wide table.** A line has two shipping dates and two return dates and channels. `shipped_on` can only hold one of them.

**So there are three facts, each with its own grain:**

| Table | One row is | Date | Channel |
|---|---|---|---|
| `fact_order_line` | one product in one order | Order date | Channel of the order |
| `fact_shipment_line` | one shipment of one order line | Shipping date | Channel of the order |
| `fact_refund_line` | one refund of one order line | Refund date | **Two**: sold in, returned in |

**Plus** `fact_order_fee`, one row per order, for the shipping fee. Placed on the line, it would be counted once per product.

**Shared dimensions:** product, date, store, channel, customer. They allow all facts to appear in one report: each is summed alone, and then they're put side by side. This is *drilling across*.

An accumulating table per order line (ordered, shipped, returned quantities, status) is useful for "which orders are still open?" It's derived from the three.

Everything can be added, except the number of orders: an order with two products is one order.

## Phase 3
Write ordered, shipped, refunded and net sales per month. Order O1 has two lines; one was shipped in two parts and returned in two parts. First show what a single join of all four tables does.

### Answer
**All tables joined:**

{{sql:80_case_retail:wrong_everything_joined}}

{{table:80_case_retail:wrong_everything_joined}}

What's right is 350 ordered, 290 shipped, 215 refunded and 16 in fees. For line 1 of O1, two shipments and two refunds make four rows. Every number is wrong, each by a different factor. No `distinct` can repair that.

**Correct: each event is a row, and they're put below each other.**

{{sql:80_case_retail:order_events}}

{{table:80_case_retail:order_events}}

O3 was ordered in March, but shipped and returned in April. So March has the demand, and April has the revenue and the refund. That isn't an error.

**The argument with the stores:**

{{table:80_case_retail:by_channel}}

By the place of return, stores have 50 of sales and 170 of refunds. By the place of *sale*, it looks like this:

{{table:80_case_retail:returns_by_origin}}

All refunds belong to web orders. 170 of 215 were brought to a store. Both views are true, and the store manager should be judged by the second.

**What's still open:**

{{table:80_case_retail:open_orders}}

## Phase 4
Tills are sometimes offline, and shipments may arrive before their order. Write the step that produces the state of one order line. How do you deal with a refund whose order you don't know?

### Answer
{{py:python/cases/rules_3.py:order_line}}

The function names problems rather than hiding them. "Shipped more than ordered" and "refund above the price paid" are rows with a status, and the store or warehouse can work on them.

**A refund without an order:** often from a till that was offline, or from before our data starts. The money was paid out, so it belongs in the total. It gets the status "no order yet", and is linked as soon as the order arrives. After 30 days it's reported.

**Different ids:** the web shop, app and tills have their own numbers. The key of a line is channel + order number + line. Without the channel, order 1001 from the web and receipt 1001 from the till would be the same.

**Late data:** each event changes one order line. That line is calculated again, and the sums of the affected *days* as well. Which days are those? Those of all its events, and not only the day of the new one.

**Till closing:** each store sends its total for the day. If our sum differs, the store's day is marked as "not complete".

## Phase 5
The daily sales combine three channels in a view with `UNION`. It has become slow. An analyst says: "It's only 4 million rows." What do you look at first?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| UNION | {{CASE-01:1_union:median}} | {{CASE-01:1_union:task_s}} | {{CASE-01:1_union:input_bytes}} | {{CASE-01:1_union:shuffle_write}} |
| UNION ALL | {{CASE-01:2_union_all:median}} | {{CASE-01:2_union_all:task_s}} | {{CASE-01:2_union_all:input_bytes}} | {{CASE-01:2_union_all:shuffle_write}} |

`UNION` removes duplicates. For that, Spark has to compare **all columns of all rows**: the plan shows a `HashAggregate` over every column, with a shuffle of all the data. Here that's over 300 MB for a result of a thousand rows.

There are no duplicates across channels, since each row contains its channel. `UNION ALL` only puts the rows below each other. Now Spark also reads only the columns it needs, so the wide receipt text isn't even opened. It's about ten times as fast.

**The other danger is worse than being slow.** If a till has no receipt number, two real sales of the same product at the same price on the same day look alike. `UNION` deletes one. That's revenue lost without any message.

**Rule:** always `UNION ALL`. If there could be duplicates, remove them on purpose, with a key and a rule for which row stays.

If a view with `UNION` already exists, compare the row counts of both versions before changing it. A difference means that somebody relied on it, or that rows were being lost.

## Phase 6
Design the report for the CEO, and make sure that the head of stores doesn't get negative sales. Which numbers appear together, and which don't?

### Answer
**CEO, one page:** net sales this week, against the same week last year. Below it a bridge: shipped, minus refunds, equals net. Demand stands apart as an early sign, with the note that not all of it will be shipped.

**By channel, a table with four columns:** sold here; returned from sales here; returned here from other channels; net by origin. The third column shows the stores' *service* for the web shop. It's work, not loss.

**Return rate:** refunds of the goods shipped in a month, divided by what was shipped in that month. It needs 60 days until it's final. "Refunds in March ÷ sales in March" mixes different goods, and explodes in January after the Christmas business.

**Selectable:** channel "sold in" or "returned in", with the name in the title. Never a filter called simply "channel".

A number for today has the time of the last delivery from each channel beside it. If the tills are missing, the total would otherwise look like a bad day.

## Phase 7
On Monday, the report shows 18% less sales than last week. The web is normal, the stores are down. Store managers say that Saturday was excellent. All jobs are green. What do you do?

### Answer
1. **Count stores with data.** If 250 of 300 delivered on Saturday, the question is almost answered.
2. **If all delivered:** compare the number of receipts and average amount. Fewer receipts means missing data. A lower amount means a price or tax problem.
3. **Look at quarantine.** A new till version may have a new field or type, and its receipts were rejected. The job is green because rejecting is allowed.
4. **Compare with the closing totals** of three stores.
5. **Say what's known:** "50 stores missing since Saturday, 14:00. The other stores are 3% up." That's true and useful, long before the repair.
6. **Repair:** deliver again, or adapt the rule and process the quarantine again. The keys prevent doubles.
7. **Prevent:** a job may only be green if the *number of stores* and the *share of rejected rows* are normal. A green job says that the code ran, not that the data is there.

## Phase 8
Defend it. "Three fact tables are too complicated for analysts. Can't you give us one table? And why not take everything directly from the ERP system?"

### Answer
- **One table:** yes, as the last layer. The table of events (`day, channel, product, kind, amount`) is one table, and it's correct. Or a daily sum per product and channel, with one column per measure. What doesn't work is one row per order line with everything beside it.
- **Three facts are for us,** and the semantic layer hides them. The analyst chooses "net sales" and "week", and doesn't join anything.
- **ERP:** it's the truth for finance, and we compare ourselves with it. It gets till data as daily totals, and doesn't know carts, demand or the channel of a return.
- **Real time for stores:** the current hour comes from a stream of tills, and the closed day from the tables. Two sources need the same definitions, and a comparison each night.
- **Limits:** we don't know if a web sale was *decided* in the store, or the other way round. Attribution is a different project (CASE-03).
- **Order of work:** first shipments and refunds, correct and reconciled with finance. Then demand. Hourly numbers last.

## Cards
- Q: [Grain] An order line has two shipments and two refunds. What does joining all three give? | A: Four rows, and each amount is too high.
- Q: [Model] How many facts do orders, shipments and refunds need? | A: Three, each with its own grain and date. Put them side by side through shared dimensions.
- Q: [Trap] A shipping fee per order is stored on the order line. What happens? | A: It's counted once per product. It belongs in a table with one row per order.
- Q: [Definition] Ordered online, returned in the store. To which channel does the refund belong? | A: Store both: sold in and returned in. Each report has to name the one it uses.
- Q: [Performance] UNION or UNION ALL for combining channels? | A: UNION ALL. UNION compares all columns of all rows, and can delete real sales.
- Q: [Metric] How do you calculate a return rate? | A: Refunds of the goods shipped in a period, divided by the goods shipped in that period.
- Q: [Incident] Sales are 18% lower, and all jobs are green. First check? | A: How many stores delivered data.

## References
- [Kimball Group: drilling across](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/drilling-across/)
- [Spark: set operators](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-setops.html)
- [Kimball Group: header/line fact tables](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/header-line-fact-table/)
