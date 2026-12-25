---
id: DM-02
title: Grain: the delivery fee that was charged three times
area: Dimensional modeling
minutes: 50
visual: dm02
labs: sql/30_dm_grain.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: From a business question to a declared grain, and how to bring an order's fee down to its lines without losing a cent.
---
## Candidate
A food delivery company wants **margin by dish**. The team has built one fact table by joining orders to their items. The report says that Roma collected 19.00 in delivery fees. Its bank account says 9.00.

Sources:
- `orders`: order, restaurant, trip, `delivery_fee`
- `order_item`: order, line, dish, amount
- `trip`: courier, `courier_cost`. One trip can carry several orders

Explain the error. Then design a model that answers margin by dish, by restaurant and by courier. Say what you'd ask first.

## Learn
### Start with processes, not tables
A process is something the business does and can count. Here there are three:

| Process | One row is | Order | Item | Restaurant | Courier | Date |
|---|---|---|---|---|---|---|
| Selling | one line of one order | ✔ | ✔ | ✔ | | ✔ |
| Charging a delivery | one order | ✔ | | ✔ | | ✔ |
| Driving | one trip | | | | ✔ | ✔ |

This is a small **bus matrix**. The empty cells matter most: a trip has no dish, so "courier cost by dish" doesn't exist until somebody decides how to divide it.

### The test for a grain
1. Say it in one sentence: "one row is one …".
2. Name the key that makes it unique.
3. Check that each measure is true **for that row**. A delivery fee isn't true for one salad.

### Questions to ask
- Does Finance accept a rule for dividing the fee? By amount, by item, or by weight?
- Is a cancelled order still a sale?
- Who pays the voucher, the restaurant or us?

## Trap
Copy the order's fee to each of its lines:

{{table:30_dm_grain:wrong_fee_on_every_line}}

Roma's food total is right, so the report looks fine. The fees are 19.00, because O1 has three lines and its fee was added three times. `SUM(DISTINCT delivery_fee)` isn't a repair: two orders with the same fee would become one.

## Solution
**1. Keep each measure at its own grain.** For a report by restaurant, group each fact first, then join:

{{table:30_dm_grain:correct_two_facts}}

**2. For margin by dish, divide the fee.** That's a business rule, so Finance has to agree. The obvious formula loses to rounding:

{{table:30_dm_grain:wrong_rounding}}

Three times 1.67 is 5.01. Over millions of orders, that no longer matches the bank. Round the **running total** instead, and take the difference between two lines:

{{sql:30_dm_grain:allocated}}

{{table:30_dm_grain:allocated}}

The rounding error moves from line to line and ends at zero.

### The model
| Table | One row is | Key | Relationships |
|---|---|---|---|
| `fact_order_line` | one line of one order | `order_id, line_no` | many to one: dish, restaurant, date |
| `fact_order` | one order | `order_id` | many to one: restaurant, date, trip |
| `fact_trip` | one trip | `trip_id` | many to one: courier, date |

`fact_order_line` holds `amount` and `fee_share`. `fact_order` holds the true fee. Both exist, and a test compares them.

**Lineage:** order system → `fact_order` → allocation → `fact_order_line` → margin by dish.

### 60–90 second answer
"The table has the grain of an order line, but the fee belongs to an order, so a three-line order counts it three times. I'd first list the processes: selling lines, charging a delivery, driving a trip. Each gets its own fact with a key I can test. By restaurant, I group each fact and then join. By dish, the fee must be divided, and that's a rule Finance has to agree to. I'd divide by amount and round the running total, so the shares of an order add up to the fee exactly. A test after each load finds orders whose shares don't. Courier cost is a third grain, since one trip carries several orders."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| One trip carries two orders | Courier cost counted per order | `fact_trip`, and a share per order if somebody needs it |
| An order has no items, only a fee | It vanishes from the line fact | It stays in `fact_order`; the test shows the difference |
| Finance wants to divide by weight | All past margins change | Keep the rule's version next to the share, and restate on purpose |
| Tips are added | Whose revenue is it? | A column on `fact_order`; not on the line |

## Followups
1. Q: Why not put a row for the fee into the line fact, as a "delivery" item?
   A: That works well when the fee is really a product line, as on many invoices. Totals are right without dividing. But "number of items" and "average line amount" now need a filter, so I'd add a line type and tell everybody. Margin by dish still needs an allocation.
2. Q: Can one fact have two grains if you add a flag for the level?
   A: Technically yes, and sooner or later somebody forgets the filter. A sum that's only right with a WHERE clause is a trap. Two tables make the mistake impossible.
3. Q: An item is refunded. What happens to its fee share?
   A: The rule has to say. If the delivery took place, the fee was earned, so I'd keep it. The refund is a row in its own fact with its own date. I wouldn't change the shares already published.
4. Q: How fine should the grain be?
   A: As fine as the source records it. You can always group later, but never split. The reason to stop is cost: if nobody has ever asked for something below the hour, clicks per second can live in cheaper storage.
5. Q: Somebody wants "average items per order" from the line fact.
   A: It's count of lines over count of distinct orders. Fine at any level, if both are computed at that level. If it's used a lot, I'd store the item count on `fact_order`, where it's a simple sum.
6. Q: The order total is zero, because everything was free. What does your allocation do?
   A: It divides by zero, and the share is NULL. I'd fall back to an equal split and say so in the rule. The test catches it too, since the shares don't add up to the fee.

## Cards
- Q: [Definition] What makes a grain statement complete? | A: One sentence that starts "one row is one …", and the key that makes it unique.
- Q: [Trap] An order fee is copied to three order lines and summed. Result? | A: Three times the fee. The fee is true for the order, not for the line.
- Q: [Trap] Why doesn't SUM(DISTINCT fee) repair it? | A: Two orders with the same fee are counted once.
- Q: [Technique] How do you divide an amount so that the shares add up exactly? | A: Round the running total, and take the difference between one line and the one before.
- Q: [Mechanism] Fee 5.00 over three equal lines, each rounded. Sum? | A: 5.01. Each share becomes 1.67.
- Q: [Architecture] When does a measure need its own fact? | A: When it isn't true for one row of the existing fact, such as a trip's cost in a table of order lines.
- Q: [Method] What do empty cells in a bus matrix tell you? | A: Which questions can't be answered without an agreed rule, such as courier cost by dish.
- Q: [Decision] Who decides how a fee is divided? | A: The business. The engineer names the options and makes the shares add up.
- Q: [Data quality] Which test belongs to an allocation? | A: Per order, the sum of the shares equals the original amount.
- Q: [Trade-off] Why take the finest grain the source has? | A: You can group it later, but you can't split a total.

## References
- [Kimball Group: grain](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/grain/)
- [Kimball Group: allocated facts](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/allocated-fact/)
