---
id: CASE-14
title: Payments: both totals say 255, and three payments are wrong
area: Payments
minutes: 75
visual: case14
labs: sql/74_case_payments.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-14/EVIDENCE.md
summary: Authorise, capture, refund, settle. Totals can agree by chance, and a smart comparison can be slower than the simple one.
---
## Phase 1
An online shop processes 6 million card payments a month through a payment processor. Each day the processor sends a file with what it settled. Finance compares only the monthly total. It has always been right, until a customer complained about being charged for an order that doesn't exist.

You're asked to build a daily reconciliation. What do you need to know about the life of a payment, and what do you ask?

### Answer
**The life of a card payment:** *authorised* (money reserved) → *captured* (charged, in one or more parts) → *settled* (the processor pays us, a day or two later, minus fees) → possibly *refunded*, or charged back by the bank.

| Question | Why |
|---|---|
| Which reference do both sides share? | Without it there's no reconciliation, only guessing |
| How many days between capture and settlement? | "Missing" may be "on its way" |
| Is the file gross, or net of fees? | Otherwise each payment differs |
| Partial captures and refunds? | One payment has several lines |
| Which currency, and who converts? | Differences in cents |
| When is a day over, and in which time zone? | Payments around midnight |

**Requirements:** each payment gets a status by 10:00 the next day. Differences above 0.00 are listed, and none is rounded away. History is kept for ten years.

**Security:** we store the processor's reference, never the card number. That keeps the system outside the strictest rules for card data (PCI DSS).

**Reconciliation has three sides:** our shop, the processor's file, and the bank account. All three pairs must fit.

## Phase 2
Design the model. Then handle this: **the customer calls their bank and gets the money back (chargeback), 70 days after the purchase. We dispute it and win.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_payment_event` | one event of one payment | Authorised, captured, refunded, chargeback, chargeback won. Never changed |
| `fact_settlement_line` | one line of the processor's file | Gross, fee, file, line number |
| `fact_bank_line` | one line of the bank statement | One transfer covers thousands of payments |
| `fact_payment` | one payment | Derived: sums per kind, status |
| `fact_recon` | one payment, one day of comparison | Status and difference, so that you see how long something has been open |

**The complication** shows why events and not a status field. A chargeback is −100, plus a fee of 15. Winning is +100, and the fee often isn't returned. Those are three movements of money, months apart. A field `status = 'paid'` can't express that.

**Rules that must always hold:**
- captured ≤ authorised
- refunded ≤ captured
- both are tested per payment, and a violation is an alarm and not a warning

**The bank statement** has one line for a whole day. It's matched through the settlement file's batch number, one level higher than the payments.

## Phase 3
Write the reconciliation. P1 was captured in two parts and refunded in two. P5 was only captured yesterday. There's a payment that only we know, one that only the processor knows, and one with a different amount. Show first why the totals prove nothing.

### Answer
**A join that multiplies.** Two captures times two refunds:

{{table:74_case_payments:wrong_pivot_join}}

P1 was captured for 100 and refunded for 25.

**One row per payment first:**

{{table:74_case_payments:payment_state}}

**Now the comparison that finance has been making:**

{{table:74_case_payments:wrong_totals}}

Equal, and still three payments are wrong. P7 is missing at the processor (70). P6 is unknown to us (65). P4 is 5 too high. 70 = 65 + 5.

**Correct: compare each payment, with a full join.**

{{sql:74_case_payments:reconcile}}

{{table:74_case_payments:reconcile}}

- *On its way:* captured too recently. Not a mistake, but it has to be gone in two days.
- *Unknown to us:* the customer who complained. It's the most urgent kind, since somebody was charged.
- *Missing at the processor:* we've delivered and won't be paid.

`is distinct from` also finds NULL against a number. With `<>`, both one-sided cases would be missing.

**Fees** are compared separately. The bank receives:

{{table:74_case_payments:bank_amount}}

## Phase 4
Events and file lines arrive late, twice and in any order. The processor sometimes sends a corrected file. Write the step that sets the status, and handle payments whose events contradict each other.

### Answer
{{py:python/cases/rules_2.py:reconcile}}

Both sides come into **one** list per payment, with `settled` as a further kind of event. So there's no join, and a late line on either side calculates the payment again.

The order of the checks matters: impossible states first, then one-sided ones, then differences. A payment that was captured for more than was authorised must not appear as "equal", only because the processor made the same mistake.

**The file:**
- The key of a line is file name plus line number. A second delivery of the same file changes nothing.
- A **corrected** file has a new version and replaces the lines of the old one, including those that no longer exist.
- Compare number of lines and sum with the file's last line before loading. Half a file would give thousands of "missing" payments.

**Errors:** an unknown kind goes to quarantine. A daily report says how many, and how much money. When a processor introduces a new kind, you find it here first.

**Retry:** fetching the file is repeated with growing waits. If it isn't there by 10:00, the report says "file is missing", and doesn't show all payments as errors.

## Phase 5
6 million payments on each side, 3 differences. A colleague proposes: "Don't join everything. Compare sums for 20,000 buckets first, and then look only into those that differ." It turns out *slower*. Read the numbers and explain.

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Full join of everything | {{CASE-14:1_full_join_of_everything:median}} | {{CASE-14:1_full_join_of_everything:task_s}} | {{CASE-14:1_full_join_of_everything:input_bytes}} | {{CASE-14:1_full_join_of_everything:shuffle_write}} |
| Buckets first | {{CASE-14:2_compare_buckets_first:median}} | {{CASE-14:2_compare_buckets_first:task_s}} | {{CASE-14:2_compare_buckets_first:input_bytes}} | {{CASE-14:2_compare_buckets_first:shuffle_write}} |
| Buckets first, with a broadcast hint | {{CASE-14:3_same_with_a_broadcast_hint:median}} | {{CASE-14:3_same_with_a_broadcast_hint:task_s}} | {{CASE-14:3_same_with_a_broadcast_hint:input_bytes}} | {{CASE-14:3_same_with_a_broadcast_hint:shuffle_write}} |

The idea is good: only 3 of 20,000 buckets differ, so nearly nothing should be left to join. But look at the shuffle. The second version sends **as much** as the first, and reads twice as much.

**Why:** at planning time, Spark doesn't know that the list of bad buckets has three rows. So it plans a sort-merge join for the filter, and both big tables are shuffled *for the filter*. Adaptive execution then notices that the list is tiny and changes the join. But by then the shuffle has already happened.

**The repair:** a hint, `/*+ broadcast(bad) */`. Now the filter runs during the scan, and only about 300 payments per bucket are shuffled.

**The honest conclusion:**
- The gain in time is modest here, since everything lies on one machine. The shuffle fell to about 3%, and in a cluster that matters more.
- It reads everything twice. If reading is what's expensive, the simple join wins.
- The method is at its best when the two sides are in **different systems**. Then only 20,000 sums travel over the network and not 6 million rows (SQL-24).

I'd start with the simple join, as it's clear and quick enough for one run a day.

## Phase 6
Design the page for the finance team. They want to know each morning: is everything fine, and if not, what do we do?

### Answer
**At the top, three numbers:** payments compared, amount that's open, age of the oldest open difference. Green only if everything older than two days is explained.

**Then a table by status:** count, amount, oldest case, and *who acts*. "Unknown to us" goes to support today, "missing at the processor" to the account manager, "on its way" to nobody.

**A chart** of open differences by age: 0–2, 3–7, 8–30, over 30 days. It shows whether problems get solved or pile up.

**Not on the page:** a match rate of "99.99%". That sounds good, and with 6 million payments it's 600 customers.

Plus and minus aren't offset. +70 and −70 are 140 of differences, not 0. So show the sum of absolute amounts beside the net.

Every difference gets a comment and a person. Nothing is closed without a reason.

## Phase 7
This morning 41,000 payments are "missing at the processor", instead of about 10. (Invented numbers.) Finance is nervous, as the quarter closes today. What do you check, in which order?

### Answer
1. **One cause or many?** 41,000 at once is nearly always *one*. Group by file, day, hour, payment method, currency.
2. **Is the file complete?** Lines and sum against its last line. If the transfer broke off, everything from a certain line on is missing. That's visible in a minute.
3. **If it's complete:** are all missing ones from one payment method? Perhaps the processor delivers it in a file of its own since yesterday.
4. **Did the reference change?** Look at one missing payment by hand. If it's in the file as `P-000123` and ours is `123`, it's the format. Then the same number would be "unknown to us".
5. **If all come from 23:00 to 24:00,** it's the time zone, or a public holiday in the processor's country.
6. **Tell finance:** "Technical cause, no money is missing, the final state follows at 14:00." With evidence: the bank's transfer fits yesterday's sum.
7. **Repair:** load the file again. The key prevents doubles, and affected payments are calculated again.
8. **Prevent:** check the file *before* loading; stop if more than 1% change status in one day.

## Phase 8
Defend it. "Why not trust the processor? They're the bank. Why daily and not in real time? And why build this if software for it exists?"

### Answer
- **Trust:** most differences are *ours*: a lost callback, an order cancelled while the payment went through. The processor's file is the best tool for finding our own mistakes.
- **Real time:** the settlement file comes once a day, so the comparison can't be faster. What should be in real time is the check against *our orders*: a captured payment without an order after five minutes is an alarm. That's the customer from Phase 1, and they'd have been found before they called.
- **Buying software:** for several processors, banks and countries, I'd look at it seriously. The rules above are then the list of requirements. Even then we need our own events, complete and with references.
- **Limits:** if both sides are wrong in the same way, no comparison finds it. So the third side, the bank account, matters.
- **Small differences:** decide on a limit under which cents are booked automatically, and *add those up*. A thousand times one cent is a pattern.
- **Scaling:** payments are independent of each other, so it can be divided as you like. Partition by capture day; only the last 90 days are open.

## Cards
- Q: [Trap] Our total equals the processor's total. Are all payments right? | A: Not necessarily. Errors can cancel out. Compare each payment.
- Q: [Lifecycle] Authorised, captured, settled: what's the difference? | A: Money reserved; charged to the customer; paid to us.
- Q: [Correctness] Two captures and two refunds for one payment, joined. What happens? | A: Both sums double. Aggregate each to one row per payment first.
- Q: [Decision] Which difference is the most urgent: missing at the processor, or unknown to us? | A: Unknown to us. A customer was charged without an order.
- Q: [Performance] A filter with a tiny list doesn't reduce the shuffle. Why? | A: The planner didn't know the list was tiny and shuffled both sides for the filter. Give a broadcast hint.
- Q: [Reporting] Why show absolute differences next to the net? | A: +70 and −70 give a net of 0, though both payments are wrong.
- Q: [Incident] Thousands of payments are suddenly missing. First check? | A: Whether the file is complete: number of lines and sum.

## References
- [Spark: adaptive query execution](https://spark.apache.org/docs/latest/sql-performance-tuning.html#adaptive-query-execution)
- [Stripe: how payments work](https://docs.stripe.com/payments/payment-intents)
- [PCI Security Standards Council: document library](https://www.pcisecuritystandards.org/document_library/)
