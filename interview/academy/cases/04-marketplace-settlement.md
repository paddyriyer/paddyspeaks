---
id: CASE-04
title: Marketplace: what do we owe each seller?
area: Marketplace finance
minutes: 75
visual: case04
labs: sql/70_case_marketplace.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-04/EVIDENCE.md
summary: Refunds arrive after the payout, and the commission rate changed in the middle of the month. A ledger survives both.
---
## Phase 1
A marketplace pays its 60,000 sellers once a month: sales minus refunds minus commission. Sellers complain about wrong payouts, and finance says "GMV", "revenue" and "payout" never fit together. You're asked for a settlement table that finance, support and sellers all trust.

Sources: orders (2 million items a day), refunds up to 60 days later, and a commission rate per seller that sales can change at any time. What do you ask first, and which definitions do you write down?

### Answer
| Question | Why it matters |
|---|---|
| Is a sale owed on order, on shipping or on delivery? | It decides when money leaves us |
| Which commission rate applies: on the sale's day, or today's? | A rate change must not rewrite old payouts |
| Is commission returned on a refund? | Changes what the seller owes us |
| What if a seller's balance is negative? | Refunds after a payout make this normal |
| Can a closed month change? | A payout that was sent can't |

**Definitions, in one sentence each:**
- **GMV:** the value of everything sold, before refunds. It isn't our money.
- **Revenue:** our commission, minus commission returned.
- **Payout:** what we owe the seller for the period.

**Assumptions:** the sale's day decides the rate; commission is returned in proportion; a closed month never changes, and later refunds count in the month in which they happen.

**Reconciliation:** for every period, sales − refunds − commission = payouts + change in open balances. And the bank statement must show the same payouts.

**Access:** a seller sees only their own rows. Bank details live elsewhere.

## Phase 2
Design the model. Then handle this: **a customer returns an item in April that was sold, and already paid out to the seller, in March.** March is closed.

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_ledger` | one movement of money for one item | sale, commission, refund, commission returned; signed amount; posting date |
| `fact_payout` | one payout to one seller | Period, amount, bank reference |
| `dim_seller` | one version of a seller | Commission rate with validity dates |
| `dim_date`, `dim_product` | | Shared with the sales reports |

**The complication** is why it's a ledger and not a table with one row per item. With one row per item, the refund would change March. In a ledger, nothing is changed: April gets two new lines, −80 for the refund and +9.60 for the commission. The seller starts April with −70.40, and next month's sales are set against that.

All measures can be added over sellers, items and time. That makes totals simple.

**The balance** per seller isn't a measure to add over months. It's the sum of all lines up to a date, so derive it.

**The rate is copied into the line when it's written.** Even if somebody repairs the seller's history later, the line shows what was really applied.

## Phase 3
Write the payout per seller and month. The rate of seller S1 changed from 10% to 15% on 15 March, item I1 has two partial refunds, and item I4 was refunded in April. First show a query that looks right and isn't.

### Answer
**The tempting version: items joined to refunds, with today's rate.**

{{sql:70_case_marketplace:wrong_joined_refunds}}

{{table:70_case_marketplace:wrong_joined_refunds}}

Three mistakes:
1. I1 has two refunds, so its 100 is counted twice. S1 sold for 300, not 400.
2. The current rate of 15% is applied to a sale from the time of 10%.
3. The refund from April is taken off March.

**Correct: each event becomes a line, and lines are only added.**

{{sql:70_case_marketplace:ledger}}

The lines of S1:

{{table:70_case_marketplace:ledger}}

{{table:70_case_marketplace:payouts}}

`union all` instead of a join: a sale and a refund are two events, not two columns of one. Nothing can multiply.

**What's still open against the payouts that were sent:**

{{table:70_case_marketplace:check_payouts}}

March agrees for both, so it doesn't appear. S2 has a debt of 70.40, which goes into the next payout.

## Phase 4
Events arrive late, twice and out of order. A refund can come *before* its sale. Write the step that turns the events of an item into ledger lines.

### Answer
One item is the key. All its events go in, and all its lines come out:

{{py:python/cases/rules_2.py:ledger}}

- **Refund before sale:** the item waits, visibly, with an amount of 0. When the sale arrives, the item is calculated again.
- **Too much refunded:** not posted but flagged. Paying out less than 0 for an item is always a mistake somewhere.
- **Cents:** commission is returned from the *running total* of refunds. If you round each of three partial refunds alone, a cent can be left over.
- **Money is whole cents**, never a float.

The runtime stores events by id and version, calculates affected items again, and commits everything at once. Tests shuffle the events 40 times, deliver some twice, crash before the commit, and always get the same ledger. It also equals the SQL result.

**The limit of recalculating:** only lines in an **open** month may change. For a closed month, the difference is posted as a new line in the current one. In production I'd add that as a step after this function: compare with what's posted, and write the difference.

## Phase 5
The dashboard shows items, orders, buyers and GMV per month. The query has three `count(distinct …)`, and the shuffle is larger than the input. Why? How do you make it cheaper without changing a number?

### Answer
In the plan stands an `Expand` node. For several distinct counts, Spark copies each row once per count, plus once for the sums: here four copies. Each copy is then shuffled.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Three distinct counts | {{CASE-04:1_three_distinct_counts:median}} | {{CASE-04:1_three_distinct_counts:task_s}} | {{CASE-04:1_three_distinct_counts:input_bytes}} | {{CASE-04:1_three_distinct_counts:shuffle_write}} |
| First one row per order | {{CASE-04:2_orders_first:median}} | {{CASE-04:2_orders_first:task_s}} | {{CASE-04:2_orders_first:input_bytes}} | {{CASE-04:2_orders_first:shuffle_write}} |

**What's known about the data saves work:** `item_id` is unique, so counting it distinctly is needless. And an order has one buyer. So first make one row per order, and then count orders with `count(*)`. Only the buyers remain a distinct count, and one doesn't need an `Expand`.

The gain is moderate, about half the time. The shuffle fell by only a quarter, since most orders in our test have few items. With twenty items per order, it would be far more.

**Before you do this, check both assumptions** with a test on the table: is `item_id` unique, and does each order have exactly one buyer? If an order could have two, it would be counted twice, silently.

If a trend is enough, use `approx_count_distinct`. For what's paid out, never.

## Phase 6
Design the page that a seller sees, and the one for finance. A seller's first question is always: "Why did I get less than I sold?"

### Answer
**Seller:** a bridge from top to bottom, for one payout: sales, − refunds, − commission, + commission returned, − debt from last month, = paid out. Each bar opens the lines behind it. The rate stands next to each item.

**Finance:** one row per period with sales, refunds, commission and payouts, the open balances, and a control "difference to the bank" that must be 0.

GMV and revenue never stand in one chart without names. In a talk with investors, mixing them up is the most expensive error of all. And a month that's still open is marked as provisional.

## Phase 7
On 2 April, the payout job stopped halfway and was started again. 412 sellers were paid twice. (An invented number.) The ledger is correct. What do you do today, and what do you change?

### Answer
1. **Stop the damage:** pause all payouts. Ask the bank whether transfers from today can still be recalled.
2. **Find the extent from the bank's data,** not from our own table: which seller and period has more than one transfer? Our table may only know one of them.
3. **Tell sellers and finance** the same day, with the amount for each.
4. **Put it right in the ledger:** the second transfer becomes a line "overpaid". For active sellers it's set against the next payout, which they've been told about. For those who left, ask for it back.
5. **The cause:** the transfer was sent and *then* noted. If the job stops in between, it doesn't know.
6. **The repair:** every payout has a fixed key, seller plus period, and the bank gets it as an idempotency key. A payout is first stored as "planned", then sent, then confirmed. When restarting, "planned" is looked up at the bank first.
7. **An alarm:** sum of transfers against sum of planned payouts, *before* sending.

## Phase 8
Defend it. "A ledger with four lines per item is four times the data. Why not simply store the payout per item and correct it? And why not leave this to the payment provider?"

### Answer
- **Volume:** 8 million small rows a day is no problem for a warehouse. It's cheaper than one argument with a seller that nobody can settle.
- **Correcting rows** destroys the answer to "what did we know on 1 April?" With a ledger, each payout can be recalculated for ever.
- **The provider** can hold balances and send money, and I'd use one for that. But the rules on commission and refunds are ours, and so is the proof.
- **Limits:** the design needs one owner for posting rules. New kinds of movement, such as advertising fees or taxes, are new line types and not new columns.
- **Tax:** VAT on commission differs by country. I'd bring in a specialist before the model is final, and not guess.
- **Scaling:** partition by posting month, cluster by seller. Closing balances per month keep a seller's page fast.

## Cards
- Q: [Definition] GMV, revenue and payout in a marketplace? | A: Everything sold; our commission; what we owe the seller.
- Q: [Model] Why a ledger and not one row per item? | A: A late refund becomes a new line in the open month. The closed month stays as it was.
- Q: [Trap] An item has two partial refunds, and you join items to refunds. Effect? | A: The sale counts twice. Turn each event into a line and use union all.
- Q: [Correctness] Which commission rate applies to a sale? | A: The one valid on its day. Copy it into the line.
- Q: [Incident] A payout job stopped halfway and is started again. How do you prevent double payments? | A: A fixed key per seller and period, sent to the bank as an idempotency key, with the status stored before sending.
- Q: [Performance] Several count(distinct) in one query. What does Spark do? | A: It copies each row once per count (Expand) and shuffles all copies.
- Q: [Rounding] Three partial refunds. How do you return the commission to the cent? | A: Calculate it from the running total of refunds, not for each alone.

## References
- [Spark: aggregate functions](https://spark.apache.org/docs/latest/sql-ref-functions-builtin.html#aggregate-functions)
- [Stripe: idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [Martin Fowler: accounting patterns](https://martinfowler.com/eaaDev/AccountingNarrative.html)
