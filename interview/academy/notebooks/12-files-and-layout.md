---
id: NB-12
title: Write files that are quick to read
kind: Spark
level: Senior to Staff
minutes: 55
covers: DE-01, DE-07, DE-12, SP-03
summary: Partition without thousands of small files, sort so that data can be skipped, replace one day, and compact safely.
---
Whoever writes the files decides how fast everybody else can read. The checks count files and rows that were read.
```python
(spark.range(200_000, numPartitions=8).select(
    F.col("id").alias("sale_id"), F.expr("date '2026-03-01' + cast(id % 10 as int)").alias("day"),
    (F.col("id") * 7919 % 1000).alias("customer_id"), (F.col("id") % 9 + 1).alias("qty"))
 .write.parquet(f"{FOLDER}/raw"))
raw = spark.read.parquet(f"{FOLDER}/raw")
```
```helpers
from pathlib import Path
import itertools, shutil
_n = itertools.count()
def new_path(): return f"{FOLDER}/t{next(_n)}"
def files(path): return len(list(Path(path).rglob("part-*.parquet")))
def saved(save, *args):
    path = new_path(); save(raw, path, *args); return path
```
## One file per day
Write `save_by_day(df, path)`. It stores the data partitioned by `day`, for queries on a single day. There are ten days, and there should be **ten files**.
```start
def save_by_day(df, path):
    raise NotImplementedError
```
```check
("all rows are there", lambda: spark.read.parquet(saved(save_by_day)).count(), 200_000),
("ten files", lambda: files(saved(save_by_day)), 10),
("a query for one day reads one file", lambda: metric(spark.read.parquet(saved(save_by_day)).where("day = date '2026-03-04'"), "numFiles"), 1),
```
### Hint
Each task writes its own file for every day it holds. How do you bring all rows of a day into one task?
### Solution
```python
def save_by_day(df, path):
    df.repartition("day").write.partitionBy("day").parquet(path)
```
If a single day is too large for one file, add a second column: `repartition("day", "bucket")`, or set `maxRecordsPerFile`.
### Trap
```python
def save_by_day(df, path):
    df.write.partitionBy("day").parquet(path)
```
Each task writes one file for every day it holds, so two tasks and ten days give 20 files here. With 200 tasks and 365 days, that would be 73,000. Opening them takes longer than reading them.
## Help the reader to skip
Most queries look for one customer. Write `save_for_customers(df, path)` in **at most 8 files**, without a folder per customer. A query for one customer should read fewer than 40,000 of the 200,000 rows.
```start
def save_for_customers(df, path):
    raise NotImplementedError
```
```check
("all rows are there", lambda: spark.read.parquet(saved(save_for_customers)).count(), 200_000),
("at most 8 files", lambda: files(saved(save_for_customers)), at_most(8)),
("rows read for one customer, fewer than 40,000", lambda: metric(spark.read.parquet(saved(save_for_customers)).where("customer_id = 500"), "numOutputRows"), at_most(39_999)),
("the query is still right", lambda: spark.read.parquet(saved(save_for_customers)).where("customer_id = 500").count(), 200),
```
### Hint
Parquet stores the smallest and largest value of each block. When is that useful? What do these values look like if the customers arrive at random?
### Solution
```python
def save_for_customers(df, path):
    df.repartitionByRange(8, "customer_id").sortWithinPartitions("customer_id").write.parquet(path)
```
Each file now holds its own range of customers, so most of it can be excluded by looking at the footer. Table formats call this clustering or sorting. It has to be kept up as new data arrives.
### Trap
```python
def save_for_customers(df, path):
    df.coalesce(8).write.parquet(path)
```
In every file, the smallest customer is near 0 and the largest near 999. The statistics exist, and they can't exclude anything.
## Replace one day
`path` holds a table partitioned by `day`. Write `replace_days(df, path)`: exactly the days contained in `df` are replaced, all others stay. A second run must change nothing.
```start
def replace_days(df, path):
    raise NotImplementedError
```
```check
("one day is new, nine are unchanged", lambda: after_replacing(replace_days, 1), (180_000, 5)),
("running it twice", lambda: after_replacing(replace_days, 2), (180_000, 5)),
```
```helpers
def after_replacing(replace_days, times):
    path = new_path()
    raw.repartition("day").write.partitionBy("day").parquet(path)
    fixed = raw.where("day = date '2026-03-04' and sale_id < 50")
    for _ in range(times): replace_days(fixed, path)
    table = spark.read.parquet(path)
    return table.where("day <> date '2026-03-04'").count(), table.where("day = date '2026-03-04'").count()
```
### Hint
There's an option called `partitionOverwriteMode`. Find out what `overwrite` does without it before you try it on real data.
### Solution
```python
def replace_days(df, path):
    df.write.mode("overwrite").option("partitionOverwriteMode", "dynamic").partitionBy("day").parquet(path)
```
Only the partitions that appear in `df` are replaced. Note the limit: a day that has *no* rows any more doesn't appear in `df`, so it isn't emptied. Table formats have clearer commands for this and also protect readers during the change.
### Trap
```python
def replace_days(df, path):
    df.write.mode("overwrite").partitionBy("day").parquet(path)
```
By default, `overwrite` deletes the entire table first. One day was corrected, and nine are gone. This has happened to many teams.
## Compact in place
A stream has left many small files in `path`. Write `compact(path, n)`: afterwards the folder has at most `n` files with the same rows. If writing fails, the old files must still be there.
```start
def compact(path, n):
    raise NotImplementedError
```
```check
("fewer files, same rows", lambda: compacted(compact), (True, 200_000, True)),
("a failure while writing loses nothing", lambda: compact_with_failure(compact), 200_000),
```
```helpers
def compacted(compact):
    path = new_path(); raw.repartition(40).write.parquet(path)
    compact(path, 4)
    table = spark.read.parquet(path)
    return files(path) <= 4, table.count(), same(table, raw)

def compact_with_failure(compact):
    from pyspark.sql.readwriter import DataFrameWriter
    path = new_path(); raw.repartition(40).write.parquet(path)
    original = DataFrameWriter.parquet
    def fail(self, target, *a, **k):
        original(self, target, *a, **k)
        for f in list(Path(target).rglob("part-*.parquet"))[1:]: f.unlink()      # only part of the output was written
        raise OSError("disk full")
    DataFrameWriter.parquet = fail
    try: compact(path, 4)
    except NotImplementedError: raise
    except Exception: pass
    finally: DataFrameWriter.parquet = original
    spark.catalog.clearCache()                     # a restarted job has no cache
    return spark.read.parquet(path).count()
```
### Hint
Write the new files next to the old ones, compare the number of rows, and only then swap the folders.
### Solution
```python
def compact(path, n):
    new, old = path + "_new", path + "_old"
    shutil.rmtree(new, ignore_errors=True)
    before = spark.read.parquet(path)
    before.coalesce(n).write.parquet(new)
    if spark.read.parquet(new).count() != before.count():
        raise ValueError("row count differs, nothing was changed")
    Path(path).rename(old); Path(new).rename(path)
    shutil.rmtree(old)
```
Between the two renames there's a short moment without a table, and object storage has no renaming of folders at all. That's the reason table formats exist: they swap a pointer, and a reader sees the old version or the new one.
### Trap
```python
def compact(path, n):
    rows = spark.read.parquet(path).cache()
    rows.count()
    rows.coalesce(n).write.mode("overwrite").parquet(path)
```
Without `cache`, Spark refuses to overwrite what it's reading. The cache seems to help, but the old files are deleted before the new ones are complete. If anything fails in between, the data is gone.
