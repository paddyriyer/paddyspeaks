# CASE-20: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Ledger lines**: 5000000
- **Budget rows**: 4800
- **1_join_lines_then_remove_copies: rows out of joins and generators**: BroadcastHashJoin=5,000,000
- **2_same_grain_first: rows out of joins and generators**: BroadcastHashJoin=4,800

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_join_lines_then_remove_copies | 2.814, 2.451, 2.684 | 2.68 | 7.7 | 99.0 | 0.0 / 0.0 |
| 2_same_grain_first | 0.625, 0.406, 0.35 | 0.41 | 0.5 | 0.2 | 0.0 / 0.0 |

## 1_join_lines_then_remove_copies

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 25 | 4 | 19 / 20 / 20 | 0.0 / 0.0 | 0 / 0 | 0.0 | 4,800 | 0.0 | 0 | 21 | 0.0 |
| 26 | 4 | 852 / 862 / 862 | 0.0 / 0.0 | 0 / 0 | 49.0 | 5,000,000 | 99.0 | 0 | 3204 | 0.0 |
| 28 | 7 | 593 / 1009 / 1009 | 12.2 / 23.7 | 616,168 / 1,201,587 | 0.0 | 0 | 0.0 | 52 | 4144 | 0.0 |
| 31 | 1 | 15 / 15 / 15 | 0.0 / 0.0 | 2,314 / 2,314 | 0.0 | 0 | 0.0 | 0 | 7 | 0.0 |

## 2_same_grain_first

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 46 | 4 | 150 / 151 / 151 | 0.0 / 0.0 | 0 / 0 | 29.6 | 5,000,000 | 0.2 | 0 | 267 | 0.0 |
| 47 | 4 | 12 / 17 / 17 | 0.0 / 0.0 | 0 / 0 | 0.0 | 4,800 | 0.0 | 0 | 18 | 0.0 |
| 49 | 1 | 20 / 20 / 20 | 0.2 / 0.2 | 19,200 / 19,200 | 0.0 | 0 | 0.0 | 0 | 14 | 0.0 |
| 52 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 400 / 400 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
