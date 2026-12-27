---
id: MOCK-13
title: "Lakehouse tables: small files, two writers, one deletion"
level: Staff
minutes: 50
summary: What's really on disk, and what happens when two jobs commit at the same moment.
---
## Q: Dimensional modeling and architecture
A stream writes to a table every minute. A nightly job corrects rows, and analysts query it all day. What does the table look like after a month, and what do you plan from the beginning?
### Checks
- Thousands of small files from writing each minute
- Regular compaction as part of the design
- Partition by day and not by minute or customer
- Snapshots and old files need an expiry
- Separates the raw table from the table for queries
### Probe
How many files, if 20 tasks write each minute?
### Probe answer
20 × 1,440 = 28,800 a day, over 860,000 in a month. Even listing and opening them takes longer than reading the content.
### Hard
Can compaction get in the way of the stream?
### Hard answer
Appending and rewriting *different* files usually works. It conflicts with jobs that change the same files. So compact days that are finished, and not the current hour.
### Strong
"Raw data come in small files, and that's fine as long as I compact finished days each night to a few hundred megabytes per file. Partitioned by day. The table for analysts is a separate one, updated every 15 minutes. Snapshots are kept for a week and then removed, or the storage bill will show it."
### Revise
DE-12, DE-11, DE-13

## Q: Data quality and recovery
Two jobs run `MERGE` on the same table at the same time. One fails with a conflict. The developer adds: "catch the error and write again." Judge this.
### Checks
- The conflict protects from a lost update
- Has to read again and calculate again, not only write again
- A limit on attempts and random waiting
- Avoids the conflict by separate partitions or one writer
- Knows that formats differ in what they check
### Probe
Why isn't it enough to write the finished data again?
### Probe answer
It was calculated from an old state. The other job has changed rows in the meantime. Writing the old result would overwrite that.
### Hard
Both only *insert*, each after checking that the key doesn't exist yet. Is there a conflict?
### Hard answer
Depending on the format and isolation level, perhaps not. Both see "doesn't exist" and both insert. Then the key is there twice. In our lab, that was the case that slipped through for one setting. So test it with your own format.
### Strong
"The error is a gift, since without it a change would be lost silently. A retry must start again with *reading*. I'd limit it to a few attempts with random waits. If it happens every day, the design is wrong: one writer per table, or partitions that don't overlap. And a test on duplicate keys after each run, because not every collision is reported."
### Revise
SQL-16, SQL-18, DE-11

## Q: Advanced SQL correctness
A customer demands deletion. You run `DELETE FROM events WHERE customer = 17`. Is the data gone? Show me how you'd prove it.
### Checks
- Old files remain for older snapshots
- Deletion markers may only hide rows
- Rewriting, then removing old files
- Also raw data, copies, exports and backups
- Proof: reads an old version and searches the files
### Probe
The query returns 0 rows. Why isn't that proof?
### Probe answer
It reads the current version. With time travel to yesterday, the rows are back. They're in files that still exist.
### Hard
Backups are kept for 90 days and can't be changed. What do you tell the customer?
### Hard answer
The truth: deleted in all live systems, and in backups at the latest after 90 days. With a list, so that the deletion is repeated after a restore. Whether the period is acceptable is decided by data protection.
### Strong
"DELETE writes a new version. I'd then rewrite the affected files and remove files that no longer belong to a valid snapshot, taking running queries into account. The proof is an attempt to read the old version, which must fail. And I have a list of all places where customer data are stored; without it, deletion in one table is only a gesture."
### Revise
DE-22, DE-11

## Q: Execution-plan interpretation and performance
A query filters by customer. The table is partitioned by day and has 2,000 files, and all are opened. Somebody proposes partitioning by customer. There are 3 million customers. Your answer?
### Checks
- 3 million partitions would be far too many small files
- Sort or cluster by customer within the days
- Statistics per file show the smallest and largest value
- Checks the effect with files read before and after
- Asks what the most frequent queries are
### Probe
Why do the statistics not help today?
### Probe answer
Rows arrive in random order. In each file, the smallest customer is near 1 and the largest near 3 million. So no file can be excluded.
### Hard
Another team filters by product. You can't sort by both.
### Hard answer
Several columns can be combined in one clustering, and each becomes somewhat less effective. Or a second, smaller table for the other question. Measure which queries cost the most, and decide by that.
### Strong
"Not by customer. I'd keep the day and cluster files by customer when compacting. Then a customer is in a few files, and the statistics exclude the others. I take ten real queries and compare files opened before and after. If the filter on customers is rare, I do nothing. Clustering costs money each night too."
### Revise
DE-12, DE-01, SQL-13

## Q: Dashboard and communication
An analyst says: "The lake is slow and never right. I'll take the data into my own database." How do you react?
### Checks
- Asks for a concrete example before defending
- Takes both complaints seriously and separates them
- Repairs one thing quickly
- Names the risk of a second truth
- Offers a good way: a small finished table
### Probe
The example shows that they query the raw table. Is it their fault?
### Probe answer
Hardly. If the raw table is the easiest one to find, it's a problem of ours: names, catalogue, rights. Good tables have to be easier to reach than bad ones.
### Hard
They've already built it, and twelve people use it.
### Hard answer
Then it's proof of a need. I look at what it does better, bring it into the platform with them as co-owner, and turn the copy off afterwards. A ban would only move it to somewhere I can't see.
### Strong
"'Show me the last query that annoyed you.' Usually there's a table that's missing, or one that nobody knows. I build this within a week and do it with them. Then I explain the one thing that worries me about the copy: in three months both have different numbers, and nobody knows which is right. That convinces better than a rule."
### Revise
DE-13, DM-15, DE-21
