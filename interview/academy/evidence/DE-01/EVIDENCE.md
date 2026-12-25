# DE-01: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Rows**: 12000000
- **Days**: 90
- **Files**: 90

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_plain_date | 0.17, 0.114, 0.138 | 0.14 | 0.0 | 0.0 | 0.0 / 0.0 |
| 2_function_on_date | 0.142, 0.099, 0.147 | 0.14 | 0.0 | 0.0 | 0.0 / 0.0 |
| 3_join_where_promo | 1.065, 0.558, 0.782 | 0.78 | 2.2 | 0.0 | 0.0 / 0.0 |
| 4_join_where_season_is_spring | 0.266, 0.163, 0.169 | 0.17 | 0.1 | 0.0 | 0.0 / 0.0 |
| 5_store_number | 0.392, 0.315, 0.337 | 0.34 | 0.9 | 0.0 | 0.0 / 0.0 |
| 6_store_as_text | 0.591, 0.38, 0.351 | 0.38 | 0.9 | 0.0 | 0.0 / 0.0 |
| 7_store_number_sort_lost_at_write | 0.227, 0.233, 0.224 | 0.23 | 0.6 | 0.0 | 0.0 / 0.0 |

## 1_plain_date

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 14 | 3 | 29 / 34 / 34 | 0.0 / 0.0 | 0 / 0 | 0.6 | 400,000 | 0.0 | 39 | 15 | 0.0 |
| 16 | 1 | 5 / 5 / 5 | 0.0 / 0.0 | 3 / 3 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 2_function_on_date

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 23 | 3 | 16 / 19 / 19 | 0.0 / 0.0 | 0 / 0 | 0.6 | 400,000 | 0.0 | 0 | 14 | 0.0 |
| 25 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 3 / 3 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 3_join_where_promo

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 34 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 0 / 0 | 0.0 | 90 | 0.0 | 0 | 4 | 0.0 |
| 35 | 5 | 547 / 570 / 570 | 0.0 / 0.0 | 0 / 0 | 17.7 | 12,000,000 | 0.0 | 212 | 1162 | 0.0 |
| 37 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 5 / 5 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 4_join_where_season_is_spring

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 46 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 0 / 0 | 0.0 | 90 | 0.0 | 0 | 3 | 0.0 |
| 47 | 3 | 30 / 46 / 46 | 0.0 / 0.0 | 0 / 0 | 0.6 | 400,000 | 0.0 | 15 | 76 | 0.0 |
| 49 | 1 | 4 / 4 / 4 | 0.0 / 0.0 | 3 / 3 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |

## 5_store_number

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 56 | 5 | 210 / 238 / 238 | 0.0 / 0.0 | 0 / 0 | 44.6 | 1,680,000 | 0.0 | 44 | 553 | 0.0 |
| 58 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 5 / 5 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 6_store_as_text

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 65 | 5 | 225 / 253 / 253 | 0.0 / 0.0 | 0 / 0 | 52.1 | 12,000,000 | 0.0 | 64 | 598 | 0.0 |
| 67 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 5 / 5 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 7_store_number_sort_lost_at_write

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 74 | 5 | 145 / 154 / 154 | 0.0 / 0.0 | 0 / 0 | 63.4 | 12,000,000 | 0.0 | 32 | 357 | 0.0 |
| 76 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 5 / 5 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
