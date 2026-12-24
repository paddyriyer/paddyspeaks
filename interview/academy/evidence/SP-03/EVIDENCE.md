# SP-03: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **All seven queries return identical results**: True
- **Rows**: 6000000
- **Daily partitions**: 90
- **1_timestamp_only — files, size of selected files, partitions, scan output rows**: ('90', '481.2 MiB', '90', '6,000,000')
- **2_function_on_timestamp — files, size of selected files, partitions, scan output rows**: ('90', '481.2 MiB', '90', '6,000,000')
- **3_with_partition_predicate — files, size of selected files, partitions, scan output rows**: ('1', '5.3 MiB', '1', '66,536')
- **4_join_boolean_filter_no_dpp — files, size of selected files, partitions, scan output rows**: ('90', '481.2 MiB', '90', '6,000,000')
- **5_join_equality_filter_dpp — files, size of selected files, partitions, scan output rows**: ('1', '5.3 MiB', '1', '66,536')
- **6_dpp_disabled — files, size of selected files, partitions, scan output rows**: ('90', '481.2 MiB', '90', '6,000,000')
- **7_timestamp_only_int64 — files, size of selected files, partitions, scan output rows**: ('90', '479.6 MiB', '90', '66,536')

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_timestamp_only | 0.618, 0.53, 0.489, 0.49, 0.447 | 0.49 | 1.0 | 0.0 | 0.0 / 0.0 |
| 2_function_on_timestamp | 0.892, 0.925, 0.696, 0.85, 0.652 | 0.85 | 1.7 | 0.0 | 0.0 / 0.0 |
| 3_with_partition_predicate | 0.155, 0.134, 0.144, 0.162, 0.151 | 0.15 | 0.0 | 0.0 | 0.0 / 0.0 |
| 4_join_boolean_filter_no_dpp | 1.147, 0.503, 0.517, 0.542, 0.453 | 0.52 | 1.0 | 0.0 | 0.0 / 0.0 |
| 5_join_equality_filter_dpp | 0.254, 0.229, 0.218, 0.218, 0.238 | 0.23 | 0.0 | 0.0 | 0.0 / 0.0 |
| 6_dpp_disabled | 0.562, 0.508, 0.424, 0.712, 0.499 | 0.51 | 1.2 | 0.0 | 0.0 / 0.0 |
| 7_timestamp_only_int64 | 0.21, 0.217, 0.183, 0.19, 0.216 | 0.21 | 0.3 | 0.0 | 0.0 / 0.0 |

## 1_timestamp_only

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 25 | 7 | 156 / 215 / 215 | 0.0 / 0.0 | 0 / 0 | 80.0 | 6,000,000 | 0.0 | 68 | 619 | 0.0 |
| 27 | 1 | 18 / 18 / 18 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 8 | 0.0 |

## 2_function_on_timestamp

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 40 | 7 | 268 / 351 / 351 | 0.0 / 0.0 | 0 / 0 | 80.0 | 6,000,000 | 0.0 | 107 | 1254 | 0.0 |
| 42 | 1 | 15 / 15 / 15 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 3_with_partition_predicate

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 55 | 2 | 34 / 34 / 34 | 0.0 / 0.0 | 0 / 0 | 0.9 | 66,536 | 0.0 | 0 | 27 | 0.0 |
| 57 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 4_join_boolean_filter_no_dpp

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 74 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 0 / 0 | 0.0 | 90 | 0.0 | 0 | 3 | 0.0 |
| 75 | 7 | 161 / 234 / 234 | 0.0 / 0.0 | 0 / 0 | 40.2 | 6,000,000 | 0.0 | 0 | 768 | 0.0 |
| 77 | 1 | 11 / 11 / 11 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |

## 5_join_equality_filter_dpp

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 94 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 0 / 0 | 0.0 | 90 | 0.0 | 0 | 6 | 0.0 |
| 95 | 2 | 35 / 35 / 35 | 0.0 / 0.0 | 0 / 0 | 0.5 | 66,536 | 0.0 | 0 | 34 | 0.0 |
| 97 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 6_dpp_disabled

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 114 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 0 / 0 | 0.0 | 90 | 0.0 | 0 | 3 | 0.0 |
| 115 | 7 | 178 / 229 / 229 | 0.0 / 0.0 | 0 / 0 | 40.2 | 6,000,000 | 0.0 | 40 | 1004 | 0.0 |
| 117 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 7_timestamp_only_int64

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 130 | 7 | 55 / 69 / 69 | 0.0 / 0.0 | 0 / 0 | 1.7 | 66,536 | 0.0 | 0 | 169 | 0.0 |
| 132 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
