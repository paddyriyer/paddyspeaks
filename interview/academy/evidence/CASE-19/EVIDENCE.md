# CASE-19: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Bookings**: 1000000
- **1_explode_then_window: rows out of joins and generators**: Generate=2,500,000
- **2_total_inside_the_row: rows out of joins and generators**: Generate=2,500,000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_explode_then_window | 0.935, 0.888, 0.882 | 0.89 | 2.2 | 34.0 | 0.0 / 0.0 |
| 2_total_inside_the_row | 0.542, 0.311, 0.288 | 0.31 | 0.6 | 0.0 | 0.0 / 0.0 |

## 1_explode_then_window

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 20 | 4 | 269 / 281 / 281 | 0.0 / 0.0 | 0 / 0 | 14.6 | 1,000,000 | 34.0 | 32 | 707 | 0.0 |
| 22 | 6 | 240 / 321 / 321 | 4.3 / 8.5 | 313,147 / 624,711 | 0.0 | 0 | 0.0 | 49 | 884 | 0.0 |
| 25 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 3,000 / 3,000 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |

## 2_total_inside_the_row

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 32 | 4 | 154 / 161 / 161 | 0.0 / 0.0 | 0 / 0 | 10.7 | 1,000,000 | 0.0 | 44 | 442 | 0.0 |
| 34 | 1 | 20 / 20 / 20 | 0.0 / 0.0 | 2,000 / 2,000 | 0.0 | 0 | 0.0 | 0 | 6 | 0.0 |
