# CASE-17: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Invoices**: 400000
- **Suppliers**: 400
- **1_same_supplier_then_compare: rows out of joins and generators**: BroadcastHashJoin=71
- **2_possible_amounts_as_a_key: rows out of joins and generators**: Generate=1,200,000; BroadcastHashJoin=71

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_same_supplier_then_compare | 7.628, 7.628, 7.541 | 7.63 | 27.8 | 0.0 | 0.0 / 0.0 |
| 2_possible_amounts_as_a_key | 1.559, 1.126, 1.043 | 1.13 | 0.5 | 0.0 | 0.0 / 0.0 |

## 1_same_supplier_then_compare

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 14 | 4 | 80 / 83 / 83 | 0.0 / 0.0 | 0 / 0 | 4.4 | 400,000 | 0.0 | 20 | 91 | 0.0 |
| 15 | 4 | 7020 / 7134 / 7134 | 0.0 / 0.0 | 0 / 0 | 4.4 | 400,000 | 0.0 | 9 | 27435 | 0.0 |
| 17 | 1 | 19 / 19 / 19 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |

## 2_possible_amounts_as_a_key

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 26 | 4 | 115 / 121 / 121 | 0.0 / 0.0 | 0 / 0 | 4.4 | 400,000 | 0.0 | 27 | 197 | 0.0 |
| 27 | 4 | 81 / 87 / 87 | 0.0 / 0.0 | 0 / 0 | 4.4 | 400,000 | 0.0 | 0 | 192 | 0.0 |
| 29 | 1 | 7 / 7 / 7 | 0.0 / 0.0 | 4 / 4 | 0.0 | 0 | 0.0 | 0 | 2 | 0.0 |
