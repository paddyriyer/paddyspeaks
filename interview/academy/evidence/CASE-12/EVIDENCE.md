# CASE-12: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Events**: 3000000
- **Devices**: 60005
- **1_join_all_earlier_logins: rows out of joins and generators**: BroadcastHashJoin=17,226,570
- **2_last_value_in_order: rows out of joins and generators**: none

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_join_all_earlier_logins | 2.67, 2.229, 2.582 | 2.58 | 7.0 | 93.2 | 0.0 / 0.0 |
| 2_last_value_in_order | 2.826, 1.559, 1.413 | 1.56 | 3.6 | 34.0 | 0.0 / 0.0 |

## 1_join_all_earlier_logins

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 56 | 4 | 263 / 268 / 268 | 0.0 / 0.0 | 0 / 0 | 35.6 | 3,000,000 | 41.0 | 0 | 804 | 0.0 |
| 57 | 4 | 77 / 86 / 86 | 0.0 / 0.0 | 0 / 0 | 25.8 | 3,000,000 | 4.1 | 0 | 202 | 0.0 |
| 59 | 4 | 68 / 77 / 77 | 1.0 / 1.0 | 75,306 / 75,329 | 0.0 | 0 | 0.0 | 0 | 66 | 0.0 |
| 61 | 4 | 911 / 1111 / 1111 | 10.2 / 10.2 | 750,000 / 750,000 | 0.0 | 0 | 40.9 | 0 | 3481 | 0.0 |
| 64 | 4 | 541 / 585 / 585 | 10.2 / 10.2 | 750,002 / 750,819 | 0.0 | 0 | 7.1 | 0 | 1917 | 0.0 |
| 68 | 4 | 61 / 62 / 62 | 1.8 / 1.8 | 178,878 / 178,890 | 0.0 | 0 | 0.0 | 0 | 142 | 0.0 |
| 73 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 2_last_value_in_order

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 94 | 4 | 231 / 233 / 233 | 0.0 / 0.0 | 0 / 0 | 25.7 | 3,000,000 | 31.0 | 0 | 725 | 0.0 |
| 96 | 6 | 398 / 656 / 656 | 3.9 / 7.8 | 378,443 / 753,806 | 0.0 | 0 | 3.0 | 0 | 2628 | 0.0 |
| 99 | 2 | 67 / 67 / 67 | 1.9 / 1.9 | 178,118 / 178,118 | 0.0 | 0 | 0.0 | 0 | 93 | 0.0 |
| 103 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 2 / 2 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
