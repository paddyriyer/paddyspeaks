"""Capture plans and *measured* runtime metrics from a live Spark application.

Metrics come from Spark's monitoring REST API (the same store the Spark UI renders).
Nothing here estimates or fills in a missing value.
"""
from __future__ import annotations

import json
import os
import re
import statistics
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from pyspark.sql import DataFrame, SparkSession

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"
DATA = Path(os.environ.get("ACADEMY_DATA", "/tmp/academy-data"))


def session(app: str, cores: int = 4, memory: str = "6g", **conf: str) -> SparkSession:
    b = (
        SparkSession.builder.master(f"local[{cores}]").appName(app)
        .config("spark.driver.memory", memory)
        .config("spark.ui.enabled", "true")
        .config("spark.ui.showConsoleProgress", "false")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.ui.explainMode", "formatted")
        # Vectored reads on the local filesystem bypass the counter behind inputBytes; turn them off so it is real.
        .config("spark.hadoop.parquet.hadoop.vectored.io.enabled", "false")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.host", "127.0.0.1")
    )
    for k, v in conf.items():
        b = b.config(k, v)
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def explain(df: DataFrame, mode: str) -> str:
    return df._sc._jvm.PythonSQLUtils.explainString(df._jdf.queryExecution(), mode)


def scrub(text: str) -> str:
    return re.sub(r"file:[^\s,\]\)]*/", "file:/.../", text)


@dataclass
class Run:
    name: str
    seconds: list[float]
    result: Any
    stages: list[dict] = field(default_factory=list)
    nodes: list[dict] = field(default_factory=list)
    final_plan: str = ""
    initial_plan: str = ""


class Forensics:
    def __init__(self, spark: SparkSession, case: str):
        self.spark, self.case, self.runs = spark, case, []
        self.out = EVIDENCE / case
        self.out.mkdir(parents=True, exist_ok=True)
        sc = spark.sparkContext
        self.base = f"{sc.uiWebUrl}/api/v1/applications/{sc.applicationId}"

    def _get(self, path: str) -> Any:
        with urllib.request.urlopen(f"{self.base}/{path}", timeout=30) as r:
            return json.load(r)

    def _settle(self) -> None:
        self.spark.sparkContext._jsc.sc().listenerBus().waitUntilEmpty()

    def run(self, name: str, build: Callable[[], DataFrame], repeats: int = 3,
            conf: dict[str, str] | None = None, action: str = "collect") -> Run:
        """Execute `repeats` times; metrics and plans describe the LAST repeat."""
        spark = self.spark
        old = {k: spark.conf.get(k, None) for k in (conf or {})}
        for k, v in (conf or {}).items():
            spark.conf.set(k, v)
        try:
            times, result, df = [], None, None
            for i in range(repeats):
                tag = f"{self.case}/{name}/{i}"
                spark.sparkContext.setJobGroup(tag, tag)
                df = build()
                t0 = time.perf_counter()
                if action == "collect":
                    result = sorted(tuple(r) for r in df.collect())
                else:
                    df.write.format("noop").mode("overwrite").save()
                times.append(round(time.perf_counter() - t0, 3))
            self._settle()
            jobs = [j for j in self._get("jobs") if j.get("jobGroup") == tag]
            stage_ids = sorted({s for j in jobs for s in j["stageIds"]})
            r = Run(name, times, result, self._stages(stage_ids))
            r.nodes = self._sql_nodes({j["jobId"] for j in jobs})
            r.initial_plan = scrub(explain(build(), "formatted"))
            r.final_plan = scrub(explain(df, "formatted")) if action == "collect" else ""
            for mode in ("extended", "cost"):
                (self.out / f"{name}.explain_{mode}.txt").write_text(scrub(explain(build(), mode)))
            (self.out / f"{name}.initial_plan.txt").write_text(r.initial_plan)
            if r.final_plan:
                (self.out / f"{name}.final_plan.txt").write_text(r.final_plan)
        finally:
            for k, v in old.items():
                spark.conf.unset(k) if v is None else spark.conf.set(k, v)
        self.runs.append(r)
        print(f"{name:34s} median={statistics.median(times):7.2f}s runs={times}", flush=True)
        return r

    def _stages(self, ids: list[int]) -> list[dict]:
        out = []
        for sid in ids:
            for att in self._get(f"stages/{sid}"):
                if att["status"] != "COMPLETE":
                    continue  # skipped stages re-used existing shuffle output
                tasks = self._get(f"stages/{sid}/{att['attemptId']}/taskList?length=20000")
                m = [t["taskMetrics"] for t in tasks if t.get("taskMetrics")]
                dur = sorted(t["duration"] for t in tasks)
                sr = sorted(x["shuffleReadMetrics"]["localBytesRead"] + x["shuffleReadMetrics"]["remoteBytesRead"] for x in m)
                rr = sorted(x["shuffleReadMetrics"]["recordsRead"] for x in m)
                q = lambda v, p: v[min(len(v) - 1, int(p * len(v)))] if v else 0
                out.append(dict(
                    stage=sid, attempt=att["attemptId"], name=att["name"], tasks=len(tasks),
                    dur_p50=q(dur, .5), dur_p95=q(dur, .95), dur_max=q(dur, 1),
                    sread_p50=q(sr, .5), sread_max=q(sr, 1), srec_p50=q(rr, .5), srec_max=q(rr, 1),
                    input_bytes=att["inputBytes"], input_records=att["inputRecords"],
                    output_bytes=att["outputBytes"],
                    shuffle_read=att["shuffleReadBytes"], shuffle_write=att["shuffleWriteBytes"],
                    mem_spill=att["memoryBytesSpilled"], disk_spill=att["diskBytesSpilled"],
                    run_ms=att["executorRunTime"], cpu_ms=att["executorCpuTime"] // 1_000_000,
                    gc_ms=att["jvmGcTime"], failed=att["numFailedTasks"],
                    fetch_wait_ms=sum(x["shuffleReadMetrics"]["fetchWaitTime"] for x in m),
                    peak_mem_max=max((x["peakExecutionMemory"] for x in m), default=0)))
        return out

    def _sql_nodes(self, job_ids: set[int]) -> list[dict]:
        found = []
        for e in self._get("sql?details=true&planDescription=false&length=5000"):
            if job_ids & set(e.get("successJobIds", [])):
                found += [dict(node=n["nodeName"], id=n["nodeId"], codegen=n.get("wholeStageCodegenId"),
                               metrics={m["name"]: m["value"] for m in n["metrics"]}) for n in e["nodes"]]
        return found

    def save(self, notes: dict[str, Any]) -> None:
        sc = self.spark.sparkContext
        env = dict(spark=self.spark.version, java=sc._jvm.System.getProperty("java.version"),
                   master=sc.master, driver_memory=sc.getConf().get("spark.driver.memory"),
                   classification="EXECUTED")
        body = dict(environment=env, notes=notes, runs=[
            {k: v for k, v in r.__dict__.items() if k not in ("initial_plan", "final_plan")} for r in self.runs])
        (self.out / "metrics.json").write_text(json.dumps(body, indent=1, default=str))
        mb = lambda b: f"{b / 1048576:.1f}"
        md = [f"# {self.case}: measured evidence", "", "Classification: **EXECUTED**. "
              f"Spark {env['spark']}, Java {env['java']}, `{env['master']}`, driver heap {env['driver_memory']}. "
              "Metrics are from the last repeat; stage IDs are real scheduler-stage IDs for this run and will differ on yours.", ""]
        md += [f"- **{k}**: {v}" for k, v in notes.items()] + ["",
              "| Variant | Runs (s) | Median (s) | Task time (s) | Shuffle write MB | Spill mem / disk MB |", "|---|---|---:|---:|---:|---:|"]
        for r in self.runs:
            s = r.stages
            md.append(f"| {r.name} | {', '.join(map(str, r.seconds))} | {statistics.median(r.seconds):.2f} | "
                      f"{sum(x['run_ms'] for x in s)/1000:.1f} | {mb(sum(x['shuffle_write'] for x in s))} | "
                      f"{mb(sum(x['mem_spill'] for x in s))} / {mb(sum(x['disk_spill'] for x in s))} |")
        for r in self.runs:
            md += ["", f"## {r.name}", "",
                   "| Stage | Tasks | Task ms p50 / p95 / max | Shuffle read MB p50 / max | Records p50 / max | Input MB | Input records | Shuffle write MB | GC ms | CPU ms | Spill disk MB |",
                   "|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|"]
            for x in r.stages:
                md.append(f"| {x['stage']} | {x['tasks']} | {x['dur_p50']} / {x['dur_p95']} / {x['dur_max']} | "
                          f"{mb(x['sread_p50'])} / {mb(x['sread_max'])} | {x['srec_p50']:,} / {x['srec_max']:,} | {mb(x['input_bytes'])} | "
                          f"{x['input_records']:,} | {mb(x['shuffle_write'])} | {x['gc_ms']} | {x['cpu_ms']} | {mb(x['disk_spill'])} |")
        (self.out / "EVIDENCE.md").write_text("\n".join(md) + "\n")
