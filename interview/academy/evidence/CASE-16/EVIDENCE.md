# CASE-16: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Rows in the daily table**: 8803334
- **Rows in the table of changes**: 400000
- **1_daily_snapshots: rows out of joins and generators**: none
- **2_changes: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_daily_snapshots | 1.515, 1.44, 1.437 | 1.44 | 4.7 | 68.3 | 0.0 / 0.0 |
| 2_changes | 0.301, 0.278, 0.275 | 0.28 | 0.5 | 6.1 | 0.0 / 0.0 |

## 1_daily_snapshots

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 27 | 4 | 503 / 526 / 526 | 0.0 / 0.0 | 0 / 0 | 5.3 | 8,803,334 | 68.3 | 40 | 1617 | 0.0 |
| 29 | 6 | 443 / 670 / 670 | 8.7 / 17.0 | 1,116,194 / 2,194,498 | 0.0 | 0 | 0.0 | 80 | 2436 | 0.0 |
| 32 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 120 / 120 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 2_changes

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 45 | 4 | 49 / 57 / 57 | 0.0 / 0.0 | 0 / 0 | 3.7 | 400,000 | 6.1 | 0 | 118 | 0.0 |
| 47 | 4 | 99 / 100 / 100 | 1.5 / 1.5 | 100,328 / 100,332 | 0.0 | 0 | 0.0 | 0 | 178 | 0.0 |
| 50 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 80 / 80 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
