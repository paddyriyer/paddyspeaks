"""Execute the notebooks (needs nbclient, ipykernel, duckdb, pyspark).   python notebooks_run.py [--write] [NB-01 ...]

Practice notebook, untouched: no error, and every check says "not written yet".
Solution notebook: each wrong answer fails at least one check, each solution passes all of them.
--write stores the outputs in evidence/notebooks/; the build copies them into the solution notebooks.
"""
import json
import re
import sys

import nbformat
from nbclient import NotebookClient

import notebooks as N


def text(cell):
    return "".join(o.get("text", "") for o in cell.get("outputs", []) if o["output_type"] == "stream" and o["name"] == "stdout")


def execute(nb):
    nb = nbformat.reads(json.dumps(nb), as_version=4); nbformat.validate(nb)
    NotebookClient(nb, timeout=240, kernel_name="python3").execute()      # an error in any cell raises
    return nb


def run(path):
    meta, intro, exercises = N.parse(path)
    blank = "".join(text(c) for c in execute(N.notebook(meta, intro, exercises, "practice")).cells if c.cell_type == "code")
    assert "✔" not in blank and "✘" not in blank and blank.count("0 of ") == len(exercises), f"{meta['id']}: untouched notebook\n{blank}"
    solved = execute(N.notebook(meta, intro, exercises, "solution"))
    outs = {c.id: text(c) for c in solved.cells if c.cell_type == "code" and text(c)}
    results = [o for o in outs.values() if re.search(r"^Exercise \d+: ", o, flags=re.M)]
    assert len(results) == 2 * len(exercises), meta["id"]
    for i, ex in enumerate(exercises):
        wrong, right = results[2 * i], results[2 * i + 1]
        assert "✘" in wrong, f"{meta['id']} {ex['title']}: the wrong answer passes every check"
        assert "✘" not in right and "…" not in right, f"{meta['id']} {ex['title']}: the solution fails\n{right}"
        print(f"{meta['id']} {i + 1}: solution {right.count('✔')} of {right.count('✔')}, wrong answer fails {wrong.count('✘')}", flush=True)
    return meta["id"], outs


if __name__ == "__main__":
    wanted = [a for a in sys.argv[1:] if not a.startswith("--")]
    for path in sorted((N.HERE / "notebooks").glob("*.md")):
        if wanted and not any(w[3:] == path.name[:2] for w in wanted): continue
        nid, outs = run(path)
        if "--write" in sys.argv:
            N.EVIDENCE.mkdir(exist_ok=True)
            (N.EVIDENCE / f"{nid}.json").write_text(json.dumps(outs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("OK")
