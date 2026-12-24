# DE-07: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Rows**: 3000000
- **Days**: 90
- **Files written**: {'partitionBy only': 360, 'repartition by day first': 90}

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_coalesce_1 | 21.037, 19.154, 19.157 | 19.16 | 19.1 | 0.0 | 0.0 / 0.0 |
| 2_repartition_1 | 6.527, 6.963, 6.761 | 6.76 | 22.9 | 26.3 | 0.0 / 0.0 |

## 1_coalesce_1

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 9 | 1 | 19075 / 19075 / 19075 | 0.0 / 0.0 | 0 / 0 | 16.8 | 3,000,000 | 0.0 | 66 | 18882 | 0.0 |

## 2_repartition_1

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 16 | 4 | 5543 / 5599 / 5599 | 0.0 / 0.0 | 0 / 0 | 16.8 | 3,000,000 | 26.3 | 308 | 21042 | 0.0 |
| 18 | 1 | 1046 / 1046 / 1046 | 26.3 / 26.3 | 3,000,000 / 3,000,000 | 0.0 | 0 | 0.0 | 4 | 1020 | 0.0 |
