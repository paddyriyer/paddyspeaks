"""One naive-versus-better Spark comparison per integrated case. Results must be identical inside each pair.

  python interview/academy/spark/case_plans.py [CASE-02 ...]
"""
import sys
from forensics import DATA, Forensics, session
from pyspark.sql import functions as F

spark = session("CASES", **{"spark.sql.shuffle.partitions": "8"})
h = lambda *c: F.pmod(F.xxhash64(*[F.lit(x) if isinstance(x, int) else F.col(x) for x in c]), F.lit(1_000_000))


def table(name, build):
    path = DATA / f"case_{name}"
    if not (path / "_SUCCESS").exists(): build().write.mode("overwrite").parquet(str(path))
    spark.read.parquet(str(path)).createOrReplaceTempView(name)


def compare(case, queries, notes=None):
    fx = Forensics(spark, case)
    spark.sql(next(iter(queries.values()))).collect()                      # warm-up, not measured
    rs = {k: fx.run(k, lambda q=q: spark.sql(q)) for k, q in queries.items()}
    res = [r.result for r in rs.values()]
    assert all(x == res[0] for x in res), {k: r.result[:3] for k, r in rs.items()}
    joins = {f"{k}: rows out of joins and generators": "; ".join(f"{n['node']}={n['metrics'].get('number of output rows', '?')}" for n in r.nodes
             if "Join" in n["node"] or n["node"] == "Generate") or "none" for k, r in rs.items()}
    fx.save({"Results identical": True, **(notes or {}), **joins})


def saas():
    table("sub", lambda: spark.range(400_000).select(F.col("id").alias("sub_id"), (F.col("id") % 250_000).alias("customer_id"),
        F.expr("date_add(date'2023-01-01', cast(pmod(xxhash64(id), 1000) as int))").alias("valid_from"),
        F.expr("date_add(date'2023-01-01', cast(pmod(xxhash64(id), 1000) + 30 + pmod(xxhash64(id, 1), 700) as int))").alias("valid_to"),
        (F.lit(50) + F.col("id") % 200).cast("decimal(12,2)").alias("mrr")))
    spark.sql("create or replace temp view month_end as select last_day(d) m from (select explode(sequence(date'2023-01-01', date'2025-12-01', interval 1 month)) d)")
    agg = "select m, count(distinct customer_id) customers, sum(mrr) mrr from"
    compare("CASE-02", {
        "1_range_join_to_month_spine": f"{agg} sub join month_end on valid_from <= m and valid_to > m group by m",
        "2_explode_only_the_active_months": f"""{agg} (select customer_id, mrr, explode(filter(
            transform(sequence(trunc(valid_from, 'MM'), trunc(valid_to, 'MM'), interval 1 month), x -> last_day(x)),
            x -> x >= valid_from and x < valid_to and x <= date'2025-12-31')) m from sub) group by m"""}, {"Subscriptions": 400_000, "Months": 36})


def ads():
    # 1 in 20 touches and 1 in 100 conversions belong to one bot-like user
    table("ad_touch", lambda: spark.range(1_000_000).select(F.col("id").alias("touch_id"),
        F.when(F.col("id") % 20 == 0, 0).otherwise(1 + h("id", 1) % 200_000).alias("user_id"), (h("id", 2) * 2).alias("ts"), (h("id", 3) % 6).alias("channel")))
    table("ad_conv", lambda: spark.range(100_000).select(F.col("id").alias("conv_id"),
        F.when(F.col("id") % 100 == 0, 0).otherwise(1 + h("id", 4) % 200_000).alias("user_id"), (h("id", 5) * 2).alias("ts"), F.lit(10).cast("decimal(12,2)").alias("value")))
    out = "select coalesce(channel, -1) channel, count(*) n, sum(value) value from ({}) group by 1"
    compare("CASE-03", {
        "1_join_every_touch_then_rank": out.format("""select conv_id, value, channel, row_number() over (partition by conv_id order by t.ts desc nulls last, touch_id desc) rn
            from ad_conv c left join ad_touch t on t.user_id = c.user_id and t.ts <= c.ts and t.ts >= c.ts - 604800""").replace(" group by 1", " where rn = 1 group by 1"),
        "2_union_and_last_value": out.format("""select conv_id, value, case when last_ts >= ts - 604800 then last_channel end channel from (
            select *, last_value(channel, true) over w last_channel, last_value(touch_ts, true) over w last_ts from (
              select user_id, ts, 0 is_conv, touch_id k, touch_id, ts touch_ts, channel, null conv_id, null value from ad_touch
              union all select user_id, ts, 1, conv_id, null, null, null, conv_id, value from ad_conv)
            window w as (partition by user_id order by ts, is_conv, k rows between unbounded preceding and current row)) where is_conv = 1"""),
    }, {"Touches": 1_000_000, "Conversions": 100_000, "Touches of the busiest user": 50_000, "Conversions of the busiest user": 1_000})


def bank():
    table("posting", lambda: spark.range(1_000_000).select((F.col("id") % 100_000).alias("account_id"),
        F.expr("date_add(date'2025-01-01', cast(pmod(xxhash64(id), 365) as int))").alias("value_date"), (h("id", 9) % 20_000 - 5_000).cast("bigint").alias("cents")))
    base = """select account_id, value_date f, coalesce(lead(value_date) over (partition by account_id order by value_date), date'2026-01-01') t, balance from (
              select account_id, value_date, sum(sum(cents)) over (partition by account_id order by value_date) balance from posting group by account_id, value_date)"""
    compare("CASE-05", {
        "1_one_row_per_account_per_day": f"select month(d) month, sum(balance) balance_days from (select balance, explode(sequence(f, date_sub(t, 1))) d from ({base})) group by 1",
        "2_intervals_split_at_month_end": f"""select month(ms) month, sum(balance * datediff(least(t, add_months(ms, 1)), greatest(f, ms))) balance_days from (
            select *, explode(sequence(trunc(f, 'MM'), trunc(date_sub(t, 1), 'MM'), interval 1 month)) ms from ({base})) group by 1"""},
        {"Postings": 1_000_000, "Accounts": 100_000, "Days": 365})


def fraud():
    # one merchant test card produces 4,000 of the transactions
    table("txn", lambda: spark.range(1_000_000).select(F.col("id").alias("txn_id"), F.when(F.col("id") < 4_000, 0).otherwise(1 + h("id", 1) % 50_000).alias("card_id"),
        F.when(F.col("id") < 4_000, F.col("id") * 20).otherwise(h("id", 2) * 2 + h("id", 3) % 2).alias("ts"), (h("id", 4) % 50_000).alias("cents")))
    out = "select sum(n) n, sum(s) s, max(n) max_n from ({})"
    compare("CASE-13", {
        "1_self_join": out.format("""select a.txn_id, count(b.txn_id) n, coalesce(sum(b.cents), 0) s from txn a left join txn b
            on a.card_id = b.card_id and b.ts < a.ts and b.ts >= a.ts - 86400 group by a.txn_id"""),
        "2_range_window": out.format("""select count(*) over w n, coalesce(sum(cents) over w, 0) s from txn
            window w as (partition by card_id order by ts range between 86400 preceding and 1 preceding)"""),
    }, {"Transactions": 1_000_000, "Transactions of the busiest card": 4_000})


def play():
    table("play", lambda: spark.range(800_000).select((h("id", 1) % 100_000).alias("profile_id"), F.floor(h("id", 2) / 30).alias("s"), (h("id", 3) % 90 + 1).alias("len")))
    compare("CASE-18", {
        "1_one_row_per_minute": "select count(*) minutes from (select distinct profile_id, explode(sequence(s, s + len - 1)) m from play)",
        "2_merge_intervals": """select sum(e - s) minutes from (select profile_id, grp, min(s) s, max(e) e from (
            select *, sum(is_new) over (partition by profile_id order by s, e rows unbounded preceding) grp from (
              select *, case when s <= max(e) over (partition by profile_id order by s, e rows between unbounded preceding and 1 preceding) then 0 else 1 end is_new
              from (select profile_id, s, s + len e from play))) group by profile_id, grp)"""}, {"Plays": 800_000, "Profiles": 100_000})


ALL = {"CASE-02": saas, "CASE-03": ads, "CASE-05": bank, "CASE-13": fraud, "CASE-18": play}
for c in sys.argv[1:] or ALL: ALL[c]()
