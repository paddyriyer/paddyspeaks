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


def market():
    table("market_item", lambda: spark.range(4_000_000).select(F.col("id").alias("item_id"), h("id", 1).alias("order_id"), (h("id", 1) * 7 % 300_000).alias("buyer_id"),
        (h("id", 1) % 12).alias("month"), (h("id", 2) % 50_000).cast("bigint").alias("cents")))
    compare("CASE-04", {
        "1_three_distinct_counts": "select month, count(distinct item_id) items, count(distinct order_id) orders, count(distinct buyer_id) buyers, sum(cents) gmv from market_item group by month",
        "2_orders_first": """select month, sum(items) items, count(*) orders, count(distinct buyer_id) buyers, sum(cents) gmv from (
            select month, order_id, buyer_id, count(*) items, sum(cents) cents from market_item group by month, order_id, buyer_id) group by month"""}, {"Items": 4_000_000, "Copies of each row in the first query": 4})


def claims():
    table("claim_ev", lambda: spark.range(1_000_000).select((F.col("id") % 200_000).alias("claim_id"), (F.col("id") % 200_000 % 5).alias("accident_year"), F.floor(F.col("id") / 200_000).alias("seq"),
        (F.col("id") % 200_000 % 5 * 12 + h("id", 1) % 4 + F.floor(F.col("id") / 200_000) * 4).alias("month"), (h("id", 2) % 9_000).cast("bigint").alias("reserve")))
    spark.sql("create or replace temp view val as select explode(sequence(0, 83)) as_of")
    compare("CASE-06", {
        "1_latest_event_per_claim_and_date": """select accident_year, as_of, sum(reserve) reserve from (select accident_year, claim_id, as_of, max_by(reserve, seq) reserve
            from claim_ev join val on month <= as_of group by accident_year, claim_id, as_of) group by accident_year, as_of""",
        "2_changes_then_running_total": """select accident_year, as_of, reserve from (select accident_year, as_of, sum(coalesce(sum(change), 0)) over (partition by accident_year order by as_of) reserve, sum(count(change)) over (partition by accident_year order by as_of) n
            from (select accident_year, month as_of, reserve - lag(reserve, 1, 0) over (partition by claim_id order by seq) change from claim_ev
                  union all select y.id, as_of, null from range(5) y cross join val) group by accident_year, as_of) where n > 0"""}, {"Events": 1_000_000, "Claims": 200_000, "Valuation months": 84})


def parcels():
    table("scan_ev", lambda: spark.range(5_000_000).select(F.floor(F.col("id") / 5).alias("parcel_id"), F.expr("elt(cast(id % 5 as int) + 1, 'pickup', 'hub', 'depot', 'attempt', 'delivered')").alias("kind"),
        (F.floor(F.col("id") / 5) % 86_400 + (F.col("id") % 5) * 20_000 + h("id", 1) % 9_000).alias("ts")).where(F.expr("not (kind = 'delivered' and parcel_id % 50 = 0)")))
    out = "select count(*) parcels, count(delivered) delivered, sum(depot - pickup) a, sum(delivered - attempt) b from "
    pick = lambda k: f"(select parcel_id, min(ts) {k} from scan_ev where kind = '{k}' group by parcel_id)"
    compare("CASE-08", {
        "1_one_join_per_milestone": out + pick("pickup") + "".join(f" left join {pick(k)} using (parcel_id)" for k in ("hub", "depot", "attempt", "delivered")),
        "2_one_pass": out + "(select parcel_id, " + ", ".join(f"min(ts) filter (where kind = '{k}') {k}" for k in ("pickup", "hub", "depot", "attempt", "delivered")) + " from scan_ev group by parcel_id)"},
        {"Scans": 4_980_000, "Parcels": 1_000_000})


def stock():
    n = 12_000_000
    path = DATA / "case_stock_move"
    if not (path / "_SUCCESS").exists():
        spark.range(n).select((h("id", 1) % 100_000).alias("item"), (F.col("id") * 36 / n).cast("int").alias("month"), (h("id", 2) % 40 - 18).alias("qty")).repartition(36, "month").write.partitionBy("month").mode("overwrite").parquet(str(path))
    spark.read.parquet(str(path)).createOrReplaceTempView("stock_move")
    table("stock_open", lambda: spark.sql("select item, sum(qty) qty from stock_move where month < 35 group by item").coalesce(1))
    out = "select count(*) items, sum(qty) units, count_if(qty <= 0) empty from (select item, sum(qty) qty from {} group by item)"
    compare("CASE-10", {"1_all_movements": out.format("stock_move"),
        "2_closing_stock_plus_this_month": out.format("(select item, qty from stock_open union all select item, qty from stock_move where month = 35)")}, {"Movements": n, "Months": 36, "Items": 100_000})


def recon():
    table("ours", lambda: spark.range(6_000_000).select(F.col("id").alias("ref"), (h("id", 1) % 90_000 + 1).cast("bigint").alias("cents"), F.sha2(F.col("id").cast("string"), 256).alias("note")))
    table("theirs", lambda: spark.sql("select ref, case when ref = 77 then cents + 5 else cents end cents, note from ours where ref not in (5000, 123456)"))
    side = lambda t, w="": f"(select ref, cents from {t} {w})"
    b = "pmod(xxhash64(ref), 20000)"
    sums = lambda t: f"(select {b} b, count(*) n, sum(cents) s, bit_xor(xxhash64(ref, cents)) x from {t} group by 1)"
    detail = "select ref, o.cents ours, t.cents theirs from {} o full join {} t using (ref) where o.cents is distinct from t.cents"
    bad = f"(select b from {sums('ours')} o full join {sums('theirs')} t using (b) where not (o.n <=> t.n and o.s <=> t.s and o.x <=> t.x))"
    compare("CASE-14", {"1_full_join_of_everything": detail.format(side("ours"), side("theirs")),
        "2_compare_buckets_first": detail.format(side("ours", f"where {b} in {bad}"), side("theirs", f"where {b} in {bad}")),
        "3_same_with_a_broadcast_hint": detail.format(*[f"(select /*+ broadcast(bad) */ ref, cents from {t} left semi join {bad} bad on {b} = bad.b)" for t in ("ours", "theirs")])}, {"Payments": 6_000_000, "Buckets": 20_000, "Differences": 3})


def opps():
    table("opp_change", lambda: spark.range(400_000).select((F.col("id") % 100_000).alias("opp"), (F.floor(F.col("id") / 100_000) * 25 + h("id", 1) % 25).alias("day"), (h("id", 2) % 5).alias("stage"), (h("id", 3) % 90_000).cast("bigint").alias("amount")))
    table("opp_daily", lambda: spark.sql("select opp, explode(sequence(day, next - 1)) day, stage, amount from (select *, lead(day, 1, 100) over (partition by opp order by day) next from opp_change)"))
    out = "select prev, stage, count(*) n, sum(amount) amount from (select stage, amount, lag(stage) over (partition by opp order by day) prev from {}) where prev <> stage group by prev, stage"
    compare("CASE-16", {"1_daily_snapshots": out.format("opp_daily"), "2_changes": out.format("opp_change")}, {"Rows in the daily table": spark.table("opp_daily").count(), "Rows in the table of changes": 400_000})


def trips():
    table("trip", lambda: spark.range(1_000_000).select(F.col("id").alias("booking_id"), (h("id", 1) % 90_000 + 1_000).cast("bigint").alias("cents"), F.expr("transform(sequence(1, cast(1 + pmod(id, 4) as int)), i -> named_struct('flight', cast(pmod(xxhash64(id, i), 500) as int), 'km', cast(300 + pmod(xxhash64(i, id), 3000) as bigint)))").alias("legs")))
    compare("CASE-19", {
        "1_explode_then_window": "select flight, count(*) legs, sum(cents * km div total) cents from (select *, sum(km) over (partition by booking_id) total from (select booking_id, cents, inline(legs) from trip)) group by flight",
        "2_total_inside_the_row": "select flight, count(*) legs, sum(cents * km div total) cents from (select cents, aggregate(legs, 0L, (a, l) -> a + l.km) total, inline(legs) from trip) group by flight"}, {"Bookings": 1_000_000})


def budget():
    table("gl_line", lambda: spark.range(5_000_000).select(F.col("id").alias("line_id"), (h("id", 1) % 400).alias("dept"), (h("id", 2) % 12).alias("month"), (h("id", 3) % 100_000).cast("bigint").alias("cents"), F.sha2(F.col("id").cast("string"), 256).alias("text")))
    table("gl_budget", lambda: spark.range(4_800).select((F.col("id") % 400).alias("dept"), F.floor(F.col("id") / 400).alias("month"), (h("id", 4) * 100).cast("bigint").alias("budget")))
    compare("CASE-20", {
        "1_join_lines_then_remove_copies": """select dept, sum(cents) actual, sum(case when rn = 1 then budget end) budget from (
            select l.dept, cents, budget, row_number() over (partition by l.dept, l.month order by line_id) rn from gl_line l join gl_budget b on b.dept = l.dept and b.month = l.month) group by dept""",
        "2_same_grain_first": "select dept, sum(actual) actual, sum(budget) budget from (select dept, month, sum(cents) actual from gl_line group by dept, month) join gl_budget using (dept, month) group by dept"}, {"Ledger lines": 5_000_000, "Budget rows": 4_800})


def cloud():
    table("bill_line", lambda: spark.range(6_000_000).select(F.when(F.col("id") % 10 < 6, None).otherwise(h("id", 1) % 400_000).alias("resource"), (h("id", 2) % 900).cast("bigint").alias("cents"), F.sha2(F.col("id").cast("string"), 256).alias("detail")))
    table("owner", lambda: spark.range(400_000).select(F.col("id").alias("resource"), (h("id", 3) % 40).alias("team")))
    spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
    out = "select coalesce(team, -1) team, sum(cents) cents, min(detail) d from {} group by 1"
    compare("CASE-21", {"1_untagged_lines_in_the_join": out.format("bill_line left join owner using (resource)"),
        "2_untagged_lines_around_the_join": out.format("(select team, cents, detail from (select * from bill_line where resource is not null) left join owner using (resource) union all select null, cents, detail from bill_line where resource is null)")},
        {"Lines": 6_000_000, "Lines without a tag": 3_600_000})
    spark.conf.unset("spark.sql.autoBroadcastJoinThreshold")


def iot():
    table("sensor_read", lambda: spark.range(500_000).select((F.col("id") % 5_000).alias("sensor"), (F.floor(F.col("id") / 5_000) * 100 + h("id", 1) % 100).alias("m"), (h("id", 2) % 300).cast("bigint").alias("temp")))
    compare("CASE-22", {
        "1_one_row_per_minute": """select sensor % 10 grp, sum(v) area, count(v) known from (select g.sensor, g.m, case when g.m - last_value(r.m, true) over w < 60 then last_value(temp, true) over w end v
            from (select sensor, explode(sequence(0, 9999)) m from (select distinct sensor from sensor_read)) g left join sensor_read r on r.sensor = g.sensor and r.m = g.m window w as (partition by g.sensor order by g.m)) group by 1""",
        "2_time_until_the_next_reading": "select sensor % 10 grp, sum(temp * least(n - m, 60)) area, sum(least(n - m, 60)) known from (select *, lead(m, 1, 10000) over (partition by sensor order by m) n from sensor_read) group by 1"},
        {"Readings": 500_000, "Sensors": 5_000, "Minutes": 10_000})


def retail():
    for ch, n in (("web", 2_000_000), ("store", 1_500_000), ("app", 500_000)):
        table(f"sale_{ch}", lambda: spark.range(n).select(F.lit(ch).alias("channel"), F.col("id").alias("sale_id"), (h("id", 1) % 365).alias("day"), (h("id", 2) % 9_000).cast("bigint").alias("cents"), F.sha2(F.col("id").cast("string"), 256).alias("receipt")))
    out = lambda u: "select channel, day, count(*) n, sum(cents) cents from (" + f" {u} ".join(f"select * from sale_{c}" for c in ("web", "store", "app")) + ") group by channel, day"
    compare("CASE-01", {"1_union": out("union"), "2_union_all": out("union all")}, {"Sales": 4_000_000})


def patients():
    table("patient", lambda: spark.range(3_000_000).select(F.col("id").alias("patient_id"), (h("id", 1) % 3_000).alias("zip"), (h("id", 2) % 90).alias("age"), (h("id", 3) % 2).alias("sex"), F.sha2(F.col("id").cast("string"), 256).alias("detail")))
    out = "select count(*) patients, count(distinct zip) zips, max(detail) last from {} where n < 5"
    compare("CASE-07", {"1_window_over_all_rows": out.format("(select *, count(*) over (partition by zip, age, sex) n from patient)"),
        "2_count_groups_then_join": "with g as (select zip, age, sex, count(*) n from patient group by zip, age, sex having count(*) < 5) select count(*) patients, count(distinct zip) zips, max(detail) last from (select /*+ broadcast(g) */ patient.* from patient join g using (zip, age, sex))"}, {"Patients": 3_000_000})


def units():
    table("unit_test", lambda: spark.range(5_000_000).select(F.floor(F.col("id") / 5).alias("unit"), (F.floor(F.col("id") / 5) % 40).alias("station"), (F.col("id") % 5).alias("attempt"), (h("id", 1) % 3 > 0).alias("passed")))
    out = "select station, count(*) units, count_if(first_ok) first_ok, count_if(final_ok) final_ok from {} group by station"
    compare("CASE-09", {
        "1_two_row_numbers": out.format("(select f.unit, f.station, f.passed first_ok, l.passed final_ok from (select *, row_number() over (partition by unit, station order by attempt) rn from unit_test) f join (select *, row_number() over (partition by unit, station order by attempt desc) rn from unit_test) l on f.unit = l.unit and f.station = l.station where f.rn = 1 and l.rn = 1)"),
        "2_min_by_and_max_by": out.format("(select unit, station, min_by(passed, attempt) first_ok, max_by(passed, attempt) final_ok from unit_test group by unit, station)")}, {"Tests": 5_000_000, "Units": 1_000_000})


def players():
    table("game_event", lambda: spark.range(5_000_000).select((h("id", 1) * 7 % 200_000).alias("player"), (F.pow(h("id", 2) / 1_000_000, 2) * 60).cast("int").alias("day"), h("id", 3).alias("payload")))
    table("game_install", lambda: spark.range(200_000).select(F.col("id").alias("player"), (h("id", 4) % 30).alias("installed")))
    n = "(1), (2), (3), (4), (5), (6), (7), (14), (28)"
    compare("CASE-11", {
        "1_join_all_events_per_day_n": f"select n, count(distinct i.player) back from game_install i join (values {n}) d(n) join game_event e on e.player = i.player and e.day = i.installed + n group by n",
        "2_one_bitmap_per_player": f"select n, count_if(getbit(days, installed + n) = 1) back from (select player, bit_or(shiftleft(1L, day)) days from game_event group by player) join game_install using (player) join (values {n}) d(n) group by n"}, {"Events": 5_000_000, "Players": 200_000})


def devices():
    table("app_event", lambda: spark.range(3_000_000).select(F.col("id"), F.when(F.col("id") % 100 == 0, h("id", 1) % 5).otherwise(h("id", 1) % 60_000 + 10).alias("device"), F.col("id").alias("ts"), F.when(h("id", 2) % 10 == 0, h("id", 3) % 500_000).alias("member")))
    out = "select count(*) events, count(person) assigned, count(distinct person) people from "
    compare("CASE-12", {
        "1_join_all_earlier_logins": out + "(select e.id, max_by(l.member, l.ts) person from app_event e left join (select device, ts, member from app_event where member is not null) l on l.device = e.device and l.ts <= e.ts group by e.id)",
        "2_last_value_in_order": out + "(select last_value(member, true) over (partition by device order by ts) person from app_event)"}, {"Events": 3_000_000, "Devices": 60_005})


def identities():
    table("identity", lambda: spark.range(1_000_000).select(F.col("id").alias("rec"), F.when(F.col("id") % 250 == 0, F.lit("shared@x.org")).otherwise(F.concat((h("id", 1) % 400_000).cast("string"), F.lit("@x.org"))).alias("email")))
    out = "select count(*) records, count(distinct root) people, sum(root) check_sum from "
    compare("CASE-15", {"1_all_pairs": out + "(select a.rec, min(b.rec) root from identity a join identity b using (email) group by a.rec)",
        "2_everyone_to_the_first": out + "(select rec, root from identity join (select email, min(rec) root from identity group by email) using (email))"}, {"Records": 1_000_000, "Records with the shared address": 4_000})


def invoices():
    table("bill", lambda: spark.range(400_000).select(F.col("id").alias("bill_id"), (h("id", 1) % 400).alias("supplier"), (h("id", 2) * 3 % 2_000_000).cast("bigint").alias("cents"), (h("id", 3) % 365).alias("day")))
    out = "select count(*) pairs, sum(a.cents) cents from bill a join {} on a.supplier = b.supplier and {} a.bill_id < b.bill_id and abs(a.day - b.day) <= 30 {}"
    compare("CASE-17", {"1_same_supplier_then_compare": out.format("bill b", "", "and abs(a.cents - b.cents) <= 1"),
        "2_possible_amounts_as_a_key": out.format("(select bill_id, supplier, day, explode(array(cents - 1, cents, cents + 1)) key from bill) b", "a.cents = b.key and", "")}, {"Invoices": 400_000, "Suppliers": 400})


def people():
    table("hr_job", lambda: spark.range(3_000_000).select(F.col("id").alias("job"), (h("id", 1) % 200).alias("dept"), (h("id", 2) % 1_400).alias("a"), (h("id", 2) % 1_400 + 30 + h("id", 3) % 1_000).alias("b")))
    ends = [1_000 + 30 * i for i in range(24)]
    compare("CASE-23", {"1_one_query_per_month": " union all ".join(f"select {d} day, dept, count(*) n from hr_job where a <= {d} and b > {d} group by dept" for d in ends),
        "2_one_query_with_all_months": "select day, dept, count(*) n from hr_job join (values " + ", ".join(f"({d})" for d in ends) + ") m(day) on a <= day and b > day group by day, dept"}, {"Jobs": 3_000_000, "Month ends": 24})


def chunks():
    table("chunk", lambda: spark.range(50_000).select(F.col("id").alias("chunk_id"), F.expr("concat_ws(' ', transform(sequence(1, 30), i -> sha2(concat(id, '-', i), 256)))").alias("body")))
    table("search_hit", lambda: spark.range(1_000_000).select(F.floor(F.col("id") / 50).alias("q"), (h("id", 1) % 50_000).alias("chunk_id"), (h("id", 2) * 1_000 + F.col("id") % 50).alias("score")))
    out = "select count(*) n, sum(length(body)) chars, sum(crc32(body)) crc from "
    compare("CASE-24", {"1_text_joined_first": out + "(select body, row_number() over (partition by q order by score desc) rn from search_hit join chunk using (chunk_id)) where rn <= 3",
        "2_text_joined_last": out + "(select chunk_id from (select chunk_id, row_number() over (partition by q order by score desc) rn from search_hit) where rn <= 3) join chunk using (chunk_id)"}, {"Hits": 1_000_000, "Questions": 20_000, "Text of one chunk, characters": 1_949})


def rewrite():
    table("legacy", lambda: spark.range(3_000_000).select(F.col("id"), (h("id", 1) % 90_000).cast("bigint").alias("cents"), F.expr("elt(cast(pmod(xxhash64(id, 9), 4) as int) + 1, ' de', 'FR ', 'us', '')").alias("country")))
    def fee(cents, country):
        c = (country or "").strip().upper()
        if c == "": return 0
        return cents * 19 // 100 if c == "DE" else cents * 20 // 100 if c == "FR" else 0
    spark.udf.register("legacy_fee", fee, "bigint")
    compare("CASE-25", {"1_function_copied_as_python": "select upper(trim(country)) c, count(*) n, sum(legacy_fee(cents, country)) fee from legacy group by 1",
        "2_written_as_sql": "select upper(trim(country)) c, count(*) n, sum(case upper(trim(country)) when 'DE' then cents * 19 div 100 when 'FR' then cents * 20 div 100 else 0L end) fee from legacy group by 1"}, {"Rows": 3_000_000})


ALL = {"CASE-02": saas, "CASE-03": ads, "CASE-05": bank, "CASE-13": fraud, "CASE-18": play,
       "CASE-04": market, "CASE-06": claims, "CASE-08": parcels, "CASE-10": stock, "CASE-14": recon, "CASE-16": opps, "CASE-19": trips, "CASE-20": budget, "CASE-21": cloud, "CASE-22": iot,
       "CASE-01": retail, "CASE-07": patients, "CASE-09": units, "CASE-11": players, "CASE-12": devices, "CASE-15": identities, "CASE-17": invoices, "CASE-23": people, "CASE-24": chunks, "CASE-25": rewrite}
for c in sys.argv[1:] or ALL: ALL[c]()
