"""SP-05 Lost parallelism. A 3M-row global ranking executed by one task, and redesigns that keep the requirement."""
from forensics import DATA, Forensics, session
from pyspark.sql import Window, functions as F

spark = session("SP-05", **{"spark.sql.shuffle.partitions": "16"})
N, p = 3_000_000, f"{DATA}/sp05_sales"
if not (DATA / "sp05_csv/_SUCCESS").exists():
    spark.range(0, N, 1, 8).select(F.col("id").alias("sale_id"), (F.col("id") % 5000).alias("store_id"),
        F.pmod(F.xxhash64("id"), F.lit(10**9)).alias("revenue"), F.sha2(F.col("id").cast("string"), 256).alias("note")).write.mode("overwrite").parquet(p)
    spark.read.parquet(p).coalesce(1).write.mode("overwrite").option("compression", "gzip").csv(f"{DATA}/sp05_gz")
    spark.read.parquet(p).coalesce(1).write.mode("overwrite").csv(f"{DATA}/sp05_csv")
src = lambda: spark.read.parquet(p)
O = (F.desc("revenue"), F.asc("sale_id"))
chk = lambda d: d.agg(F.count("*").alias("n"), F.sum(F.col("rn") * (F.col("sale_id") % 97)).alias("chk"))
def global_window(): return chk(src().withColumn("rn", F.row_number().over(Window.orderBy(*O))))
def distributed_rank():
    """Range-partition, rank inside each partition, add the row count of all preceding partitions."""
    r = src().repartitionByRange(16, *O).withColumn("pid", F.spark_partition_id())
    local = r.withColumn("lrn", F.row_number().over(Window.partitionBy("pid").orderBy(*O)))
    off = (r.groupBy("pid").count().withColumn("off", F.coalesce(F.sum("count").over(Window.orderBy("pid").rowsBetween(Window.unboundedPreceding, -1)), F.lit(0))).select("pid", "off"))
    return chk(local.join(F.broadcast(off), "pid").withColumn("rn", F.col("lrn") + F.col("off")))
def topn_window(): return src().withColumn("rn", F.row_number().over(Window.orderBy(*O))).where("rn <= 100").select("sale_id", "revenue")
def topn_limit(): return src().orderBy(*O).limit(100).select("sale_id", "revenue")
def global_agg(): return src().agg(F.count("*").alias("n"), F.sum("revenue").alias("s"))
heavy = lambda: src().groupBy("store_id").agg(F.sum(F.length(F.sha2("note", 512))).alias("x"))
sch = "sale_id long, store_id long, revenue long, note string"
csv = lambda d: spark.read.schema(sch).csv(f"{DATA}/{d}").agg(F.count("*").alias("n"), F.sum("revenue").alias("s"))
expensive = lambda d: d.withColumn("h", F.sha2(F.concat("note", "note"), 512)).where("h > '0'")
fx = Forensics(spark, "SP-05")
off = {"spark.sql.adaptive.enabled": "false"}
global_window().collect()
a = fx.run("1_global_row_number", global_window, conf=off); b = fx.run("2_distributed_rank", distributed_rank, conf=off)
c = fx.run("3_top100_via_window", topn_window, conf=off); d = fx.run("4_top100_via_order_limit", topn_limit, conf=off)
fx.run("5_global_aggregate", global_agg, conf=off)
e = fx.run("6_csv_gzip_one_file", lambda: csv("sp05_gz"), conf=off); f = fx.run("7_csv_plain_one_file", lambda: csv("sp05_csv"), conf={**off, "spark.sql.files.maxPartitionBytes": "32MB"})
fx.run("8_coalesce_1", lambda: expensive(src()).coalesce(1), conf=off, action="noop")
fx.run("9_repartition_1", lambda: expensive(src()).repartition(1), conf=off, action="noop")
assert a.result == b.result and c.result == d.result and e.result == f.result
fx.save({"Redesigns return the same answers (1=2, 3=4, 6=7)": True, "Rows": N})
