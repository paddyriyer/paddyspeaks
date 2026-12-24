# SP-02: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 1g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **All variants return identical results**: True
- **Rows**: 1500000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_partitions_4 | 3.861, 3.64, 3.609 | 3.64 | 13.2 | 551.4 | 400.0 / 362.2 |
| 2_partitions_16 | 3.168, 3.063, 2.997 | 3.06 | 10.8 | 551.5 | 0.0 / 0.0 |
| 3_partitions_64 | 3.527, 3.34, 3.138 | 3.34 | 11.2 | 551.9 | 0.0 / 0.0 |
| 4_partitions_2000 | 9.212, 7.184, 7.046 | 7.18 | 17.6 | 556.3 | 0.0 / 0.0 |
| 5_aqe_from_200 | 3.834, 3.796, 3.841 | 3.83 | 12.4 | 552.6 | 0.0 / 0.0 |
| 6_reduce_width_before_shuffle | 2.108, 2.039, 2.034 | 2.04 | 6.9 | 24.2 | 0.0 / 0.0 |

## 1_partitions_4

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 15 | 1 | 21 / 21 / 21 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
| 16 | 8 | 799 / 891 / 891 | 0.0 / 0.0 | 0 / 0 | 579.0 | 1,500,000 | 551.4 | 660 | 3833 | 0.0 |
| 17 | 4 | 1909 / 1924 / 1924 | 138.0 / 138.1 | 375,523 / 375,696 | 0.0 | 0 | 0.0 | 92 | 6413 | 362.2 |
| 18 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 2_partitions_16

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 30 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 31 | 8 | 642 / 713 / 713 | 0.0 / 0.0 | 0 / 0 | 579.0 | 1,500,000 | 551.5 | 164 | 3902 | 0.0 |
| 32 | 16 | 376 / 525 / 525 | 34.5 / 35.0 | 93,825 / 95,110 | 0.0 | 0 | 0.0 | 112 | 5066 | 0.0 |
| 33 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 16 / 16 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 3_partitions_64

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 45 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 46 | 8 | 599 / 831 / 831 | 0.0 / 0.0 | 0 / 0 | 579.0 | 1,500,000 | 551.9 | 152 | 4644 | 0.0 |
| 47 | 64 | 99 / 139 / 172 | 8.6 / 9.0 | 23,427 / 24,371 | 0.0 | 0 | 0.0 | 96 | 5247 | 0.0 |
| 48 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 64 / 64 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 4_partitions_2000

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 60 | 1 | 13 / 13 / 13 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 61 | 8 | 680 / 771 / 771 | 0.0 / 0.0 | 0 / 0 | 579.0 | 1,500,000 | 556.2 | 423 | 4142 | 0.0 |
| 62 | 2000 | 10 / 23 / 52 | 0.3 / 0.4 | 748 / 1,038 | 0.0 | 0 | 0.1 | 1245 | 8903 | 0.0 |
| 63 | 1 | 36 / 36 / 36 | 0.1 / 0.1 | 2,000 / 2,000 | 0.0 | 0 | 0.0 | 0 | 31 | 0.0 |

## 5_aqe_from_200

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 81 | 1 | 16 / 16 / 16 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 82 | 8 | 842 / 961 / 961 | 0.0 / 0.0 | 0 / 0 | 579.0 | 1,500,000 | 552.6 | 832 | 4704 | 0.0 |
| 84 | 10 | 652 / 701 / 701 | 60.7 / 61.0 | 164,779 / 165,634 | 0.0 | 0 | 0.0 | 192 | 5279 | 0.0 |
| 87 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 10 / 10 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |

## 6_reduce_width_before_shuffle

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 99 | 1 | 13 / 13 / 13 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 100 | 8 | 682 / 895 / 895 | 0.0 / 0.0 | 0 / 0 | 579.0 | 1,500,000 | 24.2 | 760 | 3985 | 0.0 |
| 101 | 4 | 411 / 539 / 539 | 6.1 / 6.1 | 375,523 / 375,696 | 0.0 | 0 | 0.0 | 40 | 1592 | 0.0 |
| 102 | 1 | 5 / 5 / 5 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
