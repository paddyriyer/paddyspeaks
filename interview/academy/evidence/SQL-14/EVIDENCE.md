# SQL-14: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Visits**: 400000
- **Ranges**: 20000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_range_only | 8.007, 9.303, 8.178 | 8.18 | 30.7 | 0.0 | 0.0 / 0.0 |
| 2_with_buckets | 0.686, 0.424, 0.288 | 0.42 | 0.2 | 0.0 | 0.0 / 0.0 |

## 1_range_only

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 14 | 1 | 18 / 18 / 18 | 0.0 / 0.0 | 0 / 0 | 0.3 | 20,000 | 0.0 | 0 | 11 | 0.0 |
| 15 | 4 | 7729 / 7968 / 7968 | 0.0 / 0.0 | 0 / 0 | 2.3 | 400,000 | 0.0 | 0 | 30473 | 0.0 |
| 17 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 2_with_buckets

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 26 | 1 | 23 / 23 / 23 | 0.0 / 0.0 | 0 / 0 | 0.3 | 20,000 | 0.0 | 0 | 11 | 0.0 |
| 27 | 4 | 48 / 50 / 50 | 0.0 / 0.0 | 0 / 0 | 2.3 | 400,000 | 0.0 | 0 | 96 | 0.0 |
| 29 | 1 | 13 / 13 / 13 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
