---
id: MOCK-06
title: "SQL screen: events, time and gaps"
level: Senior
minutes: 45
summary: Five questions on event data. Each has an answer that works on ten rows and fails on real ones.
---
## Q: Business requirements and grain
A table `door(event_time, badge, direction)` records people entering and leaving an office. I want "how many people were in the building at 14:00?" Before writing SQL: what can go wrong, and what do you ask me?
### Checks
- A person may enter without leaving, for example by following somebody
- Entries and exits can be missing or repeated
- Asked for the time zone and which building
- Asked what happens at midnight and with night shifts
- Stated how a missing exit is treated
### Probe
Somebody has an entry on Monday and no exit. Are they still inside on Thursday?
### Probe answer
Probably not. Agree on a rule, for example "after 16 hours the visit counts as ended", and report how many visits needed it.
### Hard
Somebody has two entries in a row. Is one of them wrong?
### Hard answer
You can't know. An exit may be missing, or the badge was read twice. Two reads within a minute are a repeat. Otherwise, close the first visit at the second entry at the latest, and flag it.
### Strong
"The number is entries minus exits only in a perfect world. I'd pair each entry with the next exit of the same badge, end visits without an exit after an agreed time, and count visits that contain 14:00. Beside the result I'd show how many visits were closed by the rule, because that tells you how far you can trust it. For a fire alarm I wouldn't use this number at all without that share."
### Revise
SQL-08, SQL-04

## Q: Advanced SQL correctness
Write the query for that: people inside at 14:00 on a given day. Explain each step while you write.
### Checks
- `lead(event_time)` and `lead(direction)` per badge, ordered by time
- A stable second sort key for equal times
- Interval test with a half-open end: start <= t and end > t
- Counted distinct badges, not rows
- Limited open visits
### Probe
Why `>` and not `>=` at the end of the visit?
### Probe answer
Somebody who leaves at exactly 14:00 isn't inside any more. Half-open intervals also ensure that two visits which touch are never both counted.
### Hard
Now for every hour of the day, not only 14:00.
### Hard answer
Join the visits to a small table of 24 hours with the same interval test. Or turn visits into +1 and −1 events and add them up over time. The second is better for every minute or many days.
### Strong
"First a CTE with the next event per badge. I keep rows where the direction is 'in'. The end is the next event's time if there is one, limited to start plus 16 hours. Then I count distinct badges with start <= 14:00 and end > 14:00. For all hours, I join the same intervals to a table of hours. That's 24 rows, so a nested loop join is fine."
### Revise
SQL-04, SQL-08, CASE-23

## Q: Advanced SQL correctness
A table `price(product, valid_from, price)` has a row whenever a price changes. `sale(product, sold_at, qty)` has the sales. Calculate revenue. Two prices can have the same `valid_from`, and some sales are older than the first price.
### Checks
- As-of join or window to find the last price at or before the sale
- Exactly one price per sale, also with equal times
- Kept sales without a price and reported them
- Didn't multiply sales by all earlier prices
- Named a rule for equal times, such as the higher id
### Probe
Your join finds two prices for one sale. How would you notice, without knowing the data?
### Probe answer
Compare the number of rows and the quantity before and after the join. Both must be the same.
### Hard
A price is corrected afterwards: from yesterday, 9.90 was really 8.90. Does your revenue change?
### Hard answer
With this table, yes, for all days since. If the receipt was printed with 9.90, that's wrong. Store the price paid in the sale. The price table then only explains it.
### Strong
"I'd first ask if the sale has the price that was actually paid, since that's the truth. If not: an as-of join, with the price table made unique per product and time beforehand. A left join, so that sales without a price stay visible, with their own count. And I check that the row count and sum of quantity are unchanged."
### Revise
SQL-10, SQL-05

## Q: Data quality and recovery
Your daily job calculates sales per day from events, for "yesterday" only. Finance finds that each day is about 1% too low, compared with a calculation a week later. Explain it and repair it.
### Checks
- Late events arrive after the day was calculated
- Selects by arrival time and recalculates the affected event days
- Overwrites whole days, so a repeat changes nothing
- Measured how late events are, with a distribution
- Published when a day counts as final
### Probe
Why not simply calculate the last seven days again, each night?
### Probe answer
That's often a good solution: simple and robust. It costs more, and misses what arrives after eight days. Combine it with a monthly comparison.
### Hard
An event arrives 40 days late, for a month that's closed. Now?
### Hard answer
The closed month stays. The event is booked in the current month, or listed as a correction. That's a decision for finance, and the pipeline must make such cases visible.
### Strong
"The event's day and the day it arrived are different things. I select what arrived since the last run, collect the event days it touches, and calculate those days completely again. For each day I store when it was last calculated. The dashboard shows the last days as provisional, for as long as the measured delay suggests."
### Revise
SQL-19, DE-16

## Q: Execution-plan interpretation and performance
The badge query takes 20 minutes. The table has 6 billion rows over five years, partitioned by month, and the filter is `date(event_time) = '2026-03-04'`. What do you suspect, and how do you prove it?
### Checks
- The function on the column can prevent partition pruning
- Looks at partitions and bytes read in the plan
- Rewrites it as a range on the plain column
- Remembers visits that began the day before
- Doesn't start with a larger cluster
### Probe
You rewrite the filter to that one day. The result changes. Why?
### Probe answer
Somebody who came at 22:00 the evening before is missing now. Their entry lies outside the range. Read back by the longest allowed visit and filter on 14:00 afterwards.
### Hard
The plan now shows one partition, and it's still slow. What next?
### Hard answer
A month has 100 million rows and all are read. If the files are sorted by time, statistics can skip most of them. Then look at the window: the sort is per badge, and one test badge may have millions of rows.
### Strong
"I look at how many partitions were read. If it's 60 and not 1, the function in the filter is the cause. I write `event_time >= day − 16 hours and event_time < day + 1`, with the 16 hours from our rule, so that the result stays the same. I prove it with bytes read before and after, and by comparing the results."
### Revise
SP-03, SQL-12, DE-01
