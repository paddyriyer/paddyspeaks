---
id: PY-15
title: Testing a pipeline: 100% coverage, zero bugs found
area: Python for data
minutes: 45
visual: py15
labs: python/topics/mutants.py, python/tests/test_topics_2.py
evidence: EXECUTED on Python 3.13; tests run in CI
summary: Five bugs, two test suites. The one built on mocks runs every line and finds none of them.
---
## Candidate
This loader reads pages from an API and saves the rows together with the cursor:

```python
def load(source, store):
    cursor, total = store.cursor(), 0
    while True:
        rows, following = source.page(cursor)
        rows = [r for r in rows if r["amount"] is not None]
        store.save(rows, following)
        total += len(rows)
        if following is None:
            return total
        cursor = following
```

And this is its test:

{{py:python/topics/mutants.py:suite_mocks}}

Coverage is 100%. Name bugs that this test wouldn't notice. Then write a better one.

## Learn
### What coverage measures
Which lines **ran**. Not which results were **checked**. A test without any assertion can have full coverage.

### Kinds of stand-ins
| Stand-in | What it does | Use it for |
|---|---|---|
| Mock | Records calls, accepts anything | Checking that an e-mail was sent |
| Stub | Returns fixed answers | Forcing an error or a timeout |
| Fake | A small version that works: a dictionary, SQLite | Storage and queues |

A `Mock` accepts any method with any arguments, even `store.svae(...)`. `create_autospec(Store)` refuses names that don't exist.

### Test the state, not the conversation
"`save` was called" describes how the code works. "After the run, rows 1, 2 and 4 are in the store" describes what it's for. The second kind survives a rewrite, and it finds bugs.

### Which test for which risk
| Risk | Test |
|---|---|
| Logic | Unit test with a fake, milliseconds |
| SQL, types, constraints | The real engine in a container |
| The other team's format | A contract test on real samples |
| Only production is like production | Checks on the data after every run |

## Trap
"Coverage is 100%, so we can refactor safely."

The lab puts five bugs into `load`, one at a time, and runs both suites:

{{table:PY-15:mutants}}

This is called **mutation testing**: break the code on purpose and see whether the tests complain.

## Solution
{{py:python/topics/mutants.py:suite_state}}

Three situations, chosen by risk:

1. **A normal run** with a zero, which must stay, and a missing amount, which must go.
2. **A restart** from a stored cursor.
3. **A crash between two pages.** Afterwards rows and cursor must agree. This is the property that prevents loss and duplicates, and the reason `save` takes both.

The fake store has a few lines, and it behaves like the database where it matters: it keeps state.

What this still doesn't prove: that the real database commits rows and cursor together. That needs one integration test on the real engine.

### 60–90 second answer
"Coverage tells me which lines ran, not what was checked. With plain mocks, save can get its arguments swapped or an old cursor, and the test stays green. I'd use a small fake store that keeps rows and cursor, and check the state after three scenarios: a normal run with edge values, a restart from a cursor, and a crash in the middle. To judge the suite, I break the code on purpose and see which bugs are found. Then I add one integration test on the real engine for the transaction, and a contract test on real samples of the API. I keep mocks for effects I can't observe otherwise."

## Followups
1. Q: How do you test code that depends on the current time?
   A: Pass the clock in as a parameter, with the real one as default. Then a test can use midnight, the change to summer time or 29 February. Replacing `datetime` globally works too, but it hides the dependency. The same goes for randomness and ids.
2. Q: SQLite in tests, PostgreSQL in production. Fine?
   A: For logic, yes. For SQL, no: types, NULL order, conflict clauses and isolation all differ. A test that passes on another engine proves little. Start the real engine in a container for the few tests that touch SQL.
3. Q: A test fails once in fifty runs.
   A: I don't add a retry first. Typical causes are order without `order by`, sets, time, shared state and real concurrency. I run it many times with a fixed seed, and in random order, to find which one it is. A flaky test can be the only sign of a real race.
4. Q: How do you test a Spark job?
   A: Separate the transformation from reading and writing: a function from DataFrame to DataFrame. Test it with a few rows chosen by hand, in local mode, and compare without order. Use at least two partitions, since some bugs appear only then. Performance needs a test at real size.
5. Q: What should run on each commit, and what each night?
   A: On each commit, everything under a few minutes: unit tests, contract tests on samples, one integration run. At night: the full engine, large data and mutation tests. If the commit suite takes 40 minutes, people stop waiting for it.
6. Q: All tests are green and the numbers in production are wrong. How?
   A: Tests use the data that I imagined. So production needs its own checks: unique keys, totals against the source, freshness, and shares of NULL. When one of them fails, the case goes back into the test suite.

## Cards
- Q: [Definition] What does line coverage tell you? | A: Which lines ran. Not whether any result was checked.
- Q: [Trap] A plain Mock receives a call with a misspelled method. What happens? | A: Nothing. It accepts everything. Use create_autospec, or a fake.
- Q: [Definition] What is mutation testing? | A: Putting small bugs into the code on purpose and checking that a test fails for each.
- Q: [Design] Mock or fake for a data store? | A: A fake that keeps state. Then the test can check what is stored, not which calls were made.
- Q: [Scenario] Which three situations does every resumable loader need in its tests? | A: A normal run with edge values, a restart from a stored cursor, and a crash in the middle.
- Q: [Technique] How do you test code that uses the current time? | A: Pass the clock in as a parameter.
- Q: [Trap] Is SQLite a good test for PostgreSQL queries? | A: No. Types, NULL order, conflict handling and isolation differ. Use the real engine in a container.
- Q: [Diagnosis] A test fails in one of fifty runs. Usual causes? | A: Missing order by, sets, time, shared state, or a real race.
- Q: [Technique] How do you make a Spark job testable? | A: Put the logic in functions from DataFrame to DataFrame, apart from reading and writing.
- Q: [Data quality] Tests pass and production data is wrong. What was missing? | A: Checks on the real data after each run: keys, totals, freshness, NULL shares.

## References
- [Python: unittest.mock](https://docs.python.org/3/library/unittest.mock.html)
- [pytest: documentation](https://docs.pytest.org/en/stable/)
- [Spark: testing PySpark](https://spark.apache.org/docs/latest/api/python/getting_started/testing_pyspark.html)
