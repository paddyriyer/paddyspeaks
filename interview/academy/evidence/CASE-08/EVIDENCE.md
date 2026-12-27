# CASE-08: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Scans**: 4980000
- **Parcels**: 1000000
- **1_one_join_per_milestone: rows out of joins and generators**: SortMergeJoin=1,000,000; SortMergeJoin=1,000,000; SortMergeJoin=1,000,000
- **2_one_pass: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_one_join_per_milestone | 2.675, 1.793, 1.629 | 1.79 | 4.5 | 34.7 | 0.0 / 0.0 |
| 2_one_pass | 1.011, 0.615, 0.609 | 0.61 | 1.6 | 20.8 | 0.0 / 0.0 |

## 1_one_join_per_milestone

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 47 | 4 | 217 / 217 / 217 | 0.0 / 0.0 | 0 / 0 | 30.0 | 4,980,000 | 8.9 | 48 | 509 | 0.0 |
| 48 | 4 | 164 / 168 / 168 | 0.0 / 0.0 | 0 / 0 | 30.1 | 4,980,000 | 8.7 | 0 | 495 | 0.0 |
| 49 | 4 | 150 / 159 / 159 | 0.0 / 0.0 | 0 / 0 | 30.1 | 4,980,000 | 8.5 | 0 | 489 | 0.0 |
| 50 | 4 | 200 / 204 / 204 | 0.0 / 0.0 | 0 / 0 | 30.1 | 4,980,000 | 8.6 | 60 | 486 | 0.0 |
| 55 | 6 | 341 / 506 / 506 | 4.3 / 8.7 | 498,484 / 994,108 | 0.0 | 0 | 0.0 | 20 | 1573 | 0.0 |
| 61 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 6 / 6 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 2_one_pass

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 74 | 4 | 254 / 263 / 263 | 0.0 / 0.0 | 0 / 0 | 29.7 | 4,980,000 | 20.8 | 48 | 865 | 0.0 |
| 76 | 6 | 128 / 185 / 185 | 2.6 / 5.2 | 125,249 / 250,135 | 0.0 | 0 | 0.0 | 116 | 375 | 0.0 |
| 79 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 6 / 6 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
