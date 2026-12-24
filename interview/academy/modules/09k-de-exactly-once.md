---
id: DE-17
title: Exactly once ends where the transaction ends
area: Distributed data engineering
minutes: 50
visual: de17
labs: kafka/lab.py, python/checkpoint.py
evidence: EXECUTED on Apache Kafka 4.4.0 (one local broker) and SQLite, with an injected crash
summary: The same crash in four pipelines. Kafka to Kafka stays correct. Kafka to a database counts one payment twice, unless the database helps.
---
## Candidate
Ten payments of 10 are in a Kafka topic. A job reads them and writes to a target. It crashes after it has written the fourth, and is restarted.

What's the total in each case?

1. The target is another Kafka topic, and the job uses transactions
2. The target is a database: `insert`, then commit the offset
3. The same, with an upsert on an id
4. The same, with the offset stored in the database

The vendor's page says "exactly-once semantics". For which of these is that true?

## Learn
### Delivered or effective?
A network can lose an answer. The sender then doesn't know whether the message arrived, and must either risk a loss or send again. So no system can promise that a message is *sent* exactly once.

What you can build is an **effect** that happens once: repeats are allowed, and they change nothing.

### Two ways to get there
| Way | Idea | Needs |
|---|---|---|
| Atomic | Result and progress are committed together | Both in the same system |
| Idempotent | Doing it twice gives the same state | A stable id, and a target that checks it |

### What Kafka's transactions do
They combine messages to several partitions **and** the consumer's offsets into one commit. After a crash, the same `transactional.id` ends the open transaction and locks out the old process if it's still running.

They cover Kafka, and nothing else. A database, an e-mail or an HTTP call isn't part of it.

## Trap
"We enabled exactly-once in the producer."

An aborted transaction stays in the topic. Three transactions, the second (`b`) aborted:

{{table:DE-17:isolation}}

`read_uncommitted` is the default of the consumer. Without `isolation.level=read_committed` on **every** reader, the aborted payments are counted.

And `enable.idempotence`, the other setting people mean, only removes duplicates that the producer's own retries create. If the application sends twice, it's two messages.

## Solution
{{table:DE-17:crash}}

1. **Kafka to Kafka:** correct. The output of message 4 was written but not committed. After the restart it was aborted, and the message was processed again.
2. **Plain insert:** one payment too many. The row was saved, the offset wasn't, so the message came again.
3. **Upsert on an id:** correct. The message also came twice, and the second insert did nothing. The id must come from the event or its position, and never from the moment of writing.
4. **Offset in the database:** correct. Row and offset are one transaction, and after the restart the job asks the *database* where to continue. Kafka's own offsets aren't used.

**Which one?** Use 3 if the target has keys, because it also protects against a full replay. Use 4 for totals and counters, where nothing remains to compare. It works for a table format too: Delta, for instance, can store an application id and version with each commit.

**What none of them covers:**

- The producer sent the payment twice. That needs the business id.
- An e-mail or a bank transfer. Write the *intention* into a table in the same transaction, and let one process send it with an idempotency key. The receiver must remember the key.

### 60–90 second answer
"Exactly once is a property of the effect, not of the delivery. In case 1 the total is 100: output and offsets are in one Kafka transaction, provided the readers use read_committed. In case 2 it's 110, because the row was committed and the offset wasn't. Cases 3 and 4 give 100, by an idempotent write or by storing the offset with the data. So the vendor's statement holds inside Kafka, and it ends at the database. My default is at-least-once delivery with a stable event id and a unique key in the target. And I'd test it the same way: stop the process between the two commits and compare the totals."

## Followups
1. Q: Does Spark Structured Streaming give you exactly once?
   A: Towards file and table sinks that check the batch number, yes, together with the checkpoint. Its Kafka sink is at least once, so duplicates are possible there. And in `foreachBatch` a batch may run twice: use the batch id, or merge by key. The answer always depends on the sink.
2. Q: What does a transaction cost?
   A: Additional requests per commit, so one transaction per message, as in our small lab, is slow. In production each covers many messages or a short time. Readers with `read_committed` wait for the commit, so a transaction of 30 seconds adds up to 30 seconds of delay.
3. Q: Two copies of the job run after a network failure. Both think they're the only one.
   A: With a fixed `transactional.id`, the newer one raises the epoch, and Kafka refuses the old one: fencing. For a database I need the same idea: store an epoch with the offset, and update only if mine isn't older. A lock alone isn't enough, since the old one may continue after it has lost the lock.
4. Q: You upsert a running total: `total = total + 10`. Idempotent?
   A: No. The key is the same, but the change is applied each time. Either store the single payments and calculate the sum, or keep the last processed offset in the same row and only add when the new offset is higher.
5. Q: How long must the target remember ids?
   A: As long as something can be repeated: the topic's retention, and any manual replay. A unique key in the final table remembers forever. A deduplication window of an hour protects against retries, and not against someone who replays last week.
6. Q: How do you test this before production?
   A: Kill the process at each point between reading, writing and committing, automatically, a few hundred times. Then compare the target with the source by id: missing, extra, different. Our lab does it at one point. Comparing only totals isn't enough, because one missing and one doubled payment cancel each other out.

## Cards
- Q: [Definition] What does exactly once really mean? | A: The effect happens once. Messages may still be delivered more than once.
- Q: [Mechanism] What does a Kafka transaction combine? | A: Messages to several partitions and the consumer's offsets, in one commit.
- Q: [Trap] A consumer reads a transactional topic with default settings. Problem? | A: It also sees aborted messages. Set isolation.level=read_committed.
- Q: [Trap] What does enable.idempotence protect against? | A: Duplicates from the producer's own retries. Not against an application that sends twice.
- Q: [Scenario] Row saved in the database, crash before the offset commit. Result of a plain insert? | A: The message is read again and the row is there twice.
- Q: [Technique] Two ways to fix Kafka to a database? | A: Upsert on a stable event id, or store the offset in the database in the same transaction.
- Q: [Trap] Is an upsert that adds 10 to a total idempotent? | A: No. Each repeat adds again. Store single events, or the last offset next to the total.
- Q: [Architecture] How do you send an e-mail effectively once? | A: Save the intention in the same transaction as the data, and send it from there with an idempotency key.
- Q: [Definition] What is fencing? | A: Refusing an old process that still runs, by a number that increases with each new owner.
- Q: [Data quality] How do you prove that a crash test passed? | A: Compare source and target by id. Equal totals can hide one missing and one doubled row.

## References
- [Apache Kafka: message delivery semantics](https://kafka.apache.org/44/design/design/)
- [Confluent: transactions in Apache Kafka](https://www.confluent.io/blog/transactions-apache-kafka/)
- [Spark: Kafka integration guide](https://spark.apache.org/docs/latest/streaming/structured-streaming-kafka-integration.html)
