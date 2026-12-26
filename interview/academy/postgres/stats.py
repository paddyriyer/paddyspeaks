"""SQL-15 and SQL-06: how many rows the planner expects, how many come, and what a CTE costs. Real EXPLAIN ANALYZE.

  python interview/academy/postgres/stats.py        about 30 s
"""
import statistics
import psycopg
from server import server, write

N = 1_000_000


def main():
    with server(max_parallel_workers_per_gather=0, jit="off") as dsn, psycopg.connect(dsn, autocommit=True) as con:
        run = lambda s: con.execute(s)
        plan = lambda s: run("explain (analyze, format json) " + s).fetchone()[0][0]

        def walk(p):
            yield p
            for c in p.get("Plans", []): yield from walk(c)

        # country depends on city. status is skewed: 0.1% are 'failed'.
        run(f"""create table orders as select i as id, i % 100000 as customer_id, 'city ' || (i % 1000) as city, 'country ' || (i % 1000) % 50 as country,
            case when i % 1000 = 7 then 'failed' else 'ok' end as status, timestamp '2026-01-01' + i * interval '10 seconds' as created, (i % 500)::int as amount from generate_series(1, {N}) i""")
        run("create table customer as select i as id, 'customer ' || i as name from generate_series(0, 99999) i")
        run("create index on customer(id)"); run("create index on orders(customer_id)"); run("analyze")

        def scan(where):
            p = next(x for x in walk(plan("select * from orders where " + where)["Plan"]) if x.get("Relation Name") == "orders"); return p["Plan Rows"], p["Actual Rows"] * p["Actual Loops"]
        tests = [("one column", "city = 'city 7'"), ("a rare value", "status = 'failed'"), ("city and its country", "city = 'city 7' and country = 'country 7'"),
                 ("a function on a column", "date_trunc('day', created) = '2026-02-01'")]
        before = [scan(w) for _, w in tests]
        # with mcv as well, the 1,000 pairs don't fit in the list of 100, and the dependency is no longer used
        kinds = []
        for kind in ("dependencies", "dependencies, mcv"):
            run(f"create statistics s0 ({kind}) on city, country from orders"); run("analyze orders"); kinds.append([kind, scan(tests[2][1])[0]]); run("drop statistics s0")
        run("create statistics s1 (dependencies) on city, country from orders"); run("create statistics s2 on (date_trunc('day', created)) from orders"); run("analyze orders")
        after = [scan(w) for _, w in tests]
        rows = [[t, int(b[1]), b[0], a[0]] for (t, _), b, a in zip(tests, before, after)]

        # what a wrong estimate does to a join
        run("drop statistics s1"); run("drop statistics s2"); run("analyze orders")
        q = "select count(name) from orders join customer on customer.id = customer_id where city like 'city %' and country like 'country %' and left(city, 5) = 'city ' and left(country, 8) = 'country ' and length(status) between 1 and 9 and abs(amount) = amount"
        def join():
            runs = [plan(q) for _ in range(3)]; j = next(x for x in walk(runs[0]["Plan"]) if "Join" in x["Node Type"] or x["Node Type"] == "Nested Loop")
            o = next(x for x in walk(runs[0]["Plan"]) if x.get("Relation Name") == "orders")
            return [j["Node Type"].lower(), o["Plan Rows"], int(o["Actual Rows"]), round(statistics.median(r["Execution Time"] for r in runs) / 1000, 2)]
        guess = join(); run("set enable_nestloop = off"); hashj = join(); run("reset enable_nestloop")
        write("SQL-15", {"estimates": (["filter", "rows that came", "expected", "expected, with extended statistics"], rows),
                         "join": (["join", "rows expected from orders", "rows that came", "seconds"], [guess, hashj]),
                         "kinds": (["statistics created on city, country", "rows expected"], kinds)})

        body = "select customer_id, count(*) as n, sum(amount) as total from orders group by customer_id"
        out = []
        for kind in ("", "materialized ", "not materialized "):
            for name, sql in (("one customer, used once", "select * from t where customer_id = 42"), ("all customers, used twice", "select count(*) from t a join t b using (customer_id) where a.total > b.n")):
                full = f"with t as {kind}({body}) {sql}"; runs = [plan(full) for _ in range(3)]
                n = sum(x["Actual Loops"] for x in walk(runs[0]["Plan"]) if x.get("Relation Name") == "orders")
                out.append([name, kind.strip() or "left to the planner", int(n), round(statistics.median(r["Execution Time"] for r in runs))])
        run("create table small as select * from customer where id < 2000"); run("drop index orders_customer_id_idx")
        corr = "select sum(n) from (select (select count(*) from orders o where o.customer_id = c.id and status = 'failed') as n from small c where id < {}) x"
        joined = "select sum(coalesce(n, 0)) from small c left join (select customer_id, count(*) as n from orders where status = 'failed' group by customer_id) p on customer_id = c.id where id < {}"
        assert run(corr.format(20)).fetchone() == run(joined.format(20)).fetchone()
        sub = [["correlated subquery, 20 customers", round(plan(corr.format(20))["Execution Time"])], ["group first, then join, 20 customers", round(plan(joined.format(20))["Execution Time"])], ["group first, then join, 2,000 customers", round(plan(joined.format(2000))["Execution Time"])]]
        out.sort(key=lambda r: r[0] != "one customer, used once")
        write("SQL-06", {"cte": (["query", "WITH …", "reads of the big table", "ms"], out), "correlated": (["written as", "ms"], sub)})


if __name__ == "__main__":
    main()
