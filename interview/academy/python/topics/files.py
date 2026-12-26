"""PY-10: write a file so that no reader ever sees half of it, and what formats do to your values."""
import csv, gzip, io, json, math, os, tempfile
from pathlib import Path
from evidence import write


class Crash(Exception): pass


def write_direct(path, rows, crash_after=None):
    with open(path, "w", encoding="utf-8") as f:
        for i, r in enumerate(rows):
            if i == crash_after: f.flush(); raise Crash
            f.write(json.dumps(r) + "\n")


def write_atomic(path, rows, crash_after=None):
    """Write beside the target, flush to disk, then rename. The rename is one step within a file system."""
    path = Path(path); fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with open(fd, "w", encoding="utf-8") as f:
            for i, r in enumerate(rows):
                if i == crash_after: raise Crash
                f.write(json.dumps(r, allow_nan=False) + "\n")
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp); raise


def crash_test(writer):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "report.jsonl"; writer(p, [{"day": 1}] * 100)
        try: writer(p, [{"day": 2}] * 100, crash_after=40)
        except Crash: pass
        lines = p.read_text().splitlines(); return len(lines), json.loads(lines[0])["day"], len(list(Path(d).iterdir()))


def through_csv(v):
    b = io.StringIO(newline=""); csv.writer(b).writerow([v, "end"]); b.seek(0); return next(csv.reader(b))[0]


def through_json(v):
    try: return json.loads(json.dumps(v))
    except TypeError: return "TypeError"


def truncated_gzip():
    data = gzip.compress(b"".join(b"%d\n" % i for i in range(50_000))); n = 0
    try:
        with gzip.open(io.BytesIO(data[:len(data) // 2])) as f:
            for _ in f: n += 1
    except EOFError: return n, "EOFError"
    return n, "no error"


def main():
    vals = [("None", None), ("empty text", ""), ("True", True), ("1.0", 1.0), ("(1, 2)", (1, 2)), ("{1: 'a'}", {1: "a"}), ("NaN", math.nan)]
    n, e = truncated_gzip()
    write("PY-10", crash=(["way to write", "lines after the crash", "content from day", "files left"], [["open(path, 'w')", *crash_test(write_direct)], ["temporary file, then rename", *crash_test(write_atomic)]]),
          values=(["Python value", "after CSV", "after JSON"], [[k, repr(through_csv(v)), repr(through_json(v))] for k, v in vals]), gz=(["half of a .gz file", "result"], [["lines read before the error", n], ["then", e]]))


if __name__ == "__main__": main()
