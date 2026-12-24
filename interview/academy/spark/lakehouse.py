"""Table formats that ran: what each commit writes (DE-11) and which concurrent commits fail (SQL-16).

  python interview/academy/spark/lakehouse.py delta conflicts|formats|layout  # Spark 4.3 with delta-spark 4.5.0
  python interview/academy/spark/lakehouse.py iceberg conflicts|formats   # needs a second environment: pyspark 4.1 with Iceberg 1.12.0

The jars come from Maven Central. Each run writes evidence/{DE-11,SQL-16}/<format>.json; lake_tables.py joins them.
"""
import json, shutil, sys, threading, time
from forensics import DATA, EVIDENCE, session
from pyspark.sql import functions as F

fmt = sys.argv[1]
ROOT = DATA / f"lake_{fmt}_{sys.argv[2]}"
shutil.rmtree(ROOT, ignore_errors=True)
conf = {"delta": {"spark.jars.packages": "io.delta:delta-spark_4.3_2.13:4.5.0", "spark.sql.extensions": "io.delta.sql.DeltaSparkSessionExtension",
                  "spark.sql.catalog.spark_catalog": "org.apache.spark.sql.delta.catalog.DeltaCatalog", "spark.sql.warehouse.dir": str(ROOT)},
        "iceberg": {"spark.jars.packages": "org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.12.0", "spark.sql.extensions": "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
                    "spark.sql.catalog.lake": "org.apache.iceberg.spark.SparkCatalog", "spark.sql.catalog.lake.type": "hadoop", "spark.sql.catalog.lake.warehouse": str(ROOT), "spark.sql.defaultCatalog": "lake"}}[fmt]
spark = session(f"LAKE-{fmt}", **conf, **{"spark.sql.shuffle.partitions": "4", "spark.sql.execution.pythonUDF.arrow.enabled": "false"})
sql = spark.sql
if fmt == "iceberg": sql("create namespace if not exists d")
name = lambda t: t if fmt == "delta" else f"d.{t}"
path = lambda t: ROOT / t if fmt == "delta" else ROOT / "d" / t


def kind(p):
    s = p.name
    if s.startswith(".") or s.endswith(".crc") or s in ("version-hint.text",) or "_staged_commits" in str(p): return None
    if fmt == "delta": return "metadata" if "_delta_log" in str(p) else "delete" if "deletion_vector" in s else "data"
    if "/metadata/" in str(p): return "metadata"
    return "delete" if "delete" in s or s.endswith(".puffin") else "data"


def files(t): return {p: p.stat().st_size for p in path(t).rglob("*") if p.is_file() and kind(p)}


def formats():
    t, rows, log = name("orders"), [], []
    mor = {"delta": "'delta.enableDeletionVectors'='{}'", "iceberg": "'format-version'='3','write.delete.mode'='{}'"}[fmt]
    for mode in ("copy-on-write", "merge-on-read"):
        flag = mor.format(str(mode == "merge-on-read").lower() if fmt == "delta" else mode)
        tab = "orders" if mode == "copy-on-write" else "orders_mor"; t = name(tab)
        sql(f"create table {t} (id bigint, amount double, note string) using {fmt} tblproperties ({flag})")
        def step(what, run):
            before = files(tab); run(); after = files(tab); new = {p: s for p, s in after.items() if p not in before}
            k = {x: [s for p, s in new.items() if kind(p) == x] for x in ("data", "delete", "metadata")}
            r = [fmt, mode, what, len(k["data"]), round(sum(k["data"]) / 1048576, 2), len(k["delete"]), round(sum(k["delete"]) / 1024, 2), len(k["metadata"])]
            rows.append(r); print(r, flush=True)
        step("insert 1,000,000 rows", lambda: spark.range(1_000_000).select("id", F.rand(7).alias("amount"), F.sha2(F.col("id").cast("string"), 256).alias("note")).coalesce(1).writeTo(t).append())
        step("delete one row", lambda: sql(f"delete from {t} where id = 500000"))
        assert spark.table(t).count() == 999_999
        if mode == "copy-on-write":
            step("rename a column", lambda: rename(t))
            v = {"delta": f"select count(*) from {t} version as of 1", "iceberg": f"select count(*) from {t} version as of {{}}"}[fmt]
            if fmt == "iceberg": v = v.format(sql(f"select snapshot_id from {t}.snapshots order by committed_at limit 1").first()[0])
            log.append([fmt, "rows in the first version, after the delete", sql(v).first()[0]])
        else:
            step("compact", lambda: compact(t))
            assert spark.table(t).count() == 999_999
    log.append([fmt, "unused files on disk before cleanup", unused(name("orders"), "orders")])
    save("DE-11", {"steps": rows, "log": log})


def rename(t):
    if fmt == "delta": sql(f"alter table {t} set tblproperties ('delta.columnMapping.mode'='name','delta.minReaderVersion'='2','delta.minWriterVersion'='5')")
    sql(f"alter table {t} rename column note to comment")


def compact(t):
    if fmt == "delta": sql(f"reorg table {t} apply (purge)")
    else: sql(f"call lake.system.rewrite_data_files(table => '{t}', options => map('rewrite-all','true'))")


def unused(t, tab):
    live = {r[0].split("/")[-1] for r in spark.table(t).select(F.input_file_name() if fmt == "delta" else F.col("_file")).distinct().collect()}
    return sum(1 for p in files(tab) if kind(p) == "data" and p.name not in live)


@F.udf("double")
def slow(v): time.sleep(5); return v


def race(tab, first, second):
    """`first` reads its snapshot and works for five seconds. `second` starts later and commits earlier."""
    out = {}
    def go(who, run):
        try: run(); out[who] = ("commits", time.time())
        except Exception as e: out[who] = (next((w for w in str(e).replace(":", " ").replace("]", " ").replace("[", " ").replace(".", " ").split() if "Concurrent" in w or "CONCURRENT" in w or "Validation" in w or "CommitFailed" in w), type(e).__name__), time.time()); print("   ", str(e)[:400].replace("\n", " "), flush=True)
    a = threading.Thread(target=go, args=("first", first)); a.start(); time.sleep(2.5)
    go("second", second); a.join()
    assert out["second"][1] < out["first"][1], "the overlap did not happen"
    return out["first"][0], out["second"][0]


def conflicts():
    rows = []
    def fresh(tab, props=""):
        t = name(tab); part = "partitioned by (region)"
        sql(f"create table {t} (id int, region string, balance double) using {fmt} {part} {props}")
        spark.createDataFrame([(1, "EU", 100.0), (2, "EU", 100.0), (3, "US", 100.0)], "id int, region string, balance double").coalesce(1).writeTo(t).append()
        return t
    def case(what, tab, a, b, props=""):
        t = fresh(tab, props); r = race(tab, lambda: a(t), lambda: b(t))
        state = "; ".join(f"{x.id}: {x.balance:g}" for x in spark.table(t).orderBy("id", "balance").collect())
        rows.append([fmt, what, r[1], r[0], state]); print(rows[-1], flush=True)
    upd = lambda i, v, s="{}": lambda t: sql(f"update {t} set balance = {s.format(v)} where id = {i} and region = '{'US' if i == 3 else 'EU'}'")
    spark.udf.register("slow", slow)
    case("append + append", "c1", lambda t: sql(f"insert into {t} select 4, 'EU', slow(1D)"), lambda t: sql(f"insert into {t} values (5, 'EU', 1D)"))
    case("update row 1 + update row 1", "c2", upd(1, "balance - 80", "slow({})"), upd(1, "balance - 50"))
    case("update row 1 + update row 2, same file", "c3", upd(1, "balance - 80", "slow({})"), upd(2, "balance - 50"))
    case("update row 1 + update row 3, other partition", "c4", upd(1, "balance - 80", "slow({})"), upd(3, "balance - 50"))
    total = lambda i, s: lambda t: sql(f"insert into {t} select {i}, 'EU', {s}(sum(balance)) from {t}")
    case("insert the total + insert the total", "c5", total(8, "slow"), total(9, ""))
    plain = lambda t: sql(f"insert into {t} values (5, 'EU', 1D)")
    case("insert the total + plain append", "c6", total(8, "slow"), plain)
    if fmt == "delta": case("the same, table set to Serializable", "c7", total(8, "slow"), plain, "tblproperties ('delta.isolationLevel'='Serializable')")
    keyed = lambda s, act: lambda t: sql(f"merge into {t} t using (select 9 as id, 'EU' as region, {s}(sum(balance)) as balance from {t}) s on t.id = s.id and t.region = 'EU' {act} when not matched then insert *")
    case("merge the total on its key, insert only", "c8", keyed("slow", ""), keyed("", ""))
    case("merge the total on its key, update or insert", "c9", keyed("slow", "when matched then update set *"), keyed("", "when matched then update set *"))
    save("SQL-16", {"races": rows})


def layout():
    """DE-12: the same four million rows in five layouts. How many files must a filter open?"""
    n, rows = 4_000_000, []
    h = lambda k: F.pmod(F.xxhash64("id", F.lit(k)), F.lit(100_000))
    src = spark.range(n).select("id", h(1).alias("customer_id"), h(2).alias("product_id"), (F.col("id") % 500).cast("double").alias("amount"))
    src.write.mode("overwrite").parquet(str(ROOT / "src")); src = spark.read.parquet(str(ROOT / "src"))
    spark.conf.set("spark.databricks.delta.optimize.maxFileSize", str(2 * 1048576)); spark.conf.set("spark.databricks.delta.optimize.minFileSize", str(2 * 1048576))
    def make(t, parts, after=None, cluster=""):
        sql(f"create table {t} (id bigint, customer_id bigint, product_id bigint, amount double) using delta {cluster} tblproperties ('delta.enableDeletionVectors'='false')")
        src.repartition(parts).writeTo(t).append()
        t0 = time.time()
        if after: sql(after)
        return time.time() - t0
    lay = [("400 small files", make("l1", 400)), ("compacted", make("l2", 400, "optimize l2")), ("sorted by customer", None),
           ("Z-order by customer, product", make("l4", 400, "optimize l4 zorder by (customer_id, product_id)")), ("liquid clustering on both", make("l5", 400, "optimize l5 full", "cluster by (customer_id, product_id)"))]
    sql("create table l3 (id bigint, customer_id bigint, product_id bigint, amount double) using delta"); files_now = sql("describe detail l2").first().numFiles
    src.repartitionByRange(files_now, "customer_id").sortWithinPartitions("customer_id").writeTo("l3").append()
    base = None
    for i, (what, rewrite) in enumerate(lay, 1):
        t = f"l{i}"; d = sql(f"describe detail {t}").first(); row = [what, d.numFiles, round(d.sizeInBytes / 1048576, 1)]
        for cond in ("customer_id = 4242", "product_id = 4242"):
            df = spark.table(t).where(cond); got = df.agg(F.count("*"), F.sum("id")); res = [tuple(got.first())]
            row.append(len({r[0] for r in spark.table(t).where(cond).select(F.input_file_name()).distinct().collect()})) ; row.append(scan_files(got))
            base = base or {}; assert base.setdefault(cond, res) == res
        times = []
        for _ in range(3): t0 = time.time(); spark.table(t).agg(F.sum("amount"), F.count("*")).collect(); times.append(time.time() - t0)
        rows.append(row + [round(sorted(times)[1], 2)]); print(rows[-1], flush=True)
    save("DE-12", {"DE-12:layouts": {"cols": ["layout", "files", "MB", "files with that customer", "files read for one customer", "files with that product", "files read for one product", "full scan (s)"], "rows": rows}})


def scan_files(df):
    df.collect(); plan = df._jdf.queryExecution().executedPlan()
    if "AdaptiveSparkPlan" in plan.getClass().getSimpleName(): plan = plan.executedPlan()
    found = []
    def walk(p):
        m = p.metrics()
        if m.contains("numFiles"): found.append(m.apply("numFiles").value())
        for x in [p.plan()] if "Stage" in p.getClass().getSimpleName() and "Query" in p.getClass().getSimpleName() else []: walk(x)
        c = p.children()
        for k in range(c.size()): walk(c.apply(k))
    walk(plan); return found[0]


def save(case, data):
    out = EVIDENCE / case; out.mkdir(exist_ok=True)
    import importlib.metadata as im
    (out / f"{fmt}.json").write_text(json.dumps({"environment": {"spark": spark.version, "package": conf["spark.jars.packages"], "classification": "EXECUTED"}} | data, indent=1) + "\n")


{"conflicts": conflicts, "formats": formats, "layout": layout}[sys.argv[2]]()
