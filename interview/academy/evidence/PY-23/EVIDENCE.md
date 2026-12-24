# PY-23: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Rows**: 3000000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_python_udf | 1.533, 1.39, 1.402 | 1.40 | 4.6 | 0.0 | 0.0 / 0.0 |
| 2_pandas_udf | 1.205, 1.211, 1.21 | 1.21 | 3.8 | 0.0 | 0.0 / 0.0 |
| 3_built_in | 0.519, 0.462, 0.477 | 0.48 | 1.3 | 0.0 | 0.0 / 0.0 |

## 1_python_udf

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 16 | 4 | 1202 / 1212 / 1212 | 0.0 / 0.0 | 0 / 0 | 4.8 | 3,000,000 | 0.0 | 88 | 2521 | 0.0 |
| 18 | 1 | 26 / 26 / 26 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 8 | 0.0 |

## 2_pandas_udf

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 25 | 4 | 971 / 1088 / 1088 | 0.0 / 0.0 | 0 / 0 | 4.8 | 3,000,000 | 0.0 | 116 | 2387 | 0.0 |
| 27 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |

## 3_built_in

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 34 | 4 | 353 / 369 / 369 | 0.0 / 0.0 | 0 / 0 | 4.8 | 3,000,000 | 0.0 | 44 | 1166 | 0.0 |
| 36 | 1 | 10 / 10 / 10 | 0.0 / 0.0 | 200 / 200 | 0.0 | 0 | 0.0 | 0 | 4 | 0.0 |
