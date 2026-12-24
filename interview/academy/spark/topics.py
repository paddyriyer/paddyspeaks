"""Measured comparisons for the topic decks. Variants return the same result unless the notes say otherwise.

  python interview/academy/spark/topics.py [DE-02 DE-05 DE-06 DE-07 DE-08 PY-23]
"""
import json, shutil, sys, time
from forensics import DATA, Forensics, session
from pyspark.sql import functions as F
from pyspark.sql.types import LongType

spark = session("TOPICS", **{"spark.sql.shuffle.partitions": "8"})
h = lambda *c: F.pmod(F.xxhash64(*[F.lit(x) if isinstance(x, int) else F.col(x) for x in c]), F.lit(1_000_000))


def table(name, build):
    path = DATA / f"topic_{name}"
    if not (path / "_SUCCESS").exists(): build().write.mode("overwrite").parquet(str(path))
    spark.read.parquet(str(path)).createOrReplaceTempView(name)
    return spark.table(name)


def same(runs): assert all(r.result == runs[0].result for r in runs), [r.result[:3] for r in runs]


def plan_reading():
    """One OR in a join condition removes the equality that every fast join needs."""
    table("lead", lambda: spark.range(20_000).select(F.col("id").alias("lead_id"), F.concat(F.lit("e"), h("id", 1) % 60_000).alias("email"), F.concat(F.lit("p"), h("id", 2) % 60_000).alias("phone")))
    table("person", lambda: spark.range(60_000).select(F.col("id").alias("person_id"), F.concat(F.lit("e"), F.col("id")).alias("email"), F.concat(F.lit("p"), F.col("id")).alias("phone")))
    fx = Forensics(spark, "DE-02")
    out = "select count(*) n, sum(lead_id * 7 + person_id) checksum from ({})"
    q = {"1_or_join": out.format("select lead_id, person_id from lead l join person p on l.email = p.email or l.phone = p.phone"),
         "2_union_of_two_equality_joins": out.format("""select lead_id, person_id from lead l join person p on l.email = p.email
            union select lead_id, person_id from lead l join person p on l.phone = p.phone""")}
    same([fx.run(k, lambda s=s: spark.sql(s)) for k, s in q.items()])
    fx.save({"Results identical": True, "Leads": 20_000, "People": 60_000, "Pairs compared by the OR join": 20_000 * 60_000})


def joins():
    table("fact", lambda: spark.range(12_000_000).select((h("id", 1) * 7 % 300_000).alias("k"), (F.col("id") % 100).alias("v")))
    table("dim", lambda: spark.range(300_000).select(F.col("id").alias("k"), (F.col("id") % 50).alias("g")))
    fx = Forensics(spark, "DE-05")
    q = lambda hint: f"select {hint} g, sum(v) s from fact join dim using (k) group by g"
    off = {"spark.sql.autoBroadcastJoinThreshold": "-1", "spark.sql.adaptive.autoBroadcastJoinThreshold": "-1"}
    spark.sql(q("")).collect()
    same([fx.run("1_sort_merge", lambda: spark.sql(q("/*+ MERGE(dim) */")), conf=off),
          fx.run("2_shuffled_hash", lambda: spark.sql(q("/*+ SHUFFLE_HASH(dim) */")), conf=off),
          fx.run("3_broadcast_hash", lambda: spark.sql(q("/*+ BROADCAST(dim) */"))),
          fx.run("4_no_hint_defaults", lambda: spark.sql(q("")))])
    fx.save({"Results identical": True, "Fact rows": 12_000_000, "Dimension rows": 300_000,
             "Dimension MB on disk": round(sum(f.stat().st_size for f in (DATA / "topic_dim").glob("*.parquet")) / 1048576, 1)})


def partitions():
    """coalesce(1) also removes the parallelism of everything before it, back to the last shuffle."""
    src = table("wide", lambda: spark.range(3_000_000).select("id", (h("id") % 90).alias("day")).repartition(16))
    heavy = lambda: src.select("day", F.length(F.sha2(F.concat_ws("-", *[F.sha2(F.concat("id", F.lit(i)).cast("string"), 512) for i in range(6)]), 512)).alias("n"), "id")
    fx = Forensics(spark, "DE-07")
    end = lambda df: df.mapInArrow(lambda it: it, df.schema).agg(F.count("*"), F.sum("n"), F.sum("id"))    # opaque step: keeps the plan from aggregating first
    heavy().agg(F.sum("n")).collect()
    same([fx.run("1_coalesce_1", lambda: end(heavy().coalesce(1))), fx.run("2_repartition_1", lambda: end(heavy().repartition(1)))])
    files = {}
    for name, df in {"partitionBy only": src, "repartition by day first": src.repartition(16, "day")}.items():
        path = DATA / "topic_out"; shutil.rmtree(path, ignore_errors=True)
        df.write.partitionBy("day").parquet(str(path)); files[name] = len(list(path.rglob("*.parquet")))
    fx.save({"Results identical": True, "Rows": 3_000_000, "Days": 90, "Files written": files})
    rows = [[k, v, round(v / 90, 1)] for k, v in files.items()]
    (fx.out / "tables.json").write_text(json.dumps({"DE-07:files": {"cols": ["before the write", "files", "files per day"], "rows": rows}}, indent=1) + "\n")


def caching():
    src = table("wide", lambda: None)
    heavy = lambda: src.select("day", "id", F.length(F.sha2(F.concat_ws("-", *[F.sha2(F.concat("id", F.lit(i)).cast("string"), 512) for i in range(6)]), 512)).alias("n"))
    out = []
    def once(cache, uses):
        spark.catalog.clearCache(); df = heavy()
        t = time.perf_counter()
        if cache: df.cache()
        res = [tuple(df.where(F.col("day") >= i).agg(F.sum("n"), F.sum("id")).first()) for i in range(uses)]
        t = round(time.perf_counter() - t, 3); mem = [r.memSize() for r in spark.sparkContext._jsc.sc().getRDDStorageInfo()]
        return t, res, sum(mem)
    once(False, 1)
    for uses in (1, 4):
        got = {}
        for cache in (False, True):
            r = [once(cache, uses) for _ in range(3)]; got[cache] = r[0][1]
            out.append(dict(name=f"{uses}_use{'s' if uses > 1 else ''}_{'cache' if cache else 'no_cache'}", seconds=[x[0] for x in r], cached_bytes=r[0][2])); print(out[-1])
        assert got[False] == got[True]
    # an unstable expression gives a different answer each time the lineage is computed again
    spark.catalog.clearCache()
    import random
    ids = spark.range(1000, numPartitions=4).select("id", F.udf(lambda i: random.getrandbits(60), LongType()).asNondeterministic()("id").alias("key"))
    a, b = ({r.key for r in ids.collect()} for _ in range(2))
    env = dict(spark=spark.version, master=spark.sparkContext.master, classification="EXECUTED")
    path = Forensics(spark, "DE-08").out
    (path / "metrics.json").write_text(json.dumps(dict(environment=env, notes={"Rows": 3_000_000, "Random keys that two actions agree on": len(a & b), "Random keys": 1000}, runs=out), indent=1) + "\n")
    print("keys shared by two actions", len(a & b))
    spark.catalog.clearCache()


def udfs():
    import pandas as pd
    table("txt", lambda: spark.range(3_000_000).select("id", F.concat(F.lit("  Item-"), h("id") % 5000, F.lit(" ")).alias("s")))
    fx = Forensics(spark, "PY-23")
    @F.udf("string")
    def row_udf(s): return s.strip().lower().replace("-", "_")
    @F.pandas_udf("string")
    def series_udf(s: pd.Series) -> pd.Series: return s.str.strip().str.lower().str.replace("-", "_", regex=False)
    col = {"1_python_udf": row_udf("s"), "2_pandas_udf": series_udf("s"), "3_built_in": F.replace(F.lower(F.trim("s")), F.lit("-"), F.lit("_"))}
    build = lambda c: spark.table("txt").select(c.alias("k")).groupBy("k").count().where("k like '%_77'")
    for c in col.values(): build(c).collect()
    same([fx.run(k, lambda c=c: build(c)) for k, c in col.items()])
    fx.save({"Results identical": True, "Rows": 3_000_000})
    rows = []
    key = "spark.sql.execution.pythonUDF.arrow.enabled"
    default = spark.conf.get(key)
    for arrow in ("false", "true"):
        spark.conf.set(key, arrow)
        wrong_type = F.udf(lambda i: i / 2, "int")                          # declared int, returns a float
        got = [r[0] for r in spark.range(4).select(wrong_type("id")).collect()]
        rows.append([("on" if arrow == "true" else "off") + (" (default)" if arrow == default else ""), "0.0, 0.5, 1.0, 1.5", ", ".join("NULL" if g is None else str(g) for g in got)])
    spark.conf.set(key, default)
    (fx.out / "tables.json").write_text(json.dumps({"PY-23:wrong_type": {"cols": ["Arrow for Python UDFs", "function returned", "column contains"], "rows": rows}}, indent=1) + "\n")
    print(rows)


def skew():
    """Two kinds of skew that the skew-join rule does not solve: rows without a key, and a window over one hot key."""
    n = 6_000_000
    table("visit", lambda: spark.range(n).select("id", F.when(h("id", 1) < 700_000, None).otherwise(h("id", 2) % 200_000).alias("member_id"), (F.col("id") % 97).alias("v"), F.sha2(F.col("id").cast("string"), 256).alias("url")))
    table("member", lambda: spark.range(200_000).select(F.col("id").alias("member_id"), (F.col("id") % 40).alias("tier")))
    table("ledger", lambda: spark.range(n).select(F.col("id").alias("seq"), F.when(h("id", 3) < 700_000, 0).otherwise(1 + h("id", 4) % 5_000).alias("account"), (h("id", 5) % 1000).alias("amount"), F.expr("id div 100000").alias("day")))
    fx = Forensics(spark, "DE-06")
    off = {"spark.sql.autoBroadcastJoinThreshold": "-1", "spark.sql.adaptive.autoBroadcastJoinThreshold": "-1", "spark.sql.shuffle.partitions": "16"}
    end = "select coalesce(tier, -1) tier, count(*) n, sum(v) v, sum(length(url)) u from ({}) group by 1"
    end2 = "select count(*) n, sum(running % 1000003) checksum, max(running) top from ({})"
    q = {"1_left_join_null_keys": end.format("select tier, v, url from visit left join member using (member_id)"),
         "2_null_keys_set_aside": end.format("""select tier, v, url from (select * from visit where member_id is not null) left join member using (member_id)
             union all select null as tier, v, url from visit where member_id is null"""),
         "3_window_hot_account": end2.format("select sum(amount) over (partition by account order by seq) running from ledger"),
         "4_window_in_two_levels": end2.format("""select before + sum(amount) over (partition by account, day order by seq) running from ledger join (
             select account, day, coalesce(sum(s) over (partition by account order by day rows between unbounded preceding and 1 preceding), 0) before
             from (select account, day, sum(amount) s from ledger group by account, day)) using (account, day)""")}
    r = [fx.run(k, lambda s=s: spark.sql(s), conf=off if k[0] in "12" else {"spark.sql.shuffle.partitions": "16"}) for k, s in q.items()]
    same(r[:2]); same(r[2:])
    fx.save({"Results identical": True, "Rows": n, "Rows without a member": spark.table("visit").where("member_id is null").count(), "Rows of the hot account": spark.table("ledger").where("account = 0").count()})


ALL = {"DE-02": plan_reading, "DE-05": joins, "DE-06": skew, "DE-07": partitions, "DE-08": caching, "PY-23": udfs}
if __name__ == "__main__":
    for c in sys.argv[1:] or ALL: print("==", c, flush=True); ALL[c]()
