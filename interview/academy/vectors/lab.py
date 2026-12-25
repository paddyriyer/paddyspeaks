"""DE-23: approximate vector search: recall, filters and a changed model. Synthetic vectors, real FAISS indexes.

  python interview/academy/vectors/lab.py       about a minute; writes evidence/DE-23/tables.json
"""
import json, statistics, time
from pathlib import Path
import faiss, numpy as np

OUT = Path(__file__).resolve().parents[1] / "evidence" / "DE-23"
N, D, Q, K = 200_000, 128, 200, 10


def main():
    faiss.omp_set_num_threads(1); rng = np.random.default_rng(7)
    unit = lambda a: (a / np.linalg.norm(a, axis=1, keepdims=True)).astype("float32")
    topics = rng.normal(size=(400, D)); home = rng.integers(0, 400, N)
    x = unit(topics[home] + rng.normal(scale=1.1, size=(N, D)))
    qt = rng.integers(0, 400, Q); q = unit(topics[qt] + rng.normal(scale=1.1, size=(Q, D)))

    def timed(ix, **kw):
        ts = []
        for i in range(Q):
            t = time.perf_counter(); ix.search(q[i:i + 1], K, **kw); ts.append(time.perf_counter() - t)
        return round(1000 * statistics.median(ts), 2)
    recall = lambda got, want: round(100 * np.mean([len(set(a) & set(b)) / len(b) for a, b in zip(got, want) if len(b)]), 1)

    exact = faiss.IndexFlatIP(D); exact.add(x); want = exact.search(q, K)[1]
    t = time.perf_counter(); graph = faiss.IndexHNSWFlat(D, 16, faiss.METRIC_INNER_PRODUCT); graph.hnsw.efConstruction = 80
    faiss.omp_set_num_threads(4); graph.add(x); build = time.perf_counter() - t; faiss.omp_set_num_threads(1)
    rows = [["exact, compares all", 100.0, timed(exact)]]
    for ef in (16, 64, 256): graph.hnsw.efSearch = ef; rows.append([f"graph index, search width {ef}", recall(graph.search(q, K)[1], want), timed(graph)])

    # each customer may see only their own documents: 1% of all
    tenant = rng.integers(0, 100, N); mine = np.where(tenant == 5)[0]
    sub = faiss.IndexFlatIP(D); sub.add(x[mine]); allowed = mine[sub.search(q, K)[1]]
    graph.hnsw.efSearch = 256
    def post(fetch): return [[i for i in row if i >= 0 and tenant[i] == 5][:K] for row in graph.search(q, fetch)[1]]
    sel = faiss.SearchParametersHNSW(sel=faiss.IDSelectorBatch(mine), efSearch=256)
    inside = [[i for i in row if i >= 0] for row in graph.search(q, K, params=sel)[1]]
    filt = [[name, round(float(np.mean([len(r) for r in got])), 1), recall(got, allowed)] for name, got in
            (("search 10, then filter", post(10)), ("search 200, then filter", post(200)), ("filter inside the search", inside), ("search only their documents", allowed.tolist()))]
    assert all(tenant[i] == 5 for r in inside for i in r)

    # a new model: the same texts, other coordinates (a random rotation keeps all distances)
    rot = np.linalg.qr(rng.normal(size=(D, D)))[0].astype("float32"); new = unit(x @ rot); nq = unit(q @ rot)
    rows3 = []
    for share in (0, 50, 100):
        mix = x.copy(); done = rng.permutation(N)[:N * share // 100]; mix[done] = new[done]
        ix = faiss.IndexFlatIP(D); ix.add(mix); rows3.append([f"{share}%", recall(ix.search(q, K)[1], want), recall(ix.search(nq, K)[1], want)])
    OUT.mkdir(parents=True, exist_ok=True)
    T = {"recall": (["index", "recall of the true 10, %", "ms per query"], rows), "filter": (["how", "results of 10", "recall, %"], filt),
         "model": (["documents with the new model", "recall, old model for the question", "recall, new model for the question"], rows3),
         "run": (["vectors", "dimensions", "FAISS", "build seconds"], [[N, D, faiss.__version__, round(build, 1)]])}
    (OUT / "tables.json").write_text(json.dumps({f"DE-23:{k}": {"cols": c, "rows": r} for k, (c, r) in T.items()}, indent=1) + "\n")
    for k, (c, r) in T.items(): print(k, *r, sep="\n   ")


if __name__ == "__main__":
    main()
