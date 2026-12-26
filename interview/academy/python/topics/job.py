"""PY-24: a job that the scheduler can trust: exit code, one structured log line per event, and a run id.

  python job.py --rows 5 --bad 1            exit code 0, 2 (bad data, don't retry) or 75 (try again later)
"""
import argparse, contextvars, json, logging, subprocess, sys, time, uuid
from evidence import write

run_id = contextvars.ContextVar("run_id", default="-")
OK, BAD_DATA, TRY_AGAIN = 0, 2, 75


class JsonLine(logging.Formatter):
    def format(self, r):
        d = {"level": r.levelname, "run": run_id.get(), "event": r.getMessage(), **getattr(r, "data", {})}
        if r.exc_info: d["error"] = f"{r.exc_info[0].__name__}: {r.exc_info[1]}"
        return json.dumps(d, default=str)


log = logging.getLogger("job")
def event(name, level=logging.INFO, exc=False, **data): log.log(level, name, extra={"data": data}, exc_info=exc)


class DataError(Exception): pass


def load(rows, bad, down):
    if down: raise ConnectionError("database doesn't answer")
    if bad: raise DataError(f"{bad} of {rows} rows without a key")
    return rows


def main(argv=None):
    a = argparse.ArgumentParser(); a.add_argument("--rows", type=int, default=5); a.add_argument("--bad", type=int, default=0); a.add_argument("--down", action="store_true"); a.add_argument("--run-id", default=None); a.add_argument("--swallow", action="store_true")
    a = a.parse_args(argv); h = logging.StreamHandler(sys.stderr); h.setFormatter(JsonLine()); log.handlers = [h]; log.setLevel("INFO"); log.propagate = False
    run_id.set(a.run_id or uuid.uuid4().hex[:8]); t = time.perf_counter(); event("start", rows=a.rows)
    try: n = load(a.rows, a.bad, a.down)
    except DataError: event("failed", logging.ERROR, True, retry=False); return OK if a.swallow else BAD_DATA
    except ConnectionError: event("failed", logging.ERROR, True, retry=True); return OK if a.swallow else TRY_AGAIN
    event("done", rows_written=n, seconds=round(time.perf_counter() - t, 3)); return OK


def demo():
    rows, sample = [], []
    for name, args in (("5 good rows", []), ("a row without a key", ["--bad", "1"]), ("database is down", ["--down"]), ("database is down, error caught and logged only", ["--down", "--swallow"])):
        p = subprocess.run([sys.executable, __file__, "--run-id", "r1", *args], capture_output=True, text=True); last = json.loads(p.stderr.splitlines()[-1])
        rows.append([name, last["event"], p.returncode, {0: "green", 2: "red, no retry", 75: "retry"}[p.returncode]]); sample.append([p.stderr.splitlines()[-1]] if "caught" not in name else None)
    write("PY-24", exits=(["what happened", "last log event", "exit code", "the scheduler sees"], rows), log=(["last log line of the first three runs"], [[l.replace(json.loads(l).get("seconds") and str(json.loads(l)["seconds"]) or "~", "0.0")] for l, in filter(None, sample)]))


if __name__ == "__main__": demo() if sys.argv[1:] == ["demo"] else sys.exit(main())
