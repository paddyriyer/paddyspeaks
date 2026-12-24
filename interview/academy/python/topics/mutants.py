"""PY-15: does the test suite notice a bug? Five bugs, two suites. Run directly to record evidence/PY-15/."""
import json
from pathlib import Path
from unittest.mock import Mock, create_autospec

SOURCE = '''
def load(source, store):
    """Reads one page after another. Saves the rows and the cursor together. Returns the number of rows."""
    cursor, total = store.cursor(), 0
    while True:
        rows, following = source.page(cursor)
        rows = [r for r in rows if r["amount"] is not None]
        store.save(rows, following)
        total += len(rows)
        if following is None:
            return total
        cursor = following
'''
BUGS = {"starts at the beginning instead of the saved cursor": ("store.cursor(), 0", "None, 0"),
        "saves the old cursor": ("store.save(rows, following)", "store.save(rows, cursor)"),
        "drops amounts of zero": ('r["amount"] is not None', 'r["amount"]'),
        "stops after the first page": ("if following is None:", "if True:"),
        "swaps the arguments of save": ("store.save(rows, following)", "store.save(following, rows)")}


class Source:
    def __init__(self, pages): self.pages = pages
    def page(self, cursor): return self.pages[cursor]


class Store:
    """A small working fake: it behaves like the database, and the test reads its state."""
    def __init__(self, cursor=None): self._cursor, self.rows = cursor, []
    def cursor(self): return self._cursor
    def save(self, rows, cursor): self.rows += rows; self._cursor = cursor


def compile_load(source=SOURCE):
    scope = {}; exec(source, scope); return scope["load"]


def suite_mocks(load):
    """Every line of load() runs, so coverage is 100%."""
    source, store = Mock(), Mock()
    source.page.side_effect = [([{"amount": 5}], "p2"), ([{"amount": None}], None)]
    load(source, store)
    assert store.save.called and source.page.called


def suite_state(load):
    pages = {None: ([{"id": 1, "amount": 5}, {"id": 2, "amount": 0}], "p2"), "p2": ([{"id": 3, "amount": None}, {"id": 4, "amount": 7}], None)}
    store = Store()
    assert load(Source(pages), store) == 3 and [r["id"] for r in store.rows] == [1, 2, 4]
    resumed = Store("p2")
    assert load(Source(pages), resumed) == 1 and [r["id"] for r in resumed.rows] == [4]
    class Crash(Source):
        def page(self, cursor):
            if cursor == "p2": raise TimeoutError
            return super().page(cursor)
    half = Store()
    try: load(Crash(pages), half)
    except TimeoutError: pass
    assert half.cursor() == "p2" and len(half.rows) == 2       # rows and cursor agree after a failure


def notices(suite, load) -> bool:
    try: suite(load); return False
    except Exception: return True


def results():
    assert not notices(suite_mocks, compile_load()) and not notices(suite_state, compile_load())      # both pass on correct code
    out = []
    for bug, (old, new) in BUGS.items():
        assert SOURCE.count(old) == 1
        broken = compile_load(SOURCE.replace(old, new)); out.append([bug, *("found" if notices(s, broken) else "missed" for s in (suite_mocks, suite_state))])
    return out


def spec_demo():
    """A plain Mock accepts a method that does not exist. A mock made from the class does not."""
    Mock().svae([], None)
    try: create_autospec(Store, instance=True).svae([], None)
    except AttributeError: return True


def main():
    rows = results(); out = Path(__file__).parents[2] / "evidence" / "PY-15"; out.mkdir(exist_ok=True)
    (out / "tables.json").write_text(json.dumps({"environment": {"classification": "EXECUTED"},
        "PY-15:mutants": {"cols": ["bug put into load()", "suite with mocks", "suite with a fake store"], "rows": rows}}, indent=1) + "\n")
    print(*rows, spec_demo(), sep="\n")


if __name__ == "__main__": main()
