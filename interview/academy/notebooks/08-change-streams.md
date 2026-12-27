---
id: NB-08
title: Changes in the wrong order
kind: Python
level: Senior to Staff
minutes: 50
covers: PY-07, PY-08, DE-14, PY-04
summary: Rebuild a table from a change stream with repeats, late changes and deletions, using bounded memory.
---
A database sends its changes as a stream. Each change has a position `lsn` that only grows at the source. On the way, messages can be repeated and overtaken. Standard library only.
```python
import heapq
from itertools import permutations

CHANGES = [
    {"lsn": 1, "op": "insert", "id": 1, "city": "Rome"},
    {"lsn": 2, "op": "insert", "id": 2, "city": "Bern"},
    {"lsn": 3, "op": "update", "id": 1, "city": "Oslo"},
    {"lsn": 4, "op": "delete", "id": 2, "city": None},
]
```
## Any order, any number of times
Write `apply(state, change)`. It changes the dictionary `state` in place. `rows(state)` (write this as well) returns the current table as `{id: city}`. The result must be the same for every order of the changes and with repeats.
```start
def apply(state, change):
    raise NotImplementedError

def rows(state):
    raise NotImplementedError
```
```check
("in order", lambda: replay(CHANGES), {1: "Oslo"}),
("each change twice", lambda: replay(CHANGES + CHANGES), {1: "Oslo"}),
("all 24 orders give the same table", lambda: sorted({str(replay(p)) for p in permutations(CHANGES)}), ["{1: 'Oslo'}"]),
("a row that comes back after its deletion", lambda: replay(CHANGES + [{"lsn": 5, "op": "insert", "id": 2, "city": "Genf"}]), {1: "Oslo", 2: "Genf"}),
```
```helpers
def replay(changes):
    state = {}
    for c in changes: apply(state, c)
    return dict(sorted(rows(state).items()))
```
### Hint
If you really delete a row, what tells you afterwards that an old insert is old? Something has to stay behind.
### Solution
```python
def apply(state, change):
    known = state.get(change["id"])
    if known is None or change["lsn"] > known["lsn"]:
        state[change["id"]] = change

def rows(state):
    return {id: c["city"] for id, c in state.items() if c["op"] != "delete"}
```
The state keeps the last change per id, *including deletions*. This marker is called a tombstone. It can be removed once you're sure that nothing older can arrive any more.
### Trap
```python
def apply(state, change):
    known = state.get(change["id"])
    if known and change["lsn"] <= known["lsn"]:
        return
    if change["op"] == "delete":
        state.pop(change["id"], None)
    else:
        state[change["id"]] = change

def rows(state):
    return {id: c["city"] for id, c in state.items()}
```
The version check is there, but the deletion removes the version as well. If the insert with number 2 arrives after the deletion with number 4, the customer is back.
## A snapshot and a stream
You copy a table while it's being changed. The copy was read at some time between `low` and `high`, two positions in the stream. Write `combine(snapshot, low, changes)`: `snapshot` is `{id: city}`, and the changes are in order. Return the final `{id: city}`. Changes with `lsn <= low` are already in the snapshot. Later ones may or may not be.
```start
def combine(snapshot, low, changes):
    raise NotImplementedError
```
```check
("nothing happened during the copy", lambda: combine({1: "Rome", 2: "Bern"}, 2, CHANGES), {1: "Oslo"}),
("the copy already contains the update", lambda: combine({1: "Oslo", 2: "Bern"}, 2, CHANGES), {1: "Oslo"}),
("the copy already lacks the deleted row", lambda: combine({1: "Oslo"}, 2, CHANGES), {1: "Oslo"}),
("old changes must not undo newer content", lambda: combine({1: "Oslo"}, 4, CHANGES), {1: "Oslo"}),
("your input isn't changed", lambda: (s := {1: "Rome", 2: "Bern"}, combine(s, 2, CHANGES), s)[-1], {1: "Rome", 2: "Bern"}),
```
### Hint
Applying a change that's already contained does no harm if the change says "the value is now X". So it's enough to start early enough.
### Solution
```python
def combine(snapshot, low, changes):
    table = dict(snapshot)
    for c in changes:
        if c["lsn"] <= low:
            continue
        if c["op"] == "delete":
            table.pop(c["id"], None)
        else:
            table[c["id"]] = c["city"]
    return table
```
Everything after `low` is applied again. That works because each change holds the full new value. With changes such as "+5", it would count twice.
### Trap
```python
def combine(snapshot, low, changes):
    table = dict(snapshot)
    for c in changes:
        if c["lsn"] <= low:
            continue
        if c["op"] == "delete":
            del table[c["id"]]
        else:
            table[c["id"]] = c["city"]
    return table
```
This assumes that the row must be there. If the copy was made after the deletion, `del` fails with a `KeyError`, and the first load stops at a random place.
## Merge sorted files without loading them
Write a generator `merged(*streams)`. Each stream is an iterator of changes, sorted by `lsn`. Return all changes in the order of `lsn`, and each `lsn` only once. **Don't read any stream completely**: the checks count how far ahead you read.
```start
def merged(*streams):
    raise NotImplementedError
    yield
```
```check
("two streams", lambda: [c["lsn"] for c in merged(iter([{"lsn": 1}, {"lsn": 4}]), iter([{"lsn": 2}, {"lsn": 3}]))], [1, 2, 3, 4]),
("repeats within and between streams", lambda: [c["lsn"] for c in merged(iter([{"lsn": 1}, {"lsn": 2}, {"lsn": 2}]), iter([{"lsn": 2}, {"lsn": 5}]))], [1, 2, 5]),
("an empty stream", lambda: [c["lsn"] for c in merged(iter([]), iter([{"lsn": 7}]))], [7]),
("changes read to deliver the first 3 of 2,000: at most 10", lambda: read_ahead(merged), at_most(10)),
```
```helpers
def read_ahead(merged):
    count = 0
    def stream(start):
        nonlocal count
        for n in range(1000):
            count += 1
            yield {"lsn": start + 2 * n}
    out = merged(stream(0), stream(1))
    for _ in range(3): next(out)
    return count
```
### Hint
`heapq.merge` needs only one element per stream in memory. It takes a `key`. And repeats are neighbours after sorting.
### Solution
```python
def merged(*streams):
    last = None
    for change in heapq.merge(*streams, key=lambda c: c["lsn"]):
        if change["lsn"] != last:
            last = change["lsn"]
            yield change
```
Memory grows with the number of streams and not with their length. Since equal positions are neighbours, one remembered value is enough, and no set is needed.
### Trap
```python
def merged(*streams):
    everything = {c["lsn"]: c for s in streams for c in s}
    for lsn in sorted(everything):
        yield everything[lsn]
```
The result is right, and it works for the test file. For 200 GB of changes, it reads everything before it delivers the first row.
