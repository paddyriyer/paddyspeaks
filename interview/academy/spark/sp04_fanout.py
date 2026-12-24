"""SP-04 Join fan-out: 2 shipments x 2 refunds x overlapping SCD2 rows. Correctness first, then speed."""
from forensics import DATA, Forensics, session
from pyspark.sql import functions as F

spark = session("SP-04", **{"spark.sql.shuffle.partitions": "8"})
N, C = 1_000_000, 10_000
T = {k: f"{DATA}/sp04_{k}" for k in ("line", "ship", "refund", "cust")}
if not (DATA / "sp04_cust/_SUCCESS").exists():
    r = spark.range(N)
    r.select(F.col("id").alias("line_id"), (F.col("id") % C).alias("customer_id"), F.lit("2026-03-01").cast("date").alias("order_date"),
             F.lit(100).cast("decimal(12,2)").alias("amount")).write.mode("overwrite").parquet(T["line"])
    two = lambda name: r.select(F.col("id").alias("line_id"), F.explode(F.array(F.lit(1), F.lit(2))).alias(name))
    two("shipment_no").withColumn("qty", F.lit(1)).write.mode("overwrite").parquet(T["ship"])
    two("refund_no").withColumn("refund_amount", F.lit(10).cast("decimal(12,2)")).write.mode("overwrite").parquet(T["refund"])
    # version 1 should end 2026-02-01; for 1% of customers it was never closed, so two versions cover 2026-03-01
    c = spark.range(C).select(F.col("id").alias("customer_id"), F.explode(F.array(
        F.struct(F.lit("West").alias("region"), F.lit("2025-01-01").alias("f"), F.when(F.col("id") % 100 == 0, "9999-12-31").otherwise("2026-02-01").alias("t")),
        F.struct(F.lit("East").alias("region"), F.lit("2026-02-01").alias("f"), F.lit("9999-12-31").alias("t")))).alias("s"))
    c.select("customer_id", "s.region", F.col("s.f").cast("date").alias("valid_from"), F.col("s.t").cast("date").alias("valid_to")).write.mode("overwrite").parquet(T["cust"])
for k, v in T.items(): spark.read.parquet(v).createOrReplaceTempView(k)
spark.sql("""create or replace temp view cust_ok as select customer_id, region, valid_from,
  least(valid_to, coalesce(lead(valid_from) over (partition by customer_id order by valid_from), date'9999-12-31')) valid_to from cust""")
J = "join {c} c on c.customer_id=l.customer_id and l.order_date>=c.valid_from and l.order_date<c.valid_to"
Q = {
"1_wrong_fanout": f"select sum(l.amount) sales, sum(r.refund_amount) refunds, sum(s.qty) qty from line l join ship s using(line_id) join refund r using(line_id) {J.format(c='cust')}",
"2_wrong_but_all_broadcast_dim": f"select /*+ broadcast(c) */ sum(l.amount) sales, sum(r.refund_amount) refunds, sum(s.qty) qty from line l join ship s using(line_id) join refund r using(line_id) {J.format(c='cust')}",
"3_sum_distinct": f"select sum(distinct l.amount) sales, sum(distinct r.refund_amount) refunds, sum(distinct s.qty) qty from line l join ship s using(line_id) join refund r using(line_id) {J.format(c='cust')}",
"4_correct_preaggregated": f"""select sum(l.amount) sales, sum(r.refund_amount) refunds, sum(s.qty) qty from line l
   left join (select line_id, sum(qty) qty from ship group by line_id) s using(line_id)
   left join (select line_id, sum(refund_amount) refund_amount from refund group by line_id) r using(line_id) {J.format(c='cust_ok')}""",
"5_correct_union_all": f"""select sum(sales) sales, sum(refunds) refunds, sum(qty) qty from (
   select line_id, amount sales, cast(0 as decimal(12,2)) refunds, 0 qty from line l
   union all select line_id, 0, refund_amount, 0 from refund union all select line_id, 0, 0, qty from ship)""",
}
fx = Forensics(spark, "SP-04")
spark.sql(Q["1_wrong_fanout"]).collect()
rs = {k: fx.run(k, lambda q=q: spark.sql(q)) for k, q in Q.items()}
val = {k: tuple(str(x) for x in r.result[0]) for k, r in rs.items()}
expected = ("100000000.00", "20000000.00", "2000000")
assert val["4_correct_preaggregated"] == expected and val["5_correct_union_all"] == expected, val
assert val["1_wrong_fanout"][0] == "404000000.00", val   # 2 x 2 x (99% * 1 + 1% * 2) = 4.04
joins = {k: [f"{n['node']}={n['metrics'].get('number of output rows')}" for n in r.nodes if "Join" in n["node"]] for k, r in rs.items()}
fx.save({"Expected (sales, refunds, qty)": expected, "Predicted fan-out multiplier": "2 x 2 x 1.01 = 4.04",
         **{f"{k} returns": v for k, v in val.items()}, **{f"{k} join output rows": "; ".join(v) for k, v in joins.items()}})
