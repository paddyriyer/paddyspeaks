---
id: NB-06
title: A file from somebody else
kind: Python
level: Senior
minutes: 45
covers: PY-06, PY-09, PY-12, DE-19
summary: Parse amounts strictly, reject rows with a reason, account for every line and decide when to stop.
---
A partner sends a payment file each night. It's nearly always fine. You write the part of the pipeline that notices when it isn't. Standard library only.
```python
import csv, io
from decimal import Decimal, InvalidOperation

FILE = '''payment_id,customer,amount
P1,"Smith, Ann",12.50
P2,Ben,7.00
P3,,3.00
P4,Cleo,"1,5"
P5,Dev
TOTAL,,24.00
'''
```
## An amount is an exact number
Write `cents(text)`. It returns the amount as a whole number of cents. The agreed format is digits, a point and at most two decimals, with an optional minus sign. Spaces around it are fine. Everything else raises `ValueError`.
```start
def cents(text):
    raise NotImplementedError
```
```check
("a normal amount", lambda: cents("12.50"), 1250),
("no decimals, one decimal", lambda: [cents("7"), cents("7.5")], [700, 750]),
("a value that floats get wrong", lambda: [cents("1.15"), cents("4.35"), cents("0.29")], [115, 435, 29]),
("a refund, with spaces", lambda: cents(" -3.00 "), -300),
("these are refused", lambda: [t for t in ["1,5", "1,234.00", "", "abc", "NaN", "Infinity", "1e3", "1.234", "--1", "1_000"] if not raises(ValueError, cents, t)], []),
```
### Hint
`int(float("1.15") * 100)` is 114. A regular expression can describe the format exactly, and then no floats are needed. In Python, `$` also matches before a final line break; `re.fullmatch` doesn't.
### Solution
```python
import re

def cents(text):
    m = re.fullmatch(r"(-?)([0-9]+)(?:\.([0-9]{1,2}))?", text.strip())
    if not m:
        raise ValueError(f"not an amount: {text!r}")
    sign, whole, part = m.groups()
    return (-1 if sign else 1) * (int(whole) * 100 + int((part or "").ljust(2, "0")))
```
The function states the format and accepts nothing else. "1,5" could be 1.5 or 15, so guessing isn't an option.
### Trap
```python
def cents(text):
    try:
        return int(float(text.replace(",", ".")) * 100)
    except (OverflowError, TypeError) as e:
        raise ValueError(text) from e
```
Two mistakes that look helpful: the comma is guessed, and `float` turns 1.15 into 114 cents. It also accepts "1e3".
## Every line is accounted for
Write `read_payments(text)`. It returns `(good, bad)`. `good` is a list of `(payment_id, customer, cents)`. `bad` is a list of `(line_number, reason)` with the reasons `"columns"`, `"customer"` or `"amount"`, checked in that order. Line 1 is the header. Leave out the row that starts with `TOTAL`.
```start
def read_payments(text):
    raise NotImplementedError
```
```check
("good rows", lambda: read_payments(FILE)[0], [("P1", "Smith, Ann", 1250), ("P2", "Ben", 700)]),
("bad rows, with line and reason", lambda: read_payments(FILE)[1], [(4, "customer"), (5, "amount"), (6, "columns")]),
("a customer that is only spaces", lambda: read_payments("payment_id,customer,amount\nP1,   ,1.00\n"), ([], [(2, "customer")])),
("one column too many", lambda: read_payments("payment_id,customer,amount\nP1,Ann,1.00,x\n"), ([], [(2, "columns")])),
("a line break inside a name", lambda: read_payments('payment_id,customer,amount\nP1,"Ann\nSmith",1.00\nP2,,1.00\n'), ([("P1", "Ann\nSmith", 100)], [(4, "customer")])),
```
### Hint
`csv.reader` handles quotes. It also has `line_num`, the number of physical lines read so far. Counting rows yourself goes wrong as soon as a field contains a line break.
### Solution
```python
def read_payments(text):
    good, bad = [], []
    reader = csv.reader(io.StringIO(text))
    next(reader)
    for row in reader:
        if row and row[0] == "TOTAL":
            continue
        if len(row) != 3:
            bad.append((reader.line_num, "columns"))
        elif not row[1].strip():
            bad.append((reader.line_num, "customer"))
        else:
            try:
                good.append((row[0], row[1], cents(row[2])))
            except ValueError:
                bad.append((reader.line_num, "amount"))
    return good, bad
```
Only the parsing sits inside `try`, and only `ValueError` is caught. A mistake in your own code would still stop the job.
### Trap
```python
def read_payments(text):
    good, bad = [], []
    for n, line in enumerate(text.strip().split("\n")[1:], 2):
        row = line.split(",")
        if row[0] == "TOTAL": continue
        if len(row) != 3: bad.append((n, "columns"))
        elif not row[1].strip(): bad.append((n, "customer"))
        else:
            try: good.append((row[0], row[1], cents(row[2])))
            except ValueError: bad.append((n, "amount"))
    return good, bad
```
`split(",")` cuts "Smith, Ann" in two and rejects a perfectly good payment. The report then blames the partner.
## Publish or stop?
Write `decide(good, bad, total)`. It returns `"publish"`, or the reason for stopping:

- `"empty"` if there isn't a single row
- `"rejected"` if **more than 5%** of the rows were rejected
- `"total"` if nothing was rejected, but the sum of the good rows isn't `total` (in cents)

Check in this order. If some rows were rejected but within the limit, the total can't match, so it's `"publish"`.
```start
def decide(good, bad, total):
    raise NotImplementedError
```
```check
("all good", lambda: decide([("P1", "a", 100), ("P2", "b", 50)], [], 150), "publish"),
("an empty file isn't a quiet day", lambda: decide([], [], 0), "empty"),
("all rows rejected", lambda: decide([], [(2, "amount")], 0), "rejected"),
("exactly 5% is still allowed", lambda: decide([("P", "a", 1)] * 19, [(2, "amount")], 20), "publish"),
("just over 5%", lambda: decide([("P", "a", 1)] * 18, [(2, "amount")], 19), "rejected"),
("a row is missing from the file", lambda: decide([("P1", "a", 100)], [], 150), "total"),
```
### Hint
What does "5%" divide by? Good rows, or all rows?
### Solution
```python
def decide(good, bad, total):
    rows = len(good) + len(bad)
    if rows == 0:
        return "empty"
    if len(bad) * 100 > rows * 5:
        return "rejected"
    if not bad and sum(c for _, _, c in good) != total:
        return "total"
    return "publish"
```
Comparing whole numbers avoids both the division by zero and rounding at exactly 5%. In production, also measure the rejected *amount*: 1% of the rows can be half of the money.
### Trap
```python
def decide(good, bad, total):
    if good and len(bad) / len(good) > 0.05:
        return "rejected"
    if not bad and sum(c for _, _, c in good) != total:
        return "total"
    return "publish"
```
An empty file and a completely broken one are both published. Those are the two worst files, and the test `if good` was only there to avoid a division by zero.
