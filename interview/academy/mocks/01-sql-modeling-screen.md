---
id: MOCK-01
title: SQL and modeling screen
level: Senior
minutes: 45
summary: Grain, history, semi-additive measures and incremental logic. Little time, no notes.
---
## Q: Business requirements and grain
We sell software to schools. A school can have several contracts, and each contract several products. The head of sales asks for "active customers per month". You can ask me questions. What do you want to know, and what's the grain of the table you'd build?
### Checks
- Asked what makes a customer active (contract in force, usage, or payment)
- Asked whether a customer is a school, a district or a payer
- Asked when in the month it is measured, or said month end explicitly
- Declared a grain in one sentence: one row per customer per month
- Said the count can't be added over months or over products
### Probe
A school has two contracts and cancels one. How many active customers do you count, before and after?
### Probe answer
One, both times. Activity is decided after grouping contracts to the school. If the report counts contracts, it'd show a loss that no customer experienced.
### Hard
Two schools merge in June. What should last year's figures show?
### Hard answer
Ask, because both views are valid. "As it was" keeps two customers until June, using historical keys. "By today's structure" maps both to the surviving school. Store the mapping with validity dates and let the report name its view.
### Strong
"First, who's the customer and what's active? I'd assume the school, with at least one contract in force at month end. The grain is one row per school per month end. It's a periodic snapshot, so I can count schools within a month, but not add months. Products need their own count, since a school with three products is still one school. I'd confirm the definition with sales and finance and put it next to the number."
### Revise
CASE-02, DM-01

## Q: Advanced SQL correctness
`orders(order_id, customer_id, order_ts, amount)` and `customer_history(customer_id, segment, valid_from, valid_to)`. Return revenue by the segment the customer had **at the time of the order**. Say the join condition out loud, then tell me the two checks you'd run on the result.
### Checks
- Equality on customer plus a range on the order time
- Half-open interval: from inclusive, to exclusive
- Left join, with unmatched orders shown as unknown
- Checked that the row count equals the number of orders
- Checked that total revenue equals the source
### Probe
What happens on the exact day a customer changes segment, if both ends of your interval are inclusive?
### Probe answer
The order matches both versions, so its revenue is counted twice, once in each segment. With a half-open interval every instant belongs to exactly one version.
### Hard
The totals match, but one customer's segment is wrong. How can that be, and how do you detect it?
### Hard answer
Attribution moves money between groups without changing the total. Causes are a late dimension change, an overlap balanced by a gap, or a wrong time zone. Compare by key against the source, and test each customer's history for overlaps and gaps.
### Strong
"Left join on customer id, with order time at or after valid_from and before valid_to; an open version has a far-future end. Orders without a match go to Unknown, so no revenue disappears. Then I check that joined rows equal orders, which catches overlaps, and that total revenue equals the source, which catches losses."
### Revise
SQL-03, DM-01

## Q: Advanced SQL correctness
Same database. A table has one inventory row per product and day, but some days are missing for some products. Give me total stock on 31 March. A colleague wrote `where snapshot_date = (select max(snapshot_date) ...)`. Review it.
### Checks
- Said that products without a row on the latest date disappear
- Took the latest row on or before the date, per product
- Mentioned a deterministic tie-breaker or a unique key
- Showed how old each used value is, or set a limit on staleness
- Said that stock can't be added over days
### Probe
How do you distinguish "no stock" from "no data"?
### Probe answer
Zero must be stored as a row with zero. A missing row means unknown. Report the age of the last known value and flag products that are older than the agreed limit.
### Hard
The table has 40 billion rows. How do you avoid reading all of history to find the last row per product?
### Hard answer
Bound the search: filter partitions to the agreed staleness limit, such as 35 days, and report products with nothing in that range separately. Or maintain a small current-state table incrementally, and reconcile it with the snapshots.
### Strong
"The subquery finds one date for the entire table, so any product without a row on that date vanishes, and the total is too low without an error. I'd rank rows per product by date, on or before 31 March, and take the first. I'd also return the age of each value, because carrying forward a three-month-old count isn't the same as knowing it."
### Revise
CASE-05, SQL-05

## Q: Dimensional modeling and architecture
Design the tables for an online course platform: enrolments, lesson views and certificates. The product manager also wants to know who **didn't** finish. Name each fact, its grain, and what kind of fact it is.
### Checks
- Separate facts for separate processes, with the grain of each
- Recognised enrolment to certificate as an accumulating snapshot, or argued for another design
- Explained how "didn't happen" is answered: enrolled without a certificate
- Shared (conformed) learner, course and date dimensions
- Avoided joining views to certificates row by row
### Probe
Someone joins lesson views to enrolments and sums the course price. What goes wrong?
### Probe answer
The price repeats once per lesson view, so revenue is multiplied by the number of views. Aggregate views to the enrolment first, or keep price in the enrolment fact only.
### Hard
A course is redesigned, and its lessons change. How do you keep completion rates comparable?
### Hard answer
Version the course. An enrolment refers to the version it started with, and completion is measured against the lessons of that version. A comparison over versions uses the rate, with the change marked on the chart.
### Strong
"Three processes, three grains. Enrolment: one row per learner and course start. Lesson view: one row per view, a transaction fact. Progress: one row per enrolment, updated at milestones, so an accumulating snapshot. Who didn't finish is an enrolment with no certificate date after an agreed time; you need the enrolment row to see an absence. All share learner, course and date."
### Revise
DM-01

## Q: Data quality and recovery
Your daily sales table was correct on Monday. On Tuesday, the total for *last* Thursday changed, and the business noticed before you did. Explain possible reasons, and what you'd put in place.
### Checks
- Named late-arriving records as a legitimate cause
- Named a non-idempotent rerun or duplicate load as a fault
- Named a changed dimension or restated history
- Proposed a way to see what changed: versions, load ids or a daily total log
- Proposed a policy: until when a day may change, and who is told
### Probe
How do you distinguish late data from a duplicate load within five minutes?
### Probe answer
Compare rows and distinct keys for that Thursday. If rows exceed keys, it's a duplicate load. If both rose together, new records came in; their load time tells you when.
### Hard
Finance wants closed days never to change. Operations wants the best current number. Resolve it.
### Hard answer
Publish both, with names. A closed figure as reported, and a current one, with the difference shown as late adjustments. It needs a load time on every fact, so that the closed figure can be reproduced.
### Strong
"A past day can change for good reasons, such as late orders or corrections, or for bad ones, such as a rerun that appended. I'd compare rows with distinct keys and look at load ids. Then I'd agree on a policy: a day is provisional for three days, and later changes are shown as adjustments. And I'd log each day's total on every run, so we see a change before the business does."
### Revise
SQL-24, CASE-05
