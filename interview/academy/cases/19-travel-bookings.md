---
id: CASE-19
title: Travel: bookings that were cancelled after you counted them
area: Travel
minutes: 75
visual: case19
labs: sql/76_case_travel.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-19/EVIDENCE.md
summary: One price for three flights, and a booking curve that forgets cancelled bookings. Compare this year with last year fairly.
---
## Phase 1
An airline compares bookings with last year: "30 days before departure, how full is the flight?" On the basis of this, prices go up or down each night. The revenue manager says that this year always looks better than last year, on nearly every route. And then the planes aren't fuller.

You have bookings with one price, one to six flights each, and cancellations. What do you suspect, and what do you ask?

### Answer
**Suspicion:** last year's curve only contains bookings that were *never* cancelled. This year's contains some that will still be. So this year is counted with more, and always looks better.

| Question | Why |
|---|---|
| Is a cancelled booking part of the count 30 days before, if it was active then? | The core of it |
| Which flights are compared: same date, or same weekday? | Easter moves, and so does Friday |
| How is one price divided among several flights? | Revenue per flight |
| When is revenue earned: on booking or on the flight? | Accounting says on the flight |
| What happens with changes: new booking, or a new version? | Otherwise double |
| Does "full" mean seats sold or people who come? | No-shows |

**KPIs:** bookings on hand at N days before departure, load factor, revenue per seat-kilometre, cancellation rate.

**Freshness:** each night at 02:00, before prices are calculated. **Reconciliation:** revenue over all flights equals the ticket amounts to the cent; seats equal the reservation system.

**Privacy:** the pricing model needs no names. Passport data stays in the reservation system.

## Phase 2
Design the model. Then handle this: **a passenger cancels only the return flight, and gets 40% back.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_booking_event` | one event: booked, changed, cancelled | Time and version |
| `fact_leg` | one passenger on one flight | Revenue share, booked from, cancelled at |
| `fact_flight_curve` | one flight, one day before departure | Seats and revenue on hand. Derived |
| `dim_flight` | one departure | Route, aircraft, capacity |
| `dim_fare`, `dim_channel`, `dim_date` | | Date in several roles: booked, departed |

The grain that everything hangs on is **passenger and flight**. The price belongs to the booking, so it has to be divided before it's stored here.

**The complication:** cancelling belongs to the leg and not to the booking. Each leg has its own `cancelled_at`. The 40% is a separate event with its own amount and date. The original revenue share isn't changed; the refund stands beside it. Otherwise last month's revenue would change afterwards.

**What must not be done:** dividing the remaining price again among the remaining flights. The outward flight would suddenly have more revenue, and it has perhaps already flown.

Seats on hand can be added over flights, but not over days before departure.

## Phase 3
Write two things: revenue per flight, exact to the cent, and the booking curve of flight F1 at 60, 30, 10 and 0 days before departure. B2 was booked on 1 February and cancelled on 20 April. Show the wrong version of each first.

### Answer
**Price joined to flights:**

{{table:76_case_travel:wrong_price_per_leg}}

B1 has three flights, so its price counts three times.

**Divided by distance, in whole cents:**

{{sql:76_case_travel:allocate}}

{{table:76_case_travel:allocate}}

B3: 100.00 for 800, 1,200 and 1,000 km. If you round each part, you often get 99.99 or 100.01. Here everything is rounded *down* first, and the missing cents go to the parts with the largest remainder. The sum is always exact.

**The booking curve, with a filter on active bookings:**

{{table:76_case_travel:wrong_on_the_books}}

**Correct: what was active on that day?**

{{sql:76_case_travel:on_the_books}}

{{table:76_case_travel:on_the_books}}

At 30 days before departure, B2 was still booked: 3 and not 2. At 10 days it was gone.

The condition has two parts: booked by then, and not cancelled *by then*. It's a question about a point in time, and the word "currently" has no place in it.

**This explains the manager's puzzle.** For last year, all cancellations are known, and the wrong version removes them. For this year, they're still to come.

## Phase 4
Bookings are changed often: new versions with other flights. Write the step that divides the price. It has to be exact, repeatable, and cope with a booking that's cancelled and later appears again in an old version.

### Answer
{{py:python/cases/rules_2.py:split}}

{{py:python/cases/rules_2.py:leg_revenue}}

- **Exact:** a test checks 500 random divisions. None loses a cent.
- **Always the same:** with equal remainders, the position decides. Without this rule, a cent could move from one flight to another with each run, and each comparison would find differences.
- **A new version replaces the old one completely.** Flights that no longer exist disappear, because all rows of the booking are written again.
- **An old version that arrives late** changes nothing. The runtime compares version numbers and not arrival times.

**Checks:** at least one flight, distance above 0, price in whole cents. A booking with a price of 0 is allowed: staff and award tickets take seats.

**For the curve,** the *history* of versions is needed and not only the latest state. So all versions are kept, with the time from which they applied.

**Before prices are calculated at 02:00,** the job checks: number of new bookings compared with the same weekday, and the time of the last event. If it fails, prices stay as they are. A wrong price can sell 200 seats in an hour.

## Phase 5
A million bookings, each with a list of flights inside the row. To divide the price, the job unfolds the list and then uses a window per booking for the total distance. That's a shuffle of all flights. Is it necessary?

### Answer
No. All flights of a booking are in **the same row**. After unfolding, Spark no longer knows that, and brings them together again with a shuffle.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Unfold, then a window | {{CASE-19:1_explode_then_window:median}} | {{CASE-19:1_explode_then_window:task_s}} | {{CASE-19:1_explode_then_window:input_bytes}} | {{CASE-19:1_explode_then_window:shuffle_write}} |
| Total calculated inside the row | {{CASE-19:2_total_inside_the_row:median}} | {{CASE-19:2_total_inside_the_row:task_s}} | {{CASE-19:2_total_inside_the_row:input_bytes}} | {{CASE-19:2_total_inside_the_row:shuffle_write}} |

`aggregate(legs, 0L, (a, l) -> a + l.km)` calculates the total within the row, before unfolding. Then the shuffle is only needed for the last step, the sum per flight, and that's one small row per flight and task.

**The rule:** calculate what belongs together while it's still together. It applies to all nested data: order lines, events of a session, answers of a form.

**Where are the limits?** Very long lists, with a hundred thousand elements in one row, have to fit in memory as a whole. And the query is harder to read, so it deserves a comment.

If the flights already come from the source as a table of their own, there's no choice. Then the shuffle by booking is right, or both tables are stored bucketed by booking.

## Phase 6
Design the page for the revenue manager. They have 900 departures to look after and time for perhaps thirty.

### Answer
**The list first:** departures that are furthest from their expected curve, sorted by the revenue at stake. Not by percentage: a small plane with 3 seats fewer isn't urgent.

**For one departure:** the booking curve. The horizontal axis shows days before departure, from 120 to 0. This year is a line that ends today. Last year's comparable flight, and the band of the last ten comparable flights, lie behind it. Capacity is a horizontal line.

**Beside it:** new bookings and cancellations of the last seven days, as two separate bars. If the net is 0, that can mean "nothing" or "20 in and 20 out".

**Comparable** means the same weekday and season, with holidays aligned. The page says which flight it's compared with.

Every curve is calculated *as it was known on that day*. That's written on the page, since it was the mistake.

## Phase 7
In the night, prices on 40 routes fell to the lowest class. 3,000 seats were sold too cheaply before somebody noticed at 07:30. (Invented numbers.) The jobs were green. Lead the first hours.

### Answer
1. **07:30: stop.** Set prices back to yesterday's and pause the automatic update. Search afterwards.
2. **07:45: extent.** Which flights, how many seats, what difference? Sold tickets are valid. Whether anything can be done is for the legal department.
3. **Cause:** prices fall if few bookings are on hand. So was the curve too low? Compare bookings on hand yesterday and today for the 40 routes. If they halved, bookings are missing.
4. **What do the 40 have in common?** One sales partner, one region, one aircraft type? If a partner's file didn't come, all its bookings may have been seen as "no longer there".
5. **The deeper cause:** a missing delivery was treated as a cancellation. Something *not being in a file* may only mean "cancelled" if the file is proven to be complete.
6. **Repair:** load the file, calculate the curve again, check the prices with a person, start again.
7. **Prevent:** a limit on how far a price may change in one night; stop if bookings on hand fall by more than 5% without cancellation events; an alarm at 02:15 and not at 07:30.
8. **Afterwards:** a report without blame, with these three measures, an owner and a date for each.

## Phase 8
Defend it. "Why divide by distance? Another airline divides by fare. Why store the whole curve instead of calculating it? And why should prices be set only once a night?"

### Answer
- **Distance** is simple and can be explained, and for partners there are agreed rules like it. It isn't "true". A short flight at a popular time may be worth more. I'd store the rule's name with the result, so that a second one can stand beside it.
- **Storing the curve:** it's calculated from events, so it could be repeated at any time. But 900 departures × 120 days × several years are read by many people. Store the past, which no longer changes, and calculate today.
- **Once a night:** enough to begin with. For flights in the next week, hourly makes sense. Then the checks must also run hourly. Faster decisions need faster brakes, not only faster data.
- **Limits:** the curve shows bookings at the prices *of that time*. If we were too cheap last year, the curve looks good, and is no model to follow. For demand, you'd have to include price.
- **Groups:** a school class that cancels 40 seats distorts everything. Keep groups apart.
- **Scaling:** by departure date. Flights that have departed are closed, and only the next 330 days are active.

## Cards
- Q: [Trap] Booking curve of last year, filtered on bookings that aren't cancelled. What's wrong? | A: Bookings that were active then and cancelled later are missing. Last year looks too weak.
- Q: [Correctness] When does a booking count at N days before departure? | A: If it was booked by then and not cancelled by then.
- Q: [Technique] How do you divide a price into whole cents exactly? | A: Round down, then give the missing cents to the largest remainders, with a fixed order for ties.
- Q: [Performance] You unfold a list and then sum it per row id with a window. Better? | A: Calculate the sum inside the row before unfolding. No shuffle is needed.
- Q: [Model] A passenger cancels only the return flight. Where does the cancellation belong? | A: On the leg, with the refund as an event of its own.
- Q: [Incident] A partner's file is missing, and its bookings look cancelled. What was the design error? | A: Absence was read as cancellation, without proof that the file was complete.
- Q: [Comparison] What does "same day last year" need for flights? | A: The same weekday and aligned holidays.

## References
- [Spark: higher-order functions, aggregate](https://spark.apache.org/docs/latest/sql-ref-functions-builtin.html#lambda-functions)
- [Largest remainder method (Wikipedia)](https://en.wikipedia.org/wiki/Largest_remainders_method)
- [Revenue management (Wikipedia)](https://en.wikipedia.org/wiki/Revenue_management)
