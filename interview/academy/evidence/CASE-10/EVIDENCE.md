# CASE-10: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Movements**: 12000000
- **Months**: 36
- **Items**: 100000
- **1_all_movements: rows out of joins and generators**: none
- **2_closing_stock_plus_this_month: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_all_movements | 0.83, 0.698, 0.714 | 0.71 | 2.0 | 4.0 | 0.0 / 0.0 |
| 2_closing_stock_plus_this_month | 0.459, 0.28, 0.23 | 0.28 | 0.2 | 1.9 | 0.0 / 0.0 |

## 1_all_movements

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 27 | 4 | 444 / 564 / 564 | 0.0 / 0.0 | 0 / 0 | 60.8 | 12,000,000 | 4.0 | 28 | 1560 | 0.0 |
| 29 | 4 | 32 / 40 / 40 | 1.0 / 1.0 | 100,328 / 100,332 | 0.0 | 0 | 0.0 | 0 | 93 | 0.0 |
| 32 | 1 | 5 / 5 / 5 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |

## 2_closing_stock_plus_this_month

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 45 | 2 | 73 / 73 / 73 | 0.0 / 0.0 | 0 / 0 | 2.3 | 433,333 | 1.9 | 0 | 105 | 0.0 |
| 47 | 2 | 32 / 32 / 32 | 1.0 / 1.0 | 98,322 / 98,322 | 0.0 | 0 | 0.0 | 0 | 49 | 0.0 |
| 50 | 1 | 5 / 5 / 5 | 0.0 / 0.0 | 2 / 2 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
