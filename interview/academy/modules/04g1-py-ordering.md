---
id: PY-07
title: Deterministic sorting: four right answers are three too many
area: Production Python
minutes: 35
visual: py07
labs: python/topics/ordering.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, tests run in CI on 3.12
summary: The latest event per order, from the same six events. Depending on the order in which they arrive, there are four different results.
---
## Candidate
Events of an order arrive in any order. Return the latest status for each:

```python
def latest(events):
    out = {}
    for key, ts, seq, status in events:
        if key not in out or (ts or "") > (out[key][0] or ""):
            out[key] = (ts, seq, status)
    return out
```

Sometimes two events have the same time. Sometimes the time is missing. Users report that the number of paid orders changes when the job runs again, without new data.

1. Why?
2. Repair it. What's your rule for equal times and for missing ones?
3. The file has 200 GB, and your machine 16 GB. How do you sort it?

## Learn
### Deterministic
The same input gives the same output, no matter in which order the rows come. In a distributed system, the order is **never** fixed: files are listed differently, tasks finish differently.

For that, the comparison needs a **complete order**: no two different rows may be equal.

### Sorting in Python
- `sorted` is **stable**: equal elements keep their order. That's useful, but it also means that the input order gets into the result.
- `key=` with a **tuple** sorts by several things: `(day, seq)`.
- Descending for one part only: `(-amount, name)`, or sort twice, by the less important one first.
- Different types can't be compared.

## Trap
{{table:PY-07:stable}}

With `>`, the first of two equal events wins. With `>=`, the last would win. Both depend on the arrival.

And what looks like a number may be text:

{{table:PY-07:traps}}

Sequence "10" comes before "9". It works until the tenth event.

## Solution
{{py:python/topics/ordering.py:latest}}

The key has three parts:
1. **Is there a time?** `False` is smaller than `True`, so a missing time counts as oldest. That's a decision, so write it down.
2. **The time**
3. **The sequence number** of the source, for equal times. If there's none, use a unique id. Then the choice is arbitrary, but always the same.

And if an event really exists twice, with the same key? Then it doesn't matter which one wins, as long as both are identical. If they aren't, it's an error in the data, and should be reported.

**The test** shuffles the input 200 times and expects one answer. That's a good test for every function that chooses "the latest".

**Larger than memory:**

{{py:python/topics/ordering.py:external_sort}}

Sort pieces that fit, write them, then merge: from each file, only the next line is in memory. That's exactly what Spark and databases do when they spill. In practice, I'd first use `sort` from the operating system, or DuckDB.

For the latest event, you don't need to sort at all: one pass with a dict is enough, if all keys fit in memory.

### 60–90 second answer
"Two events with the same timestamp are equal for this comparison, so whoever arrives first wins. And the arrival order changes from run to run. In our test, the same six events gave four different answers. I'd compare a tuple: is there a time, the time, and then the sequence number from the source. That's a complete order. A missing time counts as oldest, which I'd agree with the team. I'd also check that the sequence is a number, because as text, 10 comes before 9. The test shuffles the input many times. For 200 GB, I wouldn't sort: one pass with a dict per key. If I had to sort, I'd write sorted pieces and merge them."

## Followups
1. Q: Clocks on the servers differ by up to two seconds. Is the time still useful?
   A: Not for the order of close events. Use a number that the source assigns: a version of the row, or the position in the database's log (DE-14). The time then only serves for display and for coarse periods.
2. Q: Sort by revenue descending, then by name ascending, with missing revenue at the end.
   A: `key=lambda r: (r.revenue is None, -(r.revenue or 0), r.name)`. The first part puts the missing ones last, the minus reverses the numbers. For text, there's no minus; then sort twice and use the stability.
3. Q: The top 10 of a report are sometimes different people. Why?
   A: Several have the same value as number 10, and the choice between them is random. Add a second key, such as the id. Or show all with that value. The same happens with `limit 10` in SQL.
4. Q: Names with umlauts: does `sorted` do it right?
   A: By code point: "Zoe" comes before "Ärzte". For people, use the rules of their language, with `locale.strxfrm` or the ICU library. For machines, code points are better, since they're the same everywhere.
5. Q: Does Spark's `dropDuplicates(["key"])` keep the latest row?
   A: No, any one. Even if you sort before it, the shuffle destroys that order. Use `row_number` with a complete order, or `max_by(struct(…), struct(ts, seq))` (SQL-05).
6. Q: Your result must be the same down to the byte, for a comparison of files. What else matters?
   A: The order of rows and of keys in dicts, the format of numbers and times, line endings, and no time of creation in the file. For JSON: `sort_keys=True` and fixed separators. It's worth it: then a simple hash shows whether something changed.

## Cards
- Q: [Definition] When is "latest record" deterministic? | A: When the comparison is a complete order, so no two different rows are equal.
- Q: [Trap] Two events have the same timestamp. What decides without a second key? | A: The order of arrival, which changes between runs.
- Q: [Pattern] Key for the latest event with missing times? | A: (time is not None, time, sequence number).
- Q: [Trap] Sequence numbers are text. What goes wrong? | A: "10" comes before "9".
- Q: [Definition] What does a stable sort guarantee? | A: Equal elements keep their input order.
- Q: [Test] How do you test that a result doesn't depend on the order of input? | A: Shuffle the input many times and expect one answer.
- Q: [Technique] How do you sort a file larger than memory? | A: Sort pieces, write them, then merge them line by line.
- Q: [Efficiency] Do you need to sort for the latest row per key? | A: No. One pass with a dict is enough.
- Q: [Syntax] Descending number, ascending name? | A: key=lambda r: (-r.amount, r.name).
- Q: [Trap] Does dropDuplicates in Spark keep the latest row? | A: No, any row. Use row_number with a complete order.

## References
- [Python: sorting HOWTO](https://docs.python.org/3/howto/sorting.html)
- [Python: heapq.merge](https://docs.python.org/3/library/heapq.html#heapq.merge)
- [Unicode: collation algorithm](https://unicode.org/reports/tr10/)
