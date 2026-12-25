---
id: DE-25
title: The system design interview: parcel tracking in 45 minutes
area: Distributed data engineering
minutes: 60
visual: de25
labs: python/topics/capacity.py, python/tests/test_topics_3.py
evidence: Numbers EXECUTED from stated assumptions; the design is HYPOTHETICAL, with parts measured in other modules
summary: One complete design round: questions, numbers, a simple design, where it breaks, and what you'd defend.
---
## Candidate
"Design the data platform for a parcel company. Scanners, vans and depots send events. Customers want to see where their parcel is. Operations wants a live view of delays. Finance wants a correct daily bill for each business customer."

You have 45 minutes and a whiteboard. The interviewer says nothing else.

Take 5 minutes and write down: your questions, your first five numbers, and the order in which you'd talk.

## Learn
### What's being assessed
Not whether you know the "right" picture. It's how you get from an unclear request to a design you can defend: **requirements, numbers, trade-offs, failures**. At principal level, also what you leave out.

### A plan for 45 minutes
| Minutes | What |
|---|---|
| 0–7 | Questions. Who uses it, how fast, how correct? |
| 7–12 | Numbers, aloud and rounded |
| 12–22 | The simplest design that works, from source to user |
| 22–35 | Two places in depth. Offer them; let the interviewer choose |
| 35–42 | Failures, cost, security |
| 42–45 | Summary: decisions, risks, next steps |

### The most useful question
"What happens if this number is wrong, and what if it's late?" It separates the three users:

| User | Late by | Wrong |
|---|---|---|
| Customer: where is it? | a minute is fine | annoying |
| Operations: delays | a few minutes | acceptable, if small |
| Finance: the bill | a day is fine | **not acceptable** |

So there are three paths with different promises, not one system that has to do everything.

## Trap
Drawing Kafka, Flink, Spark, Iceberg and Snowflake in the first two minutes.

The interviewer asks "Why Flink?", and the honest answer is "because it's in the picture". Each box needs a reason that comes from a requirement or a number. If you can remove it and nothing breaks, remove it.

The opposite is just as weak: 20 minutes of questions, and no design.

## Solution
### 1. Assumptions, said aloud
"2 billion events a day, 800 bytes each, kept raw for 90 days. Is that the right order of magnitude?" Then calculate:

{{table:DE-25:size}}

The numbers decide something. 74 MB per second at peak isn't extreme: a small Kafka cluster is enough. If Christmas brings ten times the average, it's about 60 partitions. Since partitions can't be added later without breaking the order per key (DE-15), I'd start with the larger number.

### 2. The simplest design
```text
scanners ─→ gateway ─→ Kafka, key = parcel id ─┬→ stream job ─→ key-value store ─→ customer page
                                               │           └──→ delays per depot ─→ operations
                                               └→ raw table (Iceberg) ─→ clean ─→ star ─→ billing
```

- **Key = parcel id**, so that the events of one parcel stay in order.
- **Customer page:** only the latest state per parcel, one read by key. No warehouse behind it.
- **Billing:** from the raw table, in a daily batch. Not from the stream.

### 3. Two places in depth
**Events arrive late or out of order.** A scanner in a cellar sends three hours later. The latest state is decided by **event time**, and by the order of steps if two are equal: "delivered" wins over "on the van". An older event never overwrites a newer one.

**The bill must be right.** Duplicates are removed by event id (PY-08). The day is closed after an agreed time, and later events go onto the next bill as a correction. Each day: parcels billed + parcels rejected = parcels delivered. This is where I'd use most of the testing effort.

### 4. What fails?
| Failure | Effect | Answer |
|---|---|---|
| Stream job stops for two hours | customer page is old | show "as of 14:05"; enough spare capacity to catch up (DE-24) |
| Depot has no network | events are missing, then a burst | scanners store and resend; peak capacity |
| Scanner software sends the wrong status | wrong state everywhere | contract (DE-19), raw data to rebuild from |
| A region of the cloud fails | everything | ask what an hour costs before paying for a second region |

### 5. What I leave out
No second engine for "real-time analytics" until somebody needs answers in seconds. No machine learning for delivery times in version one. No second region without a number for the damage. Saying this shows judgement.

### 60–90 second answer
"There are three users with different needs: customers want the current state within a minute, operations wants delays within minutes, and Finance wants a bill that's right and may be a day late. So I'd have one stream of events, keyed by parcel, and two paths. A small stream job keeps the latest state per parcel in a key-value store, and counts delays per depot. Everything also goes unchanged to a raw table, and billing is a daily batch from there, with duplicates removed and a reconciliation. At 2 billion events a day, that's about 23,000 per second on average and 74 MB per second at a peak of four times, so nothing exotic. The hard parts are late events and the correctness of the bill, and I'd go into those two."

## Followups
1. Q: "Now make it exactly once."
   A: I'd ask where. On the customer page it doesn't matter: writing the same latest state twice changes nothing. For the bill, I get the effect by removing duplicates by event id in the batch. So I need it nowhere in transport, and I'd save the effort (DE-17).
2. Q: "Why not do the billing from the stream as well? Then you'd have one path."
   A: One path is attractive. But billing needs complete days, corrections and a rerun of last month after a change in prices. That's easy in batch from raw data. I'd reuse the *rules* as shared code, and not the engine. If operations and Finance need the same number, I'd compare them daily.
3. Q: "The company buys a competitor with 5 times the volume. What breaks first?"
   A: Probably the write rate of the key-value store, then the number of partitions. Storage only gets more expensive. The harder part is that parcel ids of both companies may collide (DM-08), and that "delivered" means something else there. I'd plan the meaning before the machines.
4. Q: "The budget is cut in half."
   A: Then I'd ask which promise may go. The largest savings are usually: keep raw data for 30 instead of 90 days, operations every 5 minutes instead of continuously, one environment fewer. The correctness of the bill stays. I'd put a price on each promise and let the business choose.
5. Q: "How long will it take, and with whom?"
   A: In steps that are useful by themselves. First raw data and the daily bill, because that's money. Then the customer page. Then operations. For each, I'd name the riskiest assumption and test it first. Here that's how scanners behave without a network. I'd give a range, not a date, until that's known.
6. Q: "What would you do differently from your last project?"
   A: Have a real answer ready. Name a decision you defended, what it cost, how you noticed it, and what you do now. A design that has never gone wrong tells the interviewer that you either weren't responsible or didn't measure it.

## Cards
- Q: [Method] What do you do in the first seven minutes of a design interview? | A: Ask who uses it, how fast it must be and how correct. No boxes yet.
- Q: [Method] Most useful question for each user? | A: What happens if the number is wrong, and what if it's late?
- Q: [Trap] What's weak about drawing five products at once? | A: None has a reason. Each box should follow from a requirement or a number.
- Q: [Estimate] 2 billion events of 800 bytes a day: volume per day? | A: About 1.6 TB before compression, 23,000 events per second on average.
- Q: [Architecture] Why give the bill its own batch path? | A: It needs complete days, corrections and reruns. A day's delay is fine, an error isn't.
- Q: [Architecture] Why is the parcel id the Kafka key? | A: Events of one parcel stay in order in one partition.
- Q: [Correctness] A scan arrives three hours late. How do you avoid a wrong state? | A: Compare event times. An older event never overwrites a newer one.
- Q: [Communication] How do you use the last minutes? | A: Repeat the decisions, name the biggest risks and what you'd test first.
- Q: [Judgement] What does leaving things out show? | A: That you know what a feature costs, and wait for a reason.
- Q: [Negotiation] The budget is halved. Best reaction? | A: Put a price on each promise and let the business choose which one goes.

## References
- [Google SRE book: service level objectives](https://sre.google/sre-book/service-level-objectives/)
- [Kafka: design](https://kafka.apache.org/44/design/design/)
- [Iceberg: reliability](https://iceberg.apache.org/docs/latest/reliability/)
