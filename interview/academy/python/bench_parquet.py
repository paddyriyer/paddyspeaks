"""DE-10: what's inside a Parquet file, and how layout and types change its size and what must be read.

  python interview/academy/python/bench_parquet.py      about a minute; writes evidence/DE-10/tables.json
"""
import json, os, statistics, tempfile, time
from pathlib import Path
import numpy as np, pyarrow as pa, pyarrow.compute as pc, pyarrow.feather as feather, pyarrow.orc as orc, pyarrow.parquet as pq

OUT = Path(__file__).resolve().parents[1] / "evidence" / "DE-10"
N = 4_000_000


def main():
    pa.set_cpu_count(1); rng = np.random.default_rng(3); tmp = Path(tempfile.mkdtemp(dir=os.environ.get("ACADEMY_DATA")))
    mb = lambda p: round(p.stat().st_size / 1048576, 1)
    ts = np.datetime64("2026-03-01T00:00:00", "ms") + np.sort(rng.integers(0, 31 * 86_400_000, N)).astype("timedelta64[ms]")
    cust = rng.integers(0, 50_000, N); country = np.array(["Austria", "Brazil", "Canada", "Denmark", "Estonia", "France"])[cust % 6]
    base = pa.table({"event_time": pa.array(ts), "customer_id": pa.array(cust), "country": pa.array(country), "amount": pa.array((rng.integers(100, 50_000, N) / 100).round(2)), "event_id": pa.array(rng.integers(0, 2**62, N))})
    def write(t, name, **k): p = tmp / f"{name}.parquet"; pq.write_table(t, p, compression=k.pop("compression", "zstd"), **k); return p
    def col_mb(p, c):
        m = pq.read_metadata(p); i = m.schema.names.index(c); return round(sum(m.row_group(g).column(i).total_compressed_size for g in range(m.num_row_groups)) / 1048576, 1)

    by_time = write(base, "by_time"); t2 = base.sort_by([("customer_id", "ascending"), ("event_time", "ascending")]); by_cust = write(t2, "by_customer")
    columns = [[c, col_mb(by_time, c), col_mb(by_cust, c)] for c in base.schema.names] + [["file", mb(by_time), mb(by_cust)]]

    text = base.set_column(0, "event_time", pc.strftime(base["event_time"], "%Y-%m-%dT%H:%M:%SZ")).set_column(3, "amount", pc.cast(base["amount"], pa.string())).set_column(1, "customer_id", pc.cast(base["customer_id"], pa.string()))
    cents = base.set_column(3, "amount", pc.cast(pc.round(pc.multiply(base["amount"], 100)), pa.int32())).set_column(1, "customer_id", pc.cast(base["customer_id"], pa.int32()))
    a, b, c = write(text, "text"), by_time, write(cents, "small")
    types = [[n, col_mb(a, n), col_mb(b, n), col_mb(c, n)] for n in ("event_time", "customer_id", "amount")]

    def med(f): 
        r = [];
        for _ in range(5): t = time.perf_counter(); f(); r.append(time.perf_counter() - t)
        return round(statistics.median(r), 3)
    orc.write_table(base, tmp / "o.orc", compression="zstd"); feather.write_feather(base, tmp / "f.arrow", compression="zstd"); feather.write_feather(base, tmp / "u.arrow", compression="uncompressed")
    import pyarrow.csv as csv; csv.write_csv(base, tmp / "c.csv")
    s = lambda t: pc.sum(t["amount"]).as_py()
    readers = {"CSV": (tmp / "c.csv", lambda: s(csv.read_csv(tmp / "c.csv"))), "Parquet": (by_time, lambda: s(pq.read_table(by_time, columns=["amount"]))), "ORC": (tmp / "o.orc", lambda: s(orc.read_table(tmp / "o.orc", columns=["amount"]))),
               "Arrow file, compressed": (tmp / "f.arrow", lambda: s(feather.read_table(tmp / "f.arrow", columns=["amount"]))), "Arrow file, not compressed": (tmp / "u.arrow", lambda: s(feather.read_table(tmp / "u.arrow", columns=["amount"], memory_map=True)))}
    assert len({round(f(), 0) for _, f in readers.values()}) == 1
    formats = [[k, mb(p), med(f)] for k, (p, f) in readers.items()]

    def groups(p, who):
        m = pq.read_metadata(p); i = m.schema.names.index("customer_id"); hit = 0
        for g in range(m.num_row_groups): st = m.row_group(g).column(i).statistics; hit += st.min <= who <= st.max
        return hit, m.num_row_groups
    skip = []
    for label, t, rg in (("by time, groups of 1,000,000", base, 1_000_000), ("by customer, groups of 1,000,000", t2, 1_000_000), ("by customer, groups of 100,000", t2, 100_000), ("by customer, groups of 1,000", t2, 1_000)):
        p = write(t, "rg", row_group_size=rg); hit, n = groups(p, 4242); skip.append([label, mb(p), n, hit, hit * rg])
    m = pq.read_metadata(by_time).row_group(0).column(2)
    OUT.mkdir(parents=True, exist_ok=True)
    T = {"columns": (["column, MB", "rows in time order", "rows in customer order"], columns), "types": (["column, MB", "as text", "timestamp, 64-bit, float", "32-bit, cents"], types),
         "formats": (["format", "MB", "seconds to sum one column"], formats), "groups": (["order and size", "MB", "row groups", "groups that may hold customer 4242", "rows to read"], skip),
         "chunk": (["column", "values", "encodings", "smallest", "largest"], [["country", m.num_values, ", ".join(sorted(m.encodings)), str(m.statistics.min), str(m.statistics.max)]]), "run": (["rows", "PyArrow"], [[N, pa.__version__]])}
    (OUT / "tables.json").write_text(json.dumps({f"DE-10:{k}": {"cols": c, "rows": r} for k, (c, r) in T.items()}, indent=1) + "\n")
    for k, (c, r) in T.items(): print(k, *r, sep="\n   ")
    for f in tmp.iterdir(): f.unlink()
    tmp.rmdir()


if __name__ == "__main__":
    main()
