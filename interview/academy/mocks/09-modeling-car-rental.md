---
id: MOCK-09
title: "Modeling deep dive: car rental"
level: Staff
minutes: 60
summary: History, two clocks, many-to-many and money that arrives later. The interviewer changes the business while you draw.
---
## Q: Business requirements and grain
A car rental firm asks for "utilisation" and "revenue per car and day". A rental may last three weeks, cross a month end, and change cars in the middle after a breakdown. What's your grain, and why?
### Checks
- One row per car and day as a periodic snapshot
- Rental, car assignment and invoice kept apart
- Explained how a rental's price is spread over days
- Asked if cars in repair belong in the denominator
- Named states of a car: rented, free, in repair, being moved
### Probe
Why not one row per rental with start and end?
### Probe answer
That stays as the source. But utilisation asks about days on which a car was *not* rented, and those are in no rental. The car-day table has them.
### Hard
30,000 cars × 365 days × 10 years are 110 million rows. Is that too much?
### Hard answer
No, that's small. And it compresses well, because the state seldom changes. If it were a problem, I'd store intervals and create days only for the report.
### Strong
"The grain is one car on one calendar day, with exactly one main state. Revenue is spread over the rental days in whole cents and the remainder goes to the first days. Rental, car assignment and invoice line are their own facts. The rule for a day with two states, such as returned in the morning and rented in the afternoon, is agreed and written down."
### Revise
DM-02, DM-12, CASE-19

## Q: Dimensional modeling and architecture
A car is moved to another station, gets new number plates, and its category is changed from "compact" to "medium". Which history do you keep, and which key?
### Checks
- Own key for the car, not the number plate
- Type 2 for station and category
- Type 1 or its own history for the plate, with a reason
- Half-open dates
- Facts carry the version valid on the day
### Probe
The number plate was given to another car later. What happens if it was your key?
### Probe answer
Two cars become one. Fines, repairs and revenue get mixed up. Business keys that are reused need a period, or a key of your own.
### Hard
Management wants to see 2025 by *today's* categories.
### Hard answer
Keep the durable car key in the fact as well. Then join by version for "as it was", or by the durable key with the current row for "today's view". No recalculation is needed.
### Strong
"Each car has a durable key that never changes, and each version has its own. The fact stores both. Station and category are Type 2, because reports by station need the past. Number plates have a small history of their own, since fines arrive with a plate and a date, and must find the right car."
### Revise
DM-07, DM-08, SQL-11

## Q: Dimensional modeling and architecture
A fine arrives three months after the rental. A damage is found at the return, and its cost is known six weeks later. The month is closed. Where do these go?
### Checks
- Events of their own with two dates
- Doesn't change the closed month's revenue
- Links them to rental and driver through the plate and time
- Distinguishes estimate and final cost
- Explains reports "as known then" and "as known now"
### Probe
Two people drove the car on the day of the fine. How do you find the right one?
### Probe answer
The assignment has times and not only days. Join the fine's time to the interval. If the time is missing, it isn't assigned automatically.
### Hard
The controller wants profit per rental. When is it final?
### Hard answer
Never entirely, but nearly after some time. Show profit by *age* of the rental, and mark those under 90 days as provisional.
### Strong
"Each cost has the date it belongs to and the date we learned of it. Accounting uses the second, so a closed month stays closed. Analysis of a rental uses the first. For damages I post an estimate at once and the difference later. So both questions, 'what did we report?' and 'what did it cost?', can be answered from the same table."
### Revise
DM-14, DM-09, CASE-06

## Q: Advanced SQL correctness
Give me utilisation per station and month. Cars change station during the month, and new cars are bought. Sketch the query from your car-day table and tell me how you test it.
### Checks
- Car-days rented divided by car-days available
- Grouped by the station of the day, not today's
- Denominator excludes or includes repair, as agreed
- Test: cars × days equals the number of rows
- Doesn't average percentages over stations
### Probe
A station closed on 10 March. What does your query show for March?
### Probe answer
Only its days until the 10th are in the numerator and denominator, so the percentage is fair. The number of car-days shows that it's a short month.
### Hard
Two cars are missing on one day in the table. Who notices?
### Hard answer
The test does: for each day, the number of rows must equal the number of cars owned on that day, according to the purchase and sale dates. Without it, utilisation would look a little better.
### Strong
"`sum(rented) / sum(available)`, grouped by station and month of the day. The table already has one row per car and day, so there's no join that could multiply. Tests: each car exactly once per day between purchase and sale; the states add up to 1; and monthly revenue equals the invoices, except for a list of explained differences."
### Revise
DM-15, SQL-07, DM-12

## Q: Data quality and recovery
After an update, the source sends a rental's end as "time of the *planned* return", under the same field name. Nobody told you. How would you have found it, and what do you do now?
### Checks
- Same name and type, so no schema check fails
- Checks the content: share of ends in the future, or distribution
- Stops publishing and keeps the last good state
- Repairs from the raw data
- A contract with the source and a person responsible
### Probe
Which simple rule would have raised the alarm on the first day?
### Probe answer
"Returned" rentals with an end in the future: normally 0. Or: share of ends on full hours, which rises suddenly.
### Hard
The source team says they can't restore the old field. Now?
### Hard answer
Look for another witness: mileage at the return, parking barrier, the next rental of the car. Mark affected days as estimated. And write down since when.
### Strong
"A schema test doesn't see this, because the meaning changed and not the form. So I have a few checks on content: ends in the future, durations of 0, share of missing values against last week. When one of them fails, the new day isn't published. Then I restore from raw data as far as possible, name the period affected, and agree on a contract: changes of meaning get a new field name."
### Revise
PY-20, DE-19, DE-20
