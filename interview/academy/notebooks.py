"""Turn notebooks/*.md into .ipynb files: a practice notebook and a solution notebook (standard library only).

Each exercise has a prompt, checks, a hint, a solution and a tempting wrong answer. `notebooks_run.py` executes them:
solutions must pass every check, wrong answers must fail one, untouched notebooks must run without an error.
The recorded outputs in evidence/notebooks/ are shown in the solution notebooks.
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence" / "notebooks"
RAW = "https://colab.research.google.com/github/paddyriyer/paddyspeaks/blob/main/interview.app/academy/notebooks/"
PAGE = "https://paddyspeaks.com/interview.app/academy/"

HARNESS = '''# The checker. You don't need to change anything here.
def check(exercise, *tests):
    passed = 0
    for name, run, want in tests:
        try:
            got = run()
        except NotImplementedError:
            print(f"…  {name}: not written yet"); continue
        except Exception as e:
            print(f"✘  {name}: {type(e).__name__}: {(str(e).splitlines() or [''])[0][:160]}"); continue
        if got == want:
            passed += 1; print(f"✔  {name}")
        else:
            print(f"✘  {name}\\n     expected {str(want)[:300]}\\n     got      {str(got)[:300]}")
    print(f"Exercise {exercise}: {passed} of {len(tests)} checks passed")

def raises(error, function, *args):
    try: function(*args)
    except error: return True
    return False

class at_most:
    "at_most(10) equals every number up to 10."
    def __init__(self, limit): self.limit = limit
    def __eq__(self, other): return other <= self.limit
    def __repr__(self): return f"at most {self.limit:,}"
'''
INSTALL = '''import importlib.metadata as metadata
try: ready = tuple(int(x) for x in metadata.version("{pkg}").split(".")[:2]) >= {least}
except metadata.PackageNotFoundError: ready = False
if not ready:
    %pip install -q -U {pkg}
'''
SQL = '''import re
import duckdb

def rows(*wanted):
    "Order doesn't matter in these exercises, so both sides are sorted."
    tidy = lambda v: v if v is None or isinstance(v, (bool, int, str)) else float(v) if hasattr(v, "__float__") else str(v)
    return sorted((tuple(tidy(v) for v in row) for row in wanted), key=repr)

def sql(answer, data, after=None):
    """Run the answer on a fresh database. With `after`, run it twice and return the result of `after`."""
    if not re.sub(r"--.*", "", answer).strip(): raise NotImplementedError
    db = duckdb.connect(); db.execute(data)
    result = db.execute(answer)
    if after: db.execute(answer); result = db.execute(after)
    return rows(*result.fetchall())

def show(query):
    "Look at any query, for example show('select * from ...')."
    if not re.sub(r"--.*", "", query).strip(): return
    db = duckdb.connect(); db.execute(DATA); print(db.sql(query))
'''
SPARK = '''import tempfile
from pyspark.sql import SparkSession, Window, functions as F

FOLDER = tempfile.mkdtemp()
spark = (SparkSession.builder.master("local[2]").appName("academy").config("spark.ui.enabled", False).config("spark.ui.showConsoleProgress", False)
         .config("spark.sql.shuffle.partitions", 8).config("spark.driver.memory", "2g").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

def nodes(df):
    "All steps of the plan that was really executed, with their counters."
    df.collect()
    todo = [df._jdf.queryExecution().executedPlan()]
    while todo:
        node = todo.pop(); yield node
        kind = node.getClass().getSimpleName()
        if kind == "AdaptiveSparkPlanExec": todo.append(node.executedPlan()); continue
        if kind.endswith("QueryStageExec"): todo.append(node.plan()); continue
        children = node.children()
        todo += [children.apply(i) for i in range(children.size())]

def metric(df, name):
    "Sum of one counter: rows shuffled, files read, rows that left the file scan."
    total = 0
    for node in nodes(df):
        if name == "numOutputRows" and "FileSourceScan" not in node.getClass().getSimpleName(): continue
        found = node.metrics().get(name)
        if found.isDefined(): total += found.get().value()
    return total

def plan(df):
    df.collect()
    return df._jdf.queryExecution().executedPlan().toString().split("Initial Plan")[0]

def shuffles(df): return sum(node.getClass().getSimpleName() == "ShuffleExchangeExec" for node in nodes(df))

def same(a, b): return a.exceptAll(b).isEmpty() and b.exceptAll(a).isEmpty()
'''
SETUP = {"SQL": INSTALL.format(pkg="duckdb", least=(1, 4)), "Python": "", "Spark": INSTALL.format(pkg="pyspark", least=(4, 0))}


def fence(text, name):
    return [b.strip("\n") for b in re.findall(rf"^```{name}\n(.*?)^```$", text, flags=re.M | re.S)]


def prose(text):
    return re.sub(r"^```\w+\n.*?^```$\n?", "", text, flags=re.M | re.S).strip()


def parse(path, known=None):
    _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
    meta = {k: v.strip('"') for k, v in (l.split(": ", 1) for l in head.strip().splitlines())}
    intro, *parts = re.split(r"^## (.+)$", body, flags=re.M)
    exercises = []
    for title, text in zip(parts[::2], parts[1::2]):
        bits = re.split(r"^### (.+)$", text, flags=re.M)
        sec = {"Ask": bits[0], **{bits[i].strip(): bits[i + 1] for i in range(1, len(bits), 2)}}
        assert {"Hint", "Solution", "Trap"} <= set(sec), f"{path.name}: {title}: incomplete"
        exercises.append(dict(title=title, ask=prose(sec["Ask"]), data=fence(sec["Ask"], "data"), start=fence(sec["Ask"], "start"), check=fence(sec["Ask"], "check"),
                              helpers=fence(sec["Ask"], "helpers"), after=fence(sec["Ask"], "after"), hint=prose(sec["Hint"]),
                              solution=(fence(sec["Solution"], r"\w+")[0], prose(sec["Solution"])), trap=(fence(sec["Trap"], r"\w+")[0], prose(sec["Trap"]))))
        assert exercises[-1]["check"] and exercises[-1]["solution"][1] and exercises[-1]["trap"][1], f"{path.name}: {title}: incomplete"
    meta["covers"] = [c.strip() for c in meta["covers"].split(",")]
    if known is not None: assert set(meta["covers"]) <= known, f"{path.name}: covers {meta['covers']}"
    assert len(exercises) >= 3 and meta["kind"] in SETUP, path.name
    return meta, intro, exercises


def sql_check(n, ex):
    tests = []
    for line in ex["check"][0].splitlines():
        name, extra, want = (x.strip() for x in line.lstrip("@").split(" | ", 2)) if " | | " not in line else (line[1:].split(" | | ")[0], "", line.split(" | | ")[1])
        data = "DATA" + (f' +\n        "{extra}"' if extra else "")
        after = f", after={ex['after'][0]!r}" if ex["after"] else ""
        tests.append(f"    ({name!r}, lambda: sql(answer_{n}, {data}{after}),\n        rows({want})),")
    return f"check({n},\n" + "\n".join(tests) + "\n)"


def cells(meta, intro, exercises, mode):
    """mode: practice | solution | trap. Yields (type, text)."""
    kind, stem = meta["kind"], meta["id"].lower()
    solved = mode != "practice"
    yield "markdown", f"# {meta['id']}: {meta['title']}{' (solutions)' if mode == 'solution' else ''}\n\n{meta['summary']}\n\n" \
        f"**Level:** {meta['level']} · **Time:** about {meta['minutes']} minutes · **Related decks:** {', '.join(meta['covers'])}\n\n" + (
            f"The tempting answer comes first in each exercise, with the check that catches it. [Practice notebook]({RAW}{stem}.ipynb) · [Academy]({PAGE})" if solved else
            f"Run the cells from top to bottom. Write your answers where it says so, then run the check below. Decide first, then open the hint.\n\n"
            f"Finished or stuck? [The solutions]({RAW}{stem}-solutions.ipynb) also show why the obvious answer fails. [Academy]({PAGE})")
    setup = "\n".join(x for x in (SETUP[kind],) if x)
    if setup: yield "code", setup
    yield "code", HARNESS + {"SQL": "\n" + SQL, "Spark": "\n" + SPARK, "Python": ""}[kind]
    yield "markdown", "## The data\n\n" + prose(intro) if kind != "Python" else "## Before you start\n\n" + prose(intro)
    if kind == "SQL":
        yield "code", 'DATA = """\n' + fence(intro, "data")[0] + '\n"""\nshow("show tables")'
    else:
        for block in fence(intro, "python") + fence(intro, "helpers"): yield "code", block
    for n, ex in enumerate(exercises, 1):
        if kind == "SQL":
            wrap = lambda q, n=n: f'answer_{n} = """\n{q}\n"""\nshow(answer_{n})' if not ex["after"] else f'answer_{n} = """\n{q}\n"""'
            start, test = wrap("-- write your SQL here"), sql_check(n, ex)
        else:
            wrap = lambda q: q
            start, test = ex["start"][0], f"check({n},\n    " + ex["check"][0].strip().replace("\n", "\n    ") + "\n)"
        if kind == "Python" or kind == "Spark":
            test = "\n\n".join(ex["helpers"] + [test])
        yield "markdown", f"## {n}. {ex['title']}\n\n{ex['ask']}" + ("" if solved else f"\n\n<details><summary>Hint</summary>\n\n{ex['hint']}\n\n</details>")
        if ex["data"]: yield "code", 'DATA += """\n' + ex["data"][0] + '\n"""'
        if not solved:
            yield "code", start; yield "code", test; continue
        yield "markdown", "**The tempting answer**"
        yield "code", wrap(ex["trap"][0]); yield "code", test
        yield "markdown", ex["trap"][1] + "\n\n**A correct answer**"
        yield "code", wrap(ex["solution"][0]); yield "code", test
        yield "markdown", ex["solution"][1]
    if kind == "Spark": yield "code", "spark.stop()"


def notebook(meta, intro, exercises, mode, recorded=None):
    out = []
    for i, (kind, text) in enumerate(cells(meta, intro, exercises, mode)):
        cell = dict(cell_type=kind, id=f"c{i:02d}", metadata={}, source=text.splitlines(keepends=True))
        if kind == "code":
            shown = (recorded or {}).get(f"c{i:02d}", "")
            cell |= dict(execution_count=None, outputs=[dict(output_type="stream", name="stdout", text=shown.splitlines(keepends=True))] if shown else [])
        out.append(cell)
    return dict(cells=out, metadata=dict(kernelspec=dict(display_name="Python 3", language="python", name="python3"), language_info=dict(name="python")), nbformat=4, nbformat_minor=5)


def outputs(known):
    """{file name: text} for all notebooks, and the list for the page."""
    files, listing = {}, []
    for path in sorted((HERE / "notebooks").glob("*.md")):
        meta, intro, exercises = parse(path, known)
        stem = meta["id"].lower()
        recorded = json.loads((EVIDENCE / f"{meta['id']}.json").read_text(encoding="utf-8"))
        for mode, name in (("practice", stem), ("solution", stem + "-solutions")):
            nb = notebook(meta, intro, exercises, mode, recorded if mode == "solution" else None)
            files[name + ".ipynb"] = json.dumps(nb, ensure_ascii=False, indent=1) + "\n"
        listing.append(dict(id=meta["id"], title=meta["title"], kind=meta["kind"], level=meta["level"], minutes=int(meta["minutes"]), summary=meta["summary"],
                            covers=meta["covers"], exercises=[e["title"] for e in exercises], file=f"notebooks/{stem}.ipynb", solutions=f"notebooks/{stem}-solutions.ipynb",
                            colab=f"{RAW}{stem}.ipynb"))
    return files, listing
