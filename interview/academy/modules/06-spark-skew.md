---
id: SP-01
title: One task runs forever: data skew under the microscope
area: Spark forensics
minutes: 60
visual: sp01
labs: spark/sp01_skew.py, evidence/SP-01/EVIDENCE.md, evidence/SP-01/1_baseline_aqe_off.final_plan.txt, evidence/SP-01/4_aqe_lower_thresholds.final_plan.txt
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Nine variants of the same join, identical answers, measured. Longest task and total compute do not move together.
---
## Candidate
Sales by customer region is slow. The fact table joins `dim_customer` on `customer_id`. In the join stage:

| Metric | Median task | Slowest task |
|---|---:|---:|
| Duration | {{SP-01:1_baseline_aqe_off:dur_p50}} ms | {{SP-01:1_baseline_aqe_off:dur_max}} ms |
| Shuffle read | {{SP-01:1_baseline_aqe_off:sread_p50}} MB | {{SP-01:1_baseline_aqe_off:sread_max}} MB |
| Records read | {{SP-01:1_baseline_aqe_off:rec_p50}} | {{SP-01:1_baseline_aqe_off:rec_max}} |

```
* SortMergeJoin Inner
:- * Sort
:  +- Exchange hashpartitioning(customer_id, 32)
:     +- * Filter isnotnull(customer_id)
:        +- Scan parquet fact
+- * Sort
   +- Exchange hashpartitioning(customer_id, 32)
      +- * Filter isnotnull(customer_id)
         +- Scan parquet dim_customer
```
What do you conclude, what else could it be, and what would you change first? A colleague proposes doubling the cluster.

## Learn
### Mechanism
`Exchange hashpartitioning(customer_id, 32)` sends a row to partition `pmod(hash(customer_id), 32)`. Equal keys give equal hashes, so **every row of one key lands in one partition**, and one task processes it on one core. In this lab customer 0, the guest account, holds about 60% of 3 million rows.

That's why extra partitions, extra executors and `repartition(customer_id)` all fail: none of them can split a single key.

### Reading the plan
| Operator | What it tells you here |
|---|---|
| `Exchange hashpartitioning(k, 32)` | A shuffle boundary: map stage before, reduce stage after. Prints the key and the partition count |
| `Sort` under the join | A local sort per partition, required by sort-merge. The hot partition is also the biggest sort |
| `* ` prefix, `[codegen id : n]` | Whole-stage code generation group. Not a stage number |
| `AQEShuffleRead coalesced and skewed` | Adaptive execution merged small partitions **and** split a skewed one |
| `SortMergeJoin(skew=true)` | Proof that the skew optimisation was applied, not just enabled |
| `HashAggregate` twice | Partial aggregation before the shuffle, final after |

Four different numbering systems appear in Spark: plan-node numbers `(4)`, codegen ids, job ids and scheduler-stage ids. They don't correspond to each other.

### What each remedy did
| Variant | Median runtime (s) | Longest join task (ms) | Total task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Baseline, AQE off | {{SP-01:1_baseline_aqe_off:median}} | {{SP-01:1_baseline_aqe_off:dur_max}} | {{SP-01:1_baseline_aqe_off:task_s}} | {{SP-01:1_baseline_aqe_off:shuffle_write}} |
| 256 partitions | {{SP-01:2_more_partitions_256:median}} | {{SP-01:2_more_partitions_256:dur_max}} | {{SP-01:2_more_partitions_256:task_s}} | {{SP-01:2_more_partitions_256:shuffle_write}} |
| AQE, default thresholds | {{SP-01:3_aqe_default_thresholds:median}} | {{SP-01:3_aqe_default_thresholds:dur_max}} | {{SP-01:3_aqe_default_thresholds:task_s}} | {{SP-01:3_aqe_default_thresholds:shuffle_write}} |
| AQE, 16 MB thresholds | {{SP-01:4_aqe_lower_thresholds:median}} | {{SP-01:4_aqe_lower_thresholds:dur_max}} | {{SP-01:4_aqe_lower_thresholds:task_s}} | {{SP-01:4_aqe_lower_thresholds:shuffle_write}} |
| Salt every key × 16 | {{SP-01:5_salt_every_key:median}} | {{SP-01:5_salt_every_key:dur_max}} | {{SP-01:5_salt_every_key:task_s}} | {{SP-01:5_salt_every_key:shuffle_write}} |
| Salt only the hot key | {{SP-01:6_salt_hot_key_only:median}} | {{SP-01:6_salt_hot_key_only:dur_max}} | {{SP-01:6_salt_hot_key_only:task_s}} | {{SP-01:6_salt_hot_key_only:shuffle_write}} |
| Isolate the hot key | {{SP-01:7_isolate_hot_key:median}} | {{SP-01:7_isolate_hot_key:dur_max}} | {{SP-01:7_isolate_hot_key:task_s}} | {{SP-01:7_isolate_hot_key:shuffle_write}} |
| Pre-aggregate by key | {{SP-01:8_preaggregate:median}} | {{SP-01:8_preaggregate:dur_max}} | {{SP-01:8_preaggregate:task_s}} | {{SP-01:8_preaggregate:shuffle_write}} |
| Broadcast the dimension | {{SP-01:9_broadcast_dim:median}} | {{SP-01:9_broadcast_dim:dur_max}} | {{SP-01:9_broadcast_dim:task_s}} | {{SP-01:9_broadcast_dim:shuffle_write}} |

All nine return identical results; the lab stops if they don't. "Longest join task" is the slowest task of the stage that reads the most shuffle data; for the broadcast and pre-aggregate variants, that stage does different work.

### Three findings worth remembering
1. **AQE was on and did nothing about the skew.** A partition is split only if it's larger than 256 MB *and* more than 5 times the median (Spark defaults). Ours was {{SP-01:3_aqe_default_thresholds:sread_max}} MB. The runtime still improved, through coalescing small partitions, which is why "AQE helped" doesn't mean "AQE fixed the skew".
2. **With lower thresholds AQE split the partition into only 4 pieces**, although 16 MB targets suggested about 8. AQE splits a reduce partition along map-output boundaries, and there were 4 map tasks. A few huge map tasks limit how finely it can split.
3. **Sixteen salts didn't give sixteen even pieces.** `(key, salt)` is hashed again, and several salts landed in the same partition, so the largest task still read {{SP-01:6_salt_hot_key_only:rec_max}} records against a median of {{SP-01:6_salt_hot_key_only:rec_p50}}.

### NULL keys
An inner join filters NULL keys before the shuffle; see `isnotnull` in the plan. An **outer** join must keep them, and they all hash to one partition: skew with rows that can never match. Handle them separately and `union all`. Never replace NULL with a random number that could match a real key.

## Trap
"One slow task means skew. Add salt."

A slow task with *normal* input is a different problem: a sick node, a long GC pause, a slow fetch, or one expensive record. Compare the slow task's records and bytes with the median first. Then check total cost: salting everything shortened the longest task here while total task time rose from {{SP-01:1_baseline_aqe_off:task_s}} s to {{SP-01:5_salt_every_key:task_s}} s and shuffle from {{SP-01:1_baseline_aqe_off:shuffle_write}} MB to {{SP-01:5_salt_every_key:shuffle_write}} MB.

## Solution
Work down this list and stop at the first that applies:

1. **Is the hot key real?** Guest, −1 and "unknown" often don't need the join. Give them one dimension row.
2. **Pre-aggregate** if the measure is additive. 1.8 million guest rows become one row per map task.
3. **Broadcast** the other side if it's small enough *in memory*.
4. **Let AQE split it**, after checking the size against the thresholds, and confirm `skew=true` in the final plan.
5. **Isolate or salt only the hot keys.**

```python
hot = F.col("customer_id") == 0
f = fact.withColumn("salt", F.when(hot, F.pmod(F.xxhash64("order_id"), F.lit(16))).otherwise(F.lit(0)))
d = dim.withColumn("salt", F.explode(
        F.when(hot, F.sequence(F.lit(0), F.lit(15))).otherwise(F.array(F.lit(0)))))
f.join(d, ["customer_id", "salt"])
```
Correct because each fact row has exactly one salt and the dimension row exists once for *every* salt, so each fact row still matches exactly once. The salt comes from a hash of the order id, not `rand()`, so a retried task produces the same rows.

### 60–90 second answer
"One reduce task read about forty times the median records, and its duration follows its input, so skew is my leading hypothesis. I'd confirm it with a count per key, and rule out the node, GC and fetch wait. The cause is hash partitioning: one key goes to one partition, so more executors or partitions leave that task the same size. Since we sum by region, my first choice is to pre-aggregate by customer, or broadcast the dimension if it fits. If neither applies, I'd check whether AQE's skew join triggered; the partition must exceed both 256 MB and five times the median. Salting comes last, only for the hot keys, because it duplicates the other side. I'd judge the result on total task time and identical output, not only on the longest task."

## Limits
One machine and four cores: no network, no remote fetch, no executor loss, and no spill at this size. The nine variants ran in a fixed order with three repeats each, so small differences between them aren't significant. On a real cluster the shuffle costs more, which should favour the variants that move less data.

## Followups
1. Q: You salted. The longest task improved a lot, but the whole query became slower. Why?
   A: I moved cost instead of removing it. Salting every key by 16 copies the whole dimension 16 times, and those copies are serialised, shuffled and sorted. If the cluster was already busy, extra total work means extra time. Other possibilities are a second aggregation to remove the salt, or losing a broadcast or a bucketed layout. In our lab total task time went from {{SP-01:1_baseline_aqe_off:task_s}} s to {{SP-01:5_salt_every_key:task_s}} s while the longest task fell from {{SP-01:1_baseline_aqe_off:dur_max}} ms to {{SP-01:5_salt_every_key:dur_max}} ms. The fix is to salt only the hot keys.
2. Q: Why did doubling the cluster not help?
   A: The stage ends when its longest task ends, and that task uses one core. New executors finish the other 31 tasks sooner and then wait. It helps only if the cluster was also short of cores for the normal tasks.
3. Q: AQE is enabled, and the partition is 5 GB with a median of 100 MB. It still isn't split. What do you check?
   A: The final plan for skew=true. Then the join type: in a left outer join only the left side can be split, in a right outer join only the right, and in a full outer join neither. Then whether splitting would add a shuffle, because AQE avoids that unless forceOptimizeSkewedJoin is set. Then whether this is a join at all: skew in a group-by or a window isn't covered by the skew-join rule. And finally whether one map task wrote nearly all of it, since splits follow map outputs.
4. Q: The same key is hot on both sides.
   A: Then the output itself is large: 1 million times 10 thousand matches is 10 billion rows. No partitioning trick removes that. I'd ask whether that many-to-many match is intended; usually it's a missing join condition or a default key on both sides.
5. Q: Broadcasting the dimension killed executors. It's only 300 MB on disk.
   A: Compressed columnar size isn't memory size. As a hash relation it can be several times larger, it exists once per executor, and it's collected through the driver first. I'd look at the broadcast's data size in the SQL tab, at concurrent broadcasts, and project the dimension down to key and region before broadcasting.
6. Q: Which skewed operation can salting break?
   A: Anything that isn't decomposable: count distinct, exact percentiles, and window functions that need the whole key in order. Sums and counts can be combined from partial results. For a hot-key window, I'd change the algorithm or limit the range instead.

## Cards
- Q: [Diagnosis] A stage has 200 tasks. Median shuffle read is 40 MB, maximum 2 GB, and one task spills. Leading hypothesis, and how do you verify it? | A: Skew: one reduce partition gets a disproportionate share. Compare records per task, count rows per key, and rule out GC, fetch wait and a bad host. Then read the final adaptive plan.
- Q: [Mechanism] Why does raising shuffle partitions from 32 to 256 not fix a hot key? | A: Equal keys hash to the same partition whatever the count. Only neighbours sharing that partition move away.
- Q: [Plan] What in the final plan proves that AQE handled skew? | A: SortMergeJoin(skew=true) with AQEShuffleRead marked skewed. Having the setting enabled proves nothing.
- Q: [Definition] When does AQE treat a join partition as skewed, by default? | A: When it is larger than 256 MB and more than 5 times the median partition size. Both conditions must hold.
- Q: [Mechanism] AQE wanted 8 splits and produced 4. Why? | A: It splits a reduce partition along map-output boundaries. With 4 map tasks there are at most 4 pieces.
- Q: [Correctness] What makes salting correct? | A: Each fact row gets one salt, and the other side is copied once for every salt value, so each original match happens exactly once.
- Q: [Trade-off] Longest task drops by 60%, total task time rises by 35%. Good change? | A: It depends on what is scarce. On an idle cluster, runtime falls. On a busy or per-second-billed one you pay more. Try reducing data first.
- Q: [Trap] A task is ten times slower than the median but read the same amount. Skew? | A: Not data skew. Look at host health, GC, fetch wait, retries and expensive records.
- Q: [Mechanism] Where do NULL join keys go? | A: An inner join filters them before the shuffle. An outer join keeps them, and they all hash to one partition.
- Q: [Performance] Why did pre-aggregation move so little data? | A: Partial aggregation leaves at most one row per key per map task, so 1.8 million guest rows shrink to a handful.
- Q: [Trap] Why salt with a hash of a stable id rather than rand()? | A: A recomputed task must produce the same rows. Random values can change on retry, and rows may be lost or duplicated.
- Q: [Trade-off] When does pre-aggregation make things worse? | A: When keys are almost unique: it reduces nothing, but still builds hash tables and may add a shuffle.

## References
- [Spark: optimizing skew join](https://spark.apache.org/docs/latest/sql-performance-tuning.html#optimizing-skew-join)
- [Spark: configuration](https://spark.apache.org/docs/4.3.0/configuration.html)
- [Spark: monitoring and the REST API](https://spark.apache.org/docs/latest/monitoring.html)
- [Spark Debugging handbook on this site](/interview.app/spark/)
