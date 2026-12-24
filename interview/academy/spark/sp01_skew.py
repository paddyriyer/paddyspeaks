"""SP-01 Data skew. 3M orders, 60% on guest customer 0, joined to a 200k-row customer dimension."""
from forensics import DATA, Forensics, session
from pyspark.sql import functions as F

spark = session("SP-01", **{"spark.sql.autoBroadcastJoinThreshold": "-1", "spark.sql.shuffle.partitions": "32"})
N, DIM, SALTS = 3_000_000, 200_000, 16
fp, dp = f"{DATA}/sp01_fact3", f"{DATA}/sp01_dim2"
h = lambda *c: F.pmod(F.xxhash64(*c), F.lit(10**9))
if not (DATA / "sp01_dim2/_SUCCESS").exists():
    (spark.range(N).select(
        F.col("id").alias("order_id"),
        F.when(h("id", F.lit(1)) % 100 < 60, F.lit(0)).otherwise(1 + h("id", F.lit(2)) % (DIM - 1)).cast("long").alias("customer_id"),
        ((h("id", F.lit(3)) % 20000) / 100).cast("decimal(10,2)").alias("amount"),
        F.sha2(F.col("id").cast("string"), 256).alias("payload")).write.mode("overwrite").parquet(fp))
    (spark.range(DIM).select(F.col("id").alias("customer_id"), F.concat(F.lit("R"), F.col("id") % 5).alias("region"),
        F.sha2(F.col("id").cast("string"), 256).alias("email_hash")).write.mode("overwrite").parquet(dp))
fact, dim = (lambda: spark.read.parquet(fp)), (lambda: spark.read.parquet(dp))

# payload and email_hash take part in the result so that they must travel through the shuffle.
def agg(j):
    return j.groupBy("region").agg(F.count("*").alias("n"), F.sum("amount").alias("sales"),
                                   F.sum(F.length(F.concat("payload", "email_hash"))).alias("chk"))
def plain(): return agg(fact().join(dim(), "customer_id"))
def salt_all():
    f = fact().withColumn("salt", (F.xxhash64("order_id") % SALTS + SALTS) % SALTS)
    d = dim().withColumn("salt", F.explode(F.sequence(F.lit(0), F.lit(SALTS - 1)))).withColumn("salt", F.col("salt").cast("long"))
    return agg(f.join(d, ["customer_id", "salt"]))
def salt_hot():
    hot = F.col("customer_id") == 0
    f = fact().withColumn("salt", F.when(hot, (F.xxhash64("order_id") % SALTS + SALTS) % SALTS).otherwise(F.lit(0)))
    d = dim().withColumn("salt", F.explode(F.when(hot, F.sequence(F.lit(0), F.lit(SALTS - 1))).otherwise(F.array(F.lit(0))))).withColumn("salt", F.col("salt").cast("long"))
    return agg(f.join(d, ["customer_id", "salt"]))
def split_hot():
    hot = F.col("customer_id") == 0
    a = fact().where(hot).join(F.broadcast(dim().where(hot)), "customer_id")
    b = fact().where(~hot).join(dim().where(~hot), "customer_id")
    return agg(a.unionByName(b))
def preagg():
    f = fact().groupBy("customer_id").agg(F.count("*").alias("n"), F.sum("amount").alias("s"), F.sum(F.length("payload")).alias("l"))
    return f.join(dim(), "customer_id").groupBy("region").agg(F.sum("n").alias("n"), F.sum("s").alias("sales"),
        F.sum(F.col("l") + F.col("n") * F.length("email_hash")).alias("chk"))
def bcast(): return agg(fact().join(F.broadcast(dim()), "customer_id"))

A = "spark.sql.adaptive.enabled"
off, on = {A: "false"}, {A: "true"}
fx = Forensics(spark, "SP-01")
plain().collect()  # JIT + page-cache warm-up, not recorded
rs = [fx.run("1_baseline_aqe_off", plain, conf=off),
      fx.run("2_more_partitions_256", plain, conf=off | {"spark.sql.shuffle.partitions": "256"}),
      fx.run("3_aqe_default_thresholds", plain, conf=on),
      fx.run("4_aqe_lower_thresholds", plain, conf=on | {
          "spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes": "16MB",
          "spark.sql.adaptive.advisoryPartitionSizeInBytes": "16MB"}),
      fx.run("5_salt_every_key", salt_all, conf=off),
      fx.run("6_salt_hot_key_only", salt_hot, conf=off),
      fx.run("7_isolate_hot_key", split_hot, conf=off),
      fx.run("8_preaggregate", preagg, conf=off),
      fx.run("9_broadcast_dim", bcast, conf=off)]
base = [(r[0], r[1], r[2], r[3]) for r in rs[0].result]
same = all([(r[0], r[1], r[2], r[3]) for r in x.result] == base for x in rs)
assert same, "a mitigation changed the answer"
top = fact().groupBy("customer_id").count().orderBy(F.desc("count")).limit(3).collect()
fx.save({"All nine variants return identical results": same, "Fact rows": N, "Dimension rows": DIM,
         "Top keys (customer_id: rows)": ", ".join(f"{r[0]}: {r[1]:,}" for r in top)})
