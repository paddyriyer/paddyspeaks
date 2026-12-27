# CASE-15: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Records**: 1000000
- **Records with the shared address**: 4000
- **1_all_pairs: rows out of joins and generators**: SortMergeJoin=19,573,820
- **2_everyone_to_the_first: rows out of joins and generators**: BroadcastHashJoin=1,000,000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_all_pairs | 2.104, 1.727, 1.512 | 1.73 | 4.0 | 33.6 | 0.0 / 0.0 |
| 2_everyone_to_the_first | 2.256, 1.507, 1.328 | 1.51 | 2.8 | 14.0 | 0.0 / 0.0 |

## 1_all_pairs

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 47 | 4 | 144 / 145 / 145 | 0.0 / 0.0 | 0 / 0 | 10.7 | 1,000,000 | 13.0 | 0 | 318 | 0.0 |
| 49 | 6 | 486 / 816 / 816 | 3.3 / 6.5 | 254,946 / 498,530 | 0.0 | 0 | 10.7 | 48 | 2407 | 0.0 |
| 52 | 6 | 96 / 156 / 156 | 1.3 / 2.7 | 125,210 / 250,336 | 0.0 | 0 | 10.0 | 0 | 517 | 0.0 |
| 56 | 6 | 63 / 76 / 76 | 1.3 / 2.4 | 103,186 / 191,689 | 0.0 | 0 | 0.0 | 0 | 186 | 0.0 |
| 61 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 6 / 6 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |

## 2_everyone_to_the_first

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 84 | 4 | 162 / 168 / 168 | 0.0 / 0.0 | 0 / 0 | 6.8 | 1,000,000 | 0.0 | 0 | 132 | 0.0 |
| 85 | 4 | 387 / 421 / 421 | 0.0 / 0.0 | 0 / 0 | 10.7 | 1,000,000 | 9.6 | 129 | 803 | 0.0 |
| 87 | 5 | 233 / 318 / 318 | 2.4 / 2.4 | 182,969 / 183,878 | 0.0 | 0 | 4.4 | 60 | 878 | 0.0 |
| 90 | 4 | 39 / 47 / 47 | 1.1 / 1.1 | 90,761 / 91,109 | 0.0 | 0 | 0.0 | 0 | 103 | 0.0 |
| 94 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
