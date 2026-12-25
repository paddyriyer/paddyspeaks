# DE-04: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Clicks**: 12000000
- **Pages**: 60000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_collect_then_sum | 3.373, 2.139, 2.013 | 2.14 | 7.1 | 42.7 | 0.0 / 0.0 |
| 2_sum | 0.957, 0.586, 0.716 | 0.72 | 1.9 | 4.1 | 0.0 / 0.0 |
| 3_join_then_group | 3.455, 3.151, 2.829 | 3.15 | 8.4 | 112.7 | 0.0 / 0.0 |
| 4_group_then_join | 0.921, 0.74, 0.619 | 0.74 | 1.5 | 4.7 | 0.0 / 0.0 |
| 5_carry_the_session | 4.363, 4.026, 3.95 | 4.03 | 14.7 | 847.9 | 0.0 / 0.0 |
| 6_only_what_is_used | 1.327, 1.457, 1.231 | 1.33 | 4.0 | 112.2 | 0.0 / 0.0 |

## 1_collect_then_sum

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 23 | 8 | 773 / 850 / 850 | 0.0 / 0.0 | 0 / 0 | 60.0 | 12,000,000 | 42.7 | 68 | 5514 | 0.0 |
| 25 | 5 | 278 / 326 / 326 | 10.7 / 10.7 | 119,808 / 119,968 | 0.0 | 0 | 0.0 | 44 | 897 | 0.0 |
| 28 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 5 / 5 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 2_sum

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 41 | 8 | 224 / 365 / 365 | 0.0 / 0.0 | 0 / 0 | 60.0 | 12,000,000 | 4.1 | 156 | 1190 | 0.0 |
| 43 | 4 | 50 / 64 / 64 | 1.0 / 1.0 | 120,032 / 120,968 | 0.0 | 0 | 0.0 | 0 | 126 | 0.0 |
| 46 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |

## 3_join_then_group

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 65 | 8 | 420 / 465 / 465 | 0.0 / 0.0 | 0 / 0 | 60.2 | 12,000,000 | 112.2 | 30 | 2993 | 0.0 |
| 66 | 2 | 60 / 60 / 60 | 0.0 / 0.0 | 0 / 0 | 0.3 | 60,000 | 0.5 | 30 | 30 | 0.0 |
| 69 | 5 | 1019 / 1239 / 1239 | 21.3 / 27.9 | 2,277,103 / 2,984,111 | 0.0 | 0 | 0.0 | 0 | 4917 | 0.0 |
| 73 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 4_group_then_join

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 92 | 2 | 37 / 37 / 37 | 0.0 / 0.0 | 0 / 0 | 0.3 | 60,000 | 0.5 | 0 | 32 | 0.0 |
| 93 | 8 | 163 / 274 / 274 | 0.0 / 0.0 | 0 / 0 | 60.2 | 12,000,000 | 4.1 | 0 | 1047 | 0.0 |
| 96 | 4 | 54 / 60 / 60 | 1.2 / 1.2 | 135,036 / 136,089 | 0.0 | 0 | 0.0 | 0 | 159 | 0.0 |
| 100 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 160 / 160 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 5_carry_the_session

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 113 | 8 | 1209 / 1309 / 1309 | 0.0 / 0.0 | 0 / 0 | 821.6 | 12,000,000 | 847.9 | 76 | 8794 | 0.0 |
| 115 | 16 | 347 / 390 / 390 | 53.0 / 54.6 | 750,017 / 772,966 | 0.0 | 0 | 0.0 | 0 | 5365 | 0.0 |
| 118 | 1 | 4 / 4 / 4 | 0.0 / 0.0 | 16 / 16 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |

## 6_only_what_is_used

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 131 | 8 | 384 / 405 / 405 | 0.0 / 0.0 | 0 / 0 | 60.0 | 12,000,000 | 112.2 | 0 | 2664 | 0.0 |
| 133 | 16 | 90 / 99 / 99 | 7.0 / 7.2 | 750,017 / 772,966 | 0.0 | 0 | 0.0 | 0 | 1241 | 0.0 |
| 136 | 1 | 5 / 5 / 5 | 0.0 / 0.0 | 16 / 16 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
