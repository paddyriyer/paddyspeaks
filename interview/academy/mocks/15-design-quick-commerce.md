---
id: MOCK-15
title: "System design: groceries in 15 minutes"
level: Staff
minutes: 60
summary: Stock that's right enough to promise a delivery. The interviewer cares about what happens when it's wrong.
---
## Q: Business requirements and grain
A delivery service promises groceries in 15 minutes, from 150 small warehouses with 2,500 products each. The app shows "available". Often it isn't true. Design the data for it. Begin with your questions.
### Checks
- Asked what a wrong "available" costs, and a wrong "sold out"
- Asked for causes: theft, picking errors, late bookings
- Calculated the size: 375,000 combinations
- Distinguished the live system from analysis
- Set a target such as "missing at picking in under 1%"
### Probe
Which of the two mistakes is worse?
### Probe answer
Usually "available", but not there: the customer is disappointed after paying. A wrong "sold out" is a lost sale that nobody sees. So measure both, or you'll only improve the visible one.
### Hard
Is a data platform even right for this promise?
### Hard answer
Not for the promise itself. That's a reservation in the live database, with a transaction. The platform finds out *where* stock is unreliable, and gives rules back, such as "show from 3 pieces on only".
### Strong
"375,000 combinations of warehouse and product is small. The reservation belongs in the transactional system: one step that reduces the stock or fails. My part is the second question: where does the system's stock differ from reality, and why? For this I need movements, picking errors and counts. The target is missing items at picking, by warehouse."
### Revise
CASE-10, DE-25, DM-12

## Q: Dimensional modeling and architecture
Which facts and which state do you store? A picker finds only 2 of 3 yoghurts.
### Checks
- Movements as events: delivery, sale, count, write-off
- A picking error is an event of its own
- Current stock is derived or kept with a version
- Snapshot for analysis per day or hour
- Reserved and physical stock are separate
### Probe
The system says 3, the picker finds 2. What do you write?
### Probe answer
A correction of −1 with the reason "not found at picking", linked to the order. Not simply setting the stock to 0, since the reason is what we want to learn from.
### Hard
An order is reserved and never picked, because the customer cancels. What happens to the stock?
### Hard answer
The reservation is released, as an event of its own. If this gets lost, stock seems lower and lower. So reservations have an expiry time, and a comparison looks for old ones.
### Strong
"One table of movements with a signed quantity and a reason. Physical stock is their sum; available is physical minus open reservations. Each picking error is a movement, and that gives me the error rate per product and warehouse. Once an hour I store a snapshot, so that I can answer 'since when was it empty?' later."
### Revise
CASE-10, DM-12, PY-18

## Q: Data quality and recovery
The stream of movements stops for one warehouse for 20 minutes, unnoticed. What does the app show, what do your analyses show, and how do you find out?
### Checks
- Without events it looks like nothing was sold
- Heartbeat, or expected number of events per warehouse
- Age of the data is shown and used
- The app becomes more careful with old data
- Catching up afterwards doesn't double anything
### Probe
At night there are no orders anyway. How do you tell quiet from broken?
### Probe answer
With a heartbeat every minute, even without sales. If it's missing, the connection is broken. If it's there without sales, it's night.
### Hard
After the outage all events come at once. What can go wrong?
### Hard answer
Alarms for "sold out" from 20 minutes ago are sent now. Each event has its own time, and alarms check if they're still true. And old states mustn't overwrite newer ones.
### Strong
"No event is also information, but only if I know that the line is alive. So each warehouse sends a heartbeat. Without one for 3 minutes, its data count as old: the app shows only products with plenty of stock, and the analysis marks the period as a gap. When it catches up, keys prevent double bookings."
### Revise
DE-20, DE-16, CASE-22

## Q: Execution-plan interpretation and performance
Management wants a forecast per product, warehouse and hour, recalculated every hour. Estimate the size and say whether you'd do it.
### Checks
- 375,000 combinations × 24 hours = 9 million values per run
- Sees that most products sell less than one an hour
- Suggests a coarser level: per day, or groups
- Asks which decision is made hourly
- Names a simple method as a comparison
### Probe
Why is the number of values not the real problem?
### Probe answer
9 million simple calculations are quick. The problem is that they're worthless: from three sales a week, nobody can predict Tuesday, 14:00.
### Hard
They insist: "The competition does it."
### Hard answer
I'd do a test for two weeks: hourly forecast against "same weekday average, per day", measured by missing items and waste. If it's better, we build it. I'd bet that ordering twice a day matters more.
### Strong
"Goods are ordered twice a day. A forecast per hour can't change more than two decisions. I'd forecast per product and half day for the 300 fastest, and per week for the rest. As a baseline, the average of the last four same weekdays, *only with days that had stock*. That's an SQL query and runs in a minute."
### Revise
DE-24, CASE-10, DE-21

## Q: Dashboard and communication
After three months, missing items have fallen from 6% to 3%. The CEO asks: "Why not 0?" You have two minutes.
### Checks
- Speaks of customers and money and not of technology
- Explains what the remaining 3% are
- Names the cost of further improvement
- Gives a recommendation
- Admits uncertainty
### Probe
"3% is still one order in ten, isn't it?" Is that right?
### Probe answer
Possibly. 3% of the *items*. With an order of 12 items, about 30% of the orders have at least one missing, if it's spread evenly. That's the more honest number, and I should have brought it myself.
### Hard
The CEO wants to announce 1% publicly by summer. Do you agree?
### Hard answer
Not to the number, before I know the causes. I can agree to a date on which I'll say what 1% costs. A public promise with an unknown way is a risk for them and for me.
### Strong
"Half of the rest comes from ten warehouses, and there mostly from products that are counted wrongly at delivery. With a second count there, I expect 2%, for about one more person per warehouse. The last percent is theft and breakage; it would cost more than it brings. I recommend the ten warehouses, now. In orders, by the way, it's still nearly one in three with something missing, so it's worth it."
### Revise
BI-01, DE-25, DM-15
