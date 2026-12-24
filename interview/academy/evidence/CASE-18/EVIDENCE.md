# CASE-18: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Plays**: 800000
- **Profiles**: 100000
- **1_one_row_per_minute: rows out of joins and generators**: Generate=36,380,530
- **2_merge_intervals: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_one_row_per_minute | 18.661, 19.007, 19.191 | 19.01 | 72.0 | 218.7 | 5376.0 / 392.7 |
| 2_merge_intervals | 2.274, 1.097, 0.95 | 1.10 | 2.3 | 11.9 | 0.0 / 0.0 |

## 1_one_row_per_minute

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 20 | 4 | 9277 / 9431 / 9431 | 0.0 / 0.0 | 0 / 0 | 6.2 | 800,000 | 218.7 | 319 | 34162 | 188.2 |
| 22 | 4 | 8773 / 9507 / 9507 | 54.7 / 54.7 | 9,084,269 / 9,087,721 | 0.0 | 0 | 0.0 | 230 | 33407 | 204.5 |
| 25 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 2_merge_intervals

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 38 | 4 | 150 / 182 / 182 | 0.0 / 0.0 | 0 / 0 | 6.2 | 800,000 | 11.9 | 0 | 401 | 0.0 |
| 40 | 6 | 362 / 473 / 473 | 1.5 / 3.0 | 101,540 / 199,968 | 0.0 | 0 | 0.0 | 0 | 1510 | 0.0 |
| 43 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 6 / 6 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
