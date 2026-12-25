---
id: DE-03
title: Jobs, stages and tasks: predict them, then count them
area: Distributed data engineering
minutes: 40
visual: de03
labs: spark/engine.py
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Eight lines of code. Say how many jobs, stages and tasks each starts before you look at what Spark reported.
---
## Candidate
A table with 6 files. `spark.sql.shuffle.partitions` is 8. Adaptive execution is off, and broadcast joins are off, so that the numbers are easy to predict. `small` has 1 file.

How many **jobs**, **stages** and **tasks** does each line start?

1. `e.where("v > 50").select("k")`
2. `e.count()`
3. `e.where(…).select("k").write`
4. `e.groupBy("k").count().write`
5. `e.join(small, "k").groupBy("g").count().write`
6. `e.orderBy("id").write`
7. `e.take(5)`

Then: what changes in number 5 when adaptive execution is on?

## Learn
### Who does what
| Part | Job |
|---|---|
| Driver | plans, divides the work, keeps track of it |
| Executor | a process with memory and a number of cores ("slots") |
| Task | one piece of data, one core, one attempt |

### From code to tasks
1. **Transformations** only describe. Nothing runs.
2. An **action** starts a job.
3. The job is cut into **stages** wherever data must change its place: at each **shuffle**.
4. A stage has one **task per partition**.

Steps without a shuffle, such as filter and select, are done together in one pass over each partition.

### Narrow and wide
A step is **narrow** if each output partition needs one input partition. It's **wide** if it needs many. Wide means shuffle, and a shuffle means writing files, sending them over the network and waiting for the slowest task.

## Trap
"Every line is a job, and every operation is a stage."

Line 1 starts nothing. And a filter plus a select plus a partial count are one stage, not three. If you count that way, you look for the time in the wrong place.

Also wrong: "More partitions are always faster." With 4 cores, 8 tasks run in two rounds. 10,000 tiny tasks spend their time being started.

## Solution
What Spark reported:

{{table:DE-03:steps}}

Line by line:
- **count():** the 6 files were read in 3 tasks, because Spark packs small files together. Then one task adds the partial counts. 3 + 1 = 4.
- **groupBy:** 3 tasks read and count partially, 8 finish it. 11.
- **join, groupBy:** both tables are read (3 + 1), 8 tasks join, 8 group. 20 tasks, 4 stages.
- **orderBy:** **two jobs**. To cut the data into 8 ranges of equal size, Spark first has to know the values. So it takes a sample, which reads the input. Then it sorts.
- **take(5):** one task. It reads one partition, and only looks at more if there aren't enough rows.

**With adaptive execution,** the same join has more jobs and fewer tasks. Spark runs each shuffle stage as its own job, looks at the real sizes, and joins small partitions together. "Skipped" stages are ones whose shuffle files already exist. They're good news, not errors.

### How to use this
A slow job in the UI:
1. Which **job** and which **stage** takes the time?
2. Is it one slow **task** (skew), or all of them (volume)?
3. How many tasks ran at the same time? If it's fewer than your cores, the rest is idle.

### 60–90 second answer
"Transformations only build a plan. An action starts a job. Spark cuts it into stages at each shuffle, and each stage runs one task per partition. So filter and select are free of extra stages, and a groupBy gives two: one with a task per input partition and one with 8. A join of two tables followed by a groupBy gives four. orderBy is special: it needs a sample first to find the ranges, so I'd expect a second job. take reads one partition and stops. With adaptive execution, each shuffle stage is submitted on its own, so I see more jobs, and small partitions are joined, so there are fewer tasks. In the UI I go from job to stage to task to see if it's skew or volume."

## Followups
1. Q: 200 executors with 5 cores each, and a stage with 300 tasks. How many cores work?
   A: 300 of 1,000. The other 700 wait and cost money. Either there's too little data for this cluster, or the partitions are too big. If a task handles a gigabyte, use more partitions. If it handles 50 MB, use a smaller cluster.
2. Q: One task fails. What is repeated?
   A: Only that task, up to four attempts by default. If shuffle files are lost with an executor, the tasks that wrote them run again too. That's why a task must be repeatable: writing to a database inside it can happen twice.
3. Q: Why does a stage have 200 tasks although there's hardly any data?
   A: 200 is the default for shuffle partitions. Adaptive execution joins the small ones after the shuffle. Without it, set the number to fit the data: roughly the shuffle size divided by 100 to 200 MB.
4. Q: The driver runs out of memory and the executors are bored. Why?
   A: Something sends data to the driver: `collect()`, `toPandas()`, a broadcast table that's too large, or a listing of millions of files. More executor memory doesn't help. Write the result to storage and don't collect it.
5. Q: `df.count()` after each step, to log the number of rows. What does it cost?
   A: Each count is an action and computes everything before it again. Five counts, five times the work. Use the metrics that Spark records anyway, or `observe`, which counts during the real job.
6. Q: What is speculative execution?
   A: If a task is much slower than the others, Spark starts a copy on another machine and takes whichever finishes first. It helps with a bad machine. With skew it doesn't: the copy has just as much data. And it's risky for tasks that write to outside systems.

## Cards
- Q: [Mechanism] What cuts a job into stages? | A: Shuffles. Everything between two shuffles runs in one stage.
- Q: [Mechanism] How many tasks does a stage have? | A: One per partition.
- Q: [Definition] Narrow against wide transformation? | A: Narrow: each output partition needs one input partition. Wide: it needs many, so data is shuffled.
- Q: [Trap] What runs when you call filter and select? | A: Nothing, until an action such as count or write.
- Q: [Mechanism] Why does orderBy start two jobs? | A: The first takes a sample to find ranges of equal size. The second sorts.
- Q: [Reading the UI] What does a skipped stage mean? | A: Its shuffle files already exist and are used again.
- Q: [Reading the UI] With adaptive execution, why are there more jobs? | A: Each shuffle stage is submitted alone, so that Spark can look at real sizes before it plans the rest.
- Q: [Diagnosis] A stage has fewer tasks than the cluster has cores. Meaning? | A: The remaining cores are idle.
- Q: [Trap] What's the price of calling count() after each step? | A: Each count computes all steps before it again.
- Q: [Recovery] Why must a Spark task be repeatable? | A: After a failure it's run again, and with speculation even twice at once.
- Q: [Diagnosis] The driver runs out of memory while executors are idle. Likely cause? | A: collect(), toPandas(), or a broadcast table that's too large.

## References
- [Spark: cluster mode overview](https://spark.apache.org/docs/latest/cluster-overview.html)
- [Spark: RDD guide, shuffle operations](https://spark.apache.org/docs/latest/rdd-programming-guide.html#shuffle-operations)
- [Spark: web UI](https://spark.apache.org/docs/latest/web-ui.html)
