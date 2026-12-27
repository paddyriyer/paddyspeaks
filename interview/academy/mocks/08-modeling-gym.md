---
id: MOCK-08
title: "Modeling whiteboard: a chain of gyms"
level: Senior
minutes: 45
summary: Memberships, visits and courses. The first model is nearly always wrong in the same place.
---
## Q: Business requirements and grain
A chain of 200 gyms wants to know "how many members do we have?" and "which courses are worth it?" You have contracts, door entries and course bookings. What do you ask, and what's the grain of your first fact?
### Checks
- Asked what counts as a member: contract, or visits as well
- Asked about pauses, family contracts and trial memberships
- Named the grain in one sentence per fact
- Separated contracts, visits and bookings
- Asked what "worth it" means
### Probe
A family contract covers four people. One member or four?
### Probe answer
Both numbers are needed: one contract, four people. So a contract and a person are different things in the model, with a bridge between them.
### Hard
Somebody pauses for three months and pays nothing. Are they a member?
### Hard answer
That's a business rule. I'd store the pause as a status with dates and report "active", "paused" and "total" separately. Then nobody has to argue about one hidden definition.
### Strong
"I'd have three facts: one row per contract and month end, one row per visit, one row per booking of a course place. A member is a person with a valid contract on that day; paused is a status of its own. 'Worth it' I'd first translate: cost of the course against bookings, attendance, and whether participants stay longer."
### Revise
DM-02, DM-04, CASE-02

## Q: Dimensional modeling and architecture
Design the tables for contracts and the number of members over time. The contract type can change in the middle of a month.
### Checks
- Type 2 history of the contract with half-open dates
- Periodic snapshot per month end
- Members can't be added over months
- New, cancelled and changed as movements
- Conformed dimensions for gym, person and date
### Probe
Management wants "average number of members in 2026". How do you calculate it?
### Probe answer
The average of the month ends (or days), first added over gyms for each date and then averaged over dates. Never the sum over months.
### Hard
Someone switches from gym A to gym B with the same contract. Did A lose a member?
### Hard answer
For gym A yes, for the chain no. Movements between gyms need their own type, "moved", which adds up to 0 for the chain.
### Strong
"The history of contracts is the truth: one row per version, from and to. From this I derive the monthly snapshot for reports, and the movements: new, cancelled, upgraded, moved. The snapshot plus movements must equal the next snapshot, and that's my test."
### Revise
DM-12, DM-07, CASE-16, CASE-23

## Q: Dimensional modeling and architecture
"How many members have *not* visited in the last 30 days?" Your visit fact has only visits. And a course with free places never appears in bookings. How do you model what didn't happen?
### Checks
- Recognises that a fact only contains events
- Starts from members with a valid contract, then an anti join
- Factless fact for courses offered with capacity
- `not exists` and not `not in` with NULLs
- Thought about members who joined less than 30 days ago
### Probe
Why is `count(visits) = 0` with an inner join always empty?
### Probe answer
The inner join only leaves members with at least one visit. You need a left join from the members, or `not exists`.
### Hard
A course was cancelled. Does it count as a course without bookings?
### Hard answer
No. The offer needs a status and time. Utilisation divides by places in courses that took place. Cancelled ones are a number of their own.
### Strong
"What didn't happen needs a list of what *could* have happened. For members, it's the contracts valid in these 30 days. For courses, a fact of its own with one row per scheduled course and its capacity. Then I compare it with visits and bookings through an anti join. New members are left out until they've had 30 days."
### Revise
DM-04, SQL-02, SQL-22

## Q: Advanced SQL correctness
Write the utilisation per course type: booked places divided by offered places. `course(course_id, type, capacity)` and `booking(course_id, person, status)`.
### Checks
- Aggregates bookings to the course first
- Doesn't add up capacity once per booking
- Left join, so that empty courses count
- Ratio of the sums and not the average of the ratios
- Excludes cancelled bookings
### Probe
You join and calculate `count(*) / sum(capacity)`. What comes out?
### Probe answer
Capacity is repeated for each booking. With 10 of 20 places booked, it's 10 / 200, so 5% instead of 50%.
### Hard
Average of the utilisation per course, or total bookings by total places. Which do you show?
### Hard answer
For "how full are our rooms", total by total. The average treats a course with 5 places like one with 50. State which it is.
### Strong
"First bookings per course, only confirmed ones. Then a left join from the courses, with coalesce to 0. Then per type: sum of bookings by sum of capacity. If capacity can be 0, `nullif` prevents an error. I check that the sum of capacity equals the sum in the course table."
### Revise
SQL-03, DM-12, DM-15

## Q: Dashboard and communication
The marketing head says: "Members who take courses stay twice as long. So let's give everybody free courses." You're shown a chart that supports it. How do you respond?
### Checks
- Distinguishes correlation from cause
- Names another explanation: motivated people book courses
- Notices that those who stay longer have more time to book
- Proposes a test with two groups
- Stays constructive and polite
### Probe
How would you do the comparison better with existing data only?
### Probe answer
Compare people who booked a course in their *first month* with those who didn't, from the same gym, age group and start month. That removes the time effect, but not motivation.
### Hard
They want to start tomorrow and not wait for a test.
### Hard answer
Then start in half of the gyms, chosen by chance. It costs nothing more, starts tomorrow, and gives an answer in three months.
### Strong
"The number is right, and the conclusion isn't yet. Whoever stays for two years has had more chances to book a course, and motivated people do both. I'd suggest offering it in 100 randomly chosen gyms. If you're right, we'll have proof and an amount for the other 100. If not, we've saved half of the money."
### Revise
SQL-09, BI-01, CASE-11
