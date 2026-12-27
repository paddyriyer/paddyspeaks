"""The four Python notebooks run here with the standard library. SQL and Spark ones: notebooks_run.py, by hand."""
import contextlib
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import notebooks as N  # noqa: E402

BOOKS = [N.parse(p) for p in sorted((ROOT / "notebooks").glob("*.md"))]
PYTHON = [b for b in BOOKS if b[0]["kind"] == "Python"]
name = lambda b: b[0]["id"]


def execute(nb):
    space, out = {"__name__": "__main__"}, {}
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            with contextlib.redirect_stdout(io.StringIO()) as text:
                exec(compile("".join(cell["source"]), cell["id"], "exec"), space)
            if text.getvalue(): out[cell["id"]] = text.getvalue()
    return out


@pytest.mark.parametrize("book", PYTHON, ids=name)
def test_solutions_pass_and_wrong_answers_fail_as_recorded(book):
    recorded = json.loads((N.EVIDENCE / f"{book[0]['id']}.json").read_text(encoding="utf-8"))
    assert execute(N.notebook(*book, "solution")) == recorded


@pytest.mark.parametrize("book", PYTHON, ids=name)
def test_untouched_notebook_runs(book):
    out = "".join(execute(N.notebook(*book, "practice")).values())
    assert "✔" not in out and "✘" not in out and out.count("not written yet") >= len(book[2])


@pytest.mark.parametrize("book", BOOKS, ids=name)
def test_recorded_results_are_complete(book):
    recorded = json.loads((N.EVIDENCE / f"{book[0]['id']}.json").read_text(encoding="utf-8"))
    results = [t for t in recorded.values() if "checks passed" in t]
    assert len(results) == 2 * len(book[2])
    assert all("✘" in t for t in results[::2]) and not any("✘" in t for t in results[1::2])


@pytest.mark.parametrize("book", BOOKS, ids=name)
def test_no_solution_in_the_practice_notebook(book):
    text = "".join("".join(c["source"]) for c in N.notebook(*book, "practice")["cells"])
    for ex in book[2]:
        assert ex["solution"][0] not in text and ex["trap"][0] not in text and ex["solution"][1] not in text
