---
id: PY-21
title: Paging through an API while the data moves
area: Python for data
minutes: 40
visual: py21
labs: python/topics/pagination.py, python/ingest.py, python/tests/test_topics_2.py
evidence: EXECUTED on Python 3.13 against a simulated API; tests run in CI
summary: One deleted row shifts every later page. A cursor on the timestamp alone loses rows with equal times. Only the full key is safe.
---
## Candidate
You copy orders from an API every hour. It offers three ways to read, sorted by `updated_at`:

- `?offset=0&limit=100`, then 100, 200 and so on
- `?updated_after=<time>&limit=100`
- `?after=<updated_at>,<id>&limit=100`

The first is the easiest, and your colleague has already built it. In a month, 2% of orders are missing. There's no error in the log.

Explain how. Which way do you choose, and what do you do about 429 answers?

## Learn
### An offset counts, it doesn't remember
"Skip 100" means the first 100 of the list **as it is now**. If one of those was deleted or moved after you read page 1, all others move up by one. The row that was number 101 is now number 100, and you never see it.

New rows at the front do the opposite: you read a row twice. That's harmless if you write by key.

### A cursor remembers a position
"Everything after this key" stays correct when earlier rows disappear. The key must be:

1. **sorted** in the same order as the pages
2. **unique**, or rows with equal values at the page border are lost
3. sent back exactly as received, with full precision

### Offsets are slow as well
For page 10,000 the server reads and discards a million rows. A cursor with an index starts at the right place.

## Trap
Nine orders, four per page. What each way misses:

{{table:PY-21:reads}}

- **Offset** loses order 5 because of one change to order 1. In a busy system that happens on every run.
- **`updated_at > last`** fails when a page ends in the middle of rows with the same time. Bulk updates give thousands of rows the same time.

Adding "is the row count plausible?" won't find it: the count is almost right.

## Solution
{{py:python/topics/pagination.py:read_after_key}}

The pair `(updated_at, id)` is unique, so no page border can cut between equal rows.

**If the API offers only `updated_after`:** use `>=` and write by key. You read the border rows twice. But if more rows share one time than fit in a page, you never get past it. Then use the largest page size, or fetch that moment by id.

**Between two hourly runs:** start a little before the last position. A row can appear late with an older time, if its transaction was slow. Writing by key makes the overlap harmless.

**Deletes** appear in none of the three. Ask for deleted ids, or compare all keys regularly.

**When the server says wait:**

{{py:python/topics/pagination.py:wait_seconds}}

- `Retry-After` can be seconds or a date. It wins over your own calculation.
- Otherwise wait a random time up to a limit that doubles. Without the random part, all clients come back at the same moment.
- 400, 401 and 404 aren't retried: the same request will fail again.

Better still, stay below the limit from the start. A shared limiter for all workers does that; see PY-11.

### 60–90 second answer
"With an offset, one deletion or update before my position shifts the list, and I skip a row per change, silently. That fits 2% in a month. I'd use the cursor on updated_at and id. The timestamp alone isn't unique, so rows with the same time get lost at the page border. I store the cursor in the same transaction as the rows, start the next run with a small overlap, and write by key, so repeated rows don't matter. For 429, I follow Retry-After, otherwise exponential waiting with a random part. Deletes need a separate path. And I'd first repair the missing 2% with a full comparison of keys."

## Followups
1. Q: How do you repair the last month?
   A: Fetch all ids with their update time, compare them with ours, and load the missing and older ones. Then find out from when the error exists, and tell the users of the data which days change. Comparing only counts isn't enough: a missing and an extra row cancel out.
2. Q: The full export takes six hours, and data changes meanwhile.
   A: Note the time before the start, run the export with the cursor, and then read all changes since that time. Written by key and version, the result is correct at the end. During the export the copy isn't consistent, so publish only afterwards.
3. Q: Can you read pages in parallel?
   A: Not with one cursor, since each page needs the one before. But you can split the range: one cursor per day or per customer group. All workers share one rate limit. Offsets would allow it easily, and lose rows.
4. Q: The cursor is an unreadable text and expires after an hour.
   A: Don't take it apart. Store it for the current run, and also store the last `updated_at` and id you wrote. If it has expired, start again from those with an overlap.
5. Q: The order changes on the server: `updated_at` is set by several machines.
   A: Their clocks differ, so a row can get a time that's older than one I've already read. The overlap must be larger than the clock difference plus the longest transaction. A change number given by the database would be better, or a change feed.
6. Q: 100 partners, one of them limits you to 1 request per second.
   A: One limiter per partner, not one for all, and a separate queue for each. Otherwise the slow partner keeps all workers busy, and the other 99 wait. Set a deadline too, and report the partner as late instead of delaying everything.

## Cards
- Q: [Mechanism] A row before your offset is deleted while you read. What happens? | A: Later rows move up by one, and the first row of the next page is skipped.
- Q: [Trap] Why isn't updated_at alone a good cursor? | A: It isn't unique. Rows with the same time are lost when a page ends between them.
- Q: [Definition] Which properties must a cursor key have? | A: Sorted like the pages, unique, and returned with full precision.
- Q: [Scenario] The API has only updated_after. How do you avoid gaps? | A: Use >= the last time, or start slightly earlier, and write by key.
- Q: [Recovery] 2% of rows are missing after a month of paging. How do you find them? | A: Compare all ids and update times with the source, not just counts.
- Q: [Data quality] Which changes does no incremental read by time show? | A: Physical deletes. Ask for deleted ids or compare keys.
- Q: [Technique] What forms can Retry-After have? | A: A number of seconds or an HTTP date. Follow it before your own backoff.
- Q: [Mechanism] Why add a random part to the waiting time? | A: Otherwise all clients that failed together come back together.
- Q: [Performance] Why do high offsets get slower? | A: The server reads and discards all rows before the offset.
- Q: [Design] How can cursor reading be parallel? | A: Split the key range, one cursor per range, with one shared rate limiter.

## References
- [RFC 9110: Retry-After](https://www.rfc-editor.org/rfc/rfc9110#field.retry-after)
- [PostgreSQL: LIMIT and OFFSET](https://www.postgresql.org/docs/current/queries-limit.html)
- [AWS: backoff and jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)
