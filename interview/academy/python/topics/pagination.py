"""PY-21: reading a list that changes while you read it. Run directly to record evidence/PY-21/."""
import json
from pathlib import Path


class Api:
    """Orders with (updated_at, id). `during` runs after each page, like other people using the system."""
    def __init__(self, rows, during=lambda api, page: None): self.rows, self.during, self.pages = list(rows), during, 0

    def _done(self, out): self.pages += 1; self.during(self, self.pages); return out

    def by_offset(self, offset, limit): return self._done(sorted(self.rows)[offset:offset + limit])

    def after_time(self, updated_at, limit): return self._done([r for r in sorted(self.rows) if r[0] > updated_at][:limit])

    def after_key(self, key, limit): return self._done([r for r in sorted(self.rows) if r > key][:limit])


def read_by_offset(api, limit):
    out = []
    while page := api.by_offset(len(out), limit): out += page
    return out


def read_after_time(api, limit, since=0):
    out = []
    while page := api.after_time(since, limit): out += page; since = page[-1][0]
    return out


def read_after_key(api, limit, key=(0, 0)):
    """The key is (updated_at, id): unique, ordered, and still valid when rows before it disappear."""
    out = []
    while page := api.after_key(key, limit): out += page; key = page[-1]
    return out


def delete_first(api, page):
    if page == 1: api.rows.remove(min(api.rows))


def touch_first(api, page):
    """Somebody edits row 1 while we read: it moves to the end of the list."""
    if page == 1: old = min(api.rows); api.rows.remove(old); api.rows.append((99, old[1]))


CASES = {"nothing changes": ([(t, t) for t in range(1, 10)], lambda a, p: None), "row 1 is deleted after page 1": ([(t, t) for t in range(1, 10)], delete_first),
         "row 1 is edited after page 1": ([(t, t) for t in range(1, 10)], touch_first), "rows 3 to 6 share one timestamp": ([(1, 1), (2, 2), (3, 3), (3, 4), (3, 5), (3, 6), (7, 7), (8, 8), (9, 9)], lambda a, p: None)}


def results():
    rows = []
    for what, (data, during) in CASES.items():
        line = [what]
        for read in (read_by_offset, read_after_time, read_after_key):
            api = Api(data, during); ids = [i for _, i in read(api, 4)]; missed = sorted({i for _, i in api.rows} - set(ids))
            line.append("misses " + ", ".join(map(str, missed)) if missed else "complete")
        rows.append(line)
    return rows


def wait_seconds(status: int, headers: dict, attempt: int, now: float, jitter: float, longest: float = 60) -> float | None:
    """None: do not retry. Retry-After may be a number of seconds or a date."""
    from email.utils import parsedate_to_datetime
    if status not in (429, 502, 503, 504): return None
    asked = headers.get("Retry-After")
    if asked is not None:
        return max(0.0, float(asked) if asked.strip().isdigit() else parsedate_to_datetime(asked).timestamp() - now)
    return jitter * min(longest, 2 ** attempt)                # jitter is a random number from 0 to 1


def main():
    out = Path(__file__).parents[2] / "evidence" / "PY-21"; out.mkdir(exist_ok=True)
    (out / "tables.json").write_text(json.dumps({"environment": {"classification": "EXECUTED"},
        "PY-21:reads": {"cols": ["while we read, page size 4", "offset", "updated_at > last", "(updated_at, id) > last"], "rows": results()}}, indent=1) + "\n")
    print(*results(), sep="\n")


if __name__ == "__main__": main()
