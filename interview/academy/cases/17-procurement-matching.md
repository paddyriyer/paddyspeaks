---
id: CASE-17
title: Procurement: five invoices, and only one may be paid
area: Procurement
minutes: 75
visual: case17
labs: sql/86_case_procurement.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-17/EVIDENCE.md
summary: Ordered, received, invoiced. Three documents must agree before money leaves, and one supplier has sent the same bill twice.
---
## Phase 1
A company pays 400,000 supplier invoices a year. An auditor finds that some were paid twice, and others for goods that never came. The head of purchasing wants "a dashboard on invoices". The auditor wants a *control*.

You get purchase orders, goods receipts and invoices from two systems. What do you ask?

### Answer
**A dashboard or a control?** That's the first question. A dashboard shows yesterday's mistakes. A control stops a payment *before* the money leaves. The second needs a clear yes or no for each invoice, a person for exceptions, and must run before the payment run.

| Question | Why |
|---|---|
| Is there always an order? | Rent and electricity have none |
| How much may a price deviate? | 2%? 50 euros? Set by finance |
| Are partial deliveries and partial invoices allowed? | Then it's never one to one |
| Services: who confirms the "receipt"? | There's no warehouse for consulting |
| Which discounts and freight costs are on the invoice? | They aren't in the order |
| When is the payment run? | That's the deadline |

**KPIs:** share of invoices that match automatically, blocked amount, discounts lost through late payment, duplicates found *before* payment.

**Conflict of interests:** purchasing wants to pay suppliers quickly, and audit wants certainty. The limits are a decision between both.

**Reconciliation:** invoices in our table equal those in accounting. Released amount equals the payment file.

**Separation of duties:** whoever sets a tolerance may not release invoices.

## Phase 2
Design the model. Then handle this: **one invoice covers three orders, and one of these orders is split over two invoices.**

### Answer
**Many to many.** An invoice can't have an `order_id`, and an order can't have an `invoice_id`. So it all works on *lines*:

| Table | One row is |
|---|---|
| `fact_order_line` | one line of an order: quantity, price |
| `fact_receipt_line` | one delivery for one order line |
| `fact_invoice_line` | one line of an invoice, for one order line |
| `fact_match` | one order line and its current state |
| `dim_supplier`, `dim_item`, `dim_buyer`, `dim_date` | |

The **order line** is the shared point. Deliveries and invoices are both summed to it. The invoice as a whole can be paid when *all* its lines can.

**Invoices without an order** (rent, electricity) aren't forced into the match. They get their own way: an approval by a responsible person, and a comparison with last month.

**Freight and discounts** are invoice lines with a type and without an order line. They have their own limit.

**The history of decisions** is kept: when was it blocked, who released it, for what reason? Auditors ask for this first.

Quantities can only be added within one item. 10 boxes plus 5 litres isn't 15. Amounts always work.

## Phase 3
Write the comparison of the three. P1 came in two parts and was invoiced in two parts. P2 is too expensive, P3 never arrived, P4 is incomplete, P5 was invoiced twice. What does the obvious join show?

### Answer
**Joined directly:**

{{table:86_case_procurement:wrong_joined}}

P1 has two deliveries and two invoices: 2 × 2 = 4 rows, so 200 and 200. Both are wrong *by the same factor*, and therefore the comparison is right by accident. P5 is worse: 40 against 40. The duplicate invoice has doubled the received quantity as well. **The mistake hides precisely the case you're looking for.**

**Correct: first one row per order line, for each source.**

{{sql:86_case_procurement:three_way}}

{{table:86_case_procurement:three_way}}

The order of the checks is a decision: the most serious reason comes first.

{{table:86_case_procurement:amounts}}

Of 5,500, only 1,000 can be paid without a question.

**Search for duplicates,** also if the number was typed a little differently:

{{sql:86_case_procurement:double_invoices}}

{{table:86_case_procurement:double_invoices}}

`N6` and `N-6`: a comparison by invoice number wouldn't find it. Same supplier, same amount, within 30 days. It's a *suspicion*, since a monthly rent looks the same.

## Phase 4
Receipts are often entered days after the invoice arrives. Write the decision for an order line. What happens if an invoice was already paid and then the receipt is corrected?

### Answer
{{py:python/cases/rules_3.py:three_way}}

Orders, receipts and invoices of a line come in together, in any order. If the receipt comes later, "invoiced, not received" becomes "pay" by itself. If an invoice comes without an order, it says "no order", and doesn't fail.

**The decision isn't the payment.** The function says what *would* be right by today's data. The payment is an event of its own with a time. So:
- *Before* payment: a changed decision simply applies.
- *After* payment: a new state "paid, though not received" goes on the list of claims. Nothing is overwritten.

**In the payment run:** take a snapshot of the decisions, freeze it, create the file from it. If a receipt changes in this minute, it counts for the next run. Each invoice has a fixed key, so that a run that's repeated doesn't pay twice (CASE-04).

**Integers:** prices in cents, tolerance by multiplying: `price × 100 > order price × 102`. No fraction, no rounding.

**Checks:** quantity above 0. Credit notes are their own type and not negative invoices, so nobody mistypes a minus.

## Phase 5
Search for possible duplicates among 400,000 invoices of 400 suppliers: same supplier, amount equal to within a cent, at most 30 days apart. The query compares every invoice with every other of the same supplier. How do you make it quicker without missing any?

### Answer
**400 suppliers with 1,000 invoices each:** 1,000 × 1,000 per supplier, together 400 million comparisons. Only 71 pairs are found.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Join on supplier, then compare | {{CASE-17:1_same_supplier_then_compare:median}} | {{CASE-17:1_same_supplier_then_compare:task_s}} | {{CASE-17:1_same_supplier_then_compare:input_bytes}} | {{CASE-17:1_same_supplier_then_compare:shuffle_write}} |
| Possible amounts as a key | {{CASE-17:2_possible_amounts_as_a_key:median}} | {{CASE-17:2_possible_amounts_as_a_key:task_s}} | {{CASE-17:2_possible_amounts_as_a_key:input_bytes}} | {{CASE-17:2_possible_amounts_as_a_key:shuffle_write}} |

The plan shows a hash join on the supplier. The condition on the amount is only checked *afterwards*, for each pair. A range can't be a key in a hash join.

**The trick: turn the range into a few exact values.** "Equal to within one cent" means: amount − 1, amount, or amount + 1. So write each invoice three times, once per possible amount. Now supplier *and* amount are keys, and nearly nothing is compared for nothing. Three times the rows, and about seven times as fast.

Nothing is lost, since each pair within the limit meets under exactly one value. And none appears twice. Both versions give the same result, and the lab checks it.

**For wider ranges,** such as ±5%, it's too many values. Then use buckets: divide amounts into classes, and also look in the neighbouring ones (SQL-14).

It's the same idea as in the search for similar texts: first a cheap key that brings candidates together, then the exact comparison.

## Phase 6
Design the page for the accountant who has to deal with 300 blocked invoices each morning. They currently work through the list by date.

### Answer
**A work list, not a report.** Sorted by what's lost by waiting: discount ends today, supplier threatens to stop deliveries, large amount.

**Each line says who must act:**

| Reason | Who |
|---|---|
| Invoiced, not received | Warehouse: is it there, but not entered? |
| Price too high | Buyer: was it agreed? |
| Invoiced more than ordered, possible duplicate | Accounting |
| No order | The person who placed it |

The three documents are side by side, with the difference marked. Two buttons: release with a reason, or ask back.

**For management:** share matched automatically, over time; the five suppliers with the most deviations; discounts lost. If one supplier is *always* 3% too high, that isn't an accident, but a contract discussion.

**A warning about the target:** "95% matched automatically" is easily reached with a tolerance of 10%. So show the tolerance beside it, and what it cost: the sum of all accepted deviations.

## Phase 7
Yesterday's payment run paid 2.3 million too much. (An invented number.) 640 invoices had been released, though no goods had arrived. All checks are green. What do you do?

### Answer
1. **Can it be stopped?** Call the bank. Transfers can often be recalled on the same day. Every hour counts.
2. **Stop the next run** until the cause is known.
3. **What do the 640 share?** One warehouse, one order type, one day? Look at three by hand.
4. **Suspicion one:** the goods receipts of one warehouse were loaded twice. Then the received quantity is too high, and everything seems to have arrived. Compare the number of receipts with the source.
5. **Suspicion two:** units. Ordered in boxes, received in pieces: 1 box, 12 received.
6. **Suspicion three:** somebody raised the tolerance. Look at the change log.
7. **Repair:** correct the data, calculate decisions again, list everything that was paid and shouldn't have been. Then agree with each supplier: goods will come, credit, or money back.
8. **Prevent:** "received more than ordered" is a block and not a remark. A comparison of the run's total with the usual. And above a certain amount, two people release.
9. **Tell the auditor,** before they find it.

## Phase 8
Defend it. "Our ERP can do three-way matching. Why do you build it again? Why not have AI read and check the invoices? And do we really need to check each 20-euro invoice?"

### Answer
- **The ERP can do it,** and should. If all orders, receipts and invoices were in *one* ERP, I'd turn its function on and build only the report. Here they're in two systems, and the control has to see both. I'd offer that as a temporary solution until they're merged.
- **AI for reading** invoices from PDFs: yes, very useful. It creates the invoice lines, and with a score for how sure it is. The *decision* to pay stays a rule that an auditor can follow.
- **Small amounts:** no, not each. Under 50 euros: pay automatically and check a sample. The work costs more than the mistake. But add them up per supplier: a hundred times 49 is a known kind of fraud.
- **Limits:** if the buyer, warehouse and supplier work together, all three documents agree and are false. No match finds that. For it, you need other analyses: new bank details, round amounts, suppliers without an address.
- **Bank details** are the greatest risk. A change needs a call to a known number. That isn't a data problem, and it's still the most effective control.
- **Scaling:** 400,000 a year is little. A normal database is enough.

## Cards
- Q: [Trap] Receipts and invoices are joined per order. Why might a duplicate invoice stay hidden? | A: It also doubles the received quantity, so both sums agree.
- Q: [Definition] What does a three-way match compare? | A: Order, goods receipt and invoice: quantity and price.
- Q: [Model] One invoice covers three orders, and one order has two invoices. What do you link? | A: Lines. The order line is the shared point for receipts and invoices.
- Q: [Performance] Join on "amount within one cent". How do you turn it into an equality? | A: Write each row three times: amount minus 1, the amount, plus 1. Use it as a key.
- Q: [Process] A receipt is corrected after payment. What do you do with the decision? | A: Keep the payment as an event, and create a claim. Don't overwrite.
- Q: [Control] The share of automatic matches rises to 95%. What do you ask? | A: Which tolerance was used, and what did the accepted deviations cost?
- Q: [Fraud] Why check small invoices as a sum per supplier? | A: Many amounts just below the limit are a known pattern.

## References
- [Three-way match, invoice processing (Wikipedia)](https://en.wikipedia.org/wiki/Invoice_processing)
- [Spark: join hints and strategies](https://spark.apache.org/docs/latest/sql-performance-tuning.html#join-strategy-hints-for-sql-queries)
- [DuckDB: range joins](https://duckdb.org/2022/05/27/iejoin.html)
