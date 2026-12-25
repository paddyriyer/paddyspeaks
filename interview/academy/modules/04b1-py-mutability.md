---
id: PY-02
title: Mutability: the first customer's columns in the second one's report
area: Production Python
minutes: 35
visual: py02
labs: python/topics/mutability.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, tests run in CI on 3.12
summary: A copy that isn't one, a default list that remembers, and three functions that all use the last value.
---
## Candidate
A job runs for several customers, one after the other, in the same process:

```python
DEFAULTS = {"currency": "EUR", "columns": ["id", "amount"]}

def job(customer, extra_column):
    cfg = dict(DEFAULTS)              # a copy, to be safe
    cfg["columns"].append(extra_column)
    ...
```

The first customer needs the column `iban`. The second one's report contains it as well.

1. Why, although there's a copy?
2. Name three ways to repair it. Which do you choose?
3. Where else does the same mistake hide?

## Learn
### Names point to objects
`b = a` copies nothing. Both names point to the same object. If it's changed through one name, the other sees it.

| Can be changed | Can't be changed |
|---|---|
| `list`, `dict`, `set`, most own classes | `int`, `str`, `tuple`, `frozenset`, `Decimal`, `datetime` |

### Shallow and deep
- **Shallow:** `dict(d)`, `list(l)`, `l[:]`, `d | {}`. A new outer container with the *same* contents.
- **Deep:** `copy.deepcopy(d)`. Everything new, down to the bottom. Slow for large data.

### Change or create?
`l.append(x)` and `l += [x]` change the object. `l = l + [x]` creates a new one. `sorted(l)` creates, `l.sort()` changes and returns `None`.

## Trap
{{table:PY-02:config}}

`dict(DEFAULTS)` is a new dict. But its `"columns"` is the same list as before, so `append` changes the defaults for everybody after it. Setting `cfg["currency"]` would have been harmless, since that replaces a value in the new dict.

A test with one customer passes. The order of the customers decides who gets what.

## Solution
**Build new objects and don't change old ones:**

{{py:python/topics/mutability.py:job_new}}

It's fast, clear, and leaves the defaults alone. `deepcopy` also works, and is a good emergency repair, but it hides the question of who may change what.

Better still: make the defaults unchangeable, with a tuple for the columns and a frozen dataclass (PY-12). Then the mistake gives an error at the line where it happens.

**The same mistake in other places:**

{{table:PY-02:others}}

1. **A list as default value.** It's created once, when `def` is executed, and then shared by all calls. Use `None` and create it inside.
2. **Functions in a loop.** A lambda looks up `rate` when it's *called*. By then the loop is over. `rate=rate` keeps the value. In Airflow, this creates ten tasks that all process the last table.
3. **Removing while looping.** The list moves up, and the next element is skipped. Build a new list: `[r for r in rows if r >= 0]`.

### 60–90 second answer
"dict() makes a shallow copy: a new dict, but the list inside is the same object. So append changes the defaults, and the next customer in the same process gets the column too. I'd build a new dict with a new list and never change the defaults. deepcopy would work as well, but it's slower and hides the design question. Best is to make defaults immutable, a frozen dataclass with a tuple, so that a wrong append fails immediately. The same mistake appears in default arguments like errors equals empty list, and in lambdas in a loop, which all see the last value. A test for it needs two calls in a row, because one call always looks fine."

## Followups
1. Q: A function gets a list and sorts it with `.sort()`. What's wrong with that?
   A: It changes the caller's data, and they don't expect it. Use `sorted()`, which returns a new list. If changing is intended because the data is huge, the name and the documentation should say so, and the function should return `None`, as Python itself does.
2. Q: Is the tuple `([1], 2)` immutable?
   A: Only the tuple itself. The list inside can still change. That's also why it can't be a key in a dict: hashing fails. "Immutable" goes only one level deep, just like a shallow copy.
3. Q: What does `is` compare, and when do you use it?
   A: Whether it's the same object, not whether the values are equal. I use it for `None`. `x is 1000` can be true or false, depending on how the interpreter stores numbers.
4. Q: Threads share the settings. Is reading safe?
   A: Reading an object that nobody changes is always safe. That's the best argument for immutable settings. If they must change at run time, create a new object and swap the reference in one step. Readers then have the old or the new one, never half of it.
5. Q: What happens to a large DataFrame that you pass to a function?
   A: It isn't copied; the function has the same object. With pandas 3, changes on a selection no longer affect the original (copy-on-write). But `df["x"] = …` on the object that was passed does change the caller's. Use `df.assign(x=…)` to get a new one.
6. Q: How do you find such a bug in a system you don't know?
   A: Run the job twice in one process, in both orders, and compare with a fresh process each. If the results differ, something is shared. Then look at everything at module level that can be changed, and at default arguments. A linter finds the latter.

## Cards
- Q: [Trap] cfg = dict(DEFAULTS); cfg["columns"].append("x"). What happens to DEFAULTS? | A: Its list is changed too. dict() copies only the outer level.
- Q: [Definition] Shallow against deep copy? | A: Shallow: new container, same contents. Deep: everything is new.
- Q: [Trap] def f(x, errors=[]): what's wrong? | A: The list is created once and shared by all calls. Use None.
- Q: [Trap] Lambdas made in a loop all return the same. Why? | A: They look up the loop variable when called, after the loop has ended.
- Q: [Repair] How do you fix late binding in a loop? | A: Bind the value as a default argument: lambda x, rate=rate: …
- Q: [Trap] Removing elements from a list while looping over it? | A: The next element is skipped. Build a new list.
- Q: [Difference] sort() and sorted()? | A: sort() changes the list and returns None. sorted() returns a new one.
- Q: [Design] Best protection for shared defaults? | A: Make them immutable: a frozen dataclass with tuples.
- Q: [Test] Which test finds shared state? | A: Two calls in one process, also in the other order.
- Q: [Rule] When do you compare with is? | A: For None and other single objects. Never for numbers or text.

## References
- [Python: programming FAQ](https://docs.python.org/3/faq/programming.html)
- [Python: copy](https://docs.python.org/3/library/copy.html)
- [Python: data model](https://docs.python.org/3/reference/datamodel.html)
