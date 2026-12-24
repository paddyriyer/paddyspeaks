"""PY-LAB-04: crash windows when the target and the checkpoint are SEPARATE systems.

Order: read -> transform -> write batch keyed by batch id -> advance checkpoint.
A crash between the last two replays the batch; the batch id makes the replay a no-op.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Callable, Sequence

POINTS = ("before_write", "during_transform", "before_commit", "after_commit", "after_checkpoint")


class Crash(BaseException):
    """BaseException, as with a real SIGKILL: no `except Exception` may swallow it."""


class Pipeline:
    def __init__(self, source: Sequence[int], db: str, ckpt: Path, batch: int = 3, idempotent: bool = True,
                 checkpoint_first: bool = False, crash: Callable[[str], None] = lambda p: None):
        self.source, self.ckpt, self.batch, self.idempotent = source, ckpt, batch, idempotent
        self.checkpoint_first, self.crash = checkpoint_first, crash
        self.db = sqlite3.connect(db)
        with self.db:
            self.db.execute("create table if not exists sink(batch_id integer, value integer)")
            self.db.execute("create table if not exists applied(batch_id integer primary key)")

    def offset(self) -> int:
        return json.loads(self.ckpt.read_text())["offset"] if self.ckpt.exists() else 0

    def advance(self, offset: int) -> None:
        tmp = self.ckpt.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump({"offset": offset}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.ckpt)  # readers see the old file or the new one, never half of one

    def write(self, batch_id: int, rows: list[int]) -> None:
        with self.db:  # rows and the batch marker commit together
            if self.idempotent:
                if self.db.execute("select 1 from applied where batch_id=?", (batch_id,)).fetchone():
                    return
                self.db.execute("insert into applied values(?)", (batch_id,))
            self.db.executemany("insert into sink values(?,?)", [(batch_id, r) for r in rows])
            self.crash("before_commit")

    def run(self) -> None:
        while (off := self.offset()) < len(self.source):
            rows = list(self.source[off:off + self.batch])  # offsets fix the batch boundaries, so replays are identical
            self.crash("before_write")
            out = []
            for r in rows:
                out.append(r * 10)
                self.crash("during_transform")
            if self.checkpoint_first:
                self.advance(off + len(rows))
                self.crash("after_checkpoint")
                self.write(off, out)
                continue
            self.write(off, out)
            self.crash("after_commit")
            self.advance(off + len(rows))
            self.crash("after_checkpoint")

    def values(self) -> list[int]:
        return [r[0] for r in self.db.execute("select value from sink order by value, rowid")]
