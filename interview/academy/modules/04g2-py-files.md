---
id: PY-10
title: Files: 40 lines of today, and yesterday's report is gone
area: Production Python
minutes: 40
visual: py10
labs: python/topics/files.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13 on a local file system; object storage from documentation
summary: A crash in the middle of writing, a compressed file that ends too early, and what CSV and JSON do to your values.
---
## Candidate
A job writes a report each day over the same file:

```python
with open("report.jsonl", "w") as f:
    for row in rows:
        f.write(json.dumps(row) + "\n")
```

Another program reads it whenever it likes. One night the job is stopped after 40 of 100 rows.

1. What does the reader find?
2. How do you write so that it never sees anything incomplete?
3. A partner sends a `.gz` file, and the transfer broke off halfway. How do you notice?
4. You save `None`, `True` and `1.0` as CSV and read them again. What do you get?

## Learn
### Opening with "w" empties the file at once
From that moment until `close`, the file is incomplete, even without a crash.

### Text or binary, compressed or not
| Format | Good for | Watch out |
|---|---|---|
| CSV | people, spreadsheets, old systems | no types |
| JSON lines | events with varying fields | large, slow to parse |
| Parquet | analysis | not for appending or for people |

| Compression | |
|---|---|
| gzip | everyone can read it; can't be split, so one file is one task in Spark |
| zstd | better and faster; not everywhere yet |

### `newline=""` and `encoding="utf-8"`
Always give both for CSV. Otherwise line breaks inside a field and the default of the operating system decide what comes out (PY-06).

## Trap
{{table:PY-10:crash}}

After the crash, the file has 40 rows of the new day. The old report is lost. The reader gets valid rows and no error. Every line is correct JSON; only 60 are missing.

"Then I delete the file in case of an error." If the process is killed or the power fails, no `except` runs.

## Solution
**Write beside it, then rename:**

{{py:python/topics/files.py:write_atomic}}

- The temporary file is in the **same folder**. Renaming is only one step within one file system.
- `fsync` makes sure that the data is on the disk *before* the new name points to it.
- `os.replace` swaps old for new. A reader sees one or the other.

**On object storage** such as S3, there's no renaming: it's a copy and a delete. But a single upload only becomes visible when it's complete, so that one is safe. For **several** files, write them all, and at the end a small file that says "complete": `_SUCCESS` or a manifest. Table formats do precisely that (DE-11).

**The broken gzip file:**

{{table:PY-10:gz}}

Half of the file could be read, and only the end gives an error. If you process line by line, {{cell:PY-10:gz:0:1}} lines are already in your database. So check *before* loading: number of bytes, a checksum from the partner, or a last line with the number of rows. And load in one transaction.

**What formats do to values:**

{{table:PY-10:values}}

- CSV knows only text. `None` and `""` become the same.
- JSON changes keys to text, and tuples to lists.
- `NaN` isn't valid JSON. Python writes it anyway, and other programs fail. Use `allow_nan=False`.

### 60–90 second answer
"Opening with w empties the file immediately, so the reader finds 40 new rows, and yesterday's report is gone. I'd write to a temporary file in the same folder, flush it to disk, and rename it over the old one with os.replace. Then a reader sees the old or the new version, never half. On S3, a single upload is already all or nothing. For several files, I'd write a marker or manifest at the end. The broken gzip only fails at the end, after half of the lines have been read, so I'd check size or checksum first and load in one transaction. And CSV has no types: None and empty text become the same, and True becomes the text 'True'. For data between systems, I prefer Parquet with a schema."

## Followups
1. Q: Two jobs write the same file at the same time.
   A: Each has its own temporary name, so nothing is mixed. The last rename wins, and the other result is lost without a message. If that matters, use a lock, or a check like "only replace if the version is still the one that I read". S3 offers this as a conditional write.
2. Q: You append a line to a log file, and the process crashes in the middle.
   A: The last line may be incomplete. The reader has to expect this: ignore a last line without a line break. When continuing, cut it off first. Otherwise, the next line is attached to the half one, and two are broken.
3. Q: One gzip file of 50 GB. Spark uses one task. Why, and what can you do?
   A: Gzip can only be read from the beginning, so it can't be split. Ask the sender for many files of 200 MB each, or convert it once to Parquet. With bzip2, splitting is possible but slow. Parquet compresses inside, per page, so it can be split.
4. Q: How do you read a 30 GB CSV with 8 GB of memory?
   A: Line by line with `csv.reader`, or in pieces with `pyarrow.csv.open_csv`. Or with DuckDB directly: it reads only what it needs, and uses the disk if necessary. What doesn't work is `read_csv` for the whole file.
5. Q: Excel shows long ids as 9.00720E+15, and leading zeros are missing.
   A: Excel guesses types when opening a CSV. The file is right, but if somebody saves it, the damage is permanent. For people, deliver `.xlsx` with columns formatted as text. And never load a file back that has been opened in Excel without checking it.
6. Q: How do you know if a file was already processed?
   A: By its content, not by its name: store a hash of it together with the result, in one transaction. Partners send the same name with new content, and the same content under a new name. The time of modification says little.

## Cards
- Q: [Trap] open(path, "w") on a file that others read. Problem? | A: It's empty at once and incomplete until the end. After a crash, the old content is lost.
- Q: [Pattern] How do you replace a file atomically? | A: Temporary file in the same folder, fsync, then os.replace.
- Q: [Rule] Why must the temporary file be in the same folder? | A: Renaming is only one step within one file system.
- Q: [Object storage] How do you publish several files together on S3? | A: Write all, then a manifest or marker last. Readers follow the manifest.
- Q: [Trap] A gzip file was cut off. When do you notice? | A: Only at the end, after all readable lines. Check size or checksum first.
- Q: [Trap] None written to CSV and read back? | A: Empty text. It can't be told apart from "".
- Q: [Trap] Is NaN valid JSON? | A: No. Python writes it unless you set allow_nan=False.
- Q: [Performance] Why does one large .gz file give one Spark task? | A: Gzip can't be read from the middle.
- Q: [Idempotency] How do you recognise a file that was processed already? | A: By a hash of its content, stored together with the result.
- Q: [Trap] What does JSON do with {1: "a"}? | A: The key becomes the text "1".

## References
- [Python: os.replace](https://docs.python.org/3/library/os.html#os.replace)
- [Python: csv](https://docs.python.org/3/library/csv.html)
- [Amazon S3: consistency model](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html#ConsistencyModel)
