"""DE-01, DE-03, DE-04 and DE-09: skipping, stages, shuffles and memory, measured on Spark.

  python interview/academy/spark/engine.py DE-01      one topic at a time, about a minute each
"""
import json, os, subprocess, sys, threading, time
from pathlib import Path
from forensics import DATA, EVIDENCE, Forensics, session
from pyspark.sql import functions as F

h = lambda *c: F.pmod(F.xxhash64(*[F.lit(x) if isinstance(x, int) else F.col(x) for x in c]), F.lit(1_000_000))


def table(spark, name, build, **opt):
    path = DATA / f"engine_{name}"
    if not (path / "_SUCCESS").exists():
        w = build().write.mode("overwrite")
        if "partition" in opt: w = w.partitionBy(opt["partition"])
        w.parquet(str(path))
    spark.read.parquet(str(path)).createOrReplaceTempView(name)


def save(case, **tables):
    out = EVIDENCE / case; out.mkdir(parents=True, exist_ok=True)
    (out / "tables.json").write_text(json.dumps({f"{case}:{k}": {"cols": c, "rows": r} for k, (c, r) in tables.items()}, indent=1) + "\n")


def scan_of(run, column):
    """Metrics of the scan that reads the fact: the one with the most files."""
    num = lambda s: int(s.replace(",", ""))
    scans = [n["metrics"] for n in run.nodes if n["node"].startswith("Scan") and "number of files read" in n["metrics"]]
    m = max(scans, key=lambda m: num(m["number of output rows"]))
    return num(m["number of files read"]), num(m["number of output rows"])


def skipping():
    spark = session("DE-01", **{"spark.sql.shuffle.partitions": "8", "spark.sql.session.timeZone": "UTC"})
    n = 12_000_000
    rows_of = lambda *order: (spark.range(n).select(F.col("id").alias("sale_id"), (h("id", 1) % 50_000).alias("store_id"), (h("id", 2) % 500 / 10).alias("amount"),
          F.expr("cast(id % 100000 as string)").alias("code"), F.expr("date_add(date'2026-01-01', cast(id * 90 div 12000000 as int))").alias("sale_date")).repartition(90, "sale_date").sortWithinPartitions(*order))
    table(spark, "sale", lambda: rows_of("sale_date", "store_id"), partition="sale_date")
    table(spark, "sale_unsorted", lambda: rows_of("store_id"), partition="sale_date")       # the partitioned write sorts by date again and loses this order
    table(spark, "calendar", lambda: spark.range(90).select(F.expr("date_add(date'2026-01-01', cast(id as int))").alias("day"), F.expr("id >= 60 and id < 63").alias("promo"), F.expr("if(id >= 60 and id < 63, 'spring', 'none')").alias("season")).coalesce(1))
    fx = Forensics(spark, "DE-01")
    q = "select count(*) n, round(sum(amount), 1) s from sale {}"
    groups = {
        "days": [("1_plain_date", q.format("where sale_date between date'2026-03-02' and date'2026-03-04'"), {}),
                 ("2_function_on_date", q.format("where date_format(sale_date, 'yyyyMMdd') between '20260302' and '20260304'"), {}),
                 ("3_join_where_promo", q.format("join calendar on sale_date = day where promo"), {}),
                 ("4_join_where_season_is_spring", q.format("join calendar on sale_date = day where season = 'spring'"), {})],
        "store": [("5_store_number", q.format("where store_id = 4242"), {}),
                  ("6_store_as_text", q.format("where cast(store_id as string) = '4242'"), {}),
                  ("7_store_number_sort_lost_at_write", q.format("where store_id = 4242").replace("from sale", "from sale_unsorted"), {})]}
    spark.sql(q.format("")).collect(); rows = []
    for g in groups.values():
        first = None
        for name, sql, conf in g:
            r = fx.run(name, lambda s=sql: spark.sql(s), conf=conf); first = first or r.result
            assert r.result == first and r.result[0][0] > 0, name
            files, out = scan_of(r, "sale_id")
            rows.append([name[2:].replace("_", " "), files, out, round(sum(s["input_bytes"] for s in r.stages) / 1048576, 1), sorted(r.seconds)[1]])
    fx.save({"Results identical": True, "Rows": n, "Days": 90, "Files": len(list((DATA / "engine_sale").rglob("*.parquet")))})
    save("DE-01", scans=(["query", "files read", "rows out of the scan", "MB read", "seconds"], rows))
    for r in rows: print(r)


def stages():
    """What does each line of code start? Count the jobs, stages and tasks that Spark reports."""
    spark = session("DE-03", **{"spark.sql.shuffle.partitions": "8", "spark.sql.adaptive.enabled": "false", "spark.sql.autoBroadcastJoinThreshold": "-1"})
    table(spark, "event", lambda: spark.range(2_000_000).select("id", (h("id", 1) % 1000).alias("k"), (F.col("id") % 100).alias("v")).repartition(6))
    table(spark, "small", lambda: spark.range(1000).select(F.col("id").alias("k"), (F.col("id") % 10).alias("g")).coalesce(1))
    fx = Forensics(spark, "DE-03"); e, s = spark.table("event"), spark.table("small"); rows = []
    steps = [("select, where (no action)", lambda: e.where("v > 50").select("k")),
             ("count()", lambda: e.count()),
             ("where, select, write", lambda: e.where("v > 50").select("k").write.format("noop").mode("overwrite").save()),
             ("groupBy(k).count(), write", lambda: e.groupBy("k").count().write.format("noop").mode("overwrite").save()),
             ("join, groupBy(g), write", lambda: e.join(s, "k").groupBy("g").count().write.format("noop").mode("overwrite").save()),
             ("orderBy(id), write", lambda: e.orderBy("id").write.format("noop").mode("overwrite").save()),
             ("take(5)", lambda: e.take(5)),
             ("the join again, adaptive execution on", lambda: e.join(s, "k").groupBy("g").count().write.format("noop").mode("overwrite").save())]
    for i, (name, act) in enumerate(steps):
        spark.conf.set("spark.sql.adaptive.enabled", str("adaptive" in name).lower())
        spark.sparkContext.setJobGroup(f"s{i}", name); act(); fx._settle()
        jobs = [j for j in fx._get("jobs") if j.get("jobGroup") == f"s{i}"]
        done = [a for j in jobs for sid in j["stageIds"] for a in fx._get(f"stages/{sid}")]
        ran = {a["stageId"]: a for a in done if a["status"] == "COMPLETE"}
        skipped = sum(j["numSkippedStages"] for j in jobs)
        rows.append([name, len(jobs), len(ran), skipped, sum(a["numCompleteTasks"] for a in ran.values())]); print(rows[-1])
    save("DE-03", steps=(["code", "jobs", "stages run", "stages skipped", "tasks"], rows))


def shuffles():
    spark = session("DE-04", **{"spark.sql.shuffle.partitions": "16", "spark.sql.autoBroadcastJoinThreshold": "-1", "spark.sql.adaptive.autoBroadcastJoinThreshold": "-1"})
    table(spark, "click", lambda: spark.range(12_000_000).select((h("id", 1) % 60_000).alias("page"), (F.col("id") % 100).alias("ms"), F.sha2(F.col("id").cast("string"), 256).alias("session")).repartition(8))
    table(spark, "page", lambda: spark.range(60_000).select(F.col("id").alias("page"), (F.col("id") % 40).alias("section")).repartition(2))
    fx = Forensics(spark, "DE-04")
    pairs = [("1_collect_then_sum", "select page, aggregate(collect_list(ms), 0L, (a, x) -> a + x) s from click group by page"),
             ("2_sum", "select page, sum(ms) s from click group by page"),
             ("3_join_then_group", "select section, sum(ms) s from click join page using (page) group by section"),
             ("4_group_then_join", "select section, sum(s) s from (select page, sum(ms) s from click group by page) join page using (page) group by section"),
             ("5_carry_the_session", "select count(*) n, sum(ms) s, sum(length(session)) l from (select /*+ REPARTITION(16, page) */ * from click)"),
             ("6_only_what_is_used", "select count(*) n, sum(ms) s, 64L * count(*) l from (select /*+ REPARTITION(16, page) */ page, ms from click)")]
    spark.sql("select count(session) from click").collect(); rows, last = [], None
    for i, (name, sql) in enumerate(pairs):
        wrap = f"select count(*) n, sum(s) s from ({sql})" if i < 2 else sql
        r = fx.run(name, lambda s=wrap: spark.sql(s))
        if i % 2: assert r.result == last, (name, r.result[:2], last[:2])
        last = r.result
        tot = lambda k: sum(s[k] for s in r.stages)
        rows.append([name[2:].replace("_", " "), round(tot("shuffle_write") / 1048576, 1), round(tot("run_ms") / 1000, 1), sorted(r.seconds)[1]])
    fx.save({"Results identical": True, "Clicks": 12_000_000, "Pages": 60_000})
    save("DE-04", shuffles=(["query", "MB shuffled", "task seconds", "seconds"], rows))
    for r in rows: print(r)


def memory_child(heap):
    """Same sort, one heap size per process, because a heap can't be changed after start."""
    spark = session("DE-09", memory=heap, **{"spark.sql.shuffle.partitions": "8", "spark.sql.adaptive.enabled": "false"})
    fx = Forensics(spark, "DE-09")
    ex = fx._get("executors")[0]
    df = lambda: spark.range(0, 9_000_000, 1, 8).select(F.xxhash64("id").alias("k"), F.sha2(F.col("id").cast("string"), 256).alias("payload"))
    spark.range(1000).count()
    w = "(partition by pmod(k, 8) order by k)"
    t = time.perf_counter(); spark.sparkContext.setJobGroup("win", "win")
    n2 = df().selectExpr("k", "payload", f"lag(payload) over {w} p").selectExpr("sum(length(p)) l", "count(*) n").first(); dt = time.perf_counter() - t
    fx._settle(); jobs = [j for j in fx._get("jobs") if j.get("jobGroup") == "win"]
    st = [a for j in jobs for s in j["stageIds"] for a in fx._get(f"stages/{s}") if a["status"] == "COMPLETE"]
    out = dict(heap=heap, unified=ex["maxMemory"], seconds=round(dt, 1), spill=sum(a["diskBytesSpilled"] for a in st), gc=sum(a["jvmGcTime"] for a in st), run=sum(a["executorRunTime"] for a in st), result=list(n2))
    try:
        if heap == "1g": spark.range(0, 40_000_000, 1, 4).select(F.collect_list(F.concat(F.lit("x" * 40), "id")).alias("a")).select(F.size("a")).collect()
        out["error"] = ""
    except Exception as e:
        s = str(e); assert "java.lang.OutOfMemoryError" in s, s[:400]; out["error"] = "java.lang.OutOfMemoryError: " + s.split("java.lang.OutOfMemoryError: ")[1].split("\n")[0]
    print("RESULT " + json.dumps(out), flush=True); os._exit(0)


def memory():
    runs = []
    for heap in ("1g", "2g", "6g"):
        p = subprocess.run([sys.executable, __file__, "child", heap], capture_output=True, text=True, timeout=150)
        line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None); assert line, p.stderr[-1500:]
        runs.append(json.loads(line[7:])); print(runs[-1], flush=True)
    assert len({tuple(r["result"]) for r in runs}) == 1
    mb = lambda b: round(b / 1048576)
    save("DE-09", heaps=(["heap", "Spark's share, MB", "spilled to disk, MB", "GC, % of task time", "seconds"], [[r["heap"], mb(r["unified"]), mb(r["spill"]), round(100 * r["gc"] / r["run"], 1), r["seconds"]] for r in runs]),
         oom=(["attempt", "result"], [["one list of 40 million texts, 1 GB heap", runs[0]["error"]]]))


if __name__ == "__main__":
    if sys.argv[1] == "child": memory_child(sys.argv[2])
    {"DE-01": skipping, "DE-03": stages, "DE-04": shuffles, "DE-09": memory}[sys.argv[1]]()
