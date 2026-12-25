"""DE-14: change data capture from a real PostgreSQL: polling against the log.

  python interview/academy/postgres/lab.py       starts its own server on port 55432 and removes it again (about 20 s)

Needs PostgreSQL 14+ binaries (PG_BIN, default /usr/lib/postgresql/16/bin) and psql. Writes evidence/DE-14/tables.json.
"""
import json, os, pwd, re, shutil, subprocess, tempfile
from pathlib import Path

BIN = Path(os.environ.get("PG_BIN", "/usr/lib/postgresql/16/bin"))
OUT = Path(__file__).resolve().parents[1] / "evidence" / "DE-14"
tmp = Path(tempfile.mkdtemp(prefix="academy-pg-")); data = tmp / "data"
user = "postgres" if os.geteuid() == 0 else pwd.getpwuid(os.geteuid()).pw_name      # the server refuses to run as root
if os.geteuid() == 0: shutil.chown(tmp, "postgres")


def sh(*a, **k):
    a = [str(x) for x in a]
    if os.geteuid() == 0: a = ["runuser", "-u", "postgres", "--", *a]
    return subprocess.run(a, check=True, capture_output=True, text=True, cwd="/", **k).stdout


def q(sql):
    out = sh("psql", "-h", tmp, "-p", 55432, "-U", user, "-d", "postgres", "-qAt", "-F", "|", "-v", "ON_ERROR_STOP=1", "-c", sql)
    return [l.split("|") for l in out.strip().splitlines()]


class Session:
    """A second connection that keeps its transaction open."""
    def __init__(self):
        a = ["psql", "-h", str(tmp), "-p", "55432", "-U", user, "-d", "postgres", "-qAt"]
        if os.geteuid() == 0: a = ["runuser", "-u", "postgres", "--", *a]
        self.p = subprocess.Popen(a, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd="/")
    def run(self, sql):
        self.p.stdin.write(sql + ";\nselect 'done';\n"); self.p.stdin.flush()
        while self.p.stdout.readline().strip() != "done": pass
    def close(self): self.p.stdin.close(); self.p.wait(10)


def main():
    sh(BIN / "initdb", "-D", data, "-A", "trust", "-U", user)
    sh(BIN / "pg_ctl", "-D", data, "-w", "-l", tmp / "log", "-o",
       f"-p 55432 -k {tmp} -c listen_addresses='' -c wal_level=logical -c max_wal_size=64MB -c min_wal_size=32MB", "start")
    try:
        q("create table orders(id bigserial primary key, status text, updated_at timestamptz default clock_timestamp())")
        q("select pg_create_logical_replication_slot('cdc', 'test_decoding')")
        poll = lambda mark: q(f"select id, status, updated_at from orders where updated_at > '{mark}' order by updated_at")
        got, mark, steps = {}, "-infinity", []

        def poller(label):
            nonlocal mark
            rows = poll(mark)
            for i, s, t in rows: got[i] = s
            if rows: mark = rows[-1][2]
            steps.append([label, ", ".join(f"{i} {s}" for i, s, _ in rows) or "nothing", len(got)])
        slow = Session()
        slow.run("begin"); slow.run("insert into orders(status) values ('new')")           # id 1, stamped now, not committed
        q("insert into orders(status) values ('new')")                                     # id 2, committed at once
        poller("order 1 is still in an open transaction")
        slow.run("commit"); slow.close(); poller("order 1 has committed")
        q("insert into orders(status) values ('new')"); poller("order 3 added")
        q("update orders set status = 'paid', updated_at = clock_timestamp() where id = 3")
        q("update orders set status = 'shipped', updated_at = clock_timestamp() where id = 3"); poller("order 3: paid, then shipped")
        q("delete from orders where id = 2"); poller("order 2 deleted")
        truth = {i: s for i, s in q("select id, status from orders")}

        log = [r[-1] for r in q("select data from pg_logical_slot_peek_changes('cdc', null, null)")]
        changes, applied = [], {}
        for l in log:
            m = re.match(r"table public\.orders: (\w+): id\[bigint\]:(\d+)(?: status\[text\]:'(\w+)')?", l)
            if not m: continue
            op, i, s = m.groups(); changes.append([len(changes) + 1, op.lower(), int(i), s])
            if op == "DELETE": applied.pop(i)
            else: applied[i] = s
        show = lambda d: "; ".join(f"{i} {s}" for i, s in sorted(d.items()))
        assert applied == truth and got != truth, (applied, got, truth)
        q("select count(*) from pg_logical_slot_get_changes('cdc', null, null)")

        disk = lambda: int(q("select sum(size) from pg_ls_waldir()")[0][0])
        wal = [["reader is up to date", round(disk() / 1048576)]]
        q("create table noise(t text)")
        for _ in range(6): q("insert into noise select repeat(md5(i::text), 10) from generate_series(1, 100000) i"); q("checkpoint")
        wal.append(["reader stopped, other table written", round(disk() / 1048576)])
        q("select pg_drop_replication_slot('cdc')"); q("checkpoint"); q("checkpoint")
        wal.append(["slot dropped", round(disk() / 1048576)])
        OUT.mkdir(parents=True, exist_ok=True)
        T = {"polls": (["what happened", "rows the query returned", "orders in the copy"], steps),
             "log": (["order in the log", "change", "id", "status"], changes),
             "result": (["table", "content at the end"], [["source", show(truth)], ["copy made by polling", show(got)], ["copy made from the log", show(applied)]]),
             "wal": (["situation", "log on disk, MB"], wal),
             "run": (["PostgreSQL"], [[q("show server_version")[0][0].split(" ")[0]]])}
        (OUT / "tables.json").write_text(json.dumps({f"DE-14:{k}": {"cols": c, "rows": r} for k, (c, r) in T.items()}, indent=1) + "\n")
        for k, (c, r) in T.items(): print(k, *r, sep="\n   ")
    finally:
        sh(BIN / "pg_ctl", "-D", data, "-m", "immediate", "stop"); shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
