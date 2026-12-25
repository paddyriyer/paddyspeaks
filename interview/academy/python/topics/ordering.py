"""PY-07: sorts that give the same answer every time, with missing values, ties and files larger than memory."""
import heapq, random, tempfile
from pathlib import Path
from evidence import write

EVENTS = [("A", "2026-03-01T10:00", 1, "new"), ("A", "2026-03-01T10:00", 2, "paid"), ("B", None, 1, "new"), ("B", "2026-03-01T09:00", 2, "paid"), ("C", "2026-03-01T08:00", 9, "new"), ("C", "2026-03-01T08:00", 10, "sent")]


def latest_by_time(events):
    out = {}
    for k, ts, seq, status in events:
        if k not in out or (ts or "") > (out[k][0] or ""): out[k] = (ts, seq, status)
    return {k: v[2] for k, v in out.items()}


def latest(events):
    """Highest (time, sequence) wins. A missing time counts as oldest. The key is complete, so the order of arrival doesn't matter."""
    rank = lambda e: (e[1] is not None, e[1] or "", e[2]); out = {}
    for e in events:
        if e[0] not in out or rank(e) > rank(out[e[0]]): out[e[0]] = e
    return {k: v[3] for k, v in sorted(out.items())}


def answers(f, events, tries=200):
    r = random.Random(1); seen = set()
    for _ in range(tries): e = list(events); r.shuffle(e); seen.add(tuple(sorted(f(e).items())))
    return len(seen)


def external_sort(lines, key, chunk, folder):
    """Sort more than fits in memory: sorted pieces on disk, then one merge that holds a line per piece."""
    files, part = [], []
    def flush():
        if part: p = Path(folder) / f"{len(files)}.txt"; p.write_text("".join(sorted(part, key=key))); files.append(p); part.clear()
    for l in lines:
        part.append(l)
        if len(part) == chunk: flush()
    flush(); handles = [p.open() for p in files]
    try: yield from heapq.merge(*handles, key=key)
    finally: [h.close() for h in handles]


def main():
    words = sorted(["10", "9", "2"]); nums = sorted(["10", "9", "2"], key=int)
    try: sorted([3, None, 1]); err = ""
    except TypeError as e: err = f"TypeError: {e}"
    r = random.Random(3); lines = [f"{r.randrange(10**6)}\n" for _ in range(50_000)]
    with tempfile.TemporaryDirectory() as d: assert list(external_sort(iter(lines), int, 4000, d)) == sorted(lines, key=int)
    write("PY-07", stable=(["rule for the latest event", "different answers in 200 orders of arrival"], [["later time wins", answers(latest_by_time, EVENTS)], ["time, then sequence, missing time is oldest", answers(latest, EVENTS)]]),
          traps=(["code", "result"], [["sorted(['10', '9', '2'])", str(words)], ["the same with key=int", str(nums)], ["sorted([3, None, 1])", err], ["key=lambda x: (x is None, x or 0)", str(sorted([3, None, 1], key=lambda x: (x is None, x or 0)))]]))


if __name__ == "__main__": main()
