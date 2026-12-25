"""DM-16: one logical model, three physical shapes. Star, snowflake and one wide table, in Parquet, read by DuckDB.

  python3 interview/academy/sql/bench_layouts.py        about a minute; writes evidence/DM-16/tables.json

One machine, local disk, warm page cache. Compare the shapes with each other; don't quote the seconds.
Every query must return the same rows from each shape, or the lab stops.
"""
import json, os, statistics, tempfile, time
from pathlib import Path
import duckdb

ROWS = 20_000_000
OUT = Path(__file__).resolve().parents[1] / "evidence" / "DM-16"


def main():
    tmp = Path(tempfile.mkdtemp(dir=os.environ.get("ACADEMY_DATA")))
    con = duckdb.connect(); con.execute("set threads = 4; set preserve_insertion_order = true")
    size = lambda *n: sum((tmp / f"{x}.parquet").stat().st_size for x in n) / 1048576
    def save(name, sql):
        t = time.perf_counter(); con.execute(f"copy ({sql}) to '{tmp}/{name}.parquet' (format parquet, compression zstd)")
        con.execute(f"create or replace view {name} as from '{tmp}/{name}.parquet'"); return time.perf_counter() - t
    save("dim_department", "select i as department_key, 'Department ' || i as department, 'Division ' || (i % 8) as division from range(40) t(i)")
    save("dim_category", "select i as category_key, 'Category ' || i as category, i % 40 as department_key from range(600) t(i)")
    save("snow_product", "select i as product_key, 'Product number ' || i as product, 'Brand ' || (hash(i) % 900) as brand, i % 600 as category_key from range(200000) t(i)")
    save("dim_product", "select product_key, product, brand, category, department, division from snow_product join dim_category using (category_key) join dim_department using (department_key)")
    save("dim_customer", "select i as customer_key, 'Customer ' || i as customer, 'Segment ' || (hash(i) % 5) as segment, 'City ' || (hash(i, 7) % 3000) as city, 'Country ' || (hash(i, 7) % 60) as country from range(1000000) t(i)")
    save("dim_date", "select cast(strftime(d, '%Y%m%d') as int) as date_key, d::date as day, strftime(d, '%Y-%m') as month from range(date '2024-01-01', date '2026-01-01', interval 1 day) t(d)")
    con.execute("select setseed(0.5)")
    save("fact", f"""select date '2024-01-01' + cast(i * 731 // {ROWS} as int) as sale_date,
        cast(strftime(date '2024-01-01' + cast(i * 731 // {ROWS} as int), '%Y%m%d') as int) as date_key,
        cast(hash(i, 1) % 200000 as int) as product_key, cast(hash(i, 2) % 1000000 as int) as customer_key,
        cast(1 + hash(i, 3) % 5 as int) as quantity, cast((hash(i, 4) % 20000) / 100.0 as decimal(9,2)) as amount from range({ROWS}) t(i)""")
    wide_sql = "select f.*, p.* exclude (product_key), c.* exclude (customer_key) from fact f join dim_product p using (product_key) join dim_customer c using (customer_key)"
    build = save("wide", wide_sql + " order by sale_date")

    star = "fact join dim_product using (product_key)"
    snow = "fact join snow_product using (product_key) join dim_category using (category_key) join dim_department using (department_key)"
    q = lambda src, where="": f"select division, sum(amount) as amount, sum(quantity) as quantity from {src} {where} group by 1 order by 1"
    two = lambda src: f"select division, segment, sum(amount) as amount from {src} group by 1, 2 order by 1, 2"
    shapes = {"star": star, "snowflake": snow, "wide": "wide"}
    tests = {"sales by division": {k: q(s) for k, s in shapes.items()},
             "sales by division and customer segment": {k: two(s if k == "wide" else s + " join dim_customer using (customer_key)") for k, s in shapes.items()},
             "one brand": {k: q(s, "where brand = 'Brand 77'") for k, s in shapes.items()}}
    speed = []
    for name, variants in tests.items():
        times, seen = {k: [] for k in variants}, None
        for n in range(6):
            for k, sql in variants.items():
                t = time.perf_counter(); rows = con.execute(sql).fetchall(); dt = time.perf_counter() - t
                assert rows and (seen is None or rows == seen), f"{name}: {k} differs"
                seen = rows
                if n: times[k].append(dt)
        speed.append([name, *(round(statistics.median(times[k]), 3) for k in shapes)]); print(speed[-1], flush=True)

    month = {"dimension only": "select sum(amount) from fact join dim_date using (date_key) where month = '2025-03'",
             "date on the fact": "select sum(amount) from fact where sale_date >= date '2025-03-01' and sale_date < date '2025-04-01'",
             "function on the date": "select sum(amount) from fact where strftime(sale_date, '%Y-%m') = '2025-03'"}
    con.execute("pragma enable_profiling = 'json'"); prof = tmp / "p.json"; con.execute(f"pragma profiling_output = '{prof}'")
    pruning, answers = [], set()
    for k, sql in month.items():
        ts = []
        for n in range(6):
            t = time.perf_counter(); answers.add(con.execute(sql).fetchone()[0]); ts.append(time.perf_counter() - t)
        seen = json.loads(prof.read_text())["query"]
        pruning.append([k, seen["total_row_groups_scanned"], round(seen["total_bytes_scanned"] / 1048576, 1), round(statistics.median(ts[1:]), 3)]); print(pruning[-1], flush=True)
    assert len(answers) == 1
    con.execute("pragma disable_profiling")

    names = {"star": ["fact", "dim_product"], "snowflake": ["fact", "snow_product", "dim_category", "dim_department"]}
    sizes = [["star", round(size("fact", "dim_product", "dim_customer"), 1), round(size("dim_product"), 2)],
             ["snowflake", round(size("fact", "snow_product", "dim_category", "dim_department", "dim_customer"), 1), round(size("snow_product", "dim_category", "dim_department"), 2)],
             ["wide", round(size("wide"), 1), None]]
    # one department moves to another division: what has to be written again?
    con.execute("create table moved as select * replace (case when department = 'Department 3' then 'Division 7' else division end as division) from dim_product")
    s1 = save("dim_product2", "from moved"); s0 = save("dim_department2", "select * replace (case when department_key = 3 then 'Division 7' else division end as division) from dim_department")
    s2 = save("wide2", "select * replace (case when department = 'Department 3' then 'Division 7' else division end as division) from wide")
    change = [["star", round(size("dim_product2"), 2), round(s1, 2)], ["snowflake", round(size("dim_department2"), 4), round(s0, 2)], ["wide", round(size("wide2"), 1), round(s2, 1)]]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tables.json").write_text(json.dumps({
        "DM-16:speed": {"cols": ["query, seconds", "star", "snowflake", "wide"], "rows": speed},
        "DM-16:sizes": {"cols": ["shape", "MB, all tables", "of that, product tables"], "rows": sizes},
        "DM-16:change": {"cols": ["shape", "MB written again", "seconds"], "rows": change},
        "DM-16:month": {"cols": ["filter for one month", "row groups read", "MB read", "seconds"], "rows": pruning},
        "DM-16:run": {"cols": ["fact rows", "DuckDB"], "rows": [[ROWS, duckdb.__version__]]}}, indent=1) + "\n")
    print(sizes, change)
    for f in tmp.iterdir(): f.unlink()
    tmp.rmdir()


if __name__ == "__main__":
    main()
