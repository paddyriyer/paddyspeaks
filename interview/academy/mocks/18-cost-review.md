---
id: MOCK-18
title: "Cost review: the bill has doubled"
level: Staff
minutes: 45
summary: You have the bill, the query log and one hour with the CTO tomorrow.
---
## Q: Execution-plan interpretation and performance
The warehouse bill has doubled in six months. The amount of data grew by 15%. Where do you look, in which order?
### Checks
- Splits by consumer: team, job, dashboard, person
- Looks at when the increase began
- Number of queries times cost per query
- Checks idle time and size of machines
- Knows the billing model: by time or by bytes read
### Probe
The number of queries has doubled, and the cost per query is the same. What does that suggest?
### Probe answer
Something runs more often: a new dashboard with automatic refresh, a job every 5 minutes in place of hourly, or a tool that asks permanently. It isn't a tuning problem.
### Hard
Billing is by the second of running machine. A query that takes half as long: does it cost half?
### Hard answer
Only if the machine then really stops. If it stays on for ten minutes after each query, the bill hardly changes. First fix the pauses and combine work, then tune.
### Strong
"First a table: cost by consumer and month. Then I look for the jump, not for the largest. Mostly three or four things explain most of it. I then separate: more often, more expensive, or just switched on. These are three different repairs. And I need the billing model, because 'faster' isn't always 'cheaper'."
### Revise
DE-21, CASE-21, DE-24

## Q: Execution-plan interpretation and performance
A dashboard asks the same question every minute, all day: 1,440 times, reading 200 GB each time. The data changes once a night. What do you do, and which option do you not take?
### Checks
- Calculates once after the load and stores a small table
- Turns off the refresh, or sets it to the load
- Checks whether a result cache would work and why it doesn't
- Reads fewer columns and days
- Doesn't buy a larger machine
### Probe
There's a cache for repeated queries. Why doesn't it help here?
### Probe answer
Often because of `now()` in the query, or a changing filter. Then each query is a new one. A fixed date makes the cache possible.
### Hard
The owner says: "But we need it live."
### Hard answer
The data is from last night. Refreshing 1,440 times shows the same number 1,440 times. If they really need live data, it's a different pipeline, and I'd show what it costs.
### Strong
"200 GB × 1,440 is 288 TB a day for one number. I create a table with the 500 rows that the dashboard needs, once after the nightly load. The dashboard then reads kilobytes. It takes an hour. I'd use the example in the talk with the CTO, since everybody understands it."
### Revise
DE-21, SQL-17, DM-16

## Q: Advanced SQL correctness
You find the most expensive query: a daily rebuild of a table with three years of history, although only the last days change. Make it incremental without making it wrong.
### Checks
- Selects what changed, by arrival or change time
- Recalculates affected days or keys completely
- Considers late data and deletions
- Compares regularly with a full rebuild
- Says when full is the better choice
### Probe
You only process yesterday. What goes wrong?
### Probe answer
A return from last week changes a day last week. It's missing. "What's new" and "what needs to be calculated again" aren't the same.
### Hard
The full rebuild costs 40 a day. Is the change worth it?
### Hard answer
That's about 15,000 a year (invented). Two days of work and a more complicated job that can go wrong. Yes, but only just. For 4 a day, I'd leave it as it is.
### Strong
"I collect the keys or days touched by records that arrived since the last run, and calculate those from scratch, then replace them. Once a week a full calculation runs beside it, and the difference has to be 0. Without this comparison, small errors would add up, and nobody would notice for months."
### Revise
SQL-19, SQL-17, CASE-10

## Q: Dimensional modeling and architecture
Forty teams share one bill. Who pays for the large shared cluster that's idle 30% of the time?
### Checks
- The sum of the shares must equal the bill
- Idle time is shown as its own line
- Divides by usage or reservation, with a reason
- Show first, charge later
- What can't be assigned stays visible
### Probe
You divide everything by usage. One team leaves the cluster. What happens to the others?
### Probe answer
They pay more, though they did nothing. The idle part has been spread over fewer. That's how you get unfair arguments. So idle belongs to whoever decides on the size.
### Hard
One team reserves half of the cluster and uses a tenth of it.
### Hard answer
Then it pays for the reservation, because nobody else could use it. If you divide by usage, blocking is free.
### Strong
"Direct costs go to the team. Shared ones by hours used, measured against *capacity*. What's left is idle, and belongs to the platform team, that is, to me. That gives me a reason to make it smaller. Resources without an owner are a line that should shrink every month. For the first half year we only show it, and nobody pays."
### Revise
CASE-21, DE-21

## Q: Dashboard and communication
Tomorrow you have an hour with the CTO. What do you bring, on one page? And what do you say if they ask: "Couldn't you have noticed this earlier?"
### Checks
- The answer first: amount, causes, proposal
- Three measures with amount and effort
- What you need from them
- Honest about the missing alarm
- No list of 40 details
### Probe
They ask what it will cost next year.
### Probe answer
Two numbers: if nothing happens, and with the three measures. With assumptions. A single exact number would be a pretence.
### Hard
They want to stop all new projects until costs fall.
### Hard answer
I'd show that three things explain 70% of the increase. A stop hits the others who caused nothing. My counter-proposal: these three in two weeks, a budget alarm per team, and then we look again.
### Strong
"'The bill has doubled. Three things are responsible for 70%: a dashboard, a job and a cluster that never sleeps. We can stop all three in two weeks, for ten days of work. I need your backing with one team.' To the question: 'Yes. There was no alarm per team. It's been running since yesterday, and I'd rather have had it in spring.'"
### Revise
DE-21, BI-01, DE-20
