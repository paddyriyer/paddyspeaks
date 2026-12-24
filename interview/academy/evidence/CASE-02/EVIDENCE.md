# CASE-02: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Subscriptions**: 400000
- **Months**: 36
- **1_range_join_to_month_spine: rows out of joins and generators**: Generate=36; BroadcastNestedLoopJoin=4,240,873
- **2_explode_only_the_active_months: rows out of joins and generators**: Generate=4,240,873

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_range_join_to_month_spine | 3.339, 3.099, 3.212 | 3.21 | 10.1 | 43.2 | 0.0 / 0.0 |
| 2_explode_only_the_active_months | 4.155, 3.048, 3.178 | 3.18 | 9.9 | 43.2 | 0.0 / 0.0 |

## 1_range_join_to_month_spine

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 22 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
| 23 | 4 | 1255 / 1400 / 1400 | 0.0 / 0.0 | 0 / 0 | 2.7 | 400,000 | 43.2 | 108 | 3747 | 0.0 |
| 25 | 4 | 1366 / 1393 / 1393 | 10.8 / 10.8 | 1,061,137 / 1,061,635 | 0.0 | 0 | 0.0 | 290 | 4090 | 0.0 |
| 28 | 1 | 18 / 18 / 18 | 0.0 / 0.0 | 144 / 144 | 0.0 | 0 | 0.0 | 0 | 8 | 0.0 |

## 2_explode_only_the_active_months

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 41 | 4 | 1424 / 1526 / 1526 | 0.0 / 0.0 | 0 / 0 | 2.7 | 400,000 | 43.2 | 189 | 4872 | 0.0 |
| 43 | 4 | 1029 / 1312 / 1312 | 10.8 / 10.8 | 1,061,137 / 1,061,635 | 0.0 | 0 | 0.0 | 123 | 3769 | 0.0 |
| 46 | 1 | 21 / 21 / 21 | 0.0 / 0.0 | 144 / 144 | 0.0 | 0 | 0.0 | 0 | 10 | 0.0 |
