"""SP-03 Partition pruning. 90 daily partitions; seven semantically equivalent one-day queries."""
from forensics import DATA, Forensics, session
from pyspark.sql import functions as F

spark = session("SP-03", **{"spark.sql.shuffle.partitions": "8"})
N, DAYS = 6_000_000, 90
p, dp = f"{DATA}/sp03_events", f"{DATA}/sp03_date_v2"
if not (DATA / "sp03_date_v2/_SUCCESS").exists():
    ts = F.timestamp_seconds(F.lit(1767225600) + (F.pmod(F.xxhash64("id"), F.lit(DAYS * 86400))))  # 2026-01-01 UTC
    e = spark.range(N).select(F.col("id").alias("event_id"), ts.alias("event_ts"), (F.col("id") % 50000).alias("user_id"),
        ((F.pmod(F.xxhash64("id", F.lit(7)), F.lit(10000))) / 100).cast("decimal(10,2)").alias("amount"),
        F.sha2(F.col("id").cast("string"), 256).alias("payload")).withColumn("event_date", F.to_date("event_ts"))
    e.repartition(24, "event_date").sortWithinPartitions("event_date", "event_ts").write.mode("overwrite").partitionBy("event_date").parquet(p)
    (spark.sql(f"select explode(sequence(date'2026-01-01', date'2026-01-01' + {DAYS-1})) d")
        .select(F.col("d").alias("event_date"), (F.col("d") == F.lit("2026-02-14").cast("date")).alias("is_promo_day"),
                F.when(F.col("d") == F.lit("2026-02-14").cast("date"), "VALENTINE").otherwise("NONE").alias("promo_code"))
        .coalesce(1).write.mode("overwrite").parquet(dp))
if not (DATA / "sp03_micros/_SUCCESS").exists():
    # Same rows and layout, but INT64 microsecond timestamps instead of the default INT96.
    spark.conf.set("spark.sql.parquet.outputTimestampType", "TIMESTAMP_MICROS")
    (spark.read.parquet(p).repartition(24, "event_date").sortWithinPartitions("event_date", "event_ts")
        .write.mode("overwrite").partitionBy("event_date").parquet(f"{DATA}/sp03_micros"))
spark.read.parquet(f"{DATA}/sp03_micros").createOrReplaceTempView("events_micros")
spark.read.parquet(p).createOrReplaceTempView("events"); spark.read.parquet(dp).createOrReplaceTempView("dim_date")
SEL = "select user_id % 10 as bucket, count(*) n, sum(amount) amt from events"
TS = "event_ts >= timestamp'2026-02-14 00:00:00' and event_ts < timestamp'2026-02-15 00:00:00'"
JOIN = "select user_id % 10 as bucket, count(*) n, sum(amount) amt from events e join dim_date d on e.event_date = d.event_date where {} group by 1"
Q = {
 "1_timestamp_only": f"{SEL} where {TS} group by 1",
 "2_function_on_timestamp": f"{SEL} where date_format(event_ts,'yyyy-MM-dd') = '2026-02-14' group by 1",
 "3_with_partition_predicate": f"{SEL} where {TS} and event_date = date'2026-02-14' group by 1",
 "4_join_boolean_filter_no_dpp": JOIN.format("d.is_promo_day"),
 "5_join_equality_filter_dpp": JOIN.format("d.promo_code = 'VALENTINE'"),
 "6_dpp_disabled": JOIN.format("d.promo_code = 'VALENTINE'"),
 "7_timestamp_only_int64": f"{SEL.replace('events', 'events_micros')} where {TS} group by 1",
}
fx = Forensics(spark, "SP-03")
spark.sql(Q["2_function_on_timestamp"]).collect()
rs = [fx.run(k, lambda q=q: spark.sql(q), repeats=5,
     conf={"spark.sql.optimizer.dynamicPartitionPruning.enabled": "false" if k.startswith("6") else "true"}) for k, q in Q.items()]
assert all(r.result == rs[0].result for r in rs), "queries are not equivalent"
files = {r.name: next((n["metrics"].get("number of files read"), n["metrics"].get("size of files read"), n["metrics"].get("number of partitions read"), n["metrics"].get("number of output rows"))
         for n in r.nodes if n["node"].startswith("Scan") and "number of partitions read" in n["metrics"]) for r in rs}
fx.save({"All seven queries return identical results": True, "Rows": N, "Daily partitions": DAYS,
         **{f"{k} — files, size of selected files, partitions, scan output rows": v for k, v in files.items()}})
