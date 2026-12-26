"""PY-19: the same small steps in pandas, Polars and Arrow: which values change, and how long a group-by takes.

  python interview/academy/python/bench_frames.py      about a minute; writes evidence/PY-19/tables.json
"""
import statistics, sys, time
from pathlib import Path
import numpy as np, pandas as pd, polars as pl, pyarrow as pa, pyarrow.compute as pc

sys.path.insert(0, str(Path(__file__).parent / "topics"))
from evidence import write            # noqa: E402

BIG = 2**53 + 1


def main():
    ids = {"id": [BIG, None]}
    first = lambda v: str(int(v))
    values = [["id 9007199254740993 beside a missing id", first(pd.DataFrame(ids)["id"].iloc[0]), first(pl.DataFrame(ids)["id"][0]), first(pa.table(ids)["id"][0].as_py())]]
    g = {"k": ["a", None, "a", None], "v": [1, 2, 3, 4]}
    values.append(["group by a key with missing values: sum of all groups", str(pd.DataFrame(g).groupby("k")["v"].sum().sum()), str(pl.DataFrame(g).group_by("k").agg(pl.col("v").sum())["v"].sum()), str(pc.sum(pa.table(g).group_by("k").aggregate([("v", "sum")])["v_sum"]).as_py())])
    l, r = {"k": ["a", None], "x": [1, 2]}, {"k": ["a", None], "y": [5, 6]}
    values.append(["inner join, key missing on both sides: rows", str(len(pd.DataFrame(l).merge(pd.DataFrame(r), on="k"))), str(pl.DataFrame(l).join(pl.DataFrame(r), on="k").height), str(pa.table(l).join(pa.table(r), "k", join_type="inner").num_rows)])
    s = {"v": [1.0, None]}
    values.append(["sum of a column that holds only missing values", str(pd.Series([None, None], dtype="float64").sum()), str(pl.Series([None, None], dtype=pl.Float64).sum()), str(pc.sum(pa.array([None, None], pa.float64())).as_py())])

    n = 10_000_000; rng = np.random.default_rng(5)
    t = pa.table({"customer": pa.array(rng.integers(0, 200_000, n)), "country": pa.array(np.array(["AT", "BR", "CA", "DK"])[rng.integers(0, 4, n)]), "amount": pa.array(rng.integers(0, 10_000, n))})
    df, po = t.to_pandas(), pl.from_arrow(t)
    def loop(k=200_000): out = {}; [out.__setitem__(c, out.get(c, 0) + a) for c, a in zip(df["customer"].to_numpy()[:k].tolist(), df["amount"].to_numpy()[:k].tolist())]; return out
    f = {"pandas": lambda: df[df.country == "AT"].groupby("customer")["amount"].sum(), "pandas, apply per group": None, "Polars": lambda: po.lazy().filter(pl.col("country") == "AT").group_by("customer").agg(pl.col("amount").sum()).collect(),
         "Arrow": lambda: t.filter(pc.equal(t["country"], "AT")).group_by("customer").aggregate([("amount", "sum")])}
    assert int(f["pandas"]().sum()) == f["Polars"]()["amount"].sum() == pc.sum(f["Arrow"]()["amount_sum"]).as_py()
    f["pandas, apply per group"] = lambda: df[df.country == "AT"].groupby("customer")["amount"].apply(lambda s: s.sum())
    speed = []
    for name, fn in f.items():
        ts = []
        for _ in range(2 if "apply" in name else 5): x = time.perf_counter(); fn(); ts.append(time.perf_counter() - x)
        speed.append([name, round(statistics.median(ts), 2)])
    mem = [["pandas", round(df.memory_usage(deep=True).sum() / 1e6)], ["Polars", round(po.estimated_size() / 1e6)], ["Arrow", round(t.nbytes / 1e6)]]
    write("PY-19", values=(["question", "pandas", "Polars", "Arrow"], values), speed=(["filter and group 10 million rows", "seconds"], speed), memory=(["the same table in memory", "MB"], mem), versions=(["pandas", "Polars", "PyArrow"], [[pd.__version__, pl.__version__, pa.__version__]]))


if __name__ == "__main__": main()
