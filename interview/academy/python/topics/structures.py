"""PY-03: the same job with a list, a set and a dict. Timings with timeit; compare the growth, not the numbers."""
import sys, timeit
from collections import deque
from evidence import write


def enrich_loop(orders, customers): return [{**o, "name": next((c["name"] for c in customers if c["id"] == o["customer"]), None)} for o in orders]


def enrich_dict(orders, customers):
    name = {c["id"]: c["name"] for c in customers}
    return [{**o, "name": name.get(o["customer"])} for o in orders]


def best(f, n=3): return min(timeit.repeat(f, number=1, repeat=n))


def drain_list(n):
    q = list(range(n))
    while q: q.pop(0)


def drain_deque(n):
    q = deque(range(n))
    while q: q.popleft()


def main():
    rows = []
    for n in (1000, 2000, 4000):
        c = [{"id": i, "name": f"c{i}"} for i in range(n)]; o = [{"id": i, "customer": (i * 7919) % n} for i in range(n)]
        assert enrich_loop(o, c) == enrich_dict(o, c)
        rows.append([n, round(best(lambda: enrich_loop(o, c)) * 1000, 1), round(best(lambda: enrich_dict(o, c)) * 1000, 2)])
    k = 200_000; lst = list(range(k)); s = set(lst); t = lambda f, n: round(min(timeit.repeat(f, number=n, repeat=5)) / n * 1e9)
    ops = [["x in list, 200,000 items, not found", t(lambda: -1 in lst, 20)], ["x in set, 200,000 items, not found", t(lambda: -1 in s, 100_000)],
           ["queue of 100,000: list.pop(0), per item", round(best(lambda: drain_list(100_000)) / 1e5 * 1e9)], ["queue of 100,000: deque.popleft(), per item", round(best(lambda: drain_deque(100_000)) / 1e5 * 1e9)]]
    size = [["list", round(sys.getsizeof(lst) / 1e6, 1)], ["set", round(sys.getsizeof(s) / 1e6, 1)], ["dict", round(sys.getsizeof(dict.fromkeys(lst)) / 1e6, 1)]]
    write("PY-03", join=(["orders and customers", "loop inside a loop, ms", "dict, ms"], rows), ops=(["operation", "nanoseconds"], ops), size=(["200,000 integers, container only", "MB"], size))


if __name__ == "__main__": main()
