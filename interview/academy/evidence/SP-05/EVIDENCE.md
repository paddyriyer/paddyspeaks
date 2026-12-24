# SP-05: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Redesigns return the same answers (1=2, 3=4, 6=7)**: True
- **Rows**: 3000000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_global_row_number | 3.053, 3.089, 2.75 | 3.05 | 3.4 | 30.0 | 0.0 / 0.0 |
| 2_distributed_rank | 4.863, 3.25, 2.765 | 3.25 | 8.3 | 59.5 | 0.0 / 0.0 |
| 3_top100_via_window | 0.323, 0.215, 0.301 | 0.30 | 0.7 | 0.0 | 0.0 / 0.0 |
| 4_top100_via_order_limit | 0.302, 0.178, 0.194 | 0.19 | 0.5 | 0.0 | 0.0 / 0.0 |
| 5_global_aggregate | 0.246, 0.14, 0.108 | 0.14 | 0.1 | 0.0 | 0.0 / 0.0 |
| 6_csv_gzip_one_file | 3.996, 4.074, 4.175 | 4.07 | 4.0 | 0.0 | 0.0 / 0.0 |
| 7_csv_plain_one_file | 1.213, 0.944, 0.918 | 0.94 | 3.2 | 0.0 | 0.0 / 0.0 |
| 8_coalesce_1 | 5.902, 5.585, 5.219 | 5.58 | 5.2 | 0.0 | 0.0 / 0.0 |
| 9_repartition_1 | 3.522, 3.463, 3.265 | 3.46 | 9.6 | 578.8 | 0.0 / 0.0 |

## 1_global_row_number

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 10 | 1 | 19 / 19 / 19 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 11 | 4 | 290 / 296 / 296 | 0.0 / 0.0 | 0 / 0 | 29.3 | 3,000,000 | 30.0 | 116 | 630 | 0.0 |
| 12 | 1 | 2351 / 2351 / 2351 | 30.0 / 30.0 | 3,000,000 / 3,000,000 | 0.0 | 0 | 0.0 | 10 | 2307 | 0.0 |

## 2_distributed_rank

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 36 | 1 | 19 / 19 / 19 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 37 | 4 | 158 / 181 / 181 | 0.0 / 0.0 | 0 / 0 | 29.3 | 3,000,000 | 0.0 | 48 | 448 | 0.0 |
| 38 | 4 | 276 / 294 / 294 | 0.0 / 0.0 | 0 / 0 | 29.3 | 3,000,000 | 28.2 | 0 | 859 | 0.0 |
| 39 | 16 | 41 / 78 / 78 | 1.8 / 1.9 | 190,362 / 206,244 | 0.0 | 0 | 0.0 | 0 | 404 | 0.0 |
| 40 | 16 | 13 / 22 / 22 | 0.0 / 0.0 | 1 / 2 | 0.0 | 0 | 0.0 | 0 | 44 | 0.0 |
| 41 | 1 | 13 / 13 / 13 | 0.0 / 0.0 | 16 / 16 | 0.0 | 0 | 0.0 | 0 | 6 | 0.0 |
| 43 | 16 | 83 / 133 / 133 | 1.8 / 1.9 | 190,362 / 206,244 | 0.0 | 0 | 31.3 | 28 | 936 | 0.0 |
| 44 | 16 | 370 / 711 / 711 | 2.0 / 4.1 | 183,246 / 399,718 | 0.0 | 0 | 0.0 | 96 | 4177 | 0.0 |
| 45 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 16 / 16 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 3_top100_via_window

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 55 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 56 | 4 | 212 / 221 / 221 | 0.0 / 0.0 | 0 / 0 | 29.3 | 3,000,000 | 0.0 | 164 | 339 | 0.0 |
| 57 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 400 / 400 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |

## 4_top100_via_order_limit

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 65 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 66 | 4 | 137 / 147 / 147 | 0.0 / 0.0 | 0 / 0 | 29.3 | 3,000,000 | 0.0 | 72 | 317 | 0.0 |

## 5_global_aggregate

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 76 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 77 | 4 | 44 / 46 / 46 | 0.0 / 0.0 | 0 / 0 | 17.7 | 3,000,000 | 0.0 | 0 | 80 | 0.0 |
| 78 | 1 | 5 / 5 / 5 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |

## 6_csv_gzip_one_file

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 86 | 1 | 4046 / 4046 / 4046 | 0.0 / 0.0 | 0 / 0 | 139.2 | 3,000,000 | 0.0 | 25 | 3985 | 0.0 |
| 87 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 1 / 1 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 7_csv_plain_one_file

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 92 | 8 | 391 / 592 / 592 | 0.0 / 0.0 | 0 / 0 | 252.2 | 3,000,000 | 0.0 | 112 | 2706 | 0.0 |
| 93 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 8 / 8 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 8_coalesce_1

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 98 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 99 | 1 | 5179 / 5179 / 5179 | 0.0 / 0.0 | 0 / 0 | 223.6 | 3,000,000 | 0.0 | 38 | 5108 | 0.0 |

## 9_repartition_1

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 109 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 110 | 4 | 2173 / 2368 / 2368 | 0.0 / 0.0 | 0 / 0 | 223.6 | 3,000,000 | 578.8 | 84 | 8395 | 0.0 |
| 111 | 1 | 851 / 851 / 851 | 578.8 / 578.8 | 3,000,000 / 3,000,000 | 0.0 | 0 | 0.0 | 0 | 842 | 0.0 |
