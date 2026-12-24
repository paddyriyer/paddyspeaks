# DE-05: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Fact rows**: 12000000
- **Dimension rows**: 300000
- **Dimension MB on disk**: 1.2

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_sort_merge | 3.233, 2.533, 2.748 | 2.75 | 9.0 | 113.9 | 0.0 / 0.0 |
| 2_shuffled_hash | 1.91, 1.759, 1.557 | 1.76 | 5.2 | 113.9 | 0.0 / 0.0 |
| 3_broadcast_hash | 1.155, 1.061, 0.835 | 1.06 | 2.1 | 0.0 | 0.0 / 0.0 |
| 4_no_hint_defaults | 0.938, 0.778, 0.782 | 0.78 | 1.9 | 0.0 | 0.0 / 0.0 |

## 1_sort_merge

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 63 | 4 | 54 / 57 / 57 | 0.0 / 0.0 | 0 / 0 | 1.2 | 300,000 | 2.4 | 0 | 93 | 0.0 |
| 64 | 4 | 803 / 860 / 860 | 0.0 / 0.0 | 0 / 0 | 56.1 | 12,000,000 | 111.4 | 0 | 2986 | 0.0 |
| 67 | 4 | 1464 / 1697 / 1697 | 28.5 / 28.5 | 3,078,840 / 3,079,545 | 0.0 | 0 | 0.0 | 0 | 5537 | 0.0 |
| 71 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 2_shuffled_hash

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 90 | 4 | 48 / 54 / 54 | 0.0 / 0.0 | 0 / 0 | 1.2 | 300,000 | 2.4 | 0 | 91 | 0.0 |
| 91 | 4 | 663 / 704 / 704 | 0.0 / 0.0 | 0 / 0 | 56.1 | 12,000,000 | 111.4 | 0 | 2511 | 0.0 |
| 94 | 4 | 619 / 677 / 677 | 28.5 / 28.5 | 3,078,840 / 3,079,545 | 0.0 | 0 | 0.0 | 0 | 2375 | 0.0 |
| 98 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 3_broadcast_hash

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 107 | 4 | 26 / 31 / 31 | 0.0 / 0.0 | 0 / 0 | 1.2 | 300,000 | 0.0 | 0 | 44 | 0.0 |
| 108 | 4 | 523 / 529 / 529 | 0.0 / 0.0 | 0 / 0 | 56.1 | 12,000,000 | 0.0 | 0 | 1901 | 0.0 |
| 110 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 4_no_hint_defaults

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 119 | 4 | 23 / 25 / 25 | 0.0 / 0.0 | 0 / 0 | 1.2 | 300,000 | 0.0 | 0 | 39 | 0.0 |
| 120 | 4 | 478 / 507 / 507 | 0.0 / 0.0 | 0 / 0 | 56.1 | 12,000,000 | 0.0 | 0 | 1817 | 0.0 |
| 122 | 1 | 9 / 9 / 9 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
