---
id: MOCK-11
title: "Code review: a pipeline that works on my machine"
level: Staff
minutes: 50
summary: You review a colleague's pull request. The code passes its tests. Decide what must change and how you say it.
---
## Q: Python and pipeline engineering
In the review you see: `def load(rows, seen=set(), run_date=datetime.now()):`. What does it do in production, in a process that runs for weeks?
### Checks
- Default values are created once, when the function is defined
- `seen` keeps growing and remembers across calls
- `run_date` stays at the time of the start
- Suggests None and creating inside, or passing it in
- Explains why tests didn't notice
### Probe
Why are all tests green?
### Probe answer
Each test process is new and calls the function once. The error needs a second call in the same process.
### Hard
The author says: "`seen` was meant to remember." What do you suggest?
### Hard answer
Then make it visible: a class or an object passed in, with a limit on its size, and stored so that it survives a restart. Hidden memory in a default value is neither visible nor safe.
### Strong
"Both defaults are evaluated once at import. The process will have Monday's date for three weeks, and skip rows it saw days ago. I'd ask for `seen=None` with a new set inside, and for `run_date` as a required argument from the caller. And one test that calls the function twice."
### Revise
PY-02, PY-14

## Q: Python and pipeline engineering
The next file: `try: … except Exception: logger.warning("row failed"); continue`. It surrounds parsing *and* the write to the database. Comment on it.
### Checks
- Catches everything, also programming errors and a lost connection
- The number of lost rows isn't visible
- The run ends with exit code 0
- Separates expected data errors from system errors
- Rejected rows are stored with a reason
### Probe
The database is down for an hour. What happens to 2 million rows?
### Probe answer
Each fails, each gives a warning, and the job ends "successfully". All rows are lost, and the scheduler is green.
### Hard
The author wants the job to "never fail at night". Isn't that reasonable?
### Hard answer
The aim is: nobody gets up for one broken row. That's solved by quarantine with a limit. But a job that can't write *must* fail, so that it's repeated.
### Strong
"I'd catch only the specific parsing error, around the parsing only, and store the row with its reason. Errors of the database go up: a retry, and then an exit code other than 0. At the end, read = written + rejected is checked. Then a green job means something."
### Revise
PY-24, PY-06, PY-11

## Q: Data quality and recovery
The pull request adds a retry around the entire job: "If it fails, start again from the beginning, up to three times." The job reads files, writes to three tables, and sends an e-mail. What do you examine?
### Checks
- Which steps may be repeated without damage
- The three tables can be in different states
- Suggests one transaction, or keys and versions
- The e-mail goes last, and once
- Distinguishes errors that a retry can heal
### Probe
It fails after the second table. What does a dashboard show in the meantime?
### Probe answer
New orders with old customers, for example. Totals don't fit together until the next attempt is finished. That's why the three are published together.
### Hard
The e-mail was sent, then the process crashed before noting it. How do you prevent a second one?
### Hard answer
Not with certainty. Either write "will be sent" first, with a fixed id that the mail service recognises, or accept that one may arrive twice, and choose the harmless order.
### Strong
"A retry is only as good as the step it repeats. I'd ask for: writing by key, so a repeat changes nothing; all three tables visible in one step; the e-mail as a separate step at the end, with a fixed id. And no retry for errors that never go away, such as a missing column."
### Revise
PY-18, DE-17, DE-18

## Q: Execution-plan interpretation and performance
The author has added a cache and four threads because "it was slow". The job spends its time converting text to numbers. What do you ask, and what do you expect?
### Checks
- Asks for a profile before and after
- Threads don't help with pure Python calculation
- Threads help with waiting for the network or disk
- Checks whether the cache is hit at all
- Suggests moving the work: vectorised or into the database
### Probe
How do you find out in five minutes where the time goes?
### Probe answer
Run it with a tenth of the data under a profiler and look at cumulative time. And compare processor time with elapsed time: if both are nearly equal, it isn't waiting.
### Hard
It would run on a free-threaded Python build. Would you accept the threads then?
### Hard answer
Perhaps. Then they can calculate in parallel, but shared dictionaries and libraries must be safe for it. I'd still ask for a measurement, and check if one vectorised call isn't simpler.
### Strong
"I'd ask for one number: seconds before and after, on the same file. For converting text, I expect no gain from threads, since only one calculates at a time in the usual build. If it's worth it, I'd use processes or let Arrow or DuckDB do the parsing. And if there's no measured gain, both the cache and threads go out again; they cost readability."
### Revise
PY-01, PY-16, PY-19

## Q: Dashboard and communication
You have eleven comments, three of them serious. The author has been in the team for four weeks and wants to merge today. How do you write the review?
### Checks
- Separates what must change from suggestions
- Explains the consequence and not only the rule
- Offers to look at it together
- Says something true about what's good
- Clear statement on whether it can be merged
### Probe
Do you list all eleven?
### Probe answer
The three serious ones first, marked as blocking. Of the other eight, two or three as suggestions. What a formatter can find belongs in a tool and not in a review.
### Hard
The manager says: "Merge it now, repair it later." The bug can lose rows.
### Hard answer
I'd say clearly what can happen and how likely it is, and offer the smallest change: re-raise the database error, ten minutes. If they still decide to merge, it's in writing, with an alarm and a date.
### Strong
"First: 'The structure is easy to follow, and the parser is well separated.' Then: 'Three things must change before merging, because rows can be lost without anybody noticing', each with an example that shows it. I offer half an hour together today. The rest is marked 'suggestion, your decision'. My aim is that the next pull request doesn't have these three."
### Revise
PY-15, PY-05, DE-20
