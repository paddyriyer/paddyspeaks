---
id: NB-11
title: One task does all the work
kind: Spark
level: Staff
minutes: 50
covers: SP-01, DE-06, DE-04
summary: Find the hot key, keep NULLs out of the join, and salt a join without losing or doubling a row.
---
The adaptive optimiser and automatic broadcasts are switched off here. Otherwise Spark would repair part of it by itself, and you'd learn nothing.
```python
spark.conf.set("spark.sql.adaptive.enabled", False)
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", -1)
spark.conf.set("spark.sql.shuffle.partitions", 32)

# 100,000 events: half have no customer, a quarter belong to customer 7, the rest is spread evenly
(spark.range(100_000, numPartitions=8).select(
    F.col("id").alias("event_id"),
    F.expr("case when id % 4 in (0, 1) then null when id % 4 = 2 then 7 else id % 1000 end").alias("customer_id"))
 .write.parquet(f"{FOLDER}/events"))
(spark.range(1000, numPartitions=1).select(F.col("id").alias("customer_id"), F.concat(F.lit("c"), "id").alias("name"))
 .write.parquet(f"{FOLDER}/customers"))
events, customers = spark.read.parquet(f"{FOLDER}/events"), spark.read.parquet(f"{FOLDER}/customers")
named = events.where("customer_id is not null")
```
```helpers
def largest_task(df):
    "Rows in the largest output partition."
    return df.groupBy(F.spark_partition_id().alias("p")).count().agg(F.max("count")).first()[0]
```
## Find out before you repair
Write `hot_keys(df, key, share)`. It returns a Python list of the key values that hold more than `share` of **all** rows, the most frequent first. NULL is a value here: return it as `None`.
```start
def hot_keys(df, key, share):
    raise NotImplementedError
```
```check
("NULL and customer 7", lambda: hot_keys(events, "customer_id", 0.1), [None, 7]),
("a higher limit", lambda: hot_keys(events, "customer_id", 0.4), [None]),
("no skew", lambda: hot_keys(customers, "customer_id", 0.1), []),
```
### Hint
`count("customer_id")` and `count("*")` differ in exactly the case that matters here.
### Solution
```python
def hot_keys(df, key, share):
    total = df.count()
    return [r[0] for r in df.groupBy(key).agg(F.count("*").alias("n")).where(F.col("n") > share * total).orderBy(F.desc("n")).collect()]
```
What the hot key *is* decides the repair. NULL never matches, so it needn't be joined. A test account can be excluded. A real large customer needs salting or a broadcast.
### Trap
```python
def hot_keys(df, key, share):
    total = df.count()
    return [r[0] for r in df.groupBy(key).agg(F.count(key).alias("n")).where(F.col("n") > share * total).orderBy(F.desc("n")).collect()]
```
`count(column)` leaves out NULLs, so the largest group reports 0 rows. You'd salt customer 7 and wonder why nothing gets faster.
## Keep NULLs out of the shuffle
Return `event_id` and `name` for **all** events (`name` is NULL without a customer). Shuffle fewer than 60,000 rows in total. Don't use a broadcast: imagine that the customer table is large.
```start
def with_names(events, customers):
    raise NotImplementedError
```
```check
("every event is there once", lambda: (with_names(events, customers).count(), with_names(events, customers).select("event_id").distinct().count()), (100_000, 100_000)),
("the right names", lambda: same(with_names(events, customers), events.join(customers, "customer_id", "left").select("event_id", "name")), True),
("rows shuffled, fewer than 60,000", lambda: metric(with_names(events, customers), "shuffleRecordsWritten"), at_most(59_999)),
("without a broadcast", lambda: "Broadcast" in plan(with_names(events, customers)), False),
```
### Hint
Split the events into two parts. One of them needs no join at all.
### Solution
```python
def with_names(events, customers):
    known = events.where("customer_id is not null").join(customers, "customer_id", "left").select("event_id", "name")
    unknown = events.where("customer_id is null").select("event_id", F.lit(None).cast("string").alias("name"))
    return known.unionByName(unknown)
```
50,000 rows that can never find a partner no longer travel. The table is read twice for that, so check with real sizes whether it pays off.
### Trap
```python
def with_names(events, customers):
    return events.where("customer_id is not null").join(customers, "customer_id", "left").select("event_id", "name")
```
It's fast, and half of the events are gone. With an *inner* join that would be right, and Spark would even do it by itself.
## Salt a join
Customer 7 is real, and there's no small side. Write `salted(events, customers, n)`: an inner join on `customer_id` that spreads each key over `n` parts. Return `event_id` and `name`. The same input must always give the same distribution, so don't use a random number.
```start
def salted(events, customers, n):
    raise NotImplementedError
```
```check
("no row lost, none doubled", lambda: same(salted(named, customers, 16), named.join(customers, "customer_id").select("event_id", "name")), True),
("the largest task has at most half of the rows it had", lambda: largest_task(salted(named, customers, 16)) <= largest_task(named.join(customers, "customer_id")) / 2, True),
("it also works with n = 1", lambda: salted(named, customers, 1).count(), 50_000),
("no random numbers", lambda: "rand(" in plan(salted(named, customers, 16)), False),
```
### Hint
Every event gets one salt. Every customer needs a copy for *each* salt. `event_id` can provide the salt.
### Solution
```python
def salted(events, customers, n):
    left = events.withColumn("salt", F.col("event_id") % n)
    right = customers.withColumn("salt", F.explode(F.sequence(F.lit(0).cast("long"), F.lit(n - 1).cast("long"))))
    return left.join(right, ["customer_id", "salt"]).select("event_id", "name")
```
The price is that the other side is `n` times as large. In practice you salt only the hot keys, and first try the skew handling of the adaptive optimiser. A random salt is also risky: if a task is repeated, its rows can move to other partitions.
### Trap
```python
def salted(events, customers, n):
    left = events.withColumn("salt", F.col("event_id") % n)
    right = customers.withColumn("salt", F.col("customer_id") % n)
    return left.join(right, ["customer_id", "salt"]).select("event_id", "name")
```
Each customer exists with *one* salt only. Events with another one find no partner. The job is quick and evenly spread, and most rows are missing.
