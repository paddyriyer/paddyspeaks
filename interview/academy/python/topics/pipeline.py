"""PY-25: the whole interview in one file: pages in, checked rows out, safe to stop anywhere and start again."""
import json, sqlite3, time
from decimal import Decimal, InvalidOperation
from evidence import write


class Transient(Exception): pass


class Api:
    """A stand-in for the source: pages of 3, one page fails twice, order 4 comes twice with a newer version, one row is broken."""
    ROWS = [dict(id=1, version=1, amount="10.00"), dict(id=2, version=1, amount="20.00"), dict(id=3, version=1, amount="30.00"), dict(id=4, version=2, amount="45.00"), dict(id=5, version=1, amount="x"),
            dict(id=6, version=1, amount="60.00"), dict(id=4, version=1, amount="40.00"), dict(id=7, version=1, amount="0.10")]
    def __init__(self): self.failures = {3: 2}; self.calls = 0
    def page(self, cursor):
        self.calls += 1
        if self.failures.get(cursor, 0): self.failures[cursor] -= 1; raise Transient("503")
        rows = self.ROWS[cursor:cursor + 3]; return rows, cursor + 3 if cursor + 3 < len(self.ROWS) else None


def fetch(api, cursor, tries=4, sleep=time.sleep):
    for n in range(tries):
        try: return api.page(cursor)
        except Transient:
            if n == tries - 1: raise
            sleep(2 ** n)


def check(row):
    try: cents = Decimal(row["amount"]) * 100
    except (InvalidOperation, KeyError, TypeError): return None, "amount is not a number"
    if cents != cents.to_integral_value() or cents < 0: return None, "amount is not a valid price"
    return (int(row["id"]), int(row["version"]), int(cents)), None


SCHEMA = """create table if not exists orders(id integer primary key, version int, cents int);
create table if not exists rejected(raw text primary key, reason text); create table if not exists progress(job text primary key, cursor int, done int);"""


def save(con, page, following, crash=None):
    """Rows, rejects and progress in one transaction: all or nothing."""
    with con:
        for raw in page:
            good, why = check(raw)
            if why: con.execute("insert or ignore into rejected values (?, ?)", (json.dumps(raw, sort_keys=True), why))
            else: con.execute("insert into orders values (?, ?, ?) on conflict(id) do update set version = excluded.version, cents = excluded.cents where excluded.version > orders.version", good)
        if crash == "before commit": raise KeyboardInterrupt
        con.execute("insert into progress values ('orders', ?, ?) on conflict(job) do update set cursor = excluded.cursor, done = excluded.done", (following, following is None))
    if crash == "after commit": raise KeyboardInterrupt


def run(api, con, sleep=time.sleep, crash_at=None, crash=None):
    con.executescript(SCHEMA); row = con.execute("select cursor, done from progress where job = 'orders'").fetchone(); cursor, done = row or (0, 0)
    while not done:
        page, following = fetch(api, cursor, sleep=sleep); save(con, page, following, crash if cursor == crash_at else None)
        cursor, done = following, following is None


def state(con): return con.execute("select id, version, cents from orders order by id").fetchall(), con.execute("select count(*) from rejected").fetchone()[0]


def main():
    rows, want = [], None
    for name, at, when in (("no crash", None, None), ("crash before the second commit", 3, "before commit"), ("crash after the second commit", 3, "after commit"), ("crash before the last commit", 6, "before commit")):
        con, api = sqlite3.connect(":memory:"), Api()
        try: run(api, con, lambda s: None, at, when)
        except KeyboardInterrupt: pass
        run(api, con, lambda s: None); run(api, con, lambda s: None); s = state(con); want = want or s; rows.append([name, len(s[0]), sum(r[2] for r in s[0]) / 100, s[1], api.calls]); assert s == want
    write("PY-25", crashes=(["run, then started again twice", "orders", "total", "rejected", "calls to the source"], rows))


if __name__ == "__main__": main()
