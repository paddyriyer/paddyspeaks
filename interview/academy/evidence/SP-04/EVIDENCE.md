# SP-04: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Expected (sales, refunds, qty)**: ('100000000.00', '20000000.00', '2000000')
- **Predicted fan-out multiplier**: 2 x 2 x 1.01 = 4.04
- **1_wrong_fanout returns**: ('404000000.00', '40400000.00', '4040000')
- **2_wrong_but_all_broadcast_dim returns**: ('404000000.00', '40400000.00', '4040000')
- **3_sum_distinct returns**: ('100.00', '10.00', '1')
- **4_correct_preaggregated returns**: ('100000000.00', '20000000.00', '2000000')
- **5_correct_union_all returns**: ('100000000.00', '20000000.00', '2000000')
- **1_wrong_fanout join output rows**: BroadcastHashJoin=2,000,000; BroadcastHashJoin=4,000,000; BroadcastHashJoin=4,040,000
- **2_wrong_but_all_broadcast_dim join output rows**: BroadcastHashJoin=2,000,000; BroadcastHashJoin=4,000,000; BroadcastHashJoin=4,040,000
- **3_sum_distinct join output rows**: BroadcastHashJoin=2,000,000; BroadcastHashJoin=4,000,000; BroadcastHashJoin=4,040,000
- **4_correct_preaggregated join output rows**: BroadcastHashJoin=1,000,000; BroadcastHashJoin=1,000,000; BroadcastHashJoin=1,000,000
- **5_correct_union_all join output rows**: 

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_wrong_fanout | 1.505, 1.491, 1.416 | 1.49 | 1.9 | 0.0 | 0.0 / 0.0 |
| 2_wrong_but_all_broadcast_dim | 1.361, 1.307, 1.218 | 1.31 | 1.4 | 0.0 | 0.0 / 0.0 |
| 3_sum_distinct | 2.105, 1.327, 1.518 | 1.52 | 2.4 | 0.0 | 0.0 / 0.0 |
| 4_correct_preaggregated | 3.433, 2.268, 2.214 | 2.27 | 6.0 | 9.9 | 0.0 / 0.0 |
| 5_correct_union_all | 0.609, 0.284, 0.263 | 0.28 | 0.5 | 0.0 | 0.0 / 0.0 |

## 1_wrong_fanout

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 22 | 4 | 166 / 176 / 176 | 0.0 / 0.0 | 0 / 0 | 5.6 | 1,000,000 | 0.0 | 0 | 198 | 0.0 |
| 23 | 4 | 155 / 162 / 162 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 0.0 | 32 | 202 | 0.0 |
| 24 | 4 | 23 / 33 / 33 | 0.0 / 0.0 | 0 / 0 | 0.1 | 20,000 | 0.0 | 0 | 24 | 0.0 |
| 25 | 4 | 296 / 314 / 314 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 0.0 | 32 | 964 | 0.0 |
| 27 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 2_wrong_but_all_broadcast_dim

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 40 | 4 | 132 / 141 / 141 | 0.0 / 0.0 | 0 / 0 | 5.6 | 1,000,000 | 0.0 | 0 | 144 | 0.0 |
| 41 | 4 | 133 / 138 / 138 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 0.0 | 0 | 208 | 0.0 |
| 42 | 4 | 19 / 22 / 22 | 0.0 / 0.0 | 0 / 0 | 0.1 | 20,000 | 0.0 | 0 | 26 | 0.0 |
| 43 | 4 | 182 / 192 / 192 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 0.0 | 0 | 627 | 0.0 |
| 45 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 3_sum_distinct

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 64 | 4 | 104 / 115 / 115 | 0.0 / 0.0 | 0 / 0 | 5.6 | 1,000,000 | 0.0 | 0 | 137 | 0.0 |
| 65 | 4 | 24 / 27 / 27 | 0.0 / 0.0 | 0 / 0 | 0.1 | 20,000 | 0.0 | 0 | 22 | 0.0 |
| 66 | 4 | 107 / 110 / 110 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 0.0 | 0 | 194 | 0.0 |
| 67 | 4 | 505 / 531 / 531 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 0.0 | 112 | 1616 | 0.0 |
| 69 | 1 | 21 / 21 / 21 | 0.0 / 0.0 | 12 / 12 | 0.0 | 0 | 0.0 | 0 | 8 | 0.0 |
| 72 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 1 / 1 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 4_correct_preaggregated

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 97 | 4 | 199 / 252 / 252 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 4.9 | 0 | 544 | 0.0 |
| 98 | 4 | 414 / 424 / 424 | 0.0 / 0.0 | 0 / 0 | 6.9 | 2,000,000 | 4.9 | 84 | 994 | 0.0 |
| 99 | 4 | 31 / 37 / 37 | 0.0 / 0.0 | 0 / 0 | 0.1 | 20,000 | 0.1 | 0 | 37 | 0.0 |
| 101 | 4 | 414 / 459 / 459 | 1.2 / 1.2 | 250,135 / 250,413 | 0.0 | 0 | 0.0 | 125 | 655 | 0.0 |
| 103 | 1 | 155 / 155 / 155 | 0.1 / 0.1 | 20,000 / 20,000 | 0.0 | 0 | 0.0 | 24 | 47 | 0.0 |
| 105 | 4 | 356 / 370 / 370 | 1.2 / 1.2 | 250,135 / 250,413 | 0.0 | 0 | 0.0 | 2 | 799 | 0.0 |
| 106 | 4 | 259 / 264 / 264 | 0.0 / 0.0 | 0 / 0 | 5.6 | 1,000,000 | 0.0 | 0 | 692 | 0.0 |
| 108 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |

## 5_correct_union_all

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 115 | 12 | 50 / 92 / 92 | 0.0 / 0.0 | 0 / 0 | 0.1 | 5,000,000 | 0.0 | 60 | 294 | 0.0 |
| 117 | 1 | 6 / 6 / 6 | 0.0 / 0.0 | 12 / 12 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
