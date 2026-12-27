---
id: MOCK-10
title: "Python live coding: from file to table"
level: Senior
minutes: 45
summary: Small functions, hostile input. After every answer the interviewer hands you a worse file.
---
## Q: Python and pipeline engineering
Write a function that reads a CSV of payments and returns the total per customer. The file has 40 GB, your machine 8. Talk while you write.
### Checks
- Reads line by line with `csv` and doesn't load it all
- Uses a dict with totals per customer
- Converts amounts to integer cents or Decimal
- Separates reading, checking and adding
- Named the number of customers as the memory limit
### Probe
Why not `line.split(",")`?
### Probe answer
A name such as "Smith, Ann" contains a comma in quotes. And a quoted field can contain a line break. The `csv` module knows both.
### Hard
There are 500 million different customers. The dict no longer fits.
### Hard answer
Divide by a hash of the customer into, say, 64 files, then process each alone. Or give the job to a database or DuckDB, which can write to disk. I'd do the second at work.
### Strong
"A generator yields one checked row at a time. A second function adds up in a dict. So I can test both without a file. Memory depends on the number of customers and not on the number of rows. Amounts become integer cents immediately, because 0.1 + 0.2 as a float isn't 0.3."
### Revise
PY-04, PY-06, PY-09

## Q: Python and pipeline engineering
Now some rows are broken: amount "12,50", an empty customer, a row with too few columns, and a total line at the end. What does your function do?
### Checks
- Doesn't stop at the first bad row and doesn't skip silently
- Collects rejected rows with line number and reason
- Decides on "12,50" by an agreed format and doesn't guess
- Limit on the share of rejected rows
- Uses the total line as a check
### Probe
Is "1,234" one thousand two hundred, or one point two three four?
### Probe answer
You can't know from the value. The format is agreed for each source. A function that tries both will at some point be wrong by a factor of 1,000.
### Hard
0.5% of the rows are rejected. Do you publish the result?
### Hard answer
It depends on the agreed limit, and on *which* rows. 0.5% of the rows can be 30% of the amount. So measure both, and also compare the sum with the total line.
### Strong
"Each row is either accepted or lands in a list with number and reason. At the end I compare accepted plus rejected with the number of lines read, and the sum with the control line. Above the limit, the function fails and nothing is written. An unknown number format is a rejection and never an attempt."
### Revise
PY-06, PY-12, DE-19

## Q: Python and pipeline engineering
You write the result to a file that another job reads. My colleague pulls the plug in the middle of writing. What does the other job see, and how do you prevent it?
### Checks
- Half a file can be read as if it were complete
- Writes to a temporary file on the same disk, then renames
- Flushes to disk before renaming
- Knows that rename replaces the old one in one step
- Mentions a marker or manifest for several files
### Probe
Why on the same disk?
### Probe answer
`os.replace` is only a single step within one file system. Between two, it would be a copy, and that can be interrupted.
### Hard
The target is object storage, which has no rename. Now?
### Hard answer
A single object appears only when the upload is complete. With several files, write all under a new path, and then a small manifest or a table commit that points to them. Readers follow only the pointer.
### Strong
"I write to `result.tmp` in the same folder, flush, and `os.replace` it onto the final name. A reader sees either the old complete file or the new complete one. If the job is started again after the crash, it writes the temporary file from the beginning. With several files, I add a manifest as the last step."
### Revise
PY-10, PY-18

## Q: Advanced SQL correctness
The same total should now come from a database, where the payments are stored. A colleague fetches all rows and adds them up in Python. What do you say, and how do you write it?
### Checks
- Lets the database add up
- Parameters, no text put together
- Mentions cursor memory when fetching all rows
- Equal treatment of NULL in both versions
- Compares both results as a test
### Probe
When would you still fetch the rows?
### Probe answer
When the logic can't be expressed sensibly in SQL, such as a model or a complicated text rule. Then in blocks, with a server-side cursor.
### Hard
The database is the shop's live system. Your query runs for ten minutes at noon.
### Hard answer
Don't. Use a copy, a read replica, or run it at night in portions by key. Long queries on a live system also hold old row versions and slow down cleaning up.
### Strong
"`select customer, sum(amount_cents) from payment where paid_at >= %s and paid_at < %s group by customer`. The database reads the rows anyway, so only a few results travel. The Python version stays as a test with 50 rows, where I know the answer by heart."
### Revise
PY-22, SQL-02, PY-23

## Q: Python and pipeline engineering
Show me the tests you'd write for all this. You have five minutes, so choose.
### Checks
- Tests behaviour and not implementation
- Chooses the dangerous cases: bad row, repeat, crash, empty file
- Injects clock and paths
- One example calculated by hand
- Knows what coverage doesn't say
### Probe
Your tests cover 100% of the lines. What may still be wrong?
### Probe answer
Everything you didn't think of: an input type that never appears, a check that's missing, a wrong expected value. Coverage shows what was run and not what was checked.
### Hard
How do you test "pulling the plug"?
### Hard answer
Pass in a write function that raises an error after n rows. Then check that the target still has its old content, and that a second run gives the right result.
### Strong
"Five tests. A small file with a sum I calculated by hand. One with each kind of broken row, and I check the reasons. An empty file. The same file twice, with the same result. And an interruption in the middle, after which the old result is still there. I'd rather have these five than thirty that check getters."
### Revise
PY-15, PY-14, PY-25
