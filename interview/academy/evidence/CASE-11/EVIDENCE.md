# CASE-11: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Events**: 5000000
- **Players**: 200000
- **1_join_all_events_per_day_n: rows out of joins and generators**: BroadcastHashJoin=5,000,000; BroadcastNestedLoopJoin=699,144
- **2_one_bitmap_per_player: rows out of joins and generators**: BroadcastHashJoin=200,000; BroadcastNestedLoopJoin=1,800,000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_join_all_events_per_day_n | 1.446, 0.925, 0.912 | 0.93 | 1.9 | 5.9 | 0.0 / 0.0 |
| 2_one_bitmap_per_player | 1.398, 1.073, 0.86 | 1.07 | 2.3 | 11.0 | 0.0 / 0.0 |

## 1_join_all_events_per_day_n

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 28 | 4 | 8 / 8 / 8 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
| 29 | 4 | 50 / 51 / 51 | 0.0 / 0.0 | 0 / 0 | 0.9 | 200,000 | 0.0 | 36 | 38 | 0.0 |
| 30 | 4 | 342 / 386 / 386 | 0.0 / 0.0 | 0 / 0 | 26.5 | 5,000,000 | 5.9 | 0 | 1205 | 0.0 |
| 32 | 4 | 120 / 125 / 125 | 1.5 / 1.5 | 165,635 / 166,036 | 0.0 | 0 | 0.0 | 0 | 301 | 0.0 |
| 35 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 36 / 36 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 2_one_bitmap_per_player

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 52 | 4 | 17 / 22 / 22 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |
| 53 | 4 | 453 / 513 / 513 | 0.0 / 0.0 | 0 / 0 | 26.5 | 5,000,000 | 11.0 | 0 | 1471 | 0.0 |
| 54 | 4 | 34 / 39 / 39 | 0.0 / 0.0 | 0 / 0 | 0.9 | 200,000 | 0.0 | 0 | 36 | 0.0 |
| 56 | 8 | 79 / 94 / 94 | 1.4 / 1.4 | 99,891 / 100,190 | 0.0 | 0 | 0.0 | 0 | 306 | 0.0 |
| 59 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 72 / 72 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |
