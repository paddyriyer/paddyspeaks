---
id: PY-24
title: Packaging, logs and exit codes: green although the database was down
area: Production Python
minutes: 40
visual: py24
labs: python/topics/job.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13 as separate processes, tests run in CI on 3.12
summary: An error that was "handled" is an error that nobody sees. What a job must tell the scheduler, the log and the person on call.
---
## Candidate
A script on a colleague's laptop is to become a nightly job:

```python
try:
    load()
    print("done")
except Exception as e:
    print("something went wrong:", e)
```

It runs for three weeks. All green. Then somebody notices that nothing has been loaded for eleven days.

1. Why did nobody notice?
2. What does a job need so that others can run it at night?
3. The database is down for ten minutes. A row has no key. Should the job treat both the same?

## Learn
### The exit code is the job's answer
A scheduler such as Airflow, cron or Kubernetes looks at **one number**: 0 is good, everything else is bad. Printed text doesn't count.

### Logs: for machines, with context
One line per event, as JSON. Each has a **run id**, so that you can find all lines of one run. Events have short, fixed names, and values are fields of their own:

- bad: `"Loaded 5 rows for customer 17 in 3.2s"`
- good: `{"event": "loaded", "rows": 5, "customer": 17, "seconds": 3.2}`

You can count, filter and set alarms on the second.

### Logs, metrics, traces
| | Answers |
|---|---|
| Metric | Is something wrong? A number over time |
| Trace | Where in the chain? |
| Log | What exactly? |

### Packaging
A project with a `pyproject.toml`, a lock file with exact versions, and an image that's built once and runs everywhere. "Works on my machine" then means the same machine.

## Trap
Compare the last row with the one above it:

{{table:PY-24:exits}}

The error was caught and logged, and the exit code is 0. For the scheduler, it was a success: no retry, no alarm, and the next jobs work with old data.

**`except Exception` is only right if you do something with it.** Otherwise let the error through: Python then ends with code 1 by itself. Three deleted lines would have been better than this "error handling".

## Solution
{{py:python/topics/job.py:main}}

**Two kinds of error, two codes:**
- The **database is down**: that passes. Try again.
- **Bad data**: trying again changes nothing. Stop at once and tell a person.

The scheduler has to be told what the codes mean. In Kubernetes that's a `podFailurePolicy`, and in Airflow you raise `AirflowFailException` for "don't retry".

**The log lines:**

{{table:PY-24:log}}

`run` is in every line, without being passed through all functions: a `ContextVar` holds it, and the formatter adds it. It should be the orchestrator's run id. Then you get from a red box in Airflow to the right lines with one search.

**Before the first night:**
- [ ] exit code is not 0 if something failed
- [ ] can be repeated without damage (DE-18)
- [ ] settings are checked at the start (PY-13)
- [ ] a time limit for the job and for every network call
- [ ] exact versions, built once
- [ ] an alarm if the *data* is old, no matter what the job says (DE-20)
- [ ] half a page: what does it do, whom do I call, how do I run it again?

The last but one would have found the eleven days on the first.

### 60–90 second answer
"The script catches every error, prints it and ends normally, so the exit code is 0. For the scheduler that's success. I'd let unexpected errors through, and use different codes for two cases: a database that's down is worth a retry, and a row without a key isn't. Logs are JSON, one line per event, with the orchestrator's run id in each. For operating it, I'd build one image with fixed versions, check settings at the start, set time limits, and make it safe to repeat. And I'd add an alarm on the age of the table itself, since that works even if the job lies about its success, or never starts. That alarm would have rung on the first day and not after eleven."

## Followups
1. Q: How much do you log?
   A: Start, end, each larger step with counts and duration, and every error. Not every row: ten million lines cost money and hide the important ones. Rejected rows go to a table and not to the log. And never personal data or secrets.
2. Q: `log.error(str(e))` or `log.exception(…)`?
   A: The second: it adds the traceback. `str(e)` can even be empty, or just `'id'` for a `KeyError`. But log an error in **one** place. If each level logs it and passes it on, one failure gives five entries.
3. Q: The job gets a signal to stop, because Kubernetes moves it. What happens?
   A: SIGTERM, and after a while, 30 s by default, SIGKILL. By default, Python ends at SIGTERM without running `finally`. Set a handler that notes "finish after this batch". It must also survive SIGKILL, so the real protection is transactions with a checkpoint (PY-18).
4. Q: Why a lock file if the versions are in `pyproject.toml`?
   A: There are ranges in it, such as `>=2`. And your dependencies have dependencies. Without a lock file, tonight's build is different from yesterday's, although nobody changed anything. With it, an update is a change that can be reviewed.
5. Q: A library, or everything in one repository?
   A: Code that three jobs share becomes a package with a version, in the same repository if possible. Then one change can adjust everyone. Copying is fine for the second use. What's bad is a "common" package that everything depends on and nobody dares to change.
6. Q: How do you measure if a nightly job is healthy?
   A: Duration, rows in and out, rejected rows, and the age of the data in the target. Compared with its own history. A job that takes 5% longer each week is a problem in three months, and that's visible today.

## Cards
- Q: [Trap] except Exception: print(e). What does the scheduler see? | A: Success. The exit code is 0.
- Q: [Rule] When is it right to catch Exception? | A: When you do something useful with it, and then report the failure.
- Q: [Concept] Which errors deserve a retry? | A: Those that pass by themselves, such as a timeout. Bad data doesn't.
- Q: [Technique] Why log JSON with fields? | A: So you can filter, count and set alarms on it.
- Q: [Technique] How do you find all log lines of one run? | A: A run id in each line, best the orchestrator's.
- Q: [Monitoring] Which alarm works even if a job never starts? | A: The age of the data in the target table.
- Q: [Packaging] What does a lock file add to pyproject.toml? | A: Exact versions of everything, including indirect dependencies.
- Q: [Trap] log.error(str(e)) for a KeyError shows what? | A: Only the name of the key. Use log.exception for the traceback.
- Q: [Operations] Kubernetes stops a job. What comes first, what later? | A: SIGTERM, then after a grace period SIGKILL.
- Q: [Rule] What must never be in a log? | A: Secrets and personal data.

## References
- [Python: logging cookbook](https://docs.python.org/3/howto/logging-cookbook.html)
- [Python Packaging User Guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
- [Kubernetes: pod failure policy](https://kubernetes.io/docs/tasks/job/pod-failure-policy/)
- [OpenTelemetry: signals](https://opentelemetry.io/docs/concepts/signals/)
