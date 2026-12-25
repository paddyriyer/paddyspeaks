---
id: DE-21
title: Cloud warehouse cost: 24 hours billed for 2 hours of work
area: Distributed data engineering
minutes: 45
visual: de21
labs: python/topics/warehouse.py, python/tests/test_topics_3.py
evidence: EXECUTED simulation of a billing rule (per second, 60 seconds minimum per start); no real account was used
summary: One dashboard that refreshes every five minutes keeps the warehouse awake all day. Find it before you make queries faster.
---
## Candidate
The warehouse bill has doubled in a year. The CTO asks you to "optimise the queries". You look at one ordinary day of one warehouse:

- people run 180 short queries between 8 and 18 o'clock
- a load runs every hour and takes 2.5 minutes
- a dashboard refreshes every 5 minutes, day and night
- the warehouse stops after 10 minutes without work

You're billed for the time it runs, per second, with at least 60 seconds per start.

1. How many hours are billed, and how many are work?
2. What do you change first?
3. Another team uses a warehouse that charges for bytes scanned. What's different there?

## Learn
### Two price models
| You pay for | Examples | Expensive habit | Cheap habit |
|---|---|---|---|
| **Time that machines run** | Snowflake, Databricks SQL, Redshift, BigQuery with reserved slots | running without work | doing work together, then stopping |
| **Bytes scanned** | BigQuery on demand, Athena | `select *`, no partition filter | few columns, partitions |

The same query can be cheap in one and expensive in the other.

### Size and time
A warehouse twice as large costs twice as much per hour. If the query then takes half the time, the price is the **same**, and people wait less. It stops paying off when the query can't use more machines, for example because of skew or because it's small.

### Three caches
Many warehouses keep the results of identical queries, the table data on local disks, and metadata. When the warehouse stops, the local data is gone, so the next query is slower. That's the price of stopping early.

## Trap
"Optimise the slowest queries."

{{table:DE-21:idle}}

First row: {{cell:DE-21:idle:0:3}} hours of work and {{cell:DE-21:idle:0:1}} hours billed. If you made every query twice as fast, the bill would stay the same, since the warehouse never stops. The dashboard asks every 5 minutes, and the warehouse waits for 10.

## Solution
**1. Stop sooner.** After 1 minute instead of 10: {{cell:DE-21:idle:1:1}} hours. One setting, and more than half of the bill is gone.

**2. Ask less often.** The hourly load is the only thing that changes the data. A dashboard that refreshes every 5 minutes shows the same numbers twelve times. If it refreshes right after the load, the bill is {{cell:DE-21:idle:3:1}} hours.

**3. Only then the queries.** Now that the warehouse stops, a faster query really saves money.

The price: {{cell:DE-21:idle:3:2}} starts instead of 1. Each start means a short wait and empty local caches. For people who work interactively all day, a longer limit during office hours may be right. It's a decision, not a default.

### With a price per byte
{{table:DE-21:scan}}

`limit 100` doesn't make it cheaper: the columns are read in full before the limit applies (a clustered table can be an exception). What helps is fewer columns and a filter on the partition. Protect yourself with a maximum of bytes per query, and require a partition filter on large tables.

### Making it last
1. **Assign:** each query carries a tag with its team and purpose. Without this, no one is responsible.
2. **Show:** cost per team and per table, each week. Many problems solve themselves.
3. **Limit:** budgets with an alert, and a maximum run time per query.
4. **Relate:** cost per order or per customer. A bill that doubles while the business triples is good news.

### 60–90 second answer
"Before I optimise queries, I'd compare billed time with working time. Here it's about 24 hours billed for 2 hours of work, because a dashboard asks every 5 minutes and the warehouse only stops after 10. So I'd shorten the stop time, and refresh the dashboard after the hourly load, because nothing changes in between. In the simulation that takes it from 24 to under 5 hours. Only after that do faster queries save money. With a price per byte it's the opposite: idle time costs nothing, and select star is expensive, so I'd reduce columns and require partition filters. To keep it that way, each query gets a team tag, and we look at cost per team and per order."

## Followups
1. Q: One big warehouse for all, or one per team?
   A: Per kind of work: loads, dashboards, analysts. They have different needs for size and stop time, and a heavy load doesn't block the dashboards. But each extra warehouse has its own idle time. Ten small ones that all run half empty cost more than three shared ones.
2. Q: Queries are waiting in a queue. Make the warehouse bigger?
   A: Waiting means too many at the same time, and that needs *more clusters* of the same size. Slow single queries that spill need a *bigger* one. Look at which it is: queue time or run time.
3. Q: A table costs 3,000 a month to build, and nobody knows if it's used. What do you do?
   A: Look at the access history for the last 90 days. If nobody read it, announce it, stop the job, and wait two weeks before deleting. If one report uses it once a month, build it once a month and not every hour.
4. Q: When are materialized views worth it?
   A: If the same expensive result is read much more often than its source changes. Otherwise the upkeep costs more than it saves. Compare the refresh cost with the queries it replaces. The provider's history shows both.
5. Q: How do you estimate the cost of a migration to another warehouse?
   A: With our own workload, not with a benchmark. Take one typical day of queries, run it there, and compare the bill for the day including idle time, loads and storage. Add the cost of two systems running in parallel, and of the people who rewrite the code.
6. Q: Storage is cheap. Do you still care?
   A: Usually it's a small part. But look at hidden copies: old versions kept for time travel, tables that are rewritten each day with 90 days of history, forgotten test copies. And data that nobody needs is also a risk, not only a cost.

## Cards
- Q: [Method] First comparison when a warehouse bill is too high? | A: Billed hours against hours of real work.
- Q: [Trap] Queries become twice as fast and the bill stays the same. Why? | A: The warehouse never stops, so the saved time is idle time.
- Q: [Trap] A dashboard refreshes every 5 minutes, and the stop time is 10 minutes. Result? | A: The warehouse runs all day.
- Q: [Mechanism] When does a warehouse of twice the size cost the same? | A: When the query takes half the time.
- Q: [Trap] Price per byte scanned: does LIMIT 100 help? | A: Normally not. The columns are read before the limit applies.
- Q: [Decision] Queries wait in a queue. Bigger or more? | A: More clusters. A bigger one is for single queries that are slow or spill.
- Q: [Trade-off] What's the price of stopping a warehouse quickly? | A: Local caches are lost, and each start has a short wait and a minimum charge.
- Q: [Governance] Why tag queries? | A: To see the cost per team and purpose. Without that, nobody is responsible.
- Q: [Decision] When is a materialized view worth it? | A: When it's read much more often than its source changes.
- Q: [Metric] Better measure than the total bill? | A: Cost per unit of business, such as per order.

## References
- [Snowflake: warehouse considerations](https://docs.snowflake.com/en/user-guide/warehouses-considerations)
- [BigQuery: control costs](https://docs.cloud.google.com/bigquery/docs/best-practices-costs)
- [FinOps Foundation: framework](https://www.finops.org/framework/)
