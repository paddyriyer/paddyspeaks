---
id: PY-05
title: Readable transformations: small functions that show the bug
area: Production Python
minutes: 35
visual: py05
labs: python/topics/transform.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, tests run in CI on 3.12
summary: A nested function is taken apart step by step. The new version has another result, because the old one had thrown away free orders.
---
## Candidate
Please review this function. It sums up net revenue per country:

{{py:python/topics/transform.py:report_before}}

1. What would you criticise, in order of importance?
2. Rewrite it so that each part can be tested.
3. Your version gives a different result. What now?

## Learn
### One function, one job
A good transformation function:
- gets values and returns values. It reads no file, no clock and no global variable
- doesn't change its input (PY-02)
- has a name that says *what* comes out

It's called **pure**. It can be tested with one line.

### Rows and sets
Most transformations are one of three things. Keep them apart:

| Kind | Form |
|---|---|
| one row → one row | `clean(row)` |
| filter | a condition with a name |
| many rows → few | a sum or a grouping |

### Comprehensions
Good for one step: `[clean(r) for r in rows]`. As soon as there are two loops *and* a condition *and* a calculation, a normal loop or a function is easier to read. A generator expression with round brackets does the same without a list in memory (PY-04).

## Trap
The first comment in many reviews is about style: long lines, no comprehension, `x = x + 1`. All true, and all harmless.

The important thing is in two short lines: `if r["amount"]:` and `if a:`. In Python, these are all "false":

`None`, `""`, `0`, `0.0`, `Decimal("0")`, `[]`, `{}`

So an order with the amount **0** counts as missing. It's a free order, and it isn't in the report.

## Solution
**Cleaning, one row at a time:**

{{py:python/topics/transform.py:clean}}

{{py:python/topics/transform.py:number}}

**Adding up, and putting it together:**

{{py:python/topics/transform.py:by_country}}

{{py:python/topics/transform.py:report_after}}

{{table:PY-05:result}}

Brazil appears: one order with a value of 0. And one row fewer is skipped.

**How to rewrite safely:**
1. **Before** you change anything, write a test that records today's output with real, difficult rows.
2. Take out one function at a time. After each step, the test must still pass.
3. If the result differs, stop. Is it your mistake or an old one?
4. Correct an old mistake in a **separate** change, with an announcement. Somebody may have built on the wrong number.

So in real life, I'd deliver the rewrite with the *old* behaviour first, and then the correction.

### 60–90 second answer
"The most important point isn't style. It's 'if amount', because zero is false in Python, so a free order counts as missing. I'd write 'is not None'. That's hard to see since one function parses, decides and adds up. I'd split it: number() for parsing, clean() for one row, by_country() for the sum. Each is pure and can be tested with one line. To do this safely, I first record today's output as a test, then take out one function at a time. When the result changes, I check whether it's my mistake. Here it's an old one. I'd correct it in a separate change and tell the people who use the report."

## Followups
1. Q: The list goes through `clean`, then a filter, then a sum: three passes. Isn't that slow?
   A: Three simple passes cost about as much as one complicated pass, since the work per row is the same. What costs is the lists in between. If memory matters, use generators. I'd only merge steps if a measurement says so (PY-16).
2. Q: How small should a function be?
   A: Small enough that its name says everything. If I need "and" in the name, it's two. But ten functions with one line each, used once, are also hard to read, because the reader has to jump around. I look for things that I want to test on their own.
3. Q: Unknown country is written as "??". Good idea?
   A: It keeps the row visible, which is good. But it's a magic value that somebody will show in a chart one day. Use a constant with a name. And count how many there are, so that somebody notices if it grows.
4. Q: `amount or 0` is popular. When is it dangerous?
   A: When "unknown" and "zero" mean different things. An unknown amount becomes a free order, and the average falls. In the lab it's used for the discount, where "no discount" really is 0. That's a decision about meaning, and should be a conscious one.
5. Q: Do you write this in pandas or Polars instead?
   A: For large data, yes. The structure stays: a function that receives a table and returns one, with named steps. `df.pipe(clean).pipe(by_country)` reads well. The row-wise `apply` with these Python functions would be slow, though.
6. Q: The team argues about formatting in every review. What do you do?
   A: A formatter and a linter decide it, automatically and before the review. Then people can talk about what matters: meaning, edge cases, names. I'd also agree on two or three rules that tools can't check, such as "no work in the constructor".

## Cards
- Q: [Trap] if amount: skips which valid value? | A: 0. Use "is not None" if zero is allowed.
- Q: [Definition] What is a pure function? | A: It depends only on its arguments, changes nothing outside, and returns a value.
- Q: [Method] First step before you restructure old code? | A: Record today's output as a test, with difficult rows.
- Q: [Decision] The rewrite shows an old bug. Correct it at once? | A: In a separate change with an announcement. First the rewrite with the same behaviour.
- Q: [Concept] Which three kinds of step make up most transformations? | A: One row to one row, filter, and many rows to few.
- Q: [Style] When is a comprehension too much? | A: With several loops, a condition and a calculation at once.
- Q: [Trap] When is "x or 0" wrong? | A: When unknown and zero mean different things.
- Q: [Performance] Are several simple passes much slower than one? | A: Usually not. The lists in between cost more than the loops.
- Q: [Review] What do you look for first in a code review? | A: Wrong results: missing values, zero, duplicates, edges. Style is for tools.
- Q: [Values] Name five values that count as false. | A: None, 0, empty text, empty list, empty dict.

## References
- [Python: truth value testing](https://docs.python.org/3/library/stdtypes.html#truth-value-testing)
- [Python: functional programming HOWTO](https://docs.python.org/3/howto/functional.html)
- [PEP 8: style guide](https://peps.python.org/pep-0008/)
