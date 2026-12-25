"""PY-02: one customer's settings leak into the next one's job. Four ways that shared objects do it."""
import copy
from evidence import write

DEFAULTS = {"currency": "EUR", "columns": ["id", "amount"], "limits": {"rows": 1000}}


def add_error_shared(row, errors=[]):                 # the list is made once, when the function is defined
    errors.append(row); return errors


def add_error(row, errors=None):
    errors = [] if errors is None else errors
    errors.append(row); return errors


def job_shared(customer, extra): cfg = DEFAULTS_COPY["shared"]; cfg["columns"].append(extra); return cfg
def job_shallow(customer, extra): cfg = dict(DEFAULTS_COPY["shallow"]); cfg["currency"] = customer; cfg["columns"].append(extra); return cfg
def job_deep(customer, extra): cfg = copy.deepcopy(DEFAULTS_COPY["deep"]); cfg["columns"].append(extra); return cfg
def job_new(customer, extra): d = DEFAULTS_COPY["new"]; return {**d, "columns": [*d["columns"], extra]}


DEFAULTS_COPY = {}


def leaks():
    out = []
    for name, job in (("use the defaults directly", job_shared), ("dict(defaults)", job_shallow), ("copy.deepcopy(defaults)", job_deep), ("build new objects", job_new)):
        key = job.__name__.removeprefix("job_"); DEFAULTS_COPY[key] = copy.deepcopy(DEFAULTS)
        job("first", "iban"); second = job("second", "city")
        out.append([name, ", ".join(second["columns"]), "yes" if DEFAULTS_COPY[key] != DEFAULTS else "no"])
    return out


def late_binding():
    wrong = [lambda x: x * rate for rate in (1, 2, 3)]; right = [lambda x, rate=rate: x * rate for rate in (1, 2, 3)]
    return [f(10) for f in wrong], [f(10) for f in right]


def skip_while_removing(rows):
    """Removing from a list while looping over it skips the next element."""
    rows = list(rows)
    for r in rows:
        if r < 0: rows.remove(r)
    return rows


def main():
    add_error_shared("a"); a = add_error_shared("b"); add_error("a"); b = add_error("b"); w, r = late_binding()
    write("PY-02", config=(["how the job gets its settings", "columns in the second job", "defaults changed?"], leaks()),
          others=(["code", "result", "expected"], [["errors=[] as default, second call", str(a), str(b)], ["three lambdas in a loop, called with 10", str(w), str(r)], ["remove negatives while looping over [-1, -2, 3]", str(skip_while_removing([-1, -2, 3])), "[3]"]]))


if __name__ == "__main__": main()
