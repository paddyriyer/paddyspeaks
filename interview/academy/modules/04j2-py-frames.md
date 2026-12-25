---
id: PY-19
title: pandas, Polars, Arrow: six of ten units of revenue are missing
area: Production Python
minutes: 40
visual: py19
labs: python/bench_frames.py
evidence: EXECUTED with pandas 3, Polars 2 and PyArrow 27 on one machine
summary: The same four small questions, and the libraries answer differently. Then ten million rows, and why apply is the wrong tool.
---
## Candidate
A pandas job is to be moved to Polars, "because it's faster". After the change, revenue by region is *higher* than before. The team suspects a bug in Polars.

The table has rows without a region, and a column with ids where one is missing.

1. Who's right?
2. What happens to an id like 9007199254740993 in pandas if another id is missing?
3. When do you choose which library?

## Learn
### Three libraries
| | Is | Strong at |
|---|---|---|
| **pandas** | the common standard, one core | small data, many extras, plots |
| **Polars** | its own engine, all cores, can plan ahead (`lazy`) | medium to large data on one machine |
| **Arrow** | a memory layout with basic functions | handing data over, reading files |

They can exchange data, partly without copying, because Arrow is in the middle.

### Missing values
pandas was built on NumPy, which has no "missing" for whole numbers. So a column of integers with a gap becomes `float64`, and the gap becomes `NaN`. Polars and Arrow keep a separate mark per value, and the type stays.

### Lazy
`po.lazy()…collect()`: Polars sees the whole query before it starts. It can then read only the needed columns and filter while reading, as a database does.

## Trap
{{table:PY-19:values}}

- **Group by:** pandas leaves out groups without a key by default. 6 of 10 units of revenue disappear, without a warning. Polars was right, and the old report had been wrong all the time.
- **The id** was rounded, because the column became a float. It now belongs to someone else.
- **Join:** pandas matches missing with missing. In SQL, Polars and Arrow, it doesn't match. A thousand missing keys on both sides give a million rows.
- **Sum of nothing:** 0 in two, "unknown" in Arrow, as in SQL.

## Solution
**1. In pandas, say what you mean:**

```python
df.groupby("region", dropna=False)
df = df.astype({"id": "Int64"})            # capital I: whole numbers with gaps
pd.read_parquet(path, dtype_backend="pyarrow")
df.merge(other, on="k", validate="many_to_one")
```

`validate` checks that a key is unique on the right side, and fails if it isn't. It prevents the commonest mistake with joins, the fan-out (SQL-03).

**2. Before moving, compare as with a change of engines (SQL-23):** row count, sum per group including the group without a key, and types.

**3. Speed:**

{{table:PY-19:speed}}

`apply` calls a Python function for each of 200,000 groups. That's nearly ten times as slow as the built-in sum. First rule: **use built-in functions**, whatever the library. Changing the library is the second step.

{{table:PY-19:memory}}

### Which one?
- Up to about a gigabyte, and the team knows pandas: stay with it.
- Several gigabytes on one machine: Polars or DuckDB.
- Larger than one machine's disk, or it's already in the lakehouse: Spark or the warehouse.
- Passing data between processes or languages: Arrow.

### 60–90 second answer
"Polars is right. pandas leaves out rows with a missing key in a group by, so the old revenue was too low. With dropna=False, both agree. The id is the second trap: pandas turns an integer column with a gap into floats, and above 2 to the 53 they get rounded, so an id changes. I'd use the Int64 type or the Arrow backend. And pandas joins missing with missing, which SQL doesn't. For speed, I'd first remove apply, because it calls Python per group. In our test, that was nearly ten times slower than the built-in sum. Then Polars gives several times more, since it uses all cores and plans the query. I'd change the library for data of several gigabytes, and compare results by group before switching."

## Followups
1. Q: A pandas job needs 5 times as much memory as the file has. Why?
   A: The file is compressed, and in memory it's not. Text needs a lot, and each step creates a new table while the old one still exists. Read only the needed columns, use suitable types and categories, and chain the steps so that intermediate results can be freed.
2. Q: How does Polars handle data larger than memory?
   A: With `scan_parquet` and the streaming engine: it reads in pieces, and for grouping and joins it can use the disk, within limits. Not all operations support it. DuckDB does this too, and is my first choice if the logic is SQL anyway.
3. Q: Does the order of rows stay the same?
   A: In pandas mostly, and people rely on it. In Polars, `group_by` returns groups in any order unless you ask for `maintain_order`. Joins can also change it. Sort explicitly at the end if somebody depends on it (PY-07).
4. Q: Your function can't be written with built-in ones. What then?
   A: First look again: `when/then`, window functions and list functions cover a lot. Otherwise, work on whole columns with NumPy, or compile it with Numba. A Python function per row is the last way. The same order applies in Spark (PY-23).
5. Q: What does "zero-copy" mean, and when does it fail?
   A: Two libraries look at the same memory, so nothing is converted. It works between Arrow and Polars for most types. To pandas with NumPy types, only for numbers without gaps. Text and columns with gaps are copied. For large data, look at memory while converting.
6. Q: Polars has a new version, and a function has another name. How do you deal with that?
   A: Fix the version in the project, and update on purpose, with tests. Keep the DataFrame code in few modules, with functions that take a table and return one. Then a change stays small. pandas also changes: version 3 changed the text type and copying.

## Cards
- Q: [Trap] What does pandas groupby do with a missing key? | A: It leaves the rows out, unless you set dropna=False.
- Q: [Trap] An integer column with one missing value in pandas becomes what? | A: float64. Large ids are rounded. Use Int64 or the Arrow backend.
- Q: [Trap] Missing keys on both sides of a pandas merge? | A: They match each other, unlike in SQL.
- Q: [Technique] How do you protect a merge from duplicates? | A: validate="many_to_one". It fails if the key repeats on the right.
- Q: [Performance] Why is groupby.apply slow? | A: It calls a Python function for each group.
- Q: [Definition] What does lazy mean in Polars? | A: The whole query is planned before it runs, so it reads fewer columns and rows.
- Q: [Decision] When is Polars worth the change? | A: For several gigabytes on one machine. First remove apply.
- Q: [Definition] What role does Arrow play between the libraries? | A: A common memory layout, so data can be handed over with little or no copying.
- Q: [Method] What do you compare before replacing pandas with Polars? | A: Rows, types, and sums per group, including the group without a key.
- Q: [Trap] Does Polars group_by keep the order? | A: No, unless you ask for it. Sort at the end.

## References
- [pandas: working with missing data](https://pandas.pydata.org/docs/user_guide/missing_data.html)
- [Polars: coming from pandas](https://docs.pola.rs/user-guide/migration/pandas/)
- [Arrow: Python documentation](https://arrow.apache.org/docs/python/index.html)
