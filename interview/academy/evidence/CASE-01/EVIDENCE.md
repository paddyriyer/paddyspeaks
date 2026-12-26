# CASE-01: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Sales**: 4000000
- **1_union: rows out of joins and generators**: none
- **2_union_all: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_union | 3.35, 3.046, 3.339 | 3.34 | 11.2 | 304.2 | 0.0 / 0.0 |
| 2_union_all | 0.609, 0.314, 0.309 | 0.31 | 0.6 | 0.1 | 0.0 / 0.0 |

## 1_union

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 24 | 12 | 690 / 965 / 965 | 0.0 / 0.0 | 0 / 0 | 281.2 | 4,000,000 | 304.0 | 48 | 6320 | 0.0 |
| 26 | 8 | 536 / 720 / 720 | 38.0 / 38.0 | 499,909 / 500,517 | 0.0 | 0 | 0.1 | 28 | 3846 | 0.0 |
| 29 | 1 | 16 / 16 / 16 | 0.1 / 0.1 | 8,760 / 8,760 | 0.0 | 0 | 0.0 | 0 | 9 | 0.0 |

## 2_union_all

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 36 | 12 | 54 / 99 / 99 | 0.0 / 0.0 | 0 / 0 | 13.0 | 4,000,000 | 0.1 | 0 | 363 | 0.0 |
| 38 | 1 | 10 / 10 / 10 | 0.1 / 0.1 | 4,380 / 4,380 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |
