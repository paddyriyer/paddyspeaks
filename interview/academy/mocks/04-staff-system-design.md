---
id: MOCK-04
title: "Staff system design: a delivery platform"
level: Staff
minutes: 60
summary: One design, five rounds of pressure. Numbers first, then trade-offs.
---
## Q: Business requirements and grain
Design the analytics platform for a food-delivery company: 3 million orders a day, 200,000 couriers sending a location every 5 seconds during shifts. Operations wants live delays, Finance wants correct payouts, Data Science wants history. Begin where you'd really begin.
### Checks
- Separated the three users by freshness *and* by correctness
- Asked what decision is made from the live view, and how quickly
- Estimated volume with visible arithmetic
- Named the grain of orders, status events and locations
- Raised location privacy and retention early
### Probe
Estimate the location events per day. Assume an average shift of 5 hours.
### Probe answer
200,000 couriers × 5 h × 720 messages an hour = 720 million a day if all work that day. At about 100 bytes, roughly 72 GB raw, before compression. That's significant but ordinary. Peak hours matter more than the average.
### Hard
Operations says "real time". What would you say to negotiate that?
### Hard answer
"What do you do differently at 5 seconds, compared with 60?" If a dispatcher reacts within minutes, one-minute freshness is enough and is much cheaper to run and repair. Only automatic dispatch needs seconds, and that belongs in the operational system.
### Strong
"Three users, three contracts. Operations needs about a minute and can accept a small error. Finance needs exact and reproducible, by the next morning. Data Science needs history. Locations are the volume, about 720 million a day on these assumptions; orders are small. I'd ask which decision depends on the live view, how payouts are disputed, and how long we may keep a courier's movements."
### Revise
CASE-18, DM-01

## Q: Dimensional modeling and architecture
Draw the architecture in words, from event to user. Then tell me which component you'd remove if I cut your team to three people.
### Checks
- One durable log or raw store from which everything can be rebuilt
- Finance built from complete data, not from the live path
- One shared definition of delay for both paths
- Named the operational cost of each component
- Removed something real, and said what's lost
### Probe
The live delay says 12 minutes, the daily report says 15. Which is right?
### Probe answer
Both can be, if they were calculated at different times: late events and corrections are missing live. Publish the live value as provisional, use the same rule for both, and track the difference. If it exceeds the expected level, one path has a fault.
### Hard
Why keep two paths at all, rather than one streaming pipeline for everything?
### Hard answer
One path is attractive if the stream can be replayed from storage with the same code. The hard part is long-lateness corrections and closed payout periods, which need state for weeks. I'd use one definition and one set of code, run frequently on small increments, and run it again for closing.
### Strong
"Applications publish events to a log, which lands unchanged in object storage; that's the copy we can rebuild from. Order status goes through a small streaming job to the live view. Everything else is incremental batch in an open table format: cleaned events, then facts for orders, deliveries and payouts, then a semantic layer. With three people I'd drop the streaming job and run the batch every five minutes. We'd lose about four minutes of freshness and a whole class of night-time incidents."
### Revise
CASE-05, PY-18

## Q: Execution-plan interpretation and performance
The history job joins 720 million locations a day to deliveries by courier and time range, to calculate waiting time at restaurants. It takes four hours. What do you suspect, and what do you do?
### Checks
- Recognised the range join: cost grows with pairs per courier
- Reduced data first: only locations during a delivery, near the restaurant, or one per interval
- Proposed adding an equality such as courier and day, or a sorted, windowed approach
- Asked for the plan and stage metrics before deciding
- Checked for a hot key, such as a test courier
### Probe
Why does the equality on courier alone not make this cheap?
### Probe answer
All locations of a courier are paired with all deliveries of that courier before the time condition is evaluated. Adding the day as a key cuts the pairs by the number of days in the batch.
### Hard
Could you avoid this join completely?
### Hard answer
Yes: attach the delivery id to the location when it's sent, since the courier app knows its current delivery. Or publish "arrived" and "left restaurant" events. Moving the logic to the source reduces volume, but it needs the app team and a contract.
### Strong
"A join on courier with a time range compares every location with every delivery of that courier, so I expect far more rows inside the join than come out. I'd check that in the plan first. Then add the day to the key, keep only locations while a delivery is open, or merge both into one stream per courier and carry the current delivery forward. And I'd ask why the app doesn't send the delivery id."
### Revise
CASE-03, CASE-13

## Q: Data quality and recovery
A bug in the courier app double-counted distance for 11 days. Payouts were already made. You've been asked to "fix the data". What does that mean here?
### Checks
- Separated correcting data from correcting payments
- Preserved the figures that payouts were based on
- Estimated the scope before acting: couriers, days, money
- Rebuilt from raw events with a corrected rule, in parallel to the old result
- Recognised that recovering money is a legal and human decision, not a data one
### Probe
Why not just overwrite the 11 days?
### Probe answer
We'd lose the evidence of what was paid and why. Any dispute or audit needs the original figure, the corrected one and the difference.
### Hard
The raw locations are kept for only 7 days. Now?
### Hard answer
Four days can't be rebuilt exactly. Estimate from order addresses or ratios of the correct days, label those values as estimates, and don't use them for individual deductions. Then review retention: it should be longer than the time it takes to find an error.
### Strong
"Two things: the record and the money. I'd freeze what was paid, rebuild distance from raw events with the corrected rule as a new version, and produce a difference per courier. Then Finance, Legal and the courier team decide what to do with overpayments. My part is to be exact about which couriers and how much, and about what we can't know. I'd also ask why it took 11 days: distance per delivery should've raised an alert on the first."
### Revise
CASE-05, SQL-24

## Q: Dashboard and communication
You have two minutes with the CEO. Explain why the platform costs $1.4 million a year and what they'd lose at half that. (The figure is invented.)
### Checks
- Started with the outcome, not with technology
- Divided cost by purpose or by user group
- Offered at least two options, with consequences
- Named a cost driver that could be cut without harm
- Made a recommendation
### Probe
You can use no product names and no acronyms. Say your main sentence again.
### Probe answer
"We pay to know where every order is within a minute, and to pay every courier correctly. The first is most of the cost, and we could accept five minutes instead."
### Hard
The CEO says, "A competitor does it for a third." Your answer?
### Hard answer
Don't defend the total. Ask what's included, compare per order and per user, and offer to examine the largest item. If it's true, we want to learn how; if it isn't comparable, show which service they don't have.
### Strong
"This pays for three things: correct courier payments, a live view for operations, and the data that improves our delivery estimates. The live view is the most expensive. At half the budget I'd keep payments untouched, slow the live view from one minute to five, and keep detailed history for one year and not three. I wouldn't cut the checks, because one payment error costs more. I recommend starting with the live view and reporting back in a month."
### Revise
BI-01
