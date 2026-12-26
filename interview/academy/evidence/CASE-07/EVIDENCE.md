# CASE-07: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Patients**: 3000000
- **1_window_over_all_rows: rows out of joins and generators**: none
- **2_count_groups_then_join: rows out of joins and generators**: BroadcastHashJoin=585,968

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_window_over_all_rows | 2.57, 2.498, 2.614 | 2.57 | 8.3 | 216.6 | 0.0 / 0.0 |
| 2_count_groups_then_join | 2.415, 1.798, 1.757 | 1.80 | 5.0 | 21.9 | 0.0 / 0.0 |

## 1_window_over_all_rows

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 32 | 4 | 571 / 575 / 575 | 0.0 / 0.0 | 0 / 0 | 198.0 | 3,000,000 | 215.7 | 0 | 1913 | 0.0 |
| 34 | 4 | 1577 / 1788 / 1788 | 54.0 / 54.0 | 750,894 / 750,961 | 0.0 | 0 | 0.8 | 44 | 5986 | 0.0 |
| 37 | 1 | 32 / 32 / 32 | 0.8 / 0.8 | 12,000 / 12,000 | 0.0 | 0 | 0.0 | 0 | 22 | 0.0 |
| 41 | 1 | 19 / 19 / 19 | 0.0 / 0.0 | 1 / 1 | 0.0 | 0 | 0.0 | 1 | 8 | 0.0 |

## 2_count_groups_then_join

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 60 | 4 | 468 / 472 / 472 | 0.0 / 0.0 | 0 / 0 | 7.4 | 3,000,000 | 21.1 | 0 | 1352 | 0.0 |
| 62 | 7 | 87 / 206 / 206 | 2.6 / 5.3 | 202,548 / 404,715 | 0.0 | 0 | 0.0 | 0 | 619 | 0.0 |
| 63 | 4 | 687 / 731 / 731 | 0.0 / 0.0 | 0 / 0 | 198.1 | 3,000,000 | 0.8 | 134 | 2127 | 0.0 |
| 65 | 1 | 28 / 28 / 28 | 0.8 / 0.8 | 12,000 / 12,000 | 0.0 | 0 | 0.0 | 0 | 17 | 0.0 |
| 68 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 1 / 1 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |
