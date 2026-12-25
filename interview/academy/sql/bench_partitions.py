"""SQL-13: one table, four ways to split it into folders. Files, size, what three queries open, and rows lost by the wrong date.

  python interview/academy/sql/bench_partitions.py      about a minute; writes evidence/SQL-13/tables.json
"""
import json, os, shutil, statistics, tempfile, time
from pathlib import Path
import duckdb

ROWS = 6_000_000
OUT = Path(__file__).resolve().parents[1] / "evidence" / "SQL-13"


def main():
    tmp = Path(tempfile.mkdtemp(dir=os.environ.get("ACADEMY_DATA"))); con = duckdb.connect(); con.execute("set threads = 4; set partitioned_write_max_open_files = 200")
    # 180 days, 3,000 customers. 2% of the events arrive one to three days late.
    con.execute(f"""create table event as select i as id, cast(hash(i, 1) % 3000 as int) as customer, date '2026-01-01' + cast(i * 180 // {ROWS} as int) as event_day,
        (date '2026-01-01' + cast(i * 180 // {ROWS} as int) + cast(case when hash(i, 2) % 50 = 0 then 1 + hash(i, 3) % 3 else 0 end as int))::date as load_day, cast(hash(i, 4) % 10000 as int) / 100.0 as amount from range({ROWS}) t(i)""")
    con.execute("alter table event add column month text; update event set month = strftime(event_day, '%Y-%m')")
    layouts = {"no folders": [], "month": ["month"], "day": ["event_day"], "customer": ["customer"]}
    queries = {"one day": "event_day = date '2026-03-10'", "one customer": "customer = 77", "one customer, one day": "event_day = date '2026-03-10' and customer = 77"}
    rows, answers = [], {}
    for name, by in layouts.items():
        d = tmp / name.replace(" ", "_"); part = f", partition_by ({', '.join(by)})" if by else ", per_thread_output false"
        if name == "no folders": d.mkdir(); con.execute(f"copy (from event order by event_day) to '{d}/all.parquet' (format parquet, compression zstd)")
        else: con.execute(f"copy (from event order by {by[0]}, event_day) to '{d}' (format parquet, compression zstd{part})")
        files = list(d.rglob("*.parquet")); r = [name, len(files), round(sum(f.stat().st_size for f in files) / 1048576, 1)]
        for qn, w in queries.items():
            if "month" in by: w += " and month = '2026-03'" if "event_day" in w else ""
            sql = f"select count(*), sum(amount) from read_parquet('{d}/**/*.parquet', hive_partitioning = {'true' if by else 'false'}) where {w}"; ts = []
            for k in range(4):
                t = time.perf_counter(); got = con.execute(sql).fetchone(); ts.append(time.perf_counter() - t)
            got = (got[0], round(float(got[1]), 2)); assert answers.setdefault(qn, got) == got, (name, qn); r.append(round(1000 * statistics.median(ts[1:])))
        rows.append(r); print(r, flush=True)
    late = con.execute("""select (select count(*) from event where event_day = date '2026-03-10') as truth, (select count(*) from event where event_day = date '2026-03-10' and load_day = date '2026-03-10') as same_load_day,
        (select count(*) from event where event_day = date '2026-03-10' and load_day between date '2026-03-10' and date '2026-03-13') as with_margin""").fetchone()
    OUT.mkdir(parents=True, exist_ok=True)
    T = {"layouts": (["folders by", "files", "MB", *(f"{q}, ms" for q in queries)], rows),
         "late": (["filter for the events of 10 March", "rows"], [["event_day = 10 March", late[0]], ["and load_day = 10 March", late[1]], ["and load_day from 10 to 13 March", late[2]]])}
    (OUT / "tables.json").write_text(json.dumps({f"SQL-13:{k}": {"cols": c, "rows": r} for k, (c, r) in T.items()}, indent=1) + "\n"); print(late); shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
