---
id: PY-14
title: Modular pipelines: hand in the clock, the source and the target
area: Production Python
minutes: 40
visual: py14
labs: python/topics/modular.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, tests run in CI on 3.12
summary: A job that nobody can test without a database, and the same job with its decision in one pure function.
---
## Candidate
This job copies new orders every few minutes:

```python
def run():
    con = psycopg.connect(os.environ["TARGET"])
    mark = con.execute("select max(updated) from orders").fetchone()[0]
    rows = requests.get(f"{API}/orders?since={mark}").json()
    for r in rows:
        if parse(r["updated"]) < datetime.now(UTC) - timedelta(minutes=5):    # younger ones may still change
            con.execute("insert …", …)
    con.commit()
```

There's no test, "because it needs the API and the database".

1. Which part holds a decision that could be wrong?
2. Restructure it so that this part can be tested without a network.
3. How do you test that nothing is lost if the target fails?

## Learn
### Decisions inside, effects outside
| Core | Shell |
|---|---|
| decides: which rows, how far does the mark move | reads, writes, asks for the time |
| values in, values out | talks to the world |
| many quick tests | a few slow ones |

Keep the shell so thin that there's hardly anything in it that could be wrong.

### Dependency injection
A long word for: **a function gets what it needs as an argument**, and doesn't fetch it itself. Not `datetime.now()` inside, but `clock` from outside. No framework is needed.

### Protocol
It describes what a part must be *able to do*, not what it *is*. Every class with the right methods fits, also a small one for tests.

## Trap
"Then I patch it in the test": `@patch("job.requests.get")`, `@patch("job.psycopg.connect")`, `@patch("job.datetime")`.

It works, and it tests that the code calls exactly these functions in exactly this way. Rename an import, and all tests fail, though nothing is wrong. And five patches for one `if` mean that the `if` is in the wrong place.

The other extreme: a factory, a base class and a container for a job of 60 lines. Structure should make reading easier.

## Solution
**The decision, without the outside world:**

{{py:python/topics/modular.py:plan}}

**The shell:**

{{py:python/topics/modular.py:run}}

`rows` and `mark` are saved with one call, so the real store can do it in one transaction (PY-18).

**A run in the lab,** with a source and a target that are just small classes:

{{table:PY-14:runs}}

- At 10:10, the order of 10:08 is too young and waits.
- At 10:14, the target fails. The mark stays where it was.
- At 10:15, the order is there. Nothing was lost.

To test this with real systems, you'd need a database that fails at the right second. Here it's one line: `fail = True`.

**What still needs a real test:** the class that speaks to the database, against a real one, in a container (PY-15). It's small, and it has no decisions.

### 60–90 second answer
"The decision is which orders are old enough and how far the mark may move. That's the part that can lose data, and it's buried between two network calls. I'd take it out as a pure function: orders and the current time in, rows to save and new mark out. The shell reads, calls it and saves, and gets the source, the store and the clock as arguments. In tests, I hand in small fakes, so I can say 'the target fails now' and check that the mark didn't move. I wouldn't patch imports, since that ties tests to how the code is written. The database class gets its own test against a real database. And for a 60-line job I wouldn't add any framework: arguments are enough."

## Followups
1. Q: Fake, mock, stub: which do you use?
   A: Mostly a fake: a small working version, such as a store with a dict. It behaves properly, so I can test the *result*. A mock checks which calls were made. I use that if the call itself is what matters, for example "an e-mail was sent exactly once".
2. Q: Your fake accepts everything, and the real database doesn't. How do you deal with it?
   A: The same set of tests runs against both: save, save twice, read the mark. This is called a contract test. If the fake behaves differently, it's noticed there. Without it, fakes slowly turn into wishful thinking.
3. Q: Where is everything put together?
   A: In one place, at the start of the program: read settings, create the real source and store, call `run`. Only this place knows the concrete classes. It has no logic, and one test starts it once.
4. Q: You have 40 similar jobs. One framework for all?
   A: First, find what's really the same: usually reading the mark, saving, logging, retrying. That becomes a small library that jobs *call*. A framework that calls the jobs is harder to leave. After the fifth job I'd know better than after the first.
5. Q: How do you apply this to PySpark?
   A: Functions that take a DataFrame and return one. No reading and writing inside. The test creates five rows and compares the result. `spark.table(…)` and `write` are only in the outer part. This also shows which logic could be plain SQL.
6. Q: The pure function gets all orders as a list. What about ten million?
   A: `sorted` needs them all in memory. Ask the source to sort, and work in pages: decide per page, save per page with its mark. The decision stays pure; it just sees less at a time. A generator also works, but then the mark is only known at the end.

## Cards
- Q: [Concept] What belongs in the core and what in the shell? | A: Decisions in the core, as pure functions. Reading, writing and the clock in the shell.
- Q: [Definition] Dependency injection in one sentence? | A: A function gets what it needs as an argument, and doesn't fetch it itself.
- Q: [Trap] What's wrong with many patches in a test? | A: They tie the test to how the code is written. A renamed import breaks it.
- Q: [Technique] How do you test code that depends on the time? | A: Hand in the clock.
- Q: [Definition] What is a Protocol in Python? | A: A description of the methods a part needs. Any class that has them fits.
- Q: [Difference] Fake against mock? | A: A fake works in a simple way, and you check the result. A mock records calls.
- Q: [Test] How do you keep a fake honest? | A: Run the same contract tests against the fake and the real one.
- Q: [Correctness] The target fails while saving. What must the mark do? | A: Stay where it is. Rows and mark are saved together.
- Q: [Design] Where are the concrete classes chosen? | A: In one place at the start of the program.
- Q: [PySpark] How do you make a transformation testable? | A: A function from DataFrame to DataFrame, without reading or writing inside.

## References
- [Python: Protocols](https://typing.python.org/en/latest/spec/protocol.html)
- [Martin Fowler: Mocks aren't stubs](https://martinfowler.com/articles/mocksArentStubs.html)
- [Gary Bernhardt: Functional core, imperative shell](https://www.destroyallsoftware.com/screencasts/catalog/functional-core-imperative-shell)
