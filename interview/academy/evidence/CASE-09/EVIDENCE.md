# CASE-09: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Tests**: 5000000
- **Units**: 1000000
- **1_two_row_numbers: rows out of joins and generators**: SortMergeJoin=1,000,000
- **2_min_by_and_max_by: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_two_row_numbers | 1.708, 1.566, 1.481 | 1.57 | 4.2 | 19.8 | 0.0 / 0.0 |
| 2_min_by_and_max_by | 1.181, 0.786, 0.632 | 0.79 | 1.6 | 13.4 | 0.0 / 0.0 |

## 1_two_row_numbers

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 29 | 4 | 417 / 453 / 453 | 0.0 / 0.0 | 0 / 0 | 10.5 | 5,000,000 | 9.9 | 110 | 1006 | 0.0 |
| 30 | 4 | 305 / 404 / 404 | 0.0 / 0.0 | 0 / 0 | 10.5 | 5,000,000 | 9.9 | 18 | 976 | 0.0 |
| 33 | 7 | 239 / 300 / 300 | 2.5 / 4.9 | 249,994 / 499,254 | 0.0 | 0 | 0.0 | 90 | 1053 | 0.0 |
| 37 | 1 | 26 / 26 / 26 | 0.0 / 0.0 | 280 / 280 | 0.0 | 0 | 0.0 | 0 | 6 | 0.0 |

## 2_min_by_and_max_by

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 50 | 4 | 282 / 332 / 332 | 0.0 / 0.0 | 0 / 0 | 10.5 | 5,000,000 | 13.4 | 80 | 918 | 0.0 |
| 52 | 4 | 134 / 166 / 166 | 3.3 / 3.4 | 250,039 / 250,431 | 0.0 | 0 | 0.0 | 0 | 480 | 0.0 |
| 55 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 160 / 160 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
