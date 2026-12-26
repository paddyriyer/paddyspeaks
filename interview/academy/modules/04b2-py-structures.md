---
id: PY-03
title: List, set or dict: twice the data, four times the wait
area: Production Python
minutes: 35
visual: py03
labs: python/topics/structures.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, one machine; compare the growth, not the numbers
summary: A lookup in a list inside a loop. It passes every test and stops the job when the data grows.
---
## Candidate
This function adds the customer's name to each order:

```python
def enrich(orders, customers):
    return [{**o, "name": next((c["name"] for c in customers if c["id"] == o["customer"]), None)}
            for o in orders]
```

With 1,000 orders in the test, it's fast. In production there are 200,000 orders and 200,000 customers, and it doesn't finish.

1. How does the time grow with the data?
2. Rewrite it.
3. What does your version need more of? What's different if a customer appears twice?

## Learn
### What each structure is good at
| | Find a value | Add | Order | Memory |
|---|---|---|---|---|
| `list` | look at all | at the end: fast | yes | small |
| `set` | at once | fast | no | large |
| `dict` | at once, by key | fast | order of insertion | large |
| `deque` | look at all | both ends: fast | yes | small |

"At once" means: the time doesn't depend on the size, on average. It works through **hashing**: the value itself tells where it's stored.

### How time grows
- One pass over n elements: n
- A search in a list inside a loop: n × n
- Sorting: n × log n, so nearly like n

Double the data: the first takes twice as long, the second four times.

## Trap
"It took 17 milliseconds in the test."

{{table:PY-03:join}}

Each time the data doubles, the loop needs four times as long. From 4,000 to 200,000 is a factor of 50, so 2,500 times the time: more than ten minutes, for something that a dict does in a fraction of a second.

It's easy to overlook because only one loop is visible. The second hides in `next(…)`, in `x in some_list`, in `list.index`, in `list.count`, or in a function that you call.

## Solution
**Build an index once, then look up:**

{{py:python/topics/structures.py:enrich_dict}}

It's a hash join, like in a database: build on the smaller side, walk through the larger one.

**The difference with duplicates:** the loop took the *first* customer with this id, and the dict keeps the *last*. If ids can appear twice, decide which one counts, and check for it when building.

**Other cases of the same kind:**

{{table:PY-03:ops}}

`pop(0)` moves all remaining elements by one place. A `deque` doesn't.

**The price** is memory:

{{table:PY-03:size}}

These are only the containers, without the values themselves. A set needs about five times as much as a list. For 200,000 that doesn't matter, and for 200 million it does. Then sort both sides and walk through them together, or use a database or Arrow.

### 60–90 second answer
"For each order, it searches all customers, so the time grows with n times m. Doubling the data takes four times as long. I'd build a dict from id to name once and then look each one up. That's a hash join: one pass over each side. It costs memory for the dict, which is fine at 200,000. One difference: with duplicate ids, the original takes the first and a dict keeps the last, so I'd check that ids are unique. I find such places by looking for hidden loops: 'in' on a list, index, count, pop(0). And I'd test with two sizes, because one timing says nothing about how it grows."

## Followups
1. Q: What can be a key in a dict?
   A: Anything with a hash that never changes and that fits with equality: numbers, text, tuples of those, frozen dataclasses. Not lists or dicts. Note that `1`, `1.0` and `True` are the same key, since they're equal.
2. Q: You need the ten largest of 50 million values.
   A: `heapq.nlargest(10, values)`: one pass, and only ten values in memory. Sorting everything takes longer and needs all of it at once. For half of the values, sorting would be better.
3. Q: Remove duplicates but keep the order.
   A: `list(dict.fromkeys(items))`. A dict keeps the order of insertion. A set doesn't guarantee any order, so the output could change between runs, and tests become unreliable.
4. Q: You count words. Which structure?
   A: `collections.Counter`, or `defaultdict(int)`. In a normal dict, `d[k] = d.get(k, 0) + 1` does the same. What isn't good: calling `list.count` for each word, because that's again a loop inside a loop.
5. Q: Millions of small dicts with the same keys use too much memory. Alternatives?
   A: A dataclass with `slots=True` or tuples need clearly less per row. If it's really millions, columns are better than rows: Arrow, Polars or NumPy store the values side by side, without a Python object for each (PY-19).
6. Q: Is a dict lookup always "at once"?
   A: On average. If many keys have the same hash, it gets slower. That can happen with a bad `__hash__` of your own. For text, Python uses a random start value per process, so nobody can cause it on purpose. That's also why `hash("a")` differs between runs, and must never be stored.

## Cards
- Q: [Trap] "x in some_list" inside a loop. How does the time grow? | A: With n × m. Twice the data on both sides takes four times as long.
- Q: [Pattern] How do you join two lists of dicts quickly? | A: Build a dict by key from one side, then look up for each row of the other.
- Q: [Correctness] Duplicate ids while building a dict: which row wins? | A: The last. A search in a list takes the first.
- Q: [Trap] Why is list.pop(0) slow? | A: All remaining elements move by one place. Use deque.popleft().
- Q: [Trade-off] What does a set cost compared with a list? | A: About five times the memory for the container.
- Q: [Technique] Remove duplicates and keep the order? | A: list(dict.fromkeys(items)).
- Q: [Technique] The ten largest of very many values? | A: heapq.nlargest: one pass and little memory.
- Q: [Rule] What can be a dict key? | A: Something hashable that doesn't change, such as numbers, text and tuples of them.
- Q: [Trap] May you store hash("text") in a table? | A: No. It differs between processes. Use hashlib.
- Q: [Test] How do you find quadratic code with a test? | A: Measure two sizes. If double the data takes four times as long, it's quadratic.

## References
- [Python: time complexity](https://wiki.python.org/moin/TimeComplexity)
- [Python: collections](https://docs.python.org/3/library/collections.html)
- [Python: heapq](https://docs.python.org/3/library/heapq.html)
