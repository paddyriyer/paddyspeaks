"""One incremental pattern for every case: store facts idempotently, find affected keys, rebuild only those keys.

Late, repeated and corrected records all become the same event: "this key must be recomputed". The facts, the
rebuilt output, the quarantine and the batch marker commit in ONE SQLite transaction. Fetching with retries and
paging is the job of python/ingest.py; this is the stage after it.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from typing import Any, Callable, Iterable

log = logging.getLogger("cases")
Record = dict[str, Any]


class Pipeline:
    def __init__(self, path: str, id_field: str, key_field: str,
                 validate: Callable[[Record], str | None], rebuild: Callable[[list[Record]], list[Record]]):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.id_field, self.key_field, self.validate, self.rebuild = id_field, key_field, validate, rebuild
        self.db.executescript("""
          create table if not exists fact(id text primary key, key text not null, version int not null, body text not null);
          create index if not exists fact_key on fact(key);
          create table if not exists output(key text not null, seq int not null, body text not null, primary key(key, seq));
          create table if not exists quarantine(batch text, reason text, body text);
          create table if not exists batch(id text primary key);""")

    def run(self, batch_id: str, records: Iterable[Record], crash: Callable[[str], None] = lambda point: None) -> dict[str, int]:
        if self.db.execute("select 1 from batch where id=?", (batch_id,)).fetchone():
            log.info("batch %s already committed; skipped", batch_id)
            return {"accepted": 0, "quarantined": 0, "keys": 0}
        self.db.execute("begin immediate")
        try:
            keys, bad, ok = set(), 0, 0
            for r in records:
                reason = self._reject(r)
                if reason:
                    self.db.execute("insert into quarantine values(?,?,?)", (batch_id, reason, json.dumps(r, default=str)))
                    bad += 1
                    continue
                old = self.db.execute("select key, version from fact where id=?", (r[self.id_field],)).fetchone()
                if old and old[1] >= r["version"]:
                    continue                                   # a replay or an older version changes nothing
                keys |= {r[self.key_field]} | ({old[0]} if old else set())  # a correction may move a fact to another key
                self.db.execute("insert or replace into fact values(?,?,?,?)", (r[self.id_field], r[self.key_field], r["version"], json.dumps(r)))
                ok += 1
            crash("facts written")
            for key in sorted(keys):
                facts = [json.loads(b) for (b,) in self.db.execute("select body from fact where key=? order by id", (key,))]
                self.db.execute("delete from output where key=?", (key,))
                self.db.executemany("insert into output values(?,?,?)",
                                    [(key, i, json.dumps(o)) for i, o in enumerate(self.rebuild([f for f in facts if not f.get("deleted")]))])
            self.db.execute("insert into batch values(?)", (batch_id,))
            crash("before commit")
            self.db.execute("commit")
        except BaseException:
            self.db.execute("rollback")
            raise
        log.info("batch %s accepted=%d quarantined=%d keys=%d", batch_id, ok, bad, len(keys))
        return {"accepted": ok, "quarantined": bad, "keys": len(keys)}

    def _reject(self, r: Record) -> str | None:
        for f in (self.id_field, self.key_field, "version"):
            if r.get(f) in (None, ""):
                return f"missing {f}"
        if type(r["version"]) is not int:
            return "version is not an integer"
        try:
            return self.validate(r)
        except (KeyError, TypeError, ValueError) as e:
            return f"{type(e).__name__}: {e}"

    def output(self) -> list[Record]:
        return [json.loads(b) for (b,) in self.db.execute("select body from output order by key, seq")]
