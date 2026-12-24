# CASE-03: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Touches**: 1000000
- **Conversions**: 100000
- **Touches of the busiest user**: 50000
- **Conversions of the busiest user**: 1000
- **1_join_every_touch_then_rank: rows out of joins and generators**: SortMergeJoin=12,875,245
- **2_union_and_last_value: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_join_every_touch_then_rank | 15.344, 17.656, 17.251 | 17.25 | 18.5 | 21.3 | 0.0 / 0.0 |
| 2_union_and_last_value | 3.107, 1.162, 1.338 | 1.34 | 3.2 | 23.7 | 0.0 / 0.0 |

## 1_join_every_touch_then_rank

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 44 | 4 | 234 / 241 / 241 | 0.0 / 0.0 | 0 / 0 | 13.4 | 1,000,000 | 18.2 | 0 | 488 | 0.0 |
| 45 | 4 | 47 / 55 / 55 | 0.0 / 0.0 | 0 / 0 | 1.3 | 100,000 | 1.5 | 0 | 91 | 0.0 |
| 48 | 5 | 299 / 16393 / 16393 | 4.7 / 4.7 | 261,707 / 262,771 | 0.0 | 0 | 1.7 | 11 | 16992 | 0.0 |
| 52 | 1 | 178 / 178 / 178 | 1.7 / 1.7 | 100,000 / 100,000 | 0.0 | 0 | 0.0 | 20 | 124 | 0.0 |
| 57 | 1 | 24 / 24 / 24 | 0.0 / 0.0 | 7 / 7 | 0.0 | 0 | 0.0 | 0 | 8 | 0.0 |

## 2_union_and_last_value

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 70 | 8 | 206 / 336 / 336 | 0.0 / 0.0 | 0 / 0 | 14.8 | 1,100,000 | 23.7 | 84 | 608 | 0.0 |
| 72 | 5 | 476 / 525 / 525 | 5.7 / 5.7 | 261,707 / 262,771 | 0.0 | 0 | 0.0 | 0 | 1838 | 0.0 |
| 75 | 1 | 13 / 13 / 13 | 0.0 / 0.0 | 35 / 35 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |
