"""PY-16: guess the slow line, then measure. One job, three changes; only one matters."""
import cProfile, pstats, time, tracemalloc
from datetime import datetime
from decimal import Decimal
from evidence import write

N = 60_000
def lines(n=N): return [f"{i};2026-03-{1 + i % 28:02d} 10:{i % 60:02d}:00;{i % 900}.{i % 100:02d}" for i in range(n)]


def parse_slow(l): i, t, a = l.split(";"); return int(i), datetime.strptime(t, "%Y-%m-%d %H:%M:%S"), Decimal(a)
def parse_fast(l): i, t, a = l.split(";"); return int(i), datetime.fromisoformat(t), Decimal(a)


def total(rows):
    out = {}
    for _, t, a in rows: d = t.date(); out[d] = out.get(d, 0) + a
    return out


def total_comprehension(rows):
    """The change that the reviewer asked for: 'loops are slow in Python'."""
    from collections import defaultdict
    out = defaultdict(Decimal)
    for _, t, a in rows: out[t.date()] += a
    return dict(out)


def job(data, parse=parse_slow, add=total): return add([parse(l) for l in data])
def job_stream(data): return total(map(parse_fast, data))


def best(f, n=3):
    out = []
    for _ in range(n): t = time.perf_counter(); f(); out.append(time.perf_counter() - t)
    return min(out)


def peak(f): tracemalloc.start(); f(); p = tracemalloc.get_traced_memory()[1]; tracemalloc.stop(); return p / 1e6


def main():
    data = lines(); want = job(data)
    v = {"as it was": lambda: job(data), "defaultdict in the sum": lambda: job(data, add=total_comprehension), "fromisoformat, not strptime": lambda: job(data, parse_fast), "and no list in between": lambda: job_stream(data)}
    assert all(f() == want for f in v.values())
    p = cProfile.Profile(); p.runcall(job, data); st = pstats.Stats(p).stats; whole = max(s[3] for s in st.values())
    label = lambda n: {"total": "total()", "parse_slow": "parse_slow(), all of it"}.get(n) or ("of which strptime" if "_strptime_datetime" in n else None)
    prof = {label(name): round(100 * s[3] / whole) for (_, _, name), s in st.items() if label(name)}
    write("PY-16", profile=(["function", "% of the time, with everything it calls"], sorted(([k, x] for k, x in prof.items()), key=lambda r: -r[1])),
          versions=(["version", "ms", "peak memory, MB"], [[k, round(best(f) * 1000), round(peak(f), 1)] for k, f in v.items()]))


if __name__ == "__main__": main()
