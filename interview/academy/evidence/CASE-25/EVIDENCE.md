# CASE-25: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Rows**: 3000000
- **1_function_copied_as_python: rows out of joins and generators**: none
- **2_written_as_sql: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_function_copied_as_python | 1.41, 1.215, 1.14 | 1.22 | 3.8 | 0.0 | 0.0 / 0.0 |
| 2_written_as_sql | 0.538, 0.302, 0.334 | 0.33 | 0.8 | 0.0 | 0.0 / 0.0 |

## 1_function_copied_as_python

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 11 | 4 | 960 / 980 / 980 | 0.0 / 0.0 | 0 / 0 | 13.6 | 3,000,000 | 0.0 | 68 | 2080 | 0.0 |
| 13 | 1 | 16 / 16 / 16 | 0.0 / 0.0 | 16 / 16 | 0.0 | 0 | 0.0 | 0 | 6 | 0.0 |

## 2_written_as_sql

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 20 | 4 | 195 / 198 / 198 | 0.0 / 0.0 | 0 / 0 | 13.6 | 3,000,000 | 0.0 | 48 | 568 | 0.0 |
| 22 | 1 | 25 / 25 / 25 | 0.0 / 0.0 | 16 / 16 | 0.0 | 0 | 0.0 | 0 | 7 | 0.0 |
