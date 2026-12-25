"""SQL-23: the same expression on four engines. Which answers differ?

  python interview/academy/sql/cross_engine.py       about 30 s: DuckDB, PostgreSQL (postgres/server.py), Spark, SQLite
"""
import sqlite3, sys
from pathlib import Path
import duckdb, psycopg

ROOT = Path(__file__).resolve().parents[1]; sys.path += [str(ROOT / "postgres"), str(ROOT / "spark")]
from server import server, write            # noqa: E402

TESTS = [("7 / 2", "select 7 / 2"), ("-7 % 3", "select -7 % 3"), ("1 / 0", "select 1 / 0"), ("'a' joined with NULL", "select 'a' || null"), ("'' is null", "select case when '' is null then 'yes' else 'no' end"),
         ("'abc' = 'ABC'", "select case when 'abc' = 'ABC' then 'equal' else 'different' end"), ("'a' = 'a '", "select case when 'a' = 'a ' then 'equal' else 'different' end"),
         ("round(2.5)", "select round(2.5)"), ("cast(2.5 as integer)", "select cast(2.5 as integer)"), ("cast('12x' as integer)", "select cast('12x' as integer)"), ("0.1 + 0.2 = 0.3", "select case when 0.1 + 0.2 = 0.3 then 'true' else 'false' end"),
         ("order by x: first row of 1, NULL", "select x from (select 1 as x union all select null) t order by x limit 1"),
         ("order by x desc: first row", "select x from (select 1 as x union all select null) t order by x desc limit 1"), ("count of (1, null) as distinct rows", "select count(*) from (select 1 as a, null as b union select 1, null) t")]


def show(v):
    if v is None: return "NULL"
    if isinstance(v, bool): return str(v).lower()
    try: f = float(v); return str(int(f)) if f == int(f) else str(f)
    except (TypeError, ValueError): return str(v)


def main():
    from forensics import session
    spark = session("SQL-23"); duck = duckdb.connect(); lite = sqlite3.connect(":memory:")
    with server(port=55434) as dsn, psycopg.connect(dsn, autocommit=True) as pg:
        engines = {"PostgreSQL": lambda q: pg.execute(q).fetchone()[0], "DuckDB": lambda q: duck.execute(q).fetchone()[0], "Spark": lambda q: spark.sql(q).first()[0], "SQLite": lambda q: lite.execute(q).fetchone()[0]}
        rows = []
        for name, q in TESTS:
            got = []
            for f in engines.values():
                try: got.append(show(f(q)))
                except Exception: got.append("error")
            rows.append([name, *got, "" if len(set(got)) == 1 else "differs"])
        versions = [pg.execute("show server_version").fetchone()[0].split()[0], duckdb.__version__, spark.version, sqlite3.sqlite_version]
    write("SQL-23", {"answers": (["expression", *engines, "same?"], rows), "versions": (list(engines), [versions])})


if __name__ == "__main__":
    main()
