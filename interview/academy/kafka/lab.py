"""DE-15 and DE-17 on a real Kafka broker: ordering, groups, offsets, transactions and a crash between two systems.

  KAFKA_HOME=/path/to/kafka_2.13-4.4.0 python interview/academy/kafka/lab.py

Starts one KRaft broker on port 19092 in a temporary folder, runs, stops it, and writes evidence/{DE-15,DE-17}/tables.json.
One broker: nothing here proves replication or failover.
"""
import json, os, shutil, sqlite3, subprocess, tempfile, time
from collections import defaultdict
from pathlib import Path
from confluent_kafka import Consumer, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, ConfigResource, NewPartitions, NewTopic

HOME, EVIDENCE = Path(os.environ["KAFKA_HOME"]), Path(__file__).resolve().parents[1] / "evidence"
B = "127.0.0.1:19092"
T, tables = defaultdict(dict), None


def broker(work):
    cfg = work / "server.properties"
    cfg.write_text(f"""process.roles=broker,controller
node.id=1
controller.quorum.voters=1@127.0.0.1:19093
listeners=PLAINTEXT://127.0.0.1:19092,CONTROLLER://127.0.0.1:19093
advertised.listeners=PLAINTEXT://{B}
controller.listener.names=CONTROLLER
listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
log.dirs={work / 'logs'}
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
group.initial.rebalance.delay.ms=0
log.cleaner.backoff.ms=500
log.retention.check.interval.ms=1000
""")
    sh = lambda s, *a: [str(HOME / "bin" / s), *map(str, a)]
    uid = subprocess.run(sh("kafka-storage.sh", "random-uuid"), capture_output=True, text=True).stdout.split()[-1]
    subprocess.run(sh("kafka-storage.sh", "format", "-t", uid, "-c", cfg), check=True, capture_output=True)
    p = subprocess.Popen(sh("kafka-server-start.sh", cfg), stdout=open(work / "broker.log", "w"), stderr=subprocess.STDOUT)
    admin = AdminClient({"bootstrap.servers": B, "log_level": 0})
    for _ in range(60):
        try: admin.list_topics(timeout=1); return p, admin
        except Exception: time.sleep(.5)
    p.terminate(); raise SystemExit((work / "broker.log").read_text()[-2000:])


def topic(name, parts, **conf):
    for f in admin.create_topics([NewTopic(name, parts, 1, config={k.replace("_", "."): str(v) for k, v in conf.items()})]).values(): f.result()
    time.sleep(.5)


def send(name, records, **kw):
    """Returns {key: set of partitions}."""
    where, p = defaultdict(set), Producer({"bootstrap.servers": B, "enable.idempotence": True} | kw)
    def done(err, m): assert err is None, err; where[m.key().decode() if m.key() else None].add(m.partition())
    for k, v in records: p.produce(name, key=k, value=None if v is None else str(v), on_delivery=done)
    p.flush(); return where


def consumer(group, **kw):
    return Consumer({"bootstrap.servers": B, "group.id": group, "auto.offset.reset": "earliest", "enable.auto.commit": False, "session.timeout.ms": 6000, "heartbeat.interval.ms": 500} | kw)


def drain(c, quiet=2.0):
    out, last = [], time.time() + 15                          # joining the group can take a while: wait longer for the first message
    while time.time() - last < quiet:
        m = c.poll(.2)
        if m and not m.error(): out.append(m); last = time.time()
    assert out, "read nothing: a check on an empty list proves nothing"
    return out


def ordering():
    topic("orders", 3)
    where = send("orders", [(f"order-{i}", f"{i}:{step}") for step in ("created", "paid", "shipped") for i in range(1000)])
    c = consumer("g-order"); c.subscribe(["orders"]); got = drain(c); c.close()
    assert len(got) == 3000
    per_key = defaultdict(list)
    for m in got: per_key[m.key().decode()].append(m.value().decode().split(":")[1])
    assert all(v == ["created", "paid", "shipped"] for v in per_key.values()) and all(len(p) == 1 for p in where.values())
    seq = [m.value().decode().split(":")[1] for m in got]; rank = {"created": 0, "paid": 1, "shipped": 2}
    crossings = sum(1 for a, b in zip(seq, seq[1:]) if rank[b] < rank[a])
    T["DE-15"]["order"] = {"cols": ["question", "answer"], "rows": [["orders whose own events came out of order", 0], ["times a step was followed by an earlier step of another order", crossings]]}
    assert crossings > 0
    # more partitions: the same key moves
    keys = [f"customer-{i}" for i in range(1000)]
    topic("grow", 6); before = send("grow", [(k, 1) for k in keys])
    admin.create_partitions([NewPartitions("grow", 9)])["grow"].result(); time.sleep(1)
    after = send("grow", [(k, 2) for k in keys], **{"topic.metadata.refresh.interval.ms": 500})
    moved = sum(before[k] != after[k] for k in keys)
    T["DE-15"]["grow"] = {"cols": ["keys", "partitions before", "partitions after", "keys that moved"], "rows": [[1000, 6, 9, moved]]}


def groups():
    topic("work", 4); send("work", [(f"k{i}", i) for i in range(4000)])
    rows = []
    for n in (1, 2, 4, 6):
        cs = [consumer(f"g-{n}") for _ in range(n)]
        for c in cs: c.subscribe(["work"])
        end = time.time() + 25
        while time.time() < end:
            for c in cs: c.poll(.05)
            sizes = [len(c.assignment()) for c in cs]
            if sum(sizes) == 4 and sum(s > 0 for s in sizes) == min(n, 4): break
        rows.append([n, ", ".join(map(str, sorted(sizes, reverse=True))), sum(s == 0 for s in sizes)])
        for c in cs: c.close()
    T["DE-15"]["groups"] = {"cols": ["consumers in the group", "partitions each one gets", "idle consumers"], "rows": rows}


def crash(commit_first):
    """Ten messages, a crash while handling number 6, then a restart of the same group."""
    g, handled = f"g-crash-{commit_first}", []
    c = consumer(g); c.subscribe(["ten"]); n = 0
    while n < 6:
        m = c.poll(.5)
        if not m or m.error(): continue
        n += 1
        if commit_first: c.commit(m, asynchronous=False)
        if n == 6 and commit_first: break                    # offset stored, work not done
        handled.append(int(m.value()))
        if n == 6: break                                     # work done, offset not stored
        if not commit_first: c.commit(m, asynchronous=False)
    c.close()
    c = consumer(g); c.subscribe(["ten"]); handled += [int(m.value()) for m in drain(c)]; c.close()
    lost = sorted(set(range(1, 11)) - set(handled)); twice = sorted({v for v in handled if handled.count(v) > 1})
    return ["commit, then work" if commit_first else "work, then commit", ", ".join(map(str, lost)) or "none", ", ".join(map(str, twice)) or "none"]


def offsets():
    topic("ten", 1); send("ten", [("k", i) for i in range(1, 11)])
    T["DE-15"]["crash"] = {"cols": ["order of the two steps", "lost", "handled twice"], "rows": [crash(True), crash(False)]}
    # retention does not wait for consumers
    topic("short", 1, retention_ms=1500, segment_ms=1000, segment_bytes=1048576)
    send("short", [("k", i) for i in range(5)]); time.sleep(3); send("short", [("k", i) for i in range(5, 10)])
    c, low = consumer("g-late"), 0
    for _ in range(40):
        low, high = c.get_watermark_offsets(TopicPartition("short", 0), timeout=5)
        if low: break
        time.sleep(1)
    c.close(); T["DE-15"]["retention"] = {"cols": ["messages written", "messages still readable", "messages this group had read"], "rows": [[high, high - low, 0]]}


def transactions():
    topic("ledger", 1)
    p = Producer({"bootstrap.servers": B, "transactional.id": "ledger-writer"}); p.init_transactions()
    for values, ok in ((("a1", "a2"), True), (("b1", "b2"), False), (("c1",), True)):
        p.begin_transaction()
        for v in values: p.produce("ledger", v)
        p.flush(); p.commit_transaction() if ok else p.abort_transaction()
    rows = []
    for iso in ("read_uncommitted", "read_committed"):
        c = consumer(f"g-{iso}", **{"isolation.level": iso}); c.subscribe(["ledger"]); rows.append([iso, ", ".join(m.value().decode() for m in drain(c))]); c.close()
    T["DE-17"]["isolation"] = {"cols": ["isolation.level", "messages the consumer sees"], "rows": rows}


def copy_job(crash_at=None):
    """payments -> doubled, exactly once inside Kafka: output and input offsets commit in one transaction."""
    c = consumer("g-copy", **{"isolation.level": "read_committed"}); c.subscribe(["payments"])
    p = Producer({"bootstrap.servers": B, "transactional.id": "copy-job"}); p.init_transactions()
    n, idle = 0, time.time() + 15
    while time.time() - idle < 2:
        m = c.poll(.2)
        if not m or m.error(): continue
        idle = time.time(); n += 1; p.begin_transaction(); p.produce("doubled", str(int(m.value()) * 2))
        if n == crash_at: p.flush(); c.close(); return       # output written, transaction still open
        p.send_offsets_to_transaction([TopicPartition(m.topic(), m.partition(), m.offset() + 1)], c.consumer_group_metadata()); p.commit_transaction()
    c.close()


def to_database(db, mode, crash_at=None):
    """payments -> SQLite. The database can't join a Kafka transaction."""
    c = consumer(f"g-db-{mode}"); tp = TopicPartition("payments", 0)
    if mode == "offset stored with the rows":
        row = db.execute("select next from progress").fetchone(); c.assign([TopicPartition("payments", 0, row[0] if row else 0)])
    else: c.subscribe(["payments"])
    n, idle = 0, time.time() + 15
    while time.time() - idle < 2:
        m = c.poll(.2)
        if not m or m.error(): continue
        idle = time.time(); n += 1
        with db:
            if mode == "key and upsert": db.execute("insert into paid values (?, ?) on conflict (id) do nothing", (f"{m.partition()}-{m.offset()}", int(m.value())))
            else: db.execute("insert into paid values (null, ?)", (int(m.value()),))
            if mode == "offset stored with the rows": db.execute("insert or replace into progress values (0, ?)", (m.offset() + 1,))
        if n == crash_at: break                              # row committed, Kafka offset not
        if mode != "offset stored with the rows": c.commit(m, asynchronous=False)
    c.close()


def end_to_end():
    topic("payments", 1); topic("doubled", 1); send("payments", [("k", 10)] * 10)
    copy_job(crash_at=4); copy_job()
    c = consumer("g-check", **{"isolation.level": "read_committed"}); c.subscribe(["doubled"]); got = [int(m.value()) for m in drain(c)]; c.close()
    rows = [["Kafka to Kafka, one transaction", len(got), sum(got) // 2]]
    for mode in ("plain insert", "key and upsert", "offset stored with the rows"):
        db = sqlite3.connect(":memory:"); db.executescript("create table paid(id text primary key, amount int); create table progress(p integer primary key, next int);")
        to_database(db, mode, crash_at=4); to_database(db, mode)
        rows.append([f"Kafka to a database, {mode}", *db.execute("select count(*), sum(amount) from paid").fetchone()])
    T["DE-17"]["crash"] = {"cols": ["pipeline, with a crash at message 4", "rows (10 sent)", "total (100 sent)"], "rows": rows}


work = Path(tempfile.mkdtemp(prefix="kafka-lab-"))
proc, admin = broker(work)
try:
    for step in (ordering, groups, offsets, transactions, end_to_end): t = time.time(); step(); print(step.__name__, f"{time.time() - t:.0f} s", flush=True)
finally:
    proc.terminate(); proc.wait(20); shutil.rmtree(work, ignore_errors=True)
for case, ts in T.items():
    out = EVIDENCE / case; out.mkdir(exist_ok=True)
    env = {"kafka": HOME.name, "brokers": 1, "classification": "EXECUTED"}
    (out / "tables.json").write_text(json.dumps({"environment": env} | {f"{case}:{k}": v for k, v in ts.items()}, indent=1) + "\n")
    for k, v in ts.items(): print(case, k, v["cols"], *v["rows"], sep="\n   ")
