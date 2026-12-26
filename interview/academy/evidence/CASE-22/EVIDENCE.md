# CASE-22: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Readings**: 500000
- **Sensors**: 5000
- **Minutes**: 10000
- **1_one_row_per_minute: rows out of joins and generators**: Generate=50,000,000; BroadcastHashJoin=50,000,000
- **2_time_until_the_next_reading: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_one_row_per_minute | 28.18, 27.908, 26.574 | 27.91 | 26.3 | 0.1 | 1888.0 / 235.5 |
| 2_time_until_the_next_reading | 1.175, 0.415, 0.259 | 0.41 | 0.5 | 6.1 | 0.0 / 0.0 |

## 1_one_row_per_minute

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 23 | 4 | 34 / 34 / 34 | 0.0 / 0.0 | 0 / 0 | 0.8 | 500,000 | 0.1 | 0 | 46 | 0.0 |
| 24 | 4 | 62 / 67 / 67 | 0.0 / 0.0 | 0 / 0 | 2.0 | 500,000 | 0.0 | 0 | 71 | 0.0 |
| 26 | 1 | 26109 / 26109 / 26109 | 0.1 / 0.1 | 20,000 / 20,000 | 0.0 | 0 | 0.0 | 207 | 25866 | 235.5 |
| 29 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 2_time_until_the_next_reading

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 42 | 4 | 56 / 57 / 57 | 0.0 / 0.0 | 0 / 0 | 2.0 | 500,000 | 6.1 | 0 | 123 | 0.0 |
| 44 | 4 | 79 / 87 / 87 | 1.6 / 1.6 | 127,000 / 127,600 | 0.0 | 0 | 0.0 | 0 | 233 | 0.0 |
| 47 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 40 / 40 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |
