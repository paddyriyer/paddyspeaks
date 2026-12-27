---
id: MOCK-12
title: "Streaming: electric scooters by the minute"
level: Senior to Staff
minutes: 50
summary: Kafka, event time, state and late data. You say "exactly once", and the interviewer picks up the pencil.
---
## Q: Business requirements and grain
30,000 scooters send position and battery level every 10 seconds. The operations team wants "live": which must be collected now? Finance wants kilometres per day. What do you ask, and is it one pipeline or two?
### Checks
- Asked how fast the decision has to be
- Different needs: quick and approximate, or complete and correct
- Calculated the volume: 3,000 events a second
- Shared raw data for both
- Asked what happens without a network
### Probe
How many gigabytes a day, roughly?
### Probe answer
3,000 × 86,400 = 260 million events. With 200 bytes each it's about 50 GB raw, and perhaps a tenth of that in columns with compression.
### Hard
The operations team says "real time". They drive around with a van. What do you do with this?
### Hard answer
Ask what they do with it. If the van plans its route every 30 minutes, a refresh every 5 minutes is enough, and that's much cheaper and simpler than seconds.
### Strong
"One stream of raw events, and two consumers. For operations, the last state per scooter, a minute old at most, may be wrong in a few cases. For finance, a daily calculation from stored raw data that also includes late events. Both use the same definition of a trip. The numbers don't have to agree during the day; the next morning they do."
### Revise
DE-25, DE-24, CASE-22

## Q: Python and pipeline engineering
How do you choose the topic's key and number of partitions? What happens if you double the partitions later?
### Checks
- Scooter id as the key, for order per scooter
- Partitions limit the number of consumers
- Calculated the number from throughput with a reserve
- More partitions change the assignment of keys
- Recognised a hot key as a risk
### Probe
What if you used the city as the key?
### Probe answer
Then all events of a large city are in one partition. One consumer is overloaded, and others have nothing to do. And the order you need is only per scooter.
### Hard
You double from 12 to 24. What happens to the order for one scooter?
### Hard answer
New events may go to another partition while old ones are still waiting in the first. For a time, order isn't guaranteed. So choose enough from the beginning, or move to a new topic in a controlled way.
### Strong
"The key is the scooter id: order is only needed per scooter, and 30,000 keys spread well. 3,000 events a second are little for Kafka, so the number depends on the slowest consumer. If one handles 500 a second, I need 6, and I take 24, because later changes mix up the order."
### Revise
DE-15, DE-14

## Q: Data quality and recovery
A consumer calculates battery alarms and writes them to a database. It saves its position in Kafka afterwards. You kill it in between. Then you tell me that it's "exactly once". Convince me.
### Checks
- Corrects it: at least once, with an effect that's harmless
- Names the gap between writing and saving the position
- Key per alarm, so a repeat doesn't create a second one
- Or position and result in one transaction in the database
- Says where the guarantee ends
### Probe
You send a text message to the driver with each alarm. Is that exactly once too?
### Probe answer
No. A message can't be taken back or recognised as a repeat. Save the alarm first, and let a separate sender send with the alarm's id. A rare double message is acceptable.
### Hard
Kafka offers transactions. Why not simply use those?
### Hard answer
They cover reading from Kafka and writing *to Kafka*. The database isn't part of it. As soon as the result leaves Kafka, I need a key or a shared transaction again.
### Strong
"Between the write and saving the position, there's always a moment in which a crash repeats the work. So I make the repeat harmless: the alarm's key is scooter plus the time at which the threshold was crossed. The second write finds it already there. I'd call it 'at least once, with an effect of once in this database'. Outside of it, I promise nothing."
### Revise
DE-17, PY-18

## Q: Advanced SQL correctness
Kilometres per scooter and day from positions. Some events are hours late, some positions jump by 3 km for one point. Describe the calculation and its state.
### Checks
- Distance between consecutive points in order of event time
- A late point changes two distances
- Implausible speed is filtered and counted
- Daily calculation from stored raw data
- Watermark and state explained for the live version
### Probe
Why is adding up in the order of *arrival* wrong?
### Probe answer
If point 5 arrives after point 6, the path goes from 4 to 6, back to 5. The distance gets longer. It has to be ordered by the time of the event.
### Hard
In the stream, you set a watermark of 10 minutes. A scooter was in a garage for 2 hours. What happens to its data?
### Hard answer
The stream may drop it, depending on the operation. For the live view that's fine. The raw data are stored *before* the watermark, so the daily calculation has them.
### Strong
"By scooter, sorted by event time, the distance to the previous point, without those that would need more than 40 km/h. That's a window function over the raw data, once a day, again for days with late events. In the stream I only keep the last point per scooter. The live number is an estimate, and I'd write that next to it."
### Revise
DE-16, SQL-04, SQL-19

## Q: Execution-plan interpretation and performance
After an outage of an hour, your consumer has 11 million events waiting. It handles 4,000 a second, and 3,000 new ones arrive. How long until it's up to date? What do you do?
### Checks
- Calculated: 1,000 a second to spare, about three hours
- Recognises that reserve matters and not the total speed
- Names the limit: partitions, database or calculation
- Writes in blocks
- Decides what's needed first: the current state
### Probe
You double the consumers. How long now?
### Probe answer
If the consumer was the limit and there are enough partitions: 8,000 − 3,000 = 5,000 to spare, about 37 minutes. If the database is the limit: just as long as before.
### Hard
Operations need the *current* state now, not in three hours.
### Hard answer
A second consumer group starts at the end and provides current states. The first works through the old ones for the history. With the last state per scooter, a time comparison ensures that old events don't overwrite new ones.
### Strong
"11 million by 1,000 a second to spare are around three hours. So first I look at what limits it. If it's single writes to the database, blocks of 1,000 bring more than any new machine. For the driver, I start a second reader at the end of the topic. And afterwards I plan with enough reserve that an hour's outage is caught up within an hour."
### Revise
DE-24, DE-15, PY-22
