# CASE-13: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Transactions**: 1000000
- **Transactions of the busiest card**: 4000
- **1_self_join: rows out of joins and generators**: SortMergeJoin=9,268,481
- **2_range_window: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_self_join | 1.79, 1.512, 1.576 | 1.58 | 4.2 | 46.2 | 0.0 / 0.0 |
| 2_range_window | 1.771, 0.897, 0.916 | 0.92 | 2.2 | 15.7 | 0.0 / 0.0 |

## 1_self_join

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 44 | 4 | 151 / 157 / 157 | 0.0 / 0.0 | 0 / 0 | 12.5 | 1,000,000 | 13.8 | 0 | 338 | 0.0 |
| 45 | 4 | 180 / 192 / 192 | 0.0 / 0.0 | 0 / 0 | 16.5 | 1,000,000 | 19.8 | 0 | 445 | 0.0 |
| 48 | 5 | 520 / 679 / 679 | 8.4 / 8.4 | 496,722 / 499,514 | 0.0 | 0 | 12.6 | 0 | 1981 | 0.0 |
| 52 | 4 | 152 / 157 / 157 | 3.1 / 3.1 | 250,135 / 250,413 | 0.0 | 0 | 0.0 | 0 | 400 | 0.0 |
| 57 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 2_range_window

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 70 | 4 | 142 / 154 / 154 | 0.0 / 0.0 | 0 / 0 | 12.6 | 1,000,000 | 15.7 | 68 | 390 | 0.0 |
| 72 | 5 | 357 / 613 / 613 | 3.9 / 4.0 | 248,361 / 253,075 | 0.0 | 0 | 0.0 | 0 | 1384 | 0.0 |
| 75 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 5 / 5 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
