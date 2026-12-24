---
id: PY-23
title: PySpark functions: what a UDF really costs
area: Production Python
minutes: 40
visual: py23
labs: spark/topics.py, evidence/PY-23/EVIDENCE.md
evidence: EXECUTED on Spark 4.3.0, local[4]
summary: Three versions of the same clean-up. Same result, very different cost, and a wrong return type gives wrong values without an error.
---
## Candidate
A job cleans 3 million product codes: trim, lower-case, and replace `-` with `_`. It uses this:

```python
@F.udf("string")
def clean(s):
    return s.strip().lower().replace("-", "_")
```

1. What happens to each row, physically?
2. Rewrite it in two faster ways.
3. In production, some codes are missing. And a similar function, declared as `"int"`, returns `i / 2`. What does the column contain?

## Learn
### Where the code runs
PySpark is a *description* written in Python. Spark executes DataFrame operations in the JVM, in compiled code. Your Python isn't involved, until you write a UDF.

| Function | Runs in | Data crosses as |
|---|---|---|
| Built-in (`F.lower`) | JVM, compiled with the scan | Not at all |
| pandas UDF | Python worker, one batch at a time | Arrow columns |
| Python UDF | Python worker, one value at a time | Arrow by default in Spark 4.3; pickled rows before that |

### More than the transfer
A UDF is **opaque** to the optimiser. Spark can't push a filter on its result into the file scan, can't simplify it and can't estimate how many rows survive. It also assumes the function is deterministic, and may call it more than once.

Python workers use memory *outside* the JVM heap. On a cluster, that's the overhead part of the container, so a large pandas batch can get an executor killed although the heap looks fine.

## Trap
"Rewrite it in Scala, Python is slow." That removes the transfer, but the function stays opaque to the optimiser. Look for a built-in first; for text, dates, arrays and JSON there nearly always is one.

## Solution
```python
@F.pandas_udf("string")
def clean_batch(s: pd.Series) -> pd.Series:
    return s.str.strip().str.lower().str.replace("-", "_", regex=False)

built_in = F.replace(F.lower(F.trim("s")), F.lit("-"), F.lit("_"))
```

| Version | Median (s) | Task time (s) |
|---|---:|---:|
| Python UDF | {{PY-23:1_python_udf:median}} | {{PY-23:1_python_udf:task_s}} |
| pandas UDF | {{PY-23:2_pandas_udf:median}} | {{PY-23:2_pandas_udf:task_s}} |
| Built-in functions | {{PY-23:3_built_in:median}} | {{PY-23:3_built_in:task_s}} |

The gap between the two Python versions is small here, because Spark 4.3 also uses Arrow for plain UDFs. The large step is staying in the JVM.

The query filters on the cleaned value and then groups by it. Look at the plan for the plain UDF:

{{plan:PY-23:1_python_udf:10:15}}

`ArrowEvalPython` appears **twice**. Spark moved the filter down, so the function runs once for the filter and again for the output. With an expensive function, that's a hidden cost; with a function that isn't deterministic, it's a wrong result.

**Missing codes.** Spark passes NULL as `None`, and `None.strip()` raises an error that fails the task. The built-in returns NULL for NULL. In a UDF you must handle it yourself.

**Wrong type.** `@udf("int")` with a function that returns `i / 2` gives a Python float. What you get depends on a setting:

{{table:PY-23:wrong_type}}

Neither raises an error, and an upgrade can change one into the other. Test every UDF with a real value, a NULL and the declared type.

`F.trim` removes spaces only, and Python's `strip()` also removes tabs and line breaks. The results agree here since the data has only spaces. Check such differences before replacing a UDF.

### 60–90 second answer
"A Python UDF sends each value from the JVM to a Python process and back, and hides the logic from the optimiser. So I first look for built-ins: trim, lower and replace run in the JVM, compiled together with the scan. If the logic really needs Python, such as a model, I use a pandas UDF, which moves Arrow batches. I handle None myself, and I test the return type, since a mismatch gives NULL or a truncated number, without an error. Then I compare both versions on the same data, including NULLs and tabs, before I replace anything."

## Followups
1. Q: The logic needs a machine-learning model of 500 MB. How do you apply it?
   A: With a pandas UDF of the iterator type, or `mapInPandas`: load the model once per task and then score the batches. Loading it per batch would dominate the time. Memory per Python worker times tasks per executor must fit in the overhead.
2. Q: A filter `where clean(s) = 'item_77'` reads the whole table. Why?
   A: The scan can't evaluate Python, so nothing is pushed down. Write the cleaned value to the table once, and filter on the stored column.
3. Q: Your UDF calls an external API for each row.
   A: Retries, speculative tasks and repeated evaluation can call it more than once, and concurrency is tasks times connections. I'd take it out of the query: collect distinct keys, call with a bounded client (PY-17), and join the results.
4. Q: Your UDF uses `random` or the current time. Any danger?
   A: Spark assumes determinism, so results can change when a stage is recomputed or the function is evaluated twice. Mark it `asNondeterministic()`, and write the values to storage before several steps use them; see DE-08.
5. Q: Does Arrow make the plain Python UDF as good as a pandas UDF?
   A: It makes the transfer cheaper, and the measured gap here is small. But your function is still called once per value, and it's still opaque. If the time is in the function and not in the transfer, it changes little.
6. Q: How do you find UDFs worth replacing in 300 jobs?
   A: Search plans for `BatchEvalPython` and `ArrowEvalPython`, and rank by task time in those stages. Then replace the few at the top, with a comparison test for each.

## Cards
- Q: [Definition] Does F.lower("s") run in Python? | A: No. PySpark builds a plan, and the JVM executes it. Python runs only for UDFs and driver code.
- Q: [Performance] Order by speed: Python UDF, pandas UDF, built-in. | A: Usually built-in, then pandas UDF, then Python UDF. Measure your own case.
- Q: [Trap] A UDF declared int returns i / 2. Result? | A: No error. Spark 4.3 with Arrow truncated the values; without Arrow, every value was NULL.
- Q: [Correctness] What does a Python UDF receive for SQL NULL? | A: None. Handle it, or the task fails.
- Q: [Performance] Besides transfer, what does a UDF cost? | A: It's opaque: no pushdown, no simplification, no size estimate.
- Q: [Diagnosis] Executor killed for memory although the heap is fine, and the job uses pandas UDFs. | A: Python workers use memory outside the heap. Reduce the Arrow batch size or concurrent tasks, or raise the overhead memory.
- Q: [Code] How do you load a large model once per task? | A: An iterator pandas UDF or mapInPandas: load before the loop, then score each batch.
- Q: [Trap] Is a Scala UDF as good as a built-in? | A: No. It avoids the transfer to Python, but the optimiser still can't see inside.
- Q: [Architecture] Why not call an API from a UDF? | A: Tasks may run more than once, and concurrency is hard to limit. Call it from a controlled client and join the results.
- Q: [Diagnosis] Which plan operators reveal Python UDFs? | A: ArrowEvalPython or BatchEvalPython. If one appears twice for the same function, it is evaluated twice.

## References
- [Spark: Apache Arrow in PySpark](https://spark.apache.org/docs/latest/api/python/tutorial/sql/arrow_pandas.html)
- [Spark: scalar user-defined functions](https://spark.apache.org/docs/latest/sql-ref-functions-udf-scalar.html)
