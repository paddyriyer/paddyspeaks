---
id: PY-25
title: The Python interview: a complete pipeline in 60 minutes
area: Production Python
minutes: 75
visual: py25
labs: python/topics/pipeline.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13 with SQLite, with a crash at every step; tests run in CI on 3.12
summary: Pages from an API into a table: errors, bad rows, duplicates, old versions, and a crash at any moment. Under 80 lines.
---
## Candidate
Set a timer to 60 minutes. Write a program that copies orders from an API to a database.

- `api.page(cursor)` returns up to three rows and the next cursor, or `None` at the end. It sometimes fails with a temporary error.
- A row has `id`, `version` and `amount`, a text such as `"10.00"`. Some are broken.
- The same order can come several times, also with an **older** version after a newer one.
- The program can be stopped **at any time**. A new start must continue, lose nothing and double nothing.

Use only the standard library, with SQLite as the database.

Before you write: which tables do you need, and what's in one transaction?

## Learn
### A plan for 60 minutes
| Minutes | |
|---|---|
| 0–8 | Questions, tables, what belongs in one transaction |
| 8–20 | The simple path from beginning to end: it runs |
| 20–35 | Save with progress; upsert by version |
| 35–45 | Check rows, quarantine, retries |
| 45–55 | Tests, above all: crash and start again |
| 55–60 | Say what's missing for production |

A program that runs after 20 minutes and grows is better than a perfect one that never ran.

### The question behind the question
Nearly every pipeline interview asks: **what happens if it stops between two steps?** So say aloud where the borders of your transactions are.

## Trap
The version that most people write first:

```python
for page in pages():
    save_rows(page); con.commit()
    save_cursor(page.next); con.commit()
```

A crash between both commits: the page is loaded again. If `save_rows` is a plain insert, everything is there twice. The other way round, cursor first, is worse: then the page is **lost**.

Other mistakes that cost points:
- `insert or replace`: an old version overwrites a newer one
- `except: continue`: broken rows disappear without a trace
- retrying for ever, or retrying errors that never pass
- `float` for money

## Solution
**1. Rows, rejects and progress in one transaction:**

{{py:python/topics/pipeline.py:save}}

`with con:` commits at the end, and rolls back on an error. `where excluded.version > orders.version` refuses older versions. (`crash` is only there so that the test can stop it at the worst moment.)

**2. Check one row, and give a reason:**

{{py:python/topics/pipeline.py:check}}

Cents as whole numbers, from `Decimal`. `"0.10"` becomes 10, and `"0.105"` is refused.

**3. Retry with a limit and growing waits:**

{{py:python/topics/pipeline.py:fetch}}

`sleep` is an argument, so the test doesn't have to wait. With many clients, add a random part to the wait (PY-11).

**4. Put it together:**

{{py:python/topics/pipeline.py:run}}

**The proof,** with a crash at different places and then two new starts:

{{table:PY-25:crashes}}

The result is the same each time. After a crash *before* the commit, the page is fetched once more. After a crash *behind* it, it isn't. And the second start does nothing, since the job is marked as done.

### What's missing for production
Say it yourself, before you're asked:
- **New data:** this runs once. For daily use, the cursor must continue, or a time mark must be used
- **Deletes** at the source aren't noticed
- **Two programs at once:** a lock or a lease is needed
- A time limit for each call; logs with a run id (PY-24)
- A reconciliation with the source: count and sum (SQL-24)

### Score yourself
| Points | |
|---|---|
| 3 | runs from beginning to end |
| 3 | progress and rows in one transaction |
| 2 | older version doesn't overwrite a newer one |
| 2 | broken rows are kept with a reason |
| 2 | retries with a limit |
| 3 | a test with a crash |
| 2 | named what's missing |

13 or more of 17: ready. 9 to 12: repeat PY-18 and PY-08. Below 9: write it again tomorrow, without looking.

### 60–90 second answer
"I start with what may happen at the same time. Rows, rejected rows and the cursor are saved in one transaction per page. If it stops before the commit, the page is fetched again. If it stops after it, it continues with the next one. Orders have their id as key, and an update only happens if the version is higher, so repeats and late old versions do no harm. A row that can't be read goes into a table with its reason, so nothing disappears. Temporary errors are retried up to four times with growing waits, and everything else stops the program. I test it by stopping it before and after each commit, starting again, and comparing the final state. For production, I'd add deletes, a lock against two instances, time limits and a daily reconciliation."

## Followups
1. Q: The target is S3 and not a database. There's no transaction. What do you do?
   A: Write each page to a file whose name comes from the cursor. A repeat overwrites the same file with the same content. The progress is then what's in the folder, or a manifest at the end. Or use a table format such as Delta or Iceberg, which gives transactions on files.
2. Q: Make it ten times as fast.
   A: Where does the time go? Usually in waiting for the API. Fetch several pages at once, if the cursors are known in advance or can be divided by time. Save in order, or note each finished page. And respect the source's limit (PY-17, PY-21).
3. Q: The API returns the same cursor again and again.
   A: Then it runs for ever. Check that the next cursor differs from the current one, and set a maximum of pages. A program that stops with a clear message is better than one that runs all night.
4. Q: Half of all rows are suddenly rejected. Your job is green. Good?
   A: No. Set a limit: if more than, say, 2% are rejected, stop and report it. Probably the format has changed, and then "half loaded" is worse than "not loaded" (DE-19).
5. Q: The interviewer asks: "Why not simply Airbyte or Fivetran?"
   A: A good question, and often the right answer. For a common source, I'd buy it. I'd write it myself for an unusual API, for strict rules about data, or if the price per row gets too high. The points from this exercise are then what I'd check in the tool: repeats, deletes, rejected rows.
6. Q: After 40 minutes nothing runs yet. What do you do?
   A: Say it, and reduce. Drop retries and quarantine, and get one page into the table with its cursor. Then explain what you'd add and where. An interviewer can judge a small thing that runs. They can't judge five half-finished ones.

## Cards
- Q: [Method] What do you settle first in a pipeline interview? | A: Which tables there are, and what belongs in one transaction.
- Q: [Correctness] Rows and cursor are committed separately, rows first. What does a crash in between do? | A: The page is loaded again. Without an upsert, it's there twice.
- Q: [Correctness] Cursor first, then rows. What does a crash in between do? | A: The page is lost.
- Q: [Pattern] How do you stop an old version from overwriting a newer one? | A: on conflict do update … where excluded.version > target.version.
- Q: [Test] Most convincing test for a pipeline? | A: Stop it before and after each commit, start again, and compare the final state.
- Q: [Trap] What's wrong with "except: continue" for broken rows? | A: They disappear. Keep them with a reason and count them.
- Q: [Technique] How do you test retries without waiting? | A: Hand in the sleep function.
- Q: [Money] How do you store "10.00" from an API? | A: Parse with Decimal and store whole cents.
- Q: [Trap] The API returns the same cursor for ever. Protection? | A: Check that the cursor changes, and limit the number of pages.
- Q: [Behaviour] Time is running out in a coding interview. Priority? | A: Something small that runs, then explain what you'd add.

## References
- [Python: sqlite3, transactions with the connection as context manager](https://docs.python.org/3/library/sqlite3.html#how-to-use-the-connection-context-manager)
- [SQLite: UPSERT](https://www.sqlite.org/lang_upsert.html)
- [AWS Builders' Library: timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
