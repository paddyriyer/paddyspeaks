---
id: PY-12
title: Type hints and dataclasses: who checks them?
area: Production Python
minutes: 35
visual: py12
labs: python/topics/contracts.py, python/tests/test_topics_4.py
evidence: EXECUTED on Python 3.13, tests run in CI on 3.12
summary: A dataclass says amount is a Decimal, and takes any text. Six inputs, five of them wrong, and no complaint.
---
## Candidate
A colleague proudly shows the new, "type-safe" order:

{{py:python/topics/contracts.py:LooseOrder}}

It's filled directly from JSON. Test it with an amount of `"NaN"`, a status `"payed"`, a time without a time zone, and an unknown field.

1. What happens with each?
2. Who checks type hints, and when?
3. Where in a program do you check the data, and how often?

## Learn
### Two different tools
| | Checks | When |
|---|---|---|
| Type hints with mypy or Pyright | your **code** | before it runs |
| Validation | your **data** | while it runs |

Python itself ignores hints. A checker can't help with JSON: `json.loads` returns `Any`, and `Any` fits everything.

### Check at the border
Data comes in at a few places: API, file, queue, database. Check it **there**, once, completely. After that, the inside of the program can rely on it. If you check everywhere, no one knows who's responsible. If you check nowhere, the error appears three functions later.

*Parse, don't validate:* the check returns a **new type**. An `Order` exists only if it's valid.

### Dataclass options
- `frozen=True`: can't be changed; can be used as a key
- `slots=True`: less memory, and typing errors in names give an error
- `kw_only=True`: arguments can't be mixed up

## Trap
{{table:PY-12:rows}}

The dataclass accepts everything. Even in the good row, `amount` is a text and not a `Decimal`. So `amount * 2` gives `"12.5012.50"`, with no error. The type checker was satisfied, too.

## Solution
{{py:python/topics/contracts.py:Order}}

- `parse` is the only way in from outside. It converts, and says exactly what's wrong.
- `__post_init__` checks rules about meaning. They apply to objects made inside the program as well.
- A `float` as an amount is refused: 0.1 is already inexact there (PY-09).
- `NaN` is refused, since it isn't larger, smaller or equal to anything, and gets through many checks.
- **Unknown fields are reported.** That's a choice. Between teams of one company, I want to know. For a public API that adds fields often, I'd ignore them and count them.

One bad row shouldn't stop the whole load: catch the `ValueError` per row, and put it into quarantine with its reason (DE-19).

**By hand or with a library?** Pydantic does all this with less code, and collects all errors of a row. For five classes at the edge, I'd use it. For ten million rows, checking each in Python is too slow; check columns instead, with Arrow, Polars or SQL.

### 60–90 second answer
"All of them are accepted. Python doesn't check type hints while it runs. They're for tools like mypy that look at the code, and data from JSON is Any for them. So here, amount is really text. I'd check data once, at the border: a parse method that converts, tests and returns a frozen Order, or raises an error that says which field and why. After that the rest of the program can trust it. I'd refuse floats for money, NaN, unknown statuses and times without a zone. A bad row goes to quarantine and doesn't stop the load. For many classes I'd take Pydantic, and for millions of rows I'd check whole columns and not single objects. The hints still help: they find mistakes in my own code."

## Followups
1. Q: `Optional[int]`, a default value, a required field: what's the difference?
   A: `Optional` says that the value may be `None`. It says nothing about whether the field may be missing. For that, a default is needed. `amount: int | None` without a default is required, but may be `None`. This difference is often confused in APIs.
2. Q: `TypedDict` or a dataclass?
   A: A `TypedDict` is a normal dict with hints for the checker. It's good if the data has to stay a dict, for JSON or a library. It checks nothing at run time. A dataclass is its own type, with methods and rules. At the border I want the second.
3. Q: How do you introduce type checking in 80,000 lines of old code?
   A: Not all at once. Start the checker in a tolerant mode, save today's errors as known, and allow no new ones. Then strict mode for single modules, beginning with the ones that many others use. It takes months, and helps from the first day.
4. Q: The producer adds a new status, `returned`. Your job stops. Good?
   A: It shouldn't stop, and it shouldn't load it as if nothing had happened. Rows with an unknown status go to quarantine, and an alarm goes out if there are many. Then we learn about it the same day. In the long run, the contract should say how new values are announced.
5. Q: What does a dataclass cost for ten million rows?
   A: Each is a Python object with its own values: with slots, roughly a hundred bytes and more per row, and time to create each one. So several gigabytes. For that amount I'd stay with columns. Objects are for the logic around it: settings, single orders, messages.
6. Q: Can the same definition be used for Python, JSON Schema and Avro?
   A: Partly. Pydantic can produce JSON Schema. Between teams, I'd do it the other way round: the schema is the source, stored in one place with versions, and the classes are generated. Otherwise the consumer depends on the producer's Python code.

## Cards
- Q: [Trap] A dataclass field is annotated as Decimal. What happens if you pass text? | A: Nothing. Python doesn't check hints at run time.
- Q: [Difference] Type checker against validation? | A: The checker looks at code before it runs. Validation looks at data while it runs.
- Q: [Rule] Where do you validate data? | A: At the border, once and completely. After that, it's trusted.
- Q: [Concept] What does "parse, don't validate" mean? | A: The check returns a new type that can only exist if the data is valid.
- Q: [Syntax] What does frozen=True give a dataclass? | A: It can't be changed, and can be used as a dict key.
- Q: [Trap] Why refuse NaN explicitly? | A: Comparisons with it are always false, so it gets through many checks.
- Q: [Trap] Text amount "12.50" times 2 in Python? | A: "12.5012.50". No error.
- Q: [Decision] Unknown fields in the input: reject or ignore? | A: Report them between your own teams. For public APIs, ignore and count them.
- Q: [Decision] Validate ten million rows with Pydantic? | A: No. Check columns with Arrow, Polars or SQL.
- Q: [Meaning] int | None without a default: may the field be missing? | A: No. It must be there, but may be None.

## References
- [Python: dataclasses](https://docs.python.org/3/library/dataclasses.html)
- [Python: typing](https://docs.python.org/3/library/typing.html)
- [Pydantic: models](https://docs.pydantic.dev/latest/concepts/models/)
- [Alexis King: Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/)
