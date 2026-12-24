# DE-06: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Rows**: 6000000
- **Rows without a member**: 4200248
- **Rows of the hot account**: 4199806

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_left_join_null_keys | 7.312, 3.682, 3.108 | 3.68 | 10.0 | 409.1 | 0.0 / 0.0 |
| 2_null_keys_set_aside | 3.451, 2.7, 2.26 | 2.70 | 7.7 | 128.6 | 0.0 / 0.0 |
| 3_window_hot_account | 3.551, 2.738, 2.482 | 2.74 | 5.2 | 61.5 | 0.0 / 0.0 |
| 4_window_in_two_levels | 6.186, 3.965, 3.651 | 3.96 | 10.2 | 66.3 | 0.0 / 0.0 |

## 1_left_join_null_keys

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 21 | 4 | 58 / 63 / 63 | 0.0 / 0.0 | 0 / 0 | 0.8 | 200,000 | 1.6 | 0 | 93 | 0.0 |
| 22 | 4 | 1315 / 1318 / 1318 | 0.0 / 0.0 | 0 / 0 | 390.7 | 6,000,000 | 407.5 | 40 | 4354 | 0.0 |
| 25 | 7 | 724 / 892 / 892 | 72.1 / 72.2 | 1,089,473 / 1,091,207 | 0.0 | 0 | 0.0 | 48 | 4333 | 0.0 |
| 29 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 284 / 284 | 0.0 | 0 | 0.0 | 0 | 6 | 0.0 |

## 2_null_keys_set_aside

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 48 | 4 | 639 / 658 / 658 | 0.0 / 0.0 | 0 / 0 | 390.8 | 6,000,000 | 127.0 | 88 | 2171 | 0.0 |
| 49 | 4 | 56 / 64 / 64 | 0.0 / 0.0 | 0 / 0 | 0.8 | 200,000 | 1.6 | 0 | 91 | 0.0 |
| 52 | 9 | 624 / 717 / 717 | 7.9 / 32.3 | 123,387 / 501,973 | 390.8 | 6,000,000 | 0.0 | 56 | 4617 | 0.0 |
| 56 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 204 / 204 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 3_window_hot_account

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 69 | 4 | 437 / 438 / 438 | 0.0 / 0.0 | 0 / 0 | 36.9 | 6,000,000 | 61.5 | 0 | 1551 | 0.0 |
| 71 | 4 | 1052 / 1916 / 1916 | 14.3 / 39.8 | 1,122,932 / 4,305,016 | 0.0 | 0 | 0.0 | 0 | 3331 | 0.0 |
| 74 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 4_window_in_two_levels

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 99 | 4 | 528 / 541 / 541 | 0.0 / 0.0 | 0 / 0 | 37.0 | 6,000,000 | 59.6 | 0 | 1836 | 0.0 |
| 100 | 4 | 269 / 299 / 299 | 0.0 / 0.0 | 0 / 0 | 13.9 | 6,000,000 | 3.3 | 96 | 725 | 0.0 |
| 102 | 3 | 82 / 129 / 129 | 1.0 / 1.2 | 93,601 / 112,283 | 0.0 | 0 | 3.4 | 19 | 205 | 0.0 |
| 105 | 3 | 165 / 191 / 191 | 1.1 / 1.3 | 94,443 / 112,563 | 0.0 | 0 | 0.0 | 0 | 379 | 0.0 |
| 107 | 5 | 1515 / 1546 / 1546 | 12.9 / 14.7 | 1,290,348 / 1,527,240 | 0.0 | 0 | 0.0 | 0 | 6379 | 0.0 |
| 110 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 5 / 5 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
