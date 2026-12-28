"""DE-26: what Apache Hudi does with a declared key, late events, two writers and two read views.

  python interview/academy/spark/hudi_lab.py keys|order|races|files   # pyspark 4.1 with Hudi 1.2.1, Java 17+
  python interview/academy/spark/hudi_lab.py tables                   # joins evidence/DE-26/*.json, no Spark needed

HUDI_JAR may name a downloaded hudi-spark4.1-bundle_2.13; otherwise Spark fetches it from Maven Central.
"""
import json, os, shutil, sys, threading, time
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "evidence" / "DE-26"
part, PACKAGE = sys.argv[1], "org.apache.hudi:hudi-spark4.1-bundle_2.13:1.2.1"
OCC = {"hoodie.write.concurrency.mode": "optimistic_concurrency_control", "hoodie.cleaner.policy.failed.writes": "LAZY",
       "hoodie.write.lock.provider": "org.apache.hudi.client.transaction.lock.InProcessLockProvider"}


def start():
    global spark, sql, ROOT, F
    from forensics import DATA, session
    from pyspark.sql import functions as F
    ROOT = DATA / f"hudi_{part}"; shutil.rmtree(ROOT, ignore_errors=True)
    jar = {"spark.jars": os.environ["HUDI_JAR"]} if "HUDI_JAR" in os.environ else {"spark.jars.packages": PACKAGE}
    spark = session("HUDI", **jar, **{
        "spark.serializer": "org.apache.spark.serializer.KryoSerializer", "spark.kryo.registrator": "org.apache.spark.HoodieSparkKryoRegistrar",
        "spark.sql.extensions": "org.apache.spark.sql.hudi.HoodieSparkSessionExtension", "spark.sql.catalog.spark_catalog": "org.apache.spark.sql.hudi.catalog.HoodieCatalog",
        "spark.sql.warehouse.dir": str(ROOT), "spark.sql.shuffle.partitions": "4", "spark.sql.execution.pythonUDF.arrow.enabled": "false"})
    sql = spark.sql


def table(t, cols, props="", by="", kind="cow"):
    sql(f"create table {t} ({cols}) using hudi {by} tblproperties (type='{kind}', primaryKey='id'{props})")


def show(t, *cols): return "; ".join(" ".join(f"{v:g}" if isinstance(v, float) else str(v) for v in r) for r in spark.table(t).select(*cols).orderBy(*cols).collect())


def merge(t, row, cols):
    sql(f"merge into {t} t using (select * from values {row} as v({cols})) s on t.id = s.id when matched then update set * when not matched then insert *")


def keys():
    """The table declares primaryKey='id'. How often is id 1 in it afterwards?"""
    rows = []
    def case(what, t, second, props="", conf=None):
        table(t, "id int, v string, region string", props, "partitioned by (region)")
        sql(f"insert into {t} values (1, 'old', 'EU')")
        for k, v in (conf or {}).items(): sql(f"set {k}={v}")
        try: second(t); err = ""
        except Exception as e: err = "refused"; print("   ", str(e)[:300].replace("\n", " "))
        for k in conf or {}: sql(f"reset {k}")
        rows.append([what, err or show(t, "id", "v", "region"), spark.table(t).count()]); print(rows[-1], flush=True)
    ins, mv = (lambda t: sql(f"insert into {t} values (1, 'new', 'EU')")), (lambda t: merge(t, "(1, 'new', 'US')", "id, v, region"))
    case("insert, default settings", "k1", ins)
    case("insert, operation set to upsert", "k2", ins, conf={"hoodie.spark.sql.insert.into.operation": "upsert"})
    case("insert, duplicate policy drop", "k3", ins, conf={"hoodie.datasource.insert.dup.policy": "drop"})
    case("insert, duplicate policy fail", "k4", ins, conf={"hoodie.datasource.insert.dup.policy": "fail"})
    case("merge, same region", "k5", lambda t: merge(t, "(1, 'new', 'EU')", "id, v, region"))
    case("merge, id moved to another region", "k6", mv)
    case("the same, global simple index", "k7", mv, ", 'hoodie.index.type'='GLOBAL_SIMPLE'")
    case("the same, global record index", "k8", mv, ", 'hoodie.index.type'='GLOBAL_RECORD_LEVEL_INDEX', 'hoodie.metadata.global.record.level.index.enable'='true'")
    save({"keys": rows})


def order():
    """'paid' happened at 20 and arrives first. 'placed' happened at 10 and arrives last. In between, the row may be deleted."""
    rows = []
    put = lambda t, row: merge(t, row, "id, status, ts")
    between = [("nothing", lambda t: None), ("delete from … where id = 1", lambda t: sql(f"delete from {t} where id = 1")),
               ("the same delete, then compaction", lambda t: (sql(f"delete from {t} where id = 1"), compact(t))),
               ("merge … then delete, source ts = 30", lambda t: sql(f"merge into {t} t using (select 1 as id, 'gone' as status, 30 as ts) s on t.id = s.id when matched then delete")),
               ("a row with status deleted, ts = 30", lambda t: put(t, "(1, 'deleted', 30)"))]
    for i, (what, act) in enumerate(between):
        row = [what]
        for kind, field in (("cow", ""), ("cow", "ts"), ("mor", ""), ("mor", "ts")):
            if kind == "cow" and "compaction" in what: row.append("–"); continue
            seen = set()
            for n in range(2):   # twice: the result must not depend on luck
                t = f"o{i}_{kind}{field}{n}"; table(t, "id int, status string, ts int", f", orderingFields='{field}'" if field else "", kind=kind)
                put(t, "(1, 'paid', 20)"); act(t); put(t, "(1, 'placed', 10)"); r = show(t, "status", "ts")
                if kind == "mor": compact(t); assert show(t, "status", "ts") == r, "compaction changed the answer"
                seen.add(r or "no row")
            assert len(seen) == 1, seen; row += seen
        rows.append(row); print(row, flush=True)
    save({"order": rows})


def compact(t):
    sql(f"call run_compaction(op => 'scheduleandexecute', table => '{t}', options => 'hoodie.compact.inline.max.delta.commits=1')").collect()


def races():
    """The first job starts and works for five seconds. The second starts later and commits earlier."""
    spark.udf.register("slow", F.udf(lambda v: (time.sleep(5), v)[1], "double")); rows = []
    upd = lambda i, reg: lambda f: f"update {{t}} set balance = {f}(balance - 50) where id = {i} and region = '{reg}'"
    add = lambda i: lambda f: f"insert into {{t}} select {i}, {f}(1D), 'EU'"
    cases = [("append + append", add(4), add(5)), ("update row 1 + update row 1", upd(1, "EU"), upd(1, "EU")),
             ("update row 1 + update row 2, same file", upd(1, "EU"), upd(2, "EU")), ("update row 1 + update row 3, other partition", upd(1, "EU"), upd(3, "US"))]
    for mode, conf in (("default", {}), ("optimistic", OCC)):
        for k, v in conf.items(): sql(f"set {k}={v}")
        for i, (what, a, b) in enumerate(cases):
            t, out = f"r_{mode}{i}", {}
            table(t, "id int, balance double, region string", by="partitioned by (region)")
            sql(f"insert into {t} values (1, 100D, 'EU'), (2, 100D, 'EU'), (3, 100D, 'US')")
            def go(who, stmt):
                try: sql(stmt.format(t=t)); out[who] = "commits"
                except Exception as e:
                    m = str(e); out[who] = "write conflict" if "HoodieWriteConflictException" in m else "other: " + m[:200].replace("\n", " ")
                    print("   ", who, m[:260].replace("\n", " "), flush=True)
            th = threading.Thread(target=go, args=("first", a("slow"))); th.start(); time.sleep(3)
            assert list((ROOT / t / ".hoodie" / "timeline").glob("*.inflight")), "the first job has not started"
            go("second", b("")); th.join()
            rolled = len(list((ROOT / t / ".hoodie" / "timeline").glob("*.rollback")))
            rows.append([mode, what, out["second"], out["first"], rolled, show(t, "id", "balance")]); print(rows[-1], flush=True)
    save({"races": rows})


def files():
    """A million rows in ten file groups. 100 rows spread over all of them change. What is written, and what do readers see?"""
    rows, seen = [], []
    def disk(t): return {p: p.stat().st_size for p in (ROOT / t).rglob("*") if p.is_file() and ".hoodie" not in str(p.relative_to(ROOT)) and not p.name.endswith(".crc")}
    for kind in ("cow", "mor"):
        t = f"f_{kind}"; table(t, "id bigint, amount double, note string", kind=kind)
        def step(what, run):
            before = disk(t); run(); new = {p: s for p, s in disk(t).items() if p not in before}
            base, log = [s for p, s in new.items() if p.suffix == ".parquet"], [s for p, s in new.items() if ".log." in p.name]
            rows.append([kind, what, len(base), round(sum(base) / 1048576, 2), len(log), round(sum(log) / 1024, 1)]); print(rows[-1], flush=True)
        def look(when):
            n = lambda q: spark.read.format("hudi").option("hoodie.datasource.query.type", q).load(str(ROOT / t)).where("amount = -1").count()
            seen.append([kind, when, n("snapshot"), n("read_optimized")]); print(seen[-1], flush=True)
        spark.range(0, 1_000_000, 1, 10).select("id", F.rand(7).alias("amount"), F.sha2(F.col("id").cast("string"), 256).alias("note")).createOrReplaceTempView("src")
        sql("set hoodie.spark.sql.insert.into.operation=bulk_insert");
        step("load 1,000,000 rows", lambda: sql(f"insert into {t} select * from src")); sql("reset hoodie.spark.sql.insert.into.operation")
        step("update 100 rows", lambda: sql(f"update {t} set amount = -1 where id % 10000 = 77")); look("after the update")
        if kind == "mor":
            step("compact", lambda: compact(t)); look("after compaction")
        assert spark.table(t).count() == 1_000_000
    save({"files": rows, "seen": seen})


def save(data):
    OUT.mkdir(exist_ok=True)
    env = {"spark": spark.version, "package": PACKAGE, "classification": "EXECUTED"}
    (OUT / f"{part}.json").write_text(json.dumps({"environment": env} | data, indent=1) + "\n")


def tables():
    get = lambda p: json.loads((OUT / f"{p}.json").read_text()); name = {"cow": "copy-on-write", "mor": "merge-on-read"}
    k, o, r, f = get("keys")["keys"], get("order")["order"], get("races")["races"], get("files")
    assert all(x[2] == "commits" for x in r)
    # In default mode a failed first job is only called "rolled back" if the timeline holds the rollback.
    word = lambda x: x[3] if not x[3].startswith("other") else "rolled back by the second" if x[4] else "fails"
    pair = {(x[0], x[1]): word(x) for x in r}
    out = {"DE-26:keys": {"cols": ["second statement for id 1", "rows afterwards (id, value, region)"], "rows": [x[:2] for x in k]},
           "DE-26:order": {"cols": ["between paid (20) and the late placed (10)", "copy-on-write, no ordering", "copy-on-write, orderingFields = ts", "merge-on-read, no ordering", "merge-on-read, orderingFields = ts"], "rows": o},
           "DE-26:races": {"cols": ["first job + second job", "first job, default settings", "first job, optimistic mode"], "rows": [[x[1], pair["default", x[1]], pair["optimistic", x[1]]] for x in r if x[0] == "default"]},
           "DE-26:files": {"cols": ["table type", "step", "new Parquet files", "MB", "new log files", "KB"], "rows": [[name[x[0]], *x[1:]] for x in f["files"]]},
           "DE-26:seen": {"cols": ["table type", "when", "changed rows in a snapshot query", "changed rows in a read-optimized query"], "rows": [[name[x[0]], *x[1:]] for x in f["seen"]]}}
    (OUT / "tables.json").write_text(json.dumps(out, indent=1) + "\n")


if part != "tables": start()
{"keys": keys, "order": order, "races": races, "files": files, "tables": tables}[part]()
