"""SP-02 Widespread spill. 1.5M wide rows (384-character payload), 1 GB driver heap, 4 concurrent tasks, evenly distributed keys."""
from forensics import DATA, Forensics, session
from pyspark.sql import Window, functions as F

spark = session("SP-02", memory="1g", **{"spark.sql.parquet.enableVectorizedReader": "true"})
N, p = 1_500_000, f"{DATA}/sp02_wide"
if not (DATA / "sp02_wide/_SUCCESS").exists():
    s = lambda i: F.sha2(F.concat_ws("-", "id", F.lit(i)), 512)
    spark.range(0, N, 1, 8).select("id", F.pmod(F.xxhash64("id"), F.lit(200_000)).alias("account_id"),
        F.pmod(F.xxhash64("id", F.lit(5)), F.lit(10**9)).alias("event_seq"),
        F.concat(s(1), s(2), s(3)).alias("payload")).write.mode("overwrite").parquet(p)
def build(early=False):
    """Total payload carried by events that follow a gap. lag() cannot be limited per key, so every row is shuffled and sorted."""
    w = Window.partitionBy("account_id").orderBy("event_seq", "id")
    size = F.length("payload").alias("payload") if early else F.col("payload")
    d = spark.read.parquet(p).select("id", "account_id", "event_seq", size).withColumn("prev", F.lag("event_seq").over(w))
    d = d.where("prev is null or event_seq - prev > 1000")
    return d.agg(F.count("*").alias("n"), F.sum("event_seq").alias("seq"), F.sum("payload" if early else F.length("payload")).alias("len"))
off = {"spark.sql.adaptive.enabled": "false"}
fx = Forensics(spark, "SP-02")
build().collect()
rs = [fx.run(f"{i}_partitions_{n}", build, conf=off | {"spark.sql.shuffle.partitions": str(n)}) for i, n in enumerate((4, 16, 64, 2000), 1)]
rs.append(fx.run("5_aqe_from_200", build, conf={"spark.sql.adaptive.enabled": "true", "spark.sql.shuffle.partitions": "200"}))
rs.append(fx.run("6_reduce_width_before_shuffle", lambda: build(True), conf=off | {"spark.sql.shuffle.partitions": "4"}))
assert all(r.result == rs[0].result for r in rs)
fx.save({"All variants return identical results": True, "Rows": N})
