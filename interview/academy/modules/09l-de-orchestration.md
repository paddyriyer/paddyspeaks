---
id: DE-18
title: Orchestration: every run green, the numbers wrong
area: Distributed data engineering
minutes: 45
visual: de18
labs: airflow/lab.py
evidence: EXECUTED on Apache Airflow 3.4.1 (DAG runs in one process); Dagster from documentation
summary: Three ways to write one daily task, each with a retry and a rerun. All twelve runs succeeded. One way gave the right numbers.
---
## Candidate
A daily Airflow task copies one day of sales into a report table. The source has 100, 70 and 50 for 1, 2 and 3 March.

On 3 March you run all three days, because the scheduler had been down. During the first run, the worker is lost **just after** writing, and Airflow tries again. Later somebody clears 2 March and runs it again.

The report now shows 200, 140 and 50. All runs are green.

1. What happened?
2. What if the task had used today's date?
3. How should the task be written? What does the orchestrator guarantee, and what doesn't it?

## Learn
### What an orchestrator does
It starts tasks in the right order, at the right time, tries again after a failure, and remembers what ran. It does **not** know what your task did to the data.

### A run belongs to a period
A daily run for 2 March handles the data of 2 March, no matter when it's started. Airflow hands over the start and end of that period (`data_interval_start`). Three things depend on it:

| | |
|---|---|
| **Retry** | the same run again, after an error |
| **Rerun** | the same run again, because somebody asked |
| **Backfill** | many old runs, for example after a bug was fixed |

All three run old periods again. So a task has to give the same result every time: it must be **idempotent**.

### Airflow and Dagster
Airflow thinks in **tasks**: do this, then that. Dagster thinks in **assets**: this table exists, and it's made from these. Airflow 3 has assets as well. The rule above holds for both.

## Trap
"Green means correct."

{{table:DE-18:states}}

Twelve runs, all successful. And this is in the table:

{{table:DE-18:styles}}

- **Date from the clock:** `today()` is 3 March in every run. So all four loaded 3 March, and two days are empty.
- **Append:** 1 March is doubled by the retry, because the first try had already written. 2 March is doubled by the rerun.

## Solution
**Take the day from the run, and replace that day in one transaction:**

{{py:airflow/lab.py:load}}

With `style = "overwrite"`, the old rows of the day are deleted first. No matter how often it runs, the result is 100, 70, 50.

In a lakehouse the same thing is `INSERT OVERWRITE` for one partition, `replaceWhere` in Delta, or a merge on a key.

**The checklist for each task:**
1. It uses the period of the run, never the clock.
2. Running it twice gives the same result.
3. It writes completely or not at all.
4. It checks its result, and fails if the data is wrong. Then green means something.
5. It has a time limit. A task that hangs isn't red either.

**Backfills:** run them with limited parallelism, so that they don't push out today's load. And ask first: is the *code* from back then right for the *data* from back then?

### 60–90 second answer
"The orchestrator guarantees order, timing and retries. It doesn't know what happens in the table. Here the task appended. The worker was lost after writing, so the retry wrote 1 March again, and the rerun doubled 2 March. If it had used the clock, all runs would have loaded 3 March. I'd take the day from the run's data interval and replace exactly that day in one transaction, so any number of runs gives the same result. Then I'd add a check at the end that compares with the source, so that green means correct. In our test with Airflow, all twelve runs were green, and only the version that replaces the day had the right numbers."

## Followups
1. Q: How do you test a DAG?
   A: On three levels. The functions as ordinary unit tests, without Airflow. The DAG file: does it load, are there cycles, does every task have an owner and a timeout? Then one run for a fixed date against test data, and the same run again. The second result must equal the first.
2. Q: A task needs data from another team's DAG. Sensor, trigger or asset?
   A: I'd depend on the **data**, not on their schedule: an asset or a partition that says "2 March is complete". A sensor that waits for a file works too, but it should give its worker free while waiting and have a time limit. A fixed "start at 5, they're done by then" fails one day.
3. Q: The daily run takes 26 hours. What does the orchestrator do?
   A: Runs pile up, or they overlap and write to the same table. Set the maximum of active runs to 1 to protect the data. Then fix the real problem: smaller steps, incremental loads, or processing days in parallel, if they don't depend on each other.
4. Q: Should heavy work run inside Airflow?
   A: No. Airflow starts a Spark job or a query and watches it. A pandas job on the worker competes with everything else there. And don't pass data between tasks through XCom, only paths and small values.
5. Q: Everything depends on one task that fails at 3 a.m. Whom do you wake?
   A: Nobody, if it isn't urgent. Decide per table: until when must it be there? An alert goes out when that time is in danger, not at each failed try. Otherwise people learn to ignore alerts. DE-20 goes further.
6. Q: When would you choose Dagster or something simpler?
   A: If a team thinks in tables and wants lineage and tests per table, Dagster fits well. If everything is SQL in one warehouse, dbt with a simple scheduler may be enough. I'd stay with Airflow if it's there and people know it. Changing the tool doesn't fix tasks that append.

## Cards
- Q: [Definition] When is a task idempotent? | A: When running it again for the same period gives the same result.
- Q: [Trap] A worker is lost after the write, and the task is retried. What does an append do? | A: It writes the day twice. The run is still green.
- Q: [Trap] A daily task uses today's date. What does a backfill do? | A: It loads today again and again. The old days stay empty.
- Q: [Rule] Where does a task get its date from? | A: From the period of its run, such as data_interval_start. Never from the clock.
- Q: [Limit] What does a green run tell you? | A: That the code ended without an error. Not that the data is right.
- Q: [Pattern] How do you load a day so that reruns are safe? | A: Replace the whole day in one transaction, or merge on a key.
- Q: [Definition] Retry, rerun, backfill? | A: Retry: again after an error. Rerun: again on request. Backfill: many old periods.
- Q: [Architecture] How should one pipeline wait for another? | A: For the data: a complete partition or an updated asset. Not for a clock time.
- Q: [Operations] Runs take longer than their interval. First protection? | A: One active run at a time, so that they don't write over each other.
- Q: [Trade-off] Airflow against Dagster in one line? | A: Airflow is built around tasks, Dagster around the tables they produce.

## References
- [Airflow: best practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [Airflow: DAG runs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html)
- [Dagster: assets](https://docs.dagster.io/guides/build/assets)
