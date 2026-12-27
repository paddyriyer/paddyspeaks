---
id: NB-07
title: Pull the plug
kind: Python
level: Senior to Staff
minutes: 50
covers: PY-10, PY-11, PY-18, DE-17
summary: Your job is killed at every possible moment. After a restart, the result has to be right all the same.
---
The checks simulate a crash: they raise an error at a chosen step and start your code again. If you get through this notebook, you can answer "is it exactly once?" with an example. Standard library only.
```python
import json, os, sqlite3, tempfile
from pathlib import Path

class Crash(Exception):
    "The machine stops here."

def folder():
    return Path(tempfile.mkdtemp())
```
## A file is either old or new
Write `publish(path, chunks)`. It writes all text chunks to `path`. While it runs, and after a crash, a reader must see either the complete old file or the complete new one. Leave no temporary file behind after a success.
```start
def publish(path, chunks):
    raise NotImplementedError
```
```check
("writes the file", lambda: (p := folder() / "a.txt", publish(p, ["x", "y"]), p.read_text())[-1], "xy"),
("a crash in the middle keeps the old file", lambda: crash_in_the_middle(publish), "old"),
("while writing, readers see the old file", lambda: seen_while_writing(publish), "old"),
("a second attempt after a crash works", lambda: second_attempt(publish), "new content"),
("nothing else is left in the folder", lambda: (d := folder(), publish(d / "a.txt", ["x"]), [f.name for f in d.iterdir()])[-1], ["a.txt"]),
```
```helpers
def crash_in_the_middle(publish):
    p = folder() / "a.txt"; p.write_text("old")
    def chunks():
        yield "new "
        raise Crash
    try: publish(p, chunks())
    except Crash: pass
    return p.read_text()

def seen_while_writing(publish):
    p, seen = folder() / "a.txt", []; p.write_text("old")
    def chunks():
        yield "new "
        seen.append(p.read_text() if p.exists() else "(no file)")
        yield "content"
    publish(p, chunks())
    return seen[0]

def second_attempt(publish):
    p = folder() / "a.txt"; p.write_text("old")
    def broken():
        yield "a very long first attempt that is not finished"
        raise Crash
    try: publish(p, broken())
    except Crash: pass
    publish(p, ["new ", "content"])
    return p.read_text()
```
### Hint
Write to another name in the *same folder*, then replace. `os.replace` is a single step within one file system.
### Solution
```python
def publish(path, chunks):
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(chunk)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
```
`fsync` makes sure that the content has reached the disk before the name points to it. A leftover `.tmp` file from a crash is overwritten by the next attempt.
### Trap
```python
def publish(path, chunks):
    path.unlink(missing_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(chunk)
```
From the first moment until the last, readers see nothing or half a file. And half a CSV file is a valid CSV file.
## The checkpoint and the result belong together
`source` is a list of `(offset, amount)`. Write `consume(db, source, step)`. It adds all amounts to the table `total` and stores the next offset in `progress`. Call `step()` after **every** database statement you execute: that's where the checks can crash you. After a restart with the same source, each amount must be counted exactly once.
```start
def consume(db, source, step):
    # tables: total(amount), one row; progress(next_offset), one row
    raise NotImplementedError
```
```check
("without a crash", lambda: run_with_crash(consume, None), 60),
("a crash at any of the first 12 steps", lambda: [run_with_crash(consume, n) for n in range(1, 13)], [60] * 12),
("running it again changes nothing", lambda: run_with_crash(consume, None, repeat=3), 60),
```
```helpers
SOURCE = [(0, 10), (1, 20), (2, 30)]

def run_with_crash(consume, crash_at, repeat=1):
    path = str(folder() / "db.sqlite")
    db = sqlite3.connect(path)
    db.executescript("create table total(amount int); insert into total values (0); create table progress(next_offset int); insert into progress values (0);")
    db.close()
    count = 0
    def step():
        nonlocal count
        count += 1
        if count == crash_at: raise Crash
    for _ in range(repeat + (crash_at is not None)):
        db = sqlite3.connect(path)                 # a restart: only what was committed is still there
        try: consume(db, SOURCE, step)
        except Crash: pass
        finally: db.close()
    db = sqlite3.connect(path)
    result = db.execute("select amount from total").fetchone()[0]
    db.close()
    return result
```
### Hint
Python's `sqlite3` opens a transaction before the first `update`. `with db:` commits at the end, or rolls back after an error. What has to be inside the same `with`?
### Solution
```python
def consume(db, source, step):
    start = db.execute("select next_offset from progress").fetchone()[0]
    step()
    for offset, amount in source:
        if offset < start:
            continue
        with db:
            db.execute("update total set amount = amount + ?", (amount,))
            step()
            db.execute("update progress set next_offset = ?", (offset + 1,))
            step()
```
Either both changes are stored or neither is. That's possible because both live in the same database. If the result went somewhere else, you'd need a key that makes a repeat harmless.
### Trap
```python
def consume(db, source, step):
    start = db.execute("select next_offset from progress").fetchone()[0]
    step()
    for offset, amount in source:
        if offset < start:
            continue
        db.execute("update total set amount = amount + ?", (amount,))
        db.commit(); step()
        db.execute("update progress set next_offset = ?", (offset + 1,))
        db.commit(); step()
```
Between the two commits there's a moment in which the amount is counted and the checkpoint isn't. A crash there counts the amount twice. The other order would lose it.
## Make a repeat harmless
Now the result lives in a system that has no shared transaction with your checkpoint. Messages can arrive more than once and in any order. Write `deliver(db, messages)`. Each message is `(message_id, account, amount)`. Update `balance(account, amount)` so that each `message_id` counts once, even across several calls.
```start
def deliver(db, messages):
    # tables: balance(account primary key, amount); you may create one more table
    raise NotImplementedError
```
```check
("simple", lambda: balances(deliver, [[("m1", "ana", 10), ("m2", "ben", 5)]]), {"ana": 10, "ben": 5}),
("the same message twice in one call", lambda: balances(deliver, [[("m1", "ana", 10), ("m1", "ana", 10)]]), {"ana": 10}),
("the same message in a later call", lambda: balances(deliver, [[("m1", "ana", 10)], [("m2", "ana", 1), ("m1", "ana", 10)]]), {"ana": 11}),
("equal amounts with different ids both count", lambda: balances(deliver, [[("m1", "ana", 10), ("m2", "ana", 10)]]), {"ana": 20}),
("a crash inside a call, then again", lambda: crash_in_delivery(deliver), {"ana": 30}),
```
```helpers
def balances(deliver, calls):
    db = sqlite3.connect(":memory:")
    db.execute("create table balance(account text primary key, amount int)")
    for messages in calls: deliver(db, messages)
    return dict(db.execute("select account, amount from balance"))

def crash_in_delivery(deliver):
    path = str(folder() / "db.sqlite")
    db = sqlite3.connect(path); db.execute("create table balance(account text primary key, amount int)"); db.commit()
    def broken():
        yield ("m1", "ana", 10)
        raise Crash
    try: deliver(db, broken())
    except Crash: pass
    db.close(); db = sqlite3.connect(path)
    deliver(db, [("m1", "ana", 10), ("m2", "ana", 20)])
    result = dict(db.execute("select account, amount from balance")); db.close()
    return result
```
### Hint
A table with `message_id` as its primary key. `insert or ignore` tells you through `rowcount` whether the id was new. The id and the effect have to be stored in one transaction.
### Solution
```python
def deliver(db, messages):
    db.execute("create table if not exists seen(message_id text primary key)")
    with db:
        for message_id, account, amount in messages:
            if db.execute("insert or ignore into seen values (?)", (message_id,)).rowcount:
                db.execute("insert into balance values (?, ?) on conflict(account) do update set amount = amount + excluded.amount",
                           (account, amount))
```
The delivery stays "at least once". The *effect* happens once, because the receiver remembers. In production, decide how long ids are kept: a repeat after that time counts again.
### Trap
```python
def deliver(db, messages):
    for message_id, account, amount in set(messages):
        db.execute("insert into balance values (?, ?) on conflict(account) do update set amount = amount + excluded.amount", (account, amount))
    db.commit()
```
`set` removes repeats within one call only. After a restart, the memory is empty, and the same message counts again.
