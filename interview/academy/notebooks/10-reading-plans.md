---
id: NB-10
title: Make Spark do less
kind: Spark
level: Senior to Staff
minutes: 50
covers: DE-02, DE-04, DE-05, PY-23, SP-03
summary: Four correct jobs that work too hard. The checks read the executed plan, so a right result alone isn't enough.
---
The data is small and your laptop is enough. The checks look at the **plan** and count rows, because seconds on a small file mean nothing. Automatic broadcast joins are switched off here, as if the statistics were missing.
```python
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", -1)

(spark.range(200_000, numPartitions=8).select(
    F.col("id").alias("sale_id"), (F.col("id") * 7919 % 500).alias("product_id"),
    F.expr("date '2026-01-01' + cast(id % 50 as int)").alias("day"), (F.col("id") % 9 + 1).alias("qty"),
    F.expr("timestamp '2026-01-01 00:00:00' + make_interval(0,0,0,0,0,cast(id * 31 % 100000 as int))").alias("at"),
    F.repeat(F.md5(F.col("id").cast("string")), 5).alias("note"))
 .write.parquet(f"{FOLDER}/sales"))
(spark.range(500, numPartitions=1).select(
    F.col("id").alias("product_id"), F.concat(F.lit("category "), F.col("id") % 10).alias("category"),
    F.expr("case when id % 7 = 0 then null else concat('  Code-', id, ' ') end").alias("code"))
 .write.parquet(f"{FOLDER}/product"))
sales, product = spark.read.parquet(f"{FOLDER}/sales"), spark.read.parquet(f"{FOLDER}/product")
sales.show(3, truncate=20); product.show(3)
```
## One shuffle is enough
Return `category` and `qty` (the sum of all sales). Shuffle rows **once** and not three times. The product table has 500 rows.
```start
def by_category(sales, product):
    raise NotImplementedError
```
```check
("the right result", lambda: same(by_category(sales, product), sales.join(product, "product_id").groupBy("category").agg(F.sum("qty").alias("qty"))), True),
("number of shuffles, at most 1", lambda: shuffles(by_category(sales, product)), at_most(1)),
```
### Hint
Why must both sides of a sort-merge join be shuffled? Which side could be copied to everybody?
### Solution
```python
def by_category(sales, product):
    return sales.join(F.broadcast(product), "product_id").groupBy("category").agg(F.sum("qty").alias("qty"))
```
The small table goes to every task, so the sales stay where they are. Only the sums per category are shuffled. Say in an interview when this goes wrong: when "small" grows until it no longer fits into memory.
### Trap
```python
def by_category(sales, product):
    return sales.repartition("product_id").join(product, "product_id").groupBy("category").agg(F.sum("qty").alias("qty"))
```
Repartitioning first doesn't save a shuffle. It only does by hand what the join would have done anyway.
## Read only what you need
Return one row with `qty`: the sum of all sales on 5 January 2026. The filter must reach the Parquet reader, and the wide `note` column must not be read.
```start
def one_day(sales):
    raise NotImplementedError
```
```check
("the right result", lambda: [r.qty for r in one_day(sales).collect()], [19994]),
("the filter is pushed into the scan", lambda: "EqualTo(day" in plan(one_day(sales)) or "GreaterThanOrEqual(day" in plan(one_day(sales)), True),
("the note isn't read", lambda: "note" not in plan(one_day(sales)).split("ReadSchema")[-1].split("\n")[0], True),
```
### Hint
Look at `PushedFilters` in the plan. What happens to it if you put a function around the column?
### Solution
```python
def one_day(sales):
    return sales.where(F.col("day") == F.lit("2026-01-05").cast("date")).agg(F.sum("qty").alias("qty"))
```
The plain column is compared with a constant, so the reader can use minimum and maximum values to skip data. Spark removes the unused columns by itself.
### Trap
```python
def one_day(sales):
    return sales.where(F.date_format("day", "yyyy-MM-dd") == "2026-01-05").agg(F.sum("qty").alias("qty"))
```
The result is the same. But Parquet knows nothing about `date_format`, so every row is read and formatted before it can be thrown away.
## The latest sale of each product
Return `product_id`, `sale_id` and `qty` of the latest sale per product (`at`, then the higher `sale_id`). Shuffle **fewer than 20,000** of the 200,000 rows.
```start
def latest(sales):
    raise NotImplementedError
```
```check
("one row per product", lambda: latest(sales).count(), 500),
("the right rows", lambda: same(latest(sales), sales.withColumn("n", F.expr("row_number() over (partition by product_id order by at desc, sale_id desc)")).where("n = 1").select("product_id", "sale_id", "qty")), True),
("rows shuffled, fewer than 20,000", lambda: metric(latest(sales), "shuffleRecordsWritten"), at_most(19_999)),
```
### Hint
"The largest" can be calculated in parts: each task finds its own, and then only those compete. Which aggregate returns another column of the largest row? What if you give it several columns at once?
### Solution
```python
def latest(sales):
    return (sales.groupBy("product_id").agg(F.max_by(F.struct("sale_id", "qty"), F.struct("at", "sale_id")).alias("s"))
            .select("product_id", "s.sale_id", "s.qty"))
```
Each task sends at most one row per product. One `max_by` with structs keeps `sale_id` and `qty` from the same row, even if times are equal. Recent Spark versions can also shorten `row_number() = 1` in a similar way (`WindowGroupLimit`). Look for it in the plan and don't rely on it.
### Trap
```python
def latest(sales):
    w = Window.partitionBy("product_id")
    return (sales.withColumn("last", F.max(F.struct("at", "sale_id")).over(w))
            .where(F.struct("at", "sale_id") == F.col("last")).select("product_id", "sale_id", "qty"))
```
It's correct, and even handles ties. But a window over the whole group needs all its rows in one place, so every sale is shuffled and sorted to find 500.
## Without Python in the middle
Return `product_id` and `clean`: the code without surrounding spaces and in lower case. NULL stays NULL. No row may leave the JVM.
```start
def clean_codes(product):
    raise NotImplementedError
```
```check
("the right result", lambda: [r.clean for r in clean_codes(product).orderBy("product_id").limit(3).collect()], [None, "code-1", "code-2"]),
("all products are there", lambda: clean_codes(product).count(), 500),
("no Python in the plan", lambda: "EvalPython" in plan(clean_codes(product)), False),
```
### Hint
`F.trim` and `F.lower`. What do they do with NULL?
### Solution
```python
def clean_codes(product):
    return product.select("product_id", F.lower(F.trim("code")).alias("clean"))
```
Built-in functions run inside the generated code and pass NULL on. For logic that really needs Python, use a pandas or Arrow function, so that rows travel in blocks.
### Trap
```python
def clean_codes(product):
    tidy = F.udf(lambda s: s.strip().lower() if s is not None else None)
    return product.select("product_id", tidy("code").alias("clean"))
```
It's correct, even for NULL. But each row is packed, sent to a Python process and back, and the optimiser can't see inside the function.
