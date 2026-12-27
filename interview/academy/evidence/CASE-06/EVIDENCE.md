# CASE-06: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Events**: 1000000
- **Claims**: 200000
- **Valuation months**: 84
- **1_latest_event_per_claim_and_date: rows out of joins and generators**: Generate=84; BroadcastNestedLoopJoin=50,501,478
- **2_changes_then_running_total: rows out of joins and generators**: Generate=84; BroadcastNestedLoopJoin=420

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_latest_event_per_claim_and_date | 15.882, 15.266, 14.751 | 15.27 | 52.8 | 341.0 | 5329.0 / 377.0 |
| 2_changes_then_running_total | 1.849, 0.821, 0.683 | 0.82 | 1.2 | 13.9 | 0.0 / 0.0 |

## 1_latest_event_per_claim_and_date

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 23 | 1 | 4 / 4 / 4 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 24 | 4 | 10283 / 10590 / 10590 | 0.0 / 0.0 | 0 / 0 | 6.4 | 1,000,000 | 341.0 | 291 | 36005 | 377.0 |
| 26 | 8 | 1914 / 2034 / 2034 | 42.6 / 42.7 | 5,099,952 / 5,104,992 | 0.0 | 0 | 0.0 | 36 | 14727 | 0.0 |
| 29 | 1 | 14 / 14 / 14 | 0.0 / 0.0 | 2,400 / 2,400 | 0.0 | 0 | 0.0 | 0 | 6 | 0.0 |

## 2_changes_then_running_total

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 52 | 1 | 8 / 8 / 8 | 0.0 / 0.0 | 0 / 0 | 0.0 | 0 | 0.0 | 0 | 1 | 0.0 |
| 53 | 4 | 159 / 182 / 182 | 0.0 / 0.0 | 0 / 0 | 6.4 | 1,000,000 | 13.9 | 48 | 355 | 0.0 |
| 55 | 8 | 130 / 162 / 162 | 3.5 / 3.5 | 249,525 / 250,290 | 0.0 | 5 | 0.0 | 52 | 376 | 0.0 |
| 58 | 1 | 17 / 17 / 17 | 0.0 / 0.0 | 820 / 820 | 0.0 | 0 | 0.0 | 0 | 7 | 0.0 |
| 62 | 1 | 17 / 17 / 17 | 0.0 / 0.0 | 420 / 420 | 0.0 | 0 | 0.0 | 0 | 8 | 0.0 |
