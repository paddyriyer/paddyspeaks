---
id: DE-15
title: Kafka: partitions, groups and the order of two steps
area: Distributed data engineering
minutes: 50
visual: de15
labs: kafka/lab.py
evidence: EXECUTED on Apache Kafka 4.4.0, one local broker; replication and failover were not tested
summary: Order exists per partition only. Extra consumers sit idle. And whether a crash loses or repeats a message depends on two lines of your code.
---
## Candidate
A shop sends order events to a topic with six partitions: created, paid, shipped. A consumer group writes them to a database.

1. What guarantees that "paid" is processed after "created"?
2. The group is too slow. You start ten consumers. What happens?
3. The team adds three partitions. What can go wrong?
4. A consumer crashes at message 6. Is the message lost, or handled twice?

## Learn
### The parts
- A **topic** is split into **partitions**. Each is a list that only grows at the end.
- An **offset** is a position in one partition.
- A **consumer group** shares the partitions: each partition is read by exactly one member.
- The group **commits** offsets: "we're done up to here". Kafka doesn't know whether that's true.

Reading doesn't delete anything. Ten groups can read the same topic, each with its own offsets.

### Where a message goes
The producer hashes the key and takes the remainder by the number of partitions. Same key, same partition, so same order. Without a key, messages are spread.

**A trap between languages:** the Java client uses the hash murmur2 by default. Clients based on librdkafka, such as Confluent's for Python, use CRC32. Two services can send the same key to different partitions. Set `partitioner=murmur2_random` in the second.

### How long messages stay
By time or size, or by key with compaction, where at least the newest message of each key is kept. Retention doesn't wait for a slow consumer.

## Trap
"Kafka guarantees order."

{{table:DE-15:order}}

We sent all "created", then all "paid", then all "shipped". Each order's own events arrived in order. Over the whole topic, the reader received steps of different orders in another sequence than they were sent: it finishes a piece of one partition before it reads the next.

So choose the key by asking: **which events must stay in order?** Here it's the order id.

## Solution
**Question 2: more consumers.** A topic with four partitions:

{{table:DE-15:groups}}

The number of partitions is the limit. The fifth and sixth do nothing except wait as a reserve. First check *why* the consumer is slow; often it's one database write per message, and writing in batches helps more than anything else.

**Question 3: more partitions.** We sent the same thousand keys before and after:

{{table:DE-15:grow}}

Two thirds of the keys now go elsewhere. Old events of an order are in one partition, new ones in another, and "shipped" can overtake "paid". Options: start with more partitions than you need, or create a new topic, let the consumers finish the old one, and then switch.

**Question 4: the crash.** Ten messages, a crash at number 6, then a restart:

{{table:DE-15:crash}}

Both are your choice:

| | Name | Use it for |
|---|---|---|
| Commit, then work | At most once | Measurements where a gap doesn't matter |
| Work, then commit | At least once | Nearly everything, with a target that tolerates repeats |

Automatic commit decides by a timer. If you hand messages to other threads, it can commit work that isn't done.

**Retention doesn't wait.** Ten messages, retention set very short, and a group that starts late:

{{table:DE-15:retention}}

They're gone unread. So alert on **lag in time** compared with retention, not only on the number of messages.

### 60–90 second answer
"Order holds within one partition, and the key chooses the partition, so I use the order id as key. A group can use at most as many consumers as partitions; the rest are idle. Before adding any, I'd batch the database writes. Adding partitions changes where keys go, so the order for existing keys can break; I'd rather plan extra partitions from the start or migrate to a new topic. After a crash it depends on my code. If I commit first, the message is lost. If I work first, it's repeated. I choose the second and make the write idempotent with the event id. And I watch the lag against the retention time, because Kafka deletes without asking."

## Followups
1. Q: One key gets half of all messages.
   A: Its partition is always behind, and more partitions don't help. If the order within that key isn't needed, add a suffix to the key and combine later. If it's needed, make handling faster, or move that customer to a topic of its own.
2. Q: One bad message makes the consumer crash again and again.
   A: Everything behind it in the partition waits. After a few attempts, write it to a separate topic with the error and the original position, commit, and go on. But if the order per key matters, the later messages of this key must wait as well.
3. Q: The group rebalances all the time.
   A: Usually handling a batch takes longer than `max.poll.interval.ms`, so the member is considered dead, its partitions move, and the work is repeated. Fetch fewer records, or speed the work up. Then look at restarts, and use fixed member ids during deployments.
4. Q: You must process yesterday again.
   A: Find the offsets for that time and reset the group, or better, read with a new group into a second table and compare. The target must be idempotent. And check that the messages are still there: if retention is one day, you need the copy in the data lake.
5. Q: How many partitions do you choose?
   A: Take the target throughput and divide it by what one consumer really manages, measured. Add room for growth and for catching up after an outage. For example, 60,000 messages per second and 5,000 per consumer make 12, so I'd choose 24. Each partition costs memory, files and time in a failover, so thousands "to be safe" aren't free.
6. Q: You just need many workers, and the order doesn't matter.
   A: Then a queue fits better. Newer Kafka versions have share groups: several consumers share a partition, confirm messages one by one, and there may be more consumers than partitions. In return you give up order. Check that your client and platform support them.

## Cards
- Q: [Definition] What order does Kafka guarantee? | A: Within one partition only. Messages with the same key go to the same partition.
- Q: [Scenario] 4 partitions, 6 consumers in one group. What do numbers 5 and 6 do? | A: Nothing. They wait as a reserve.
- Q: [Trap] What breaks when you add partitions to a keyed topic? | A: Many keys move to another partition, so old and new events of one key are no longer in order.
- Q: [Correctness] Commit the offset, then work. What does a crash cause? | A: A lost message: at most once.
- Q: [Correctness] Work, then commit the offset. What does a crash cause? | A: A repeated message: at least once. Make the write idempotent.
- Q: [Trap] A Java service and a Python service send the same key. Same partition? | A: Not by default. The Java client uses murmur2, librdkafka clients use CRC32.
- Q: [Operations] Which lag do you alert on? | A: Lag in time compared with the retention. Messages are deleted whether they were read or not.
- Q: [Diagnosis] A group rebalances again and again. First suspect? | A: Handling takes longer than max.poll.interval.ms, so members are removed.
- Q: [Recovery] A poison message blocks a partition. What do you do? | A: After a few tries, move it to a dead-letter topic with error and position, and continue.
- Q: [Design] How do you choose the number of partitions? | A: Peak throughput divided by the measured rate per consumer, plus room for growth and catching up.

## References
- [Apache Kafka: design](https://kafka.apache.org/44/design/design/)
- [Apache Kafka: consumer configuration](https://kafka.apache.org/44/configuration/consumer-configs/)
- [librdkafka: configuration, partitioner](https://github.com/confluentinc/librdkafka/blob/master/CONFIGURATION.md)
