# CASE-14: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Payments**: 6000000
- **Buckets**: 20000
- **Differences**: 3
- **1_full_join_of_everything: rows out of joins and generators**: SortMergeJoin=6,000,000
- **2_compare_buckets_first: rows out of joins and generators**: BroadcastHashJoin=854; SortMergeJoin=20,000; BroadcastHashJoin=856; SortMergeJoin=856
- **3_same_with_a_broadcast_hint: rows out of joins and generators**: BroadcastHashJoin=854; SortMergeJoin=20,000; BroadcastHashJoin=856; SortMergeJoin=856

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_full_join_of_everything | 1.828, 1.718, 1.753 | 1.75 | 5.8 | 120.6 | 0.0 / 0.0 |
| 2_compare_buckets_first | 3.66, 2.32, 1.969 | 2.32 | 6.7 | 124.3 | 0.0 / 0.0 |
| 3_same_with_a_broadcast_hint | 1.676, 1.258, 0.845 | 1.26 | 2.1 | 3.7 | 0.0 / 0.0 |

## 1_full_join_of_everything

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 17 | 4 | 413 / 475 / 475 | 0.0 / 0.0 | 0 / 0 | 48.9 | 5,999,998 | 60.3 | 40 | 1280 | 0.0 |
| 18 | 4 | 370 / 375 / 375 | 0.0 / 0.0 | 0 / 0 | 48.9 | 6,000,000 | 60.3 | 0 | 1231 | 0.0 |
| 21 | 4 | 761 / 769 / 769 | 30.2 / 30.2 | 2,999,962 / 3,002,596 | 0.0 | 0 | 0.0 | 24 | 2645 | 0.0 |

## 2_compare_buckets_first

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 62 | 4 | 330 / 335 / 335 | 0.0 / 0.0 | 0 / 0 | 48.9 | 6,000,000 | 1.9 | 120 | 793 | 0.0 |
| 63 | 4 | 379 / 389 / 389 | 0.0 / 0.0 | 0 / 0 | 48.9 | 6,000,000 | 60.3 | 0 | 1309 | 0.0 |
| 64 | 4 | 201 / 223 / 223 | 0.0 / 0.0 | 0 / 0 | 48.9 | 5,999,998 | 1.9 | 0 | 548 | 0.0 |
| 65 | 4 | 489 / 504 / 504 | 0.0 / 0.0 | 0 / 0 | 48.9 | 5,999,998 | 60.3 | 0 | 1528 | 0.0 |
| 68 | 2 | 69 / 69 / 69 | 2.3 / 2.3 | 100,448 / 100,448 | 0.0 | 0 | 0.0 | 0 | 70 | 0.0 |
| 72 | 1 | 4 / 4 / 4 | 0.0 / 0.0 | 3 / 3 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 74 | 4 | 187 / 196 / 196 | 15.1 / 15.1 | 1,500,000 / 1,500,000 | 0.0 | 0 | 0.0 | 0 | 681 | 0.0 |
| 76 | 4 | 185 / 192 / 192 | 15.1 / 15.1 | 1,500,000 / 1,500,000 | 0.0 | 0 | 0.0 | 0 | 639 | 0.0 |
| 81 | 1 | 13 / 13 / 13 | 0.0 / 0.0 | 1,710 / 1,710 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |

## 3_same_with_a_broadcast_hint

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 102 | 4 | 169 / 181 / 181 | 0.0 / 0.0 | 0 / 0 | 48.9 | 6,000,000 | 1.9 | 0 | 571 | 0.0 |
| 103 | 4 | 171 / 173 / 173 | 0.0 / 0.0 | 0 / 0 | 48.9 | 5,999,998 | 1.9 | 0 | 545 | 0.0 |
| 106 | 2 | 63 / 63 / 63 | 2.3 / 2.3 | 100,448 / 100,448 | 0.0 | 0 | 0.0 | 0 | 88 | 0.0 |
| 107 | 4 | 125 / 138 / 138 | 0.0 / 0.0 | 0 / 0 | 48.9 | 6,000,000 | 0.0 | 0 | 338 | 0.0 |
| 108 | 4 | 103 / 104 / 104 | 0.0 / 0.0 | 0 / 0 | 48.9 | 5,999,998 | 0.0 | 0 | 359 | 0.0 |
| 111 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 1,710 / 1,710 | 0.0 | 0 | 0.0 | 0 | 5 | 0.0 |
