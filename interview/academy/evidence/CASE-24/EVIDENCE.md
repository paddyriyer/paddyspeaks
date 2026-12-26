# CASE-24: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Hits**: 1000000
- **Questions**: 20000
- **Text of one chunk, characters**: 1949
- **1_text_joined_first: rows out of joins and generators**: BroadcastHashJoin=1,000,000
- **2_text_joined_last: rows out of joins and generators**: BroadcastHashJoin=60,000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_text_joined_first | 2.706, 2.365, 2.362 | 2.37 | 6.7 | 429.7 | 0.0 / 0.0 |
| 2_text_joined_last | 1.037, 0.858, 0.535 | 0.86 | 1.1 | 0.8 | 0.0 / 0.0 |

## 1_text_joined_first

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 25 | 4 | 89 / 94 / 94 | 0.0 / 0.0 | 0 / 0 | 10.0 | 1,000,000 | 0.0 | 0 | 151 | 0.0 |
| 26 | 4 | 1221 / 1303 / 1303 | 0.0 / 0.0 | 0 / 0 | 94.1 | 50,000 | 429.7 | 64 | 4412 | 0.0 |
| 28 | 8 | 216 / 284 / 284 | 54.1 / 54.7 | 30,240 / 30,528 | 0.0 | 0 | 0.0 | 56 | 1338 | 0.0 |
| 31 | 1 | 5 / 5 / 5 | 0.0 / 0.0 | 8 / 8 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 2_text_joined_last

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 44 | 4 | 95 / 121 / 121 | 0.0 / 0.0 | 0 / 0 | 10.0 | 1,000,000 | 0.8 | 0 | 327 | 0.0 |
| 46 | 1 | 42 / 42 / 42 | 0.8 / 0.8 | 60,000 / 60,000 | 0.0 | 0 | 0.0 | 0 | 35 | 0.0 |
| 47 | 4 | 180 / 189 / 189 | 0.0 / 0.0 | 0 / 0 | 94.1 | 50,000 | 0.0 | 0 | 655 | 0.0 |
| 49 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
