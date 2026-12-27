# CASE-21: measured evidence

Classification: **EXECUTED**. Spark 4.3.0, Java 21.0.13.1, `local[4]`, driver heap 6g. Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.

- **Results identical**: True
- **Lines**: 6000000
- **Lines without a tag**: 3600000
- **1_untagged_lines_in_the_join: rows out of joins and generators**: SortMergeJoin(skew=true)=6,000,000
- **2_untagged_lines_around_the_join: rows out of joins and generators**: SortMergeJoin=2,400,000

| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |
|---|---|---:|---:|---:|---:|
| 1_untagged_lines_in_the_join | 2.851, 2.709, 2.755 | 2.75 | 9.6 | 413.1 | 0.0 / 0.0 |
| 2_untagged_lines_around_the_join | 2.875, 2.062, 2.064 | 2.06 | 6.5 | 173.1 | 0.0 / 0.0 |

## 1_untagged_lines_in_the_join

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 29 | 4 | 1285 / 1320 / 1320 | 0.0 / 0.0 | 0 / 0 | 399.6 | 6,000,000 | 409.9 | 44 | 4118 | 0.0 |
| 30 | 4 | 45 / 47 / 47 | 0.0 / 0.0 | 0 / 0 | 1.9 | 400,000 | 3.2 | 0 | 119 | 0.0 |
| 33 | 8 | 660 / 769 / 769 | 65.6 / 65.7 | 1,023,931 / 1,024,557 | 0.0 | 0 | 0.0 | 172 | 3849 | 0.0 |
| 37 | 1 | 19 / 19 / 19 | 0.0 / 0.0 | 324 / 324 | 0.0 | 0 | 0.0 | 0 | 11 | 0.0 |

## 2_untagged_lines_around_the_join

| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |
|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 56 | 4 | 658 / 806 / 806 | 0.0 / 0.0 | 0 / 0 | 399.7 | 6,000,000 | 169.9 | 56 | 2103 | 0.0 |
| 57 | 4 | 63 / 95 / 95 | 0.0 / 0.0 | 0 / 0 | 1.9 | 400,000 | 3.2 | 0 | 126 | 0.0 |
| 60 | 10 | 436 / 567 / 567 | 21.7 / 43.2 | 350,393 / 698,654 | 399.7 | 6,000,000 | 0.0 | 112 | 3246 | 0.0 |
| 64 | 1 | 18 / 18 / 18 | 0.0 / 0.0 | 244 / 244 | 0.0 | 0 | 0.0 | 0 | 10 | 0.0 |
