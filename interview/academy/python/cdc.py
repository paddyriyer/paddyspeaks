"""PY-LAB-03: version-aware CDC apply with tombstones."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Change:
    key: int
    lsn: int          # source commit order, unique per key and change
    op: str           # I, U or D
    arrived: int      # arrival order, for the wrong version only
    value: str | None


class ConflictingVersion(Exception):
    pass


def latest(batch: Iterable[Change]) -> dict[int, Change]:
    best: dict[int, Change] = {}
    for c in batch:
        cur = best.get(c.key)
        if cur and cur.lsn == c.lsn and (cur.op == "D", cur.value) != (c.op == "D", c.value):
            raise ConflictingVersion(f"key={c.key} lsn={c.lsn}")
        if cur is None or c.lsn > cur.lsn:
            best[c.key] = c
    return best


def wrong_latest_by_arrival(batch: Iterable[Change]) -> dict[int, str | None]:
    best: dict[int, Change] = {}
    for c in batch:
        if c.key not in best or c.arrived >= best[c.key].arrived:
            best[c.key] = c
    return {k: c.value for k, c in best.items() if c.op != "D"}


DDL = "create table if not exists target(key integer primary key, lsn integer not null, deleted integer not null, value text)"
# The tombstone row stays, so an older update that arrives in a LATER batch still loses the lsn comparison.
MERGE = """insert into target values(?,?,?,?) on conflict(key) do update
set lsn=excluded.lsn, deleted=excluded.deleted, value=excluded.value where excluded.lsn > target.lsn"""


def apply(db: sqlite3.Connection, batch: Iterable[Change]) -> None:
    rows = [(c.key, c.lsn, int(c.op == "D"), None if c.op == "D" else c.value) for c in latest(batch).values()]
    with db:
        db.execute(DDL)
        db.executemany(MERGE, rows)


def current(db: sqlite3.Connection) -> dict[int, str]:
    return dict(db.execute("select key, value from target where deleted=0 order by key"))
