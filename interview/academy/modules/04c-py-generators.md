---
id: PY-04
title: Generators and chunks: a 40 GB file on a 2 GB machine
area: Production Python
minutes: 35
visual: py04
labs: python/topics/chunks.py, python/tests/test_topics.py
evidence: EXECUTED (CPython, tracemalloc)
summary: Memory should depend on the chunk size, not on the file size. And a generator can only be read once.
---
## Candidate
A 40 GB file has one JSON record per line. The container has 2 GB of memory. This code is killed:

```python
rows = [json.loads(line) for line in open(path)]
for i in range(0, len(rows), 1000):
    write(rows[i:i + 1000])
```

1. Rewrite it so that memory use doesn't depend on the file size.
2. A colleague changes your version to log `sum(1 for _ in rows)` before writing. The target table is now empty. Why?

## Learn
### Pull, not push
A generator produces one value when the consumer asks for it. Between requests it's paused. A chain of generators moves one record at a time through every step, so nothing accumulates.

| | List | Generator |
|---|---|---|
| Memory | All values | One value |
| Read again | Yes | **No**: empty after the first pass |
| Length known | Yes | No |
| Errors appear | When it's built | When it's consumed, perhaps far away |

### Measured
{{table:PY-04:peak_memory}}

Ten times the rows needed ten times the memory with a list, and no more with chunks.

### Why chunks and not single rows
One write per row means one round trip or one tiny file per row. One write for everything needs all the memory, and a failure loses all the work. A chunk is a compromise: large enough to be efficient, small enough to hold and to repeat.

## Trap
Counting a generator before using it. The count reads every value, and the loop after it finds nothing. No exception, only an empty table and a log line that says 40 million rows.

Variants of the same mistake: `max(rows)` before `min(rows)`, a debug `list(rows)`, or passing one generator to two functions. `in` consumes it as well.

## Solution
{{py:python/topics/chunks.py:read_rows}}

{{py:python/topics/chunks.py:load}}

- `itertools.batched` exists since Python 3.12. It also returns the last, shorter chunk, which hand-written versions often forget.
- The line number travels with the record, so an error can say where it happened.
- **Count while you write**, and return the total. No second pass is needed.

Open the file in a `with` block around the *consumption*:

```python
with open(path, encoding="utf-8") as lines:
    total = load(lines, write)
```

If `with` is inside a function that returns a generator expression, the file is closed before the first line is read.

### The check
Compare lines read, rows written and rows rejected: read = written + rejected. An empty target after a successful run should never pass.

### 60–90 second answer
"The list holds 40 GB of text as Python objects, which is even larger. I'd iterate over the file, parse one line at a time in a generator, and write in chunks of, say, a thousand, so memory depends on the chunk and not on the file. The colleague's count consumed the generator. It can be read only once, so the writing loop saw nothing. I'd count while writing and return the total. I'd also keep line numbers for bad records, and compare read, written and rejected at the end, because an empty result must not look like a success."

## Followups
1. Q: Line 31 million is broken JSON. What happens to your job?
   A: As written, it stops there, with earlier chunks already written. For production, catch the error per line, send the line with its number and reason to quarantine, and stop if the share of bad lines passes a limit. The rerun must be idempotent; see PY-18.
2. Q: How do you choose the chunk size?
   A: By bytes and not only by rows, since rows vary. Start from the target: a bulk API's limit, or 128 MB and more for Parquet files. Then measure time per chunk; larger chunks help less and less, and cost more to repeat.
3. Q: You need to sort the 40 GB.
   A: That can't be streamed, since the smallest record may be last. Sort chunks, write them to disk, then merge with `heapq.merge`, which reads them lazily. Or let DuckDB or Spark do it, which work this way internally.
4. Q: Two consumers need the same stream. `itertools.tee`?
   A: Only if they advance together. `tee` stores everything that one has read and the other hasn't, so in the worst case it holds the whole file. It's better to do both jobs in one loop.
5. Q: The file is gzip-compressed. Does your code change?
   A: `gzip.open(path, "rt")` gives lines in the same way. But gzip can't be split, so one reader handles the entire file, in Spark as well. For parallel reading use Parquet, or several files.
6. Q: Memory still grows slowly over hours. Where do you look?
   A: At what survives a chunk: a list of errors, a set of seen ids, a cache without a limit, log records. `tracemalloc` compares two snapshots and shows the lines that allocate. Deduplicating by a set of ids is a hidden list of the entire file.

## Cards
- Q: [Trap] You count a generator, then loop over it. What does the loop see? | A: Nothing. The count consumed it. Count while processing.
- Q: [Definition] What determines memory use in a chunked pipeline? | A: The chunk size and anything you keep between chunks, not the file size.
- Q: [Trap] Hand-written chunking loses up to 999 rows. How? | A: The last, incomplete chunk is never written. itertools.batched returns it.
- Q: [Diagnosis] An exception appears far from the line that created the generator. Why? | A: Generators run when consumed, so errors surface there. Keep the line number with the record.
- Q: [Trap] A function opens a file in a with block and returns a generator expression over it. Result? | A: The file is closed before it's read. Make the function itself a generator, or open the file in the caller.
- Q: [Trade-off] Why not write row by row? | A: One round trip or tiny file per row. Chunks spread the fixed cost and limit what a failure repeats.
- Q: [Performance] When does itertools.tee use a lot of memory? | A: When one consumer runs ahead. It buffers everything the other hasn't read.
- Q: [Code] Sort a file larger than memory? | A: Sort chunks to disk and merge them with heapq.merge, or use an engine that spills.
- Q: [Diagnosis] A streaming job's memory grows for hours. Usual suspects? | A: A set of seen ids, a growing error list or an unlimited cache.
- Q: [Correctness] Which equation do you check after the load? | A: Rows read = rows written + rows rejected. And zero rows shouldn't pass silently.

## References
- [Python: itertools.batched](https://docs.python.org/3/library/itertools.html#itertools.batched)
- [Python: generators](https://docs.python.org/3/howto/functional.html#generators)
- [Python: tracemalloc](https://docs.python.org/3/library/tracemalloc.html)
