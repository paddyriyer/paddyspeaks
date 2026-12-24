"""DE-16: event time, a watermark, and exactly which late events it drops. Deterministic: one file per micro-batch.

  python interview/academy/spark/de16_watermark.py     # writes evidence/DE-16/tables.json
"""
import json, shutil
from collections import Counter
from forensics import DATA, EVIDENCE, session
from pyspark.sql.functions import window

# (event id, minutes after 10:00). Windows last 10 minutes; the watermark allows 10 minutes of lateness.
BATCHES = [[("a", 1), ("b", 4)], [("c", 12), ("d", 3)], [("e", 21)], [("f", 7), ("g", 14)], [("h", 35)], [("i", 24)], [("j", 60)]]
hm = lambda m: f"{10 + m // 60}:{m % 60:02d}"

spark = session("DE-16", **{"spark.sql.shuffle.partitions": "2"})
base = DATA / "topic_stream"
shutil.rmtree(base, ignore_errors=True); (base / "in").mkdir(parents=True)
sent = {}                                        # window start -> (count, after which input file)
current = 0


def collect(df, epoch):
    for r in df.collect():
        assert r.start not in sent, "append mode sends each window once"
        sent[r.start] = (r.n, current)


events = spark.readStream.schema("id string, ts timestamp").option("maxFilesPerTrigger", 1).json(str(base / "in"))
counts = events.withWatermark("ts", "10 minutes").groupBy(window("ts", "10 minutes")).count().selectExpr("date_format(window.start, 'HH:mm') as start", "count as n")
q = counts.writeStream.outputMode("append").foreachBatch(collect).option("checkpointLocation", str(base / "ck")).start()
for current, batch in enumerate(BATCHES, 1):
    (base / "in" / f"{current}.json").write_text("".join(json.dumps({"id": e, "ts": f"2026-03-01T{hm(m)}:00Z"}) + "\n" for e, m in batch))
    q.processAllAvailable()
progress = [p for p in (json.loads(p.json) if hasattr(p, "json") else p for p in q.recentProgress) if p["numInputRows"]]
q.stop()
assert len(progress) == len(BATCHES)
log = [[i, ", ".join(f"{e} ({hm(m)})" for e, m in b), "none yet" if p["eventTime"]["watermark"].startswith("1970") else p["eventTime"]["watermark"][11:16],
        p["stateOperators"][0]["numRowsDroppedByWatermark"]] for i, (b, p) in enumerate(zip(BATCHES, progress), 1)]
truth = Counter(m // 10 * 10 for b in BATCHES for _, m in b)
windows = [[hm(w), n, *sent.get(hm(w), (None, None))] for w, n in sorted(truth.items())]
out = EVIDENCE / "DE-16"; out.mkdir(exist_ok=True)
(out / "tables.json").write_text(json.dumps({"environment": {"spark": spark.version, "classification": "EXECUTED"},
    "DE-16:log": {"cols": ["file", "events (event time)", "watermark while processing", "dropped"], "rows": log},
    "DE-16:windows": {"cols": ["window start", "events that happened", "count sent", "sent after file"], "rows": windows}}, indent=1) + "\n")
print(*log, *windows, sep="\n")
