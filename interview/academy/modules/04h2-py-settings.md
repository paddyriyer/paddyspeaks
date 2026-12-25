---
id: PY-13
title: Settings and secrets: DRY_RUN=False, and nothing was written
area: Production Python
minutes: 35
visual: py13
labs: python/topics/settings.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, tests run in CI on 3.12
summary: An environment variable is always text, and any text is true. Settings that fail at the start and secrets that don't show themselves.
---
## Candidate
A job reads its settings like this:

```python
DRY_RUN = bool(os.environ.get("JOB_DRY_RUN", True))
PASSWORD = os.environ["JOB_DB_PASSWORD"]
BATCH = int(os.environ.get("JOB_BATCHSIZE", 500))      # the documentation says JOB_BATCH_SIZE
log.info("starting with %s", dict(os.environ))
```

In production, `JOB_DRY_RUN=False` is set. The job is green and writes nothing.

1. Find the mistakes. There are at least four.
2. Design settings for a job that runs locally, in tests and in production.
3. How does a secret get to the program, and where must it never appear?

## Learn
### Where settings come from
From weak to strong; the stronger one wins:

**default in the code → file → environment → command line**

- Default: safe values
- File: what belongs to this job, in Git
- Environment: what differs between test and production
- Command line: for a single run

### Three kinds of values
| | In Git? | In the log? |
|---|---|---|
| Setting: batch size, table name | yes | yes, with its source |
| Setting per environment: address of the database | file per environment | yes |
| **Secret**: password, key | **never** | **never** |

### Fail early
If something is wrong, the job should say so in the first second, and say everything at once. Not after two hours, at the first write.

## Trap
{{table:PY-13:traps}}

`bool("False")` is `True`, because the text isn't empty. So the dry run stayed on.

The other mistakes in the code:
- The wrong name `JOB_BATCHSIZE` silently gives 500.
- A missing password raises `KeyError`, without help, and only for the first missing one.
- `dict(os.environ)` writes **all secrets into the log**. There they're copied to other systems, and kept for months.
- Everything happens on import. So a test can't use other values.

## Solution
{{py:python/topics/settings.py:Settings.load}}

`load` receives the file's content and the environment as arguments. So a test needs no environment variables.

**It knows where each value comes from:**

{{table:PY-13:sources}}

This table belongs into the log at the start. "Why does it run with 1,000?" is then answered.

**Three mistakes at once give one complete message:**

{{table:PY-13:errors}}

The unknown setting `batchsize` is reported. That's the most useful check of all, because it finds typing errors.

**The secret protects itself:**

{{py:python/topics/settings.py:Secret}}

It must be asked for with `.reveal()`, which can be searched for in the code. It protects against accidents, not against an attacker in the same process.

**How a secret gets there:** from a store such as Vault or the cloud's secret manager, read at the start by the *identity* of the job. Best of all is no secret: a role that the platform gives to the job, with passwords that are valid for an hour. A `.env` file is for your own machine only, and is listed in `.gitignore`.

### 60–90 second answer
"An environment variable is text, and bool of any non-empty text is True, so 'False' turned the dry run on. I'd parse true and false explicitly, and reject anything else. The batch size reads a name that isn't documented, so the default is used silently: I'd report unknown settings. And logging the whole environment puts the password into the log system, so it has to be changed. My design: one frozen settings object, loaded once at the start, with a fixed order of default, file, environment. All mistakes are reported together, before any work begins. I log each value with its source, and secrets are wrapped so that printing shows stars. The secret itself comes from a secret manager through the job's identity, never from Git."

## Followups
1. Q: A key was committed to Git and removed in the next commit. Is it fine now?
   A: No. It's still in the history and in every copy. **Replace it first**, that's the only thing that really helps. Then check in the provider's log if it was used. Cleaning the history comes last, and a scanner before each commit prevents the next one.
2. Q: The password changes every 30 days. The job runs for weeks.
   A: Don't read it once and keep it. Ask the store again when a login fails, or shortly before it expires. For the change, both passwords should be valid for a while. If I can choose, I'd use short-lived tokens that the platform renews.
3. Q: What's the safe default for `dry_run`?
   A: `True`: without a setting, nothing is written. But then the job must say so loudly at the start and at the end, otherwise it's green and useless, as in this story. For production, I'd make it a required setting without a default.
4. Q: Where would you put a business rule such as "orders above 10,000 need a check"?
   A: Not in an environment variable. It changes with the business, has a history, and somebody is responsible for it. A small table with a validity period is right. Environment variables are for technical differences between environments.
5. Q: How many settings are too many?
   A: Every one is a path that somebody has to test. If a value has never been changed in two years, make it a constant. I'd ask of each new setting: who changes it, and when?
6. Q: How do you give different settings to a test?
   A: The function gets the settings object as an argument. A test creates one with the values it needs. If code reads `os.environ` deep inside, tests have to change global state and influence each other (PY-14).

## Cards
- Q: [Trap] bool(os.environ["DRY_RUN"]) with the value "False"? | A: True. Any non-empty text is true.
- Q: [Order] Which source of settings wins? | A: Command line over environment over file over default.
- Q: [Rule] When should wrong settings be reported? | A: At the start, all at once, before any work.
- Q: [Trap] Why is logging the whole environment dangerous? | A: It contains the secrets, and logs are copied and kept.
- Q: [Technique] How do you find a typing error in the name of a setting? | A: Report unknown names instead of ignoring them.
- Q: [Incident] A secret was committed and then deleted. First step? | A: Replace the secret. It's still in the history.
- Q: [Technique] How do you keep a secret out of messages? | A: Wrap it in a type whose repr shows stars.
- Q: [Architecture] Best way for a cloud job to reach a database? | A: Its own identity with short-lived credentials, without a stored password.
- Q: [Design] What do you log about settings at the start? | A: Each value with its source, without secrets.
- Q: [Decision] Does a business limit belong in an environment variable? | A: No. It needs a history and an owner, so a table.

## References
- [The Twelve-Factor App: config](https://12factor.net/config)
- [OWASP: secrets management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Pydantic: settings management](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
