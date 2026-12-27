# CASE-04: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Items**: 4000000
- **Copies of each row in the first query**: 4
- **1_three_distinct_counts: rows out of joins and generators**: none
- **2_orders_first: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_three_distinct_counts | 3.111, 2.763, 2.87 | 2.87 | 10.4 | 95.2 | 0.0 / 0.0 |
| 2_orders_first | 2.312, 1.585, 1.242 | 1.58 | 4.0 | 71.2 | 0.0 / 0.0 |

## 1_three_distinct_counts

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 20 | 4 | 1697 / 1705 / 1705 | 0.0 / 0.0 | 0 / 0 | 71.0 | 4,000,000 | 95.2 | 36 | 6454 | 0.0 |
| 22 | 4 | 958 / 1007 / 1007 | 23.8 / 23.8 | 1,920,332 / 1,921,541 | 0.0 | 0 | 0.0 | 0 | 3582 | 0.0 |
| 25 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 48 / 48 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 2_orders_first

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 46 | 4 | 568 / 587 / 587 | 0.0 / 0.0 | 0 / 0 | 55.6 | 4,000,000 | 57.3 | 0 | 2063 | 0.0 |
| 48 | 4 | 401 / 409 / 409 | 14.3 / 14.4 | 632,775 / 633,715 | 0.0 | 0 | 14.0 | 0 | 1402 | 0.0 |
| 51 | 4 | 97 / 98 / 98 | 3.5 / 3.5 | 181,811 / 183,208 | 0.0 | 0 | 0.0 | 0 | 232 | 0.0 |
| 55 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 48 / 48 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
