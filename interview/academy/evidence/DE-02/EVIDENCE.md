# DE-02: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Leads**: 20000
- **People**: 60000
- **Pairs compared by the OR join**: 1200000000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_or_join | 10.402, 7.246, 7.489 | 7.49 | 26.3 | 0.0 | 0.0 / 0.0 |
| 2_union_of_two_equality_joins | 1.396, 0.591, 0.615 | 0.61 | 0.7 | 0.4 | 0.0 / 0.0 |

## 1_or_join

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 12 | 4 | 42 / 43 / 43 | 0.0 / 0.0 | 0 / 0 | 0.3 | 20,000 | 0.0 | 40 | 37 | 0.0 |
| 13 | 4 | 6979 / 7205 / 7205 | 0.0 / 0.0 | 0 / 0 | 0.7 | 60,000 | 0.0 | 0 | 25793 | 0.0 |
| 15 | 1 | 13 / 13 / 13 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 2_union_of_two_equality_joins

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 32 | 4 | 36 / 40 / 40 | 0.0 / 0.0 | 0 / 0 | 0.3 | 20,000 | 0.0 | 0 | 30 | 0.0 |
| 33 | 4 | 24 / 27 / 27 | 0.0 / 0.0 | 0 / 0 | 0.3 | 20,000 | 0.0 | 0 | 28 | 0.0 |
| 34 | 8 | 82 / 103 / 103 | 0.0 / 0.0 | 0 / 0 | 1.0 | 120,000 | 0.4 | 56 | 197 | 0.0 |
| 36 | 1 | 47 / 47 / 47 | 0.4 / 0.4 | 40,000 / 40,000 | 0.0 | 0 | 0.0 | 0 | 26 | 0.0 |
| 39 | 1 | 15 / 15 / 15 | 0.0 / 0.0 | 1 / 1 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
