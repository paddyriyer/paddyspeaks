# CASE-05: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Postings**: 1000000
- **Accounts**: 100000
- **Days**: 365
- **1_one_row_per_account_per_day: rows out of joins and generators**: Generate=33,235,149
- **2_intervals_split_at_month_end: rows out of joins and generators**: Generate=1,993,431

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_one_row_per_account_per_day | 1.577, 1.348, 1.119 | 1.35 | 3.0 | 25.1 | 0.0 / 0.0 |
| 2_intervals_split_at_month_end | 1.433, 0.971, 1.054 | 1.05 | 2.7 | 25.1 | 0.0 / 0.0 |

## 1_one_row_per_account_per_day

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 32 | 4 | 222 / 224 / 224 | 0.0 / 0.0 | 0 / 0 | 7.1 | 1,000,000 | 12.5 | 0 | 639 | 0.0 |
| 34 | 4 | 183 / 195 / 195 | 3.1 / 3.1 | 249,518 / 249,569 | 0.0 | 0 | 12.6 | 0 | 623 | 0.0 |
| 37 | 4 | 394 / 426 / 426 | 3.2 / 3.2 | 247,714 / 247,732 | 0.0 | 0 | 0.0 | 50 | 1304 | 0.0 |
| 41 | 1 | 17 / 17 / 17 | 0.0 / 0.0 | 48 / 48 | 0.0 | 0 | 0.0 | 0 | 6 | 0.0 |

## 2_intervals_split_at_month_end

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 62 | 4 | 201 / 202 / 202 | 0.0 / 0.0 | 0 / 0 | 7.1 | 1,000,000 | 12.5 | 0 | 624 | 0.0 |
| 64 | 4 | 203 / 213 / 213 | 3.1 / 3.1 | 249,518 / 249,569 | 0.0 | 0 | 12.6 | 0 | 688 | 0.0 |
| 67 | 4 | 317 / 402 / 402 | 3.2 / 3.2 | 247,714 / 247,732 | 0.0 | 0 | 0.0 | 18 | 1106 | 0.0 |
| 71 | 1 | 12 / 12 / 12 | 0.0 / 0.0 | 48 / 48 | 0.0 | 0 | 0.0 | 0 | 3 | 0.0 |
