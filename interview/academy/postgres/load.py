"""PY-22: reading from and writing to a database in bulk. Real PostgreSQL over a socket, so without network delay.

  python interview/academy/postgres/load.py        about a minute
"""
import statistics, subprocess, sys, time, tracemalloc
import psycopg
from server import server, write

N = 200_000


def main():
    with server() as dsn, psycopg.connect(dsn) as con:
        cur = con.cursor(); con.execute("create table target(id int primary key, customer int, amount numeric(10,2), note text)"); con.commit()
        rows = [(i, i % 5000, f"{i % 900}.{i % 100:02d}", f"order number {i}") for i in range(N)]

        def each(k):
            for r in rows[:k]: con.execute("insert into target values (%s, %s, %s, %s)", r); con.commit()
        def one_tx(k):
            for r in rows[:k]: con.execute("insert into target values (%s, %s, %s, %s)", r)
            con.commit()
        def many(k): cur.executemany("insert into target values (%s, %s, %s, %s)", rows[:k]); con.commit()
        def copy(k):
            with cur.copy("copy target from stdin") as c:
                for r in rows[:k]: c.write_row(r)
            con.commit()
        def staged(k):
            con.execute("create temp table stage (like target) on commit drop")
            with cur.copy("copy stage from stdin") as c:
                for r in rows[:k]: c.write_row(r)
            con.execute("insert into target select * from stage on conflict (id) do update set customer = excluded.customer, amount = excluded.amount, note = excluded.note"); con.commit()
        speed = []
        for name, f, k in (("insert, commit after each row", each, 5000), ("insert, one commit", one_tx, 20_000), ("executemany", many, 50_000), ("COPY", copy, N), ("COPY to a staging table, then upsert", staged, N)):
            ts = []
            for _ in range(3): con.execute("truncate target"); con.commit(); t = time.perf_counter(); f(k); ts.append(time.perf_counter() - t)
            assert con.execute("select count(*) from target").fetchone()[0] == k; con.commit(); speed.append([name, round(k / statistics.median(ts))])
        staged(N); assert con.execute("select count(*) from target").fetchone()[0] == N; con.commit()          # a second time: nothing doubles

        read = []
        for name, kind in (("fetchall()", "all"), ("fetchmany(2000), normal cursor", "many"), ("server-side cursor", "server")):      # a fresh process each: freed memory would hide the growth
            p = subprocess.run([sys.executable, __file__, kind, dsn], capture_output=True, text=True, check=True).stdout.split(); read.append([name, float(p[0]), int(p[1])])

        # pages with offset while somebody else deletes
        con.execute("create table live as select i as id from generate_series(1, 10) i"); con.commit(); other = psycopg.connect(dsn, autocommit=True)
        def pages(kind):
            other.execute("truncate live"); other.execute("insert into live select generate_series(1, 10)"); got, last, n = [], 0, 0
            con.execute("begin isolation level repeatable read") if kind == "snapshot" else None
            while True:
                q = f"select id from live where id > {last} order by id limit 4" if kind == "key" else f"select id from live order by id limit 4 offset {n}"
                page = [r[0] for r in con.execute(q)]
                if kind != "snapshot": con.commit()
                if not page: break
                got += page; last, n = page[-1], n + 4
                if len(got) == 4: other.execute("delete from live where id <= 2")
            con.commit(); return ", ".join(map(str, sorted(set(range(3, 11)) - set(got)))) or "none"
        page = [["limit and offset", pages("offset")], ["where id > last id", pages("key")], ["offset in one snapshot (repeatable read)", pages("snapshot")]]; other.close()
        write("PY-22", speed=(["way to write", "rows per second"], speed), read=(["way to read 200,000 rows", "peak in Python objects, MB", "growth of the process, MB"], read), pages=(["pages of 4, two read rows are deleted meanwhile", "existing rows that are skipped"], page))


def reader(kind, dsn):
    """Read the whole table once and print: peak of Python objects in MB, growth of the process in MB."""
    def go(con):
        if kind == "server":
            with con.cursor(name="big") as c: c.itersize = 2000; c.execute("select * from target"); return sum(r[0] for r in c)
        c = con.cursor(); c.execute("select * from target")
        if kind == "all": return sum(r[0] for r in c.fetchall())
        s = 0
        while b := c.fetchmany(2000): s += sum(r[0] for r in b)
        return s
    with psycopg.connect(dsn) as con:
        con.execute("select * from target limit 10").fetchall(); before = high_water(); got = go(con); grown = high_water() - before; assert got == N * (N - 1) // 2
        tracemalloc.start(); go(con); print(round(tracemalloc.get_traced_memory()[1] / 1e6, 1), round(grown / 1e6))


def high_water():
    """The most memory this process has ever used. The kernel keeps count, so no peak is missed."""
    with open("/proc/self/status") as f: return next(int(l.split()[1]) * 1024 for l in f if l.startswith("VmHWM"))


if __name__ == "__main__": reader(*sys.argv[1:]) if sys.argv[1:] else main()
