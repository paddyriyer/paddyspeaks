"""SQL-01 and SQL-14: one report, improved step by step, and two ways to join on a range.

  python interview/academy/spark/sql_tuning.py SQL-01       one topic at a time, about a minute each
"""
import sys
from forensics import Forensics, session
from engine import save, scan_of, table
from pyspark.sql import functions as F

h = lambda c, k: F.pmod(F.xxhash64(F.col(c), F.lit(k)), F.lit(1_000_000))


def report():
    spark = session("SQL-01", **{"spark.sql.shuffle.partitions": "16", "spark.sql.autoBroadcastJoinThreshold": "-1", "spark.sql.adaptive.autoBroadcastJoinThreshold": "-1", "spark.sql.session.timeZone": "UTC"})
    n = 12_000_000
    table(spark, "ord", lambda: spark.range(n).select(F.col("id").alias("order_id"), (h("id", 1) % 300_000).alias("customer_id"), (h("id", 2) % 50_000 / 100).alias("amount"),
          F.sha2(F.col("id").cast("string"), 256).alias("note"), F.expr("date_add(date'2025-01-01', cast(id * 600 div 12000000 as int))").alias("day"), F.expr("date_format(date_add(date'2025-01-01', cast(id * 600 div 12000000 as int)), 'yyyy-MM')").alias("month")).repartition(20, "month"), partition="month")
    table(spark, "cust", lambda: spark.range(300_000).select(F.col("id").alias("customer_id"), F.concat(F.lit("segment "), F.col("id") % 6).alias("segment")).coalesce(2))
    fx = Forensics(spark, "SQL-01")
    q = {"1_as_written": """select segment, count(distinct order_id) orders, round(sum(amount), 2) amount from (select * , row_number() over (partition by order_id order by day) rn from ord join cust using (customer_id))
              where rn = 1 and date_format(day, 'yyyy-MM') = '2026-03' group by segment order by segment""",
         "2_read_one_month": """select segment, count(distinct order_id) orders, round(sum(amount), 2) amount from (select * , row_number() over (partition by order_id order by day) rn from ord join cust using (customer_id) where month = '2026-03')
              where rn = 1 group by segment order by segment""",
         "3_no_needless_window": "select segment, count(distinct order_id) orders, round(sum(amount), 2) amount from ord join cust using (customer_id) where month = '2026-03' group by segment order by segment",
         "4_count_the_key_once": "select segment, count(*) orders, round(sum(amount), 2) amount from ord join cust using (customer_id) where month = '2026-03' group by segment order by segment",
         "5_broadcast_customers": "select /*+ BROADCAST(cust) */ segment, count(*) orders, round(sum(amount), 2) amount from ord join cust using (customer_id) where month = '2026-03' group by segment order by segment"}
    spark.sql("select count(note) from ord").collect(); rows, first = [], None
    for k, s in q.items():
        r = fx.run(k, lambda s=s: spark.sql(s)); first = first or r.result; assert r.result == first and first, (k, r.result[:1], first[:1])
        rows.append([k[2:].replace("_", " "), scan_of(r, "")[0], round(sum(x["shuffle_write"] for x in r.stages) / 1048576, 1), round(sum(x["run_ms"] for x in r.stages) / 1000, 1), sorted(r.seconds)[1]])
    fx.save({"Results identical": True, "Orders": n}); save("SQL-01", steps=(["step", "files read", "MB shuffled", "task seconds", "seconds"], rows)); print(*rows, sep="\n")


def ranges():
    """Find the price that was valid at each sale. The condition is a range, so no hash join is possible on it alone."""
    spark = session("SQL-14", **{"spark.sql.shuffle.partitions": "8"})
    table(spark, "visit2", lambda: spark.range(400_000).select("id", (h("id", 1) * 1000 + h("id", 2) % 1000).alias("ip")).repartition(4))
    table(spark, "block", lambda: spark.range(20_000).select(F.col("id").alias("block_id"), (F.col("id") * 50_000).alias("low"), (F.col("id") * 50_000 + 49_999).alias("high")).coalesce(1))
    fx = Forensics(spark, "SQL-14"); end = "select count(*) n, sum(block_id) s from ({})"
    q = {"1_range_only": end.format("select block_id from visit2 join block on ip between low and high"),
         "2_with_buckets": end.format("""select block_id from (select ip, ip div 1000000 as b from visit2) v
              join (select *, explode(sequence(low div 1000000, high div 1000000)) as b from block) k on v.b = k.b and ip between low and high""")}
    rows, first = [], None
    for k, s in q.items():
        r = fx.run(k, lambda s=s: spark.sql(s)); first = first or r.result; assert r.result == first and first[0][0] == 400_000
        node = next(n["node"] for n in r.nodes if "Join" in n["node"]); rows.append([k[2:].replace("_", " "), node, round(sum(x["run_ms"] for x in r.stages) / 1000, 1), sorted(r.seconds)[1]])
    fx.save({"Results identical": True, "Visits": 400_000, "Ranges": 20_000})
    gb = lambda small, big, nodes: [f"{small} GB with {big:,} GB", nodes, small * nodes, round((small + big) * (nodes - 1) / nodes)]
    save("SQL-14", ranges=(["join", "Spark uses", "task seconds", "seconds"], rows), moved=(["tables", "machines", "GB sent, broadcast", "GB sent, shuffle"], [gb(1, 1000, 20), gb(10, 1000, 20), gb(10, 1000, 200), gb(100, 1000, 20)]))
    print(*rows, sep="\n")


if __name__ == "__main__":
    {"SQL-01": report, "SQL-14": ranges}[sys.argv[1]]()
