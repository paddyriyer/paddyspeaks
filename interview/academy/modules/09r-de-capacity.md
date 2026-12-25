---
id: DE-24
title: Capacity planning: why 95% busy means standing in line
area: Distributed data engineering
minutes: 45
visual: de24
labs: python/topics/capacity.py, python/tests/test_topics_3.py
evidence: EXECUTED simulation, checked against the textbook formula for this queue
summary: From 80% to 95% busy, the wait grows almost sixfold. And after two hours of downtime, a system at 95% needs a day and a half to catch up.
---
## Candidate
A streaming job uses its machines to 95%. The manager is proud: "No waste." Two complaints:

1. Most of the time everything is fast, but some events need 20 seconds instead of one.
2. After an outage of two hours, the dashboard was late for more than a day.

Finance asks why you want to pay for capacity that's "not used".

Explain both with numbers. How busy should the system be? How do you find the size you need?

## Learn
### Why waiting explodes
Work doesn't arrive evenly. If all machines happen to be busy, the next event waits. At 50% there's nearly always a free one. At 95% there's hardly ever one, and each small burst makes a queue that takes long to disappear.

### Three rules for estimates
- **Little's law:** number in the system = arrivals per second × time each spends there. 1,000 events per second, 2 seconds each: 2,000 are always under way.
- **Average, then peak.** A day has 86,400 seconds; take 100,000 for the estimate in your head. Then multiply by the peak: often 3 to 10.
- **The narrowest place decides.** Twice as many workers don't help if the database can't write faster.

### What scaling costs
Twice the machines rarely give twice the speed. There's work that can't be divided (Amdahl), and there's talking to each other: shuffles, locks, leaders.

## Trap
"95% busy is efficient."

Four servers, one second of work per event on average, random arrivals:

{{table:DE-24:wait}}

Up to 80%, hardly anyone waits long. Then it goes up steeply. The **average** still looks harmless at 90%. The slowest 1% is what users feel.

## Solution
**1. The 20 seconds** are the queue at 95%. The events aren't harder than others; they came at a bad moment. Look at the 99th percentile, not at the average.

**2. Catching up** depends on the **free** capacity, because new events keep coming:

*hours to catch up = hours down × busy ÷ (1 − busy)*

{{table:DE-24:backlog}}

At 95%, only 5% is left for two hours of backlog. That's the best argument for Finance: spare capacity isn't unused. It's what you pay so that a failure doesn't last for days.

**3. How busy, then?** It depends on what people wait for:

| Work | Aim for |
|---|---|
| Someone is waiting: API, streaming | 50 to 70% at the usual peak |
| Batch with an end time | as much as you like, if a complete rerun still fits before the deadline |
| Experiments | whatever is left |

Or grow on demand. That works if the platform is faster than the burst, and if the narrowest place can grow at all.

**4. Finding the size:**
1. Measure what **one** worker can do, with real data, until the wait goes up.
2. Peak load ÷ that number ÷ target share = workers.
3. Add one, so that a failure doesn't push the others over the limit.
4. Test it: replay an hour of production at double speed.

### 60–90 second answer
"Arrivals are random, so at 95% nearly every burst meets busy machines and forms a queue. In a simulation with four servers, the slowest 1% waited 5 seconds at 80% and 19 at 95%. That's the first complaint. The second is about catching up: while the system works off the backlog, new events arrive, so only the free 5% helps. Two hours down at 95% need 38 hours, at 80% eight. So I'd aim for 50 to 70% at peak where someone is waiting. For batch, I'd ask whether a full rerun still fits before the deadline. The size comes from measuring one worker, dividing the peak by it, and adding a reserve for one failure. Then I'd test with a replay at double speed."

## Followups
1. Q: Why not simply use autoscaling?
   A: It helps against slow changes, such as day and night. A burst of 30 seconds is over before a new machine is ready. In streaming, scaling also means moving state, which stops the work for a moment. And it doesn't help if the database behind it is full. I'd have a fixed base plus scaling, with an upper limit for the bill.
2. Q: The queue keeps growing, and you can't add machines today. What do you do?
   A: Reduce the work. Handle the important events first, make optional steps wait, write larger batches, or sample. Say openly what's delayed. A queue without a limit isn't a solution: at some point everything in it is too old.
3. Q: How does this apply to a Spark batch job?
   A: Its deadline is the measure. If it takes 3 hours and must be done by 6, starting at 2:30 leaves no room for a rerun. I'd want twice the run time between start and deadline, or steps small enough to continue where it stopped.
4. Q: Four servers or one that's four times as fast?
   A: On average, the fast one is better, because a single event is done faster. But one long event blocks everyone behind it, and if it fails, everything stops. With very uneven work, several servers are safer. That's also the argument against one giant task in Spark.
5. Q: What's wrong with averages from monitoring over 5 minutes?
   A: They hide bursts. One minute at 100% and four at 50% show as 60%. Users feel that minute. Look at shorter windows, at the length of the queue, and at the age of the oldest event. That last number is the best single alarm for a stream.
6. Q: How do you plan for next year?
   A: Take the growth of the business figure behind it, such as orders, and not of CPU. Then ask where the next limit is: partitions, connections, the size of one table. Some limits can be moved in minutes and others take months, and those need the early start.

## Cards
- Q: [Mechanism] Why does waiting explode near 100% busy? | A: Arrivals are uneven, and there's no free capacity to work off a burst.
- Q: [Formula] How long does catching up take after an outage? | A: Hours down × busy ÷ (1 − busy). At 80%, two hours need eight.
- Q: [Definition] What does Little's law say? | A: Number in the system = arrival rate × time in the system.
- Q: [Trap] The average wait looks fine at 90% busy. What do you check? | A: The 99th percentile.
- Q: [Rule] How busy should a system be if someone is waiting? | A: About 50 to 70% at the usual peak.
- Q: [Argument] How do you explain spare capacity to Finance? | A: It's what works off the backlog after a failure. Without it, two hours down can cost days.
- Q: [Method] How do you find the number of workers? | A: Measure one, divide the peak by it and by the target share, and add one for failures.
- Q: [Estimate] 2 billion events a day: how many per second? | A: About 23,000 on average. Then multiply by the peak factor.
- Q: [Trap] You double the workers and nothing gets faster. Why? | A: Something else is the narrowest place, such as the database.
- Q: [Alarm] Best single alarm for a stream? | A: The age of the oldest event that hasn't been processed.

## References
- [M/M/c queue (Wikipedia)](https://en.wikipedia.org/wiki/M/M/c_queue)
- [Google SRE book: handling overload](https://sre.google/sre-book/handling-overload/)
- [AWS Builders' Library: avoiding insurmountable queue backlogs](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/)
