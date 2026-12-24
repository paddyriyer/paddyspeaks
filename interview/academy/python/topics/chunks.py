"""PY-04: generators and chunked processing. Run directly to record peak memory in evidence/PY-04/."""
import json, platform, tracemalloc
from itertools import batched, islice
from pathlib import Path


def read_rows(lines):
    """One parsed row at a time. The caller decides how much stays in memory."""
    for number, line in enumerate(lines, 1):
        if line.strip():
            yield number, json.loads(line)


def load(lines, write, size=1000):
    """Write in chunks. The last, short chunk is written too, and an empty source writes nothing."""
    total = 0
    for chunk in batched(read_rows(lines), size):
        write([row for _, row in chunk])
        total += len(chunk)
    return total


def fake_file(n):
    for i in range(n):
        yield '{"id": %d, "amount": %d, "note": "xxxxxxxxxxxxxxxxxxxxxxxx"}\n' % (i, i % 100)


def peak_mb(fn):
    tracemalloc.start(); fn(); peak = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
    return round(peak / 1048576, 1)


def main():
    out = []
    for n in (20_000, 200_000):
        whole = peak_mb(lambda: len([r for _, r in read_rows(fake_file(n))]))
        chunked = peak_mb(lambda: load(fake_file(n), lambda rows: None))
        out.append([n, whole, chunked]); print(out[-1])
    path = Path(__file__).resolve().parents[2] / "evidence" / "PY-04" / "tables.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"PY-04:peak_memory": {"cols": ["rows", "list of all rows (MB)", "chunks of 1,000 (MB)"], "rows": out},
                                "environment": {"python": platform.python_version(), "tool": "tracemalloc", "classification": "EXECUTED"}}, indent=1) + "\n")


if __name__ == "__main__":
    main()
