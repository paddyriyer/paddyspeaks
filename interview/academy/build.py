#!/usr/bin/env python3
"""Build /interview.app/academy/data/ from interview/academy/ (sources: modules/, cases/, mocks/, notebooks/, worksheets/, evidence/, visuals.py).

  python3 interview/academy/build.py            write the page data
  python3 interview/academy/build.py --check    fail if the data is stale or a rule is broken (CI, stdlib only)
  python3 interview/academy/build.py --decks    also write the editable .pptx decks (needs python-pptx)

Measured numbers are never typed. A module writes {{SP-01:1_baseline_aqe_off:median}} and the build reads the value
from evidence/SP-01/metrics.json. {{table:file:block}} shows a recorded SQL result (evidence/sql.json, written by
sql/lab_sql.py --write), {{sql:file:block}} the SQL that produced it, {{py:file:name}} the source of a tested
function. An unknown token fails the build.
"""
import ast
import importlib.util
import json
import re
import statistics
import textwrap
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "interview.app" / "academy" / "data"
DECKS = ROOT / "interview.app" / "academy" / "decks"
BOOKS = ROOT / "interview.app" / "academy" / "notebooks"
sys.path.insert(0, str(HERE))
import notebooks  # noqa: E402
import visuals  # noqa: E402

_s = importlib.util.spec_from_file_location("loop_build", ROOT / "interview" / "loop" / "build.py")
_loop = importlib.util.module_from_spec(_s); _s.loader.exec_module(_loop)
md = _loop.md

SECTIONS = ("Candidate", "Learn", "Trap", "Solution", "Followups", "Cards", "References")
BANNED = re.compile(r"asked at|verbatim question|real interview question|\b(?:Uber|Google|Meta|Amazon|Netflix)-style", re.I)
_runs = {}


def runs(case):
    if case not in _runs:
        d = json.loads((HERE / "evidence" / case / "metrics.json").read_text())
        _runs[case] = {r["name"]: r for r in d["runs"]}
    return _runs[case]


def metric(token):
    """SP-01:variant:key"""
    case, variant, key = token.split(":")
    r = runs(case)[variant]
    st, mb = r.get("stages", []), (lambda b: f"{b / 1048576:.1f}")
    total = lambda k: sum(s[k] for s in st)
    if key == "median": return f"{statistics.median(r['seconds']):.2f}"
    if key == "cached_mb": return f"{r['cached_bytes'] / 1048576:.0f}"
    if key == "task_s": return f"{total('run_ms') / 1000:.1f}"
    if key == "gc_ms": return f"{total('gc_ms'):,}"
    if key in ("shuffle_write", "mem_spill", "disk_spill", "input_bytes"): return mb(total(key))
    if key == "tasks_total": return f"{total('tasks'):,}"
    if key.startswith("result"): return str(r["result"][0][int(key[6:])])
    if key.startswith("rows_"):   # the largest output of that plan node, e.g. rows_Generate
        return max((n["metrics"]["number of output rows"] for n in r["nodes"] if n["node"] == key[5:]), key=lambda v: int(v.replace(",", "")))
    if key.startswith("scan_"):
        name = {"files": "number of files read", "partitions": "number of partitions read", "rows": "number of output rows", "size": "size of files read"}[key[5:]]
        return next(n["metrics"][name] for n in r["nodes"] if n["node"].startswith("Scan") and "number of partitions read" in n["metrics"])
    # everything else describes the stage that reads the most shuffle data
    hot = max(st, key=lambda s: (s["shuffle_read"], s["run_ms"]))
    if key in ("rec_p50", "rec_max"): return f"{hot['s' + key]:,}"
    if key in ("sread_p50", "sread_max"): return mb(hot[key])
    if key == "stage_spill": return mb(hot["disk_spill"])
    return f"{hot[{'stage_tasks': 'tasks'}.get(key, key)]:,}"


SQL_RESULTS = json.loads((HERE / "evidence" / "sql.json").read_text())
for f in (HERE / "evidence").glob("*/tables.json"): SQL_RESULTS |= json.loads(f.read_text())   # tables written by a lab


def sql_block(file, name):
    text = (HERE / "sql" / f"{file}.sql").read_text(encoding="utf-8")
    body = next(b for b in re.split(r"^-- @name ", text, flags=re.M)[1:] if b.split("\n", 1)[0].strip() == name)
    return "\n".join(l for l in body.split("\n")[1:] if not l.startswith("-- @")).strip()


def sql_table(file, name):
    r = SQL_RESULTS[f"{file}:{name}"]
    num = [all(isinstance(row[i], (int, float)) or row[i] is None for row in r["rows"]) for i in range(len(r["cols"]))]
    show = lambda v: "–" if v is None else str(v).lower() if isinstance(v, bool) else f"{v:,.2f}".removesuffix(".00") if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else v
    lines = [r["cols"], ["---:" if n else "---" for n in num]] + [[show(v) for v in row] for row in r["rows"]]
    return "\n".join("| " + " | ".join(l) + " |" for l in lines)


def py_source(file, name):
    text = (HERE / file).read_text(encoding="utf-8")
    node = ast.parse(text)
    for part in name.split("."):
        node = next(n for n in node.body if getattr(n, "name", None) == part)
    code = text.splitlines()[node.lineno - 1:node.end_lineno]
    return "\n".join(l[node.col_offset:] for l in code)


def token(t):
    kind, _, rest = t.partition(":")
    if kind == "table": return sql_table(*rest.split(":"))
    if kind == "cell":                          # {{cell:DE-12:layouts:0:3}}: one value of a recorded table (row, column)
        file, name, r, c = rest.split(":"); v = SQL_RESULTS[f"{file}:{name}"]["rows"][int(r)][int(c)]
        return f"{v:,}" if isinstance(v, (int, float)) else str(v)
    if kind == "sql": return f"```sql\n{sql_block(*rest.split(':'))}\n```"
    if kind == "note":                          # {{note:DE-05:Dimension MB on disk}}
        case, name = rest.split(":"); v = json.loads((HERE / "evidence" / case / "metrics.json").read_text())["notes"][name]
        return f"{v:,}" if isinstance(v, (int, float)) else str(v)
    if kind == "plan":                          # {{plan:DE-02:1_or_join:4:14}}: those lines of the final plan
        case, run, a, b = rest.split(":")
        return "```text\n" + textwrap.dedent("\n".join((HERE / "evidence" / case / f"{run}.final_plan.txt").read_text().splitlines()[int(a) - 1:int(b)])) + "\n```"
    if kind == "py": return f"```python\n{py_source(*rest.split(':'))}\n```"
    return metric(t)


def fill(text):
    return re.sub(r"\{\{([^}]+)\}\}", lambda m: token(m.group(1).strip()), text)


def split_sections(body):
    parts = re.split(r"^## (.+)$", body, flags=re.M)
    return {parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts), 2)}


def read(path):
    _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
    assert not BANNED.search(body), f"{path.name}: provenance claim"
    return {k: v.strip('"') for k, v in (l.split(": ", 1) for l in head.strip().splitlines())}, fill(body)


def check_labs(path, meta):
    labs = [l.strip() for l in meta["labs"].split(",")]
    for l in labs: assert (HERE / l).exists(), f"{path.name}: lab {l} does not exist"
    return labs


def read_cards(path, sec, least):
    cards = re.findall(r"^- Q: \[([^\]]+)\] (.+?) \| A: (.+)$", sec["Cards"], flags=re.M)
    assert len(cards) >= least, f"{path.name}: {len(cards)} cards, need {least}"
    assert len(cards) == sec["Cards"].count("- Q:"), f"{path.name}: a card did not parse"
    return cards


# phase title, competency, points: the 100-point rubric for integrated interviews
PHASES = [("Business requirements", "Business requirements and grain", 15), ("Data modeling", "Dimensional modeling and architecture", 12),
          ("SQL", "Advanced SQL correctness", 20), ("Python pipeline", "Python and pipeline engineering", 15),
          ("Distributed performance", "Execution-plan interpretation and performance", 15), ("Dashboard and semantic layer", "Dashboard and communication", 5),
          ("Production incident", "Data quality and recovery", 10), ("Architectural defense", "Dimensional modeling and architecture", 8)]
assert sum(p[2] for p in PHASES) == 100
COMPETENCIES = {p[1] for p in PHASES}


def parse_case(path):
    meta, body = read(path)
    sec = split_sections(body)
    phases = []
    for i in range(1, 9):
        ask, _, answer = sec[f"Phase {i}"].partition("### Answer")
        assert len(ask.split()) >= 12 and len(answer.split()) >= 60, f"{path.name}: phase {i} is too thin"
        phases.append((ask.strip(), answer.strip()))
    return meta, phases, read_cards(path, sec, 5), check_labs(path, meta), sec["References"]


def parse_mock(path, known):
    meta, body = read(path)
    out = []
    for part in re.split(r"^## Q: ", body, flags=re.M)[1:]:
        comp, rest = part.split("\n", 1)
        assert comp in COMPETENCIES, f"{path.name}: unknown competency {comp}"
        bits = re.split(r"^### (.+)$", rest, flags=re.M)
        q = {"competency": comp, "ask": bits[0].strip(), **{bits[i].strip(): bits[i + 1].strip() for i in range(1, len(bits), 2)}}
        q["checks"] = re.findall(r"^- (.+)$", q["Checks"], flags=re.M)
        q["revise"] = [x.strip() for x in q["Revise"].split(",")]
        assert 4 <= len(q["checks"]) <= 6 and all(q[k] for k in ("Probe", "Probe answer", "Hard", "Hard answer", "Strong")), f"{path.name}: incomplete question"
        assert set(q["revise"]) <= known, f"{path.name}: revise {q['revise']}"
        out.append(q)
    assert len(out) >= 5, f"{path.name}: {len(out)} questions, need 5"
    return meta, out


def parse(path):
    meta, body = read(path)
    sec = split_sections(body)
    missing = [s for s in SECTIONS if s not in sec]
    assert not missing, f"{path.name}: missing sections {missing}"
    ups = re.findall(r"^\d+\. Q: (.+?)\n\s+A: (.+?)(?=\n\d+\. Q:|\Z)", sec["Followups"], flags=re.M | re.S)
    assert len(ups) >= 5, f"{path.name}: {len(ups)} follow-ups, need 5"
    return meta, sec, ups, read_cards(path, sec, 10), check_labs(path, meta)


def parse_worksheet(path):
    """Printable page. Besides Markdown: [field: A | B], [lines: 3], [grid: col | col ; rows : label / label], [box: height in mm], [blank]."""
    meta, body = read(path)
    out, text = [], []
    esc = lambda s: md(s.strip()).removeprefix("<p>").removesuffix("</p>") if s.strip() else ""

    def flush():
        if any(t.strip() for t in text): out.append(md("\n".join(text)).replace("[blank]", '<span class="ws-blank"></span>'))
        text.clear()
    for line in body.strip().splitlines():
        m = re.fullmatch(r"\[(field|lines|grid|box): (.+)\]", line)
        if line.startswith("- [ ] "):
            flush(); out.append(f'<p class="ws-check"><span class="ws-tick" aria-hidden="true"></span><span>{esc(line[6:])}</span></p>')
        elif not m: text.append(line)
        else:
            flush(); kind, arg = m.groups()
            if kind == "field": out.append('<div class="ws-fields">' + "".join(f"<span>{esc(f)}:</span>" for f in arg.split(" | ")) + "</div>")
            elif kind == "lines": out.append('<div class="ws-line"></div>' * int(arg))
            elif kind == "box": out.append(f'<div class="ws-box" style="height:{int(arg)}mm"></div>')
            else:
                cols, _, rest = arg.partition(" ; ")
                count, _, labels = rest.partition(" : ")
                cols, labels = cols.split("|"), labels.split(" / ") if labels else [""] * int(count)
                assert len(labels) == int(count), f"{path.name}: {arg}"
                head = "".join(f'<th scope="col">{esc(c)}</th>' if c.strip() else "<td></td>" for c in cols)
                out.append(f'<div class="ws-scroll"><table class="ws-grid"><thead><tr>{head}</tr></thead><tbody>' + "".join(
                    "<tr>" + (f'<th scope="row">{esc(l)}</th>' if l else "<td></td>") + "<td></td>" * (len(cols) - 1) + "</tr>" for l in labels) + "</tbody></table></div>")
    flush()
    first, *parts = re.split(r"(?=<h[345])", "".join(out))          # one block per heading, so a page never ends with a heading
    html = first + "".join(f'<div class="ws-part">{p}</div>' for p in parts)
    assert len(parts) >= 4 and not re.search(r"\[(?:field|lines|grid|box|blank)", html), f"{path.name}: unknown field"
    return dict(id=meta["id"], title=meta["title"], kind=meta["kind"], minutes=int(meta["minutes"]), summary=meta["summary"], html=html)


def outputs():
    modules, solutions, cards_out = [], {}, []
    for path in sorted((HERE / "modules").glob("*.md")):
        meta, sec, ups, cards, labs = parse(path)
        mid = meta["id"]
        pic = getattr(visuals, meta["visual"])(metric)
        modules.append(dict(id=mid, title=meta["title"], area=meta["area"], minutes=int(meta["minutes"]), summary=meta["summary"],
                            evidence=meta["evidence"], labs=labs, candidate=md(sec["Candidate"]), nfollow=len(ups),
                            deck=f"decks/{mid.lower()}.pptx"))
        solutions[mid] = dict(claim=pic.claim, svg=pic.svg(mid.lower()), learn=md(sec["Learn"]), trap=md(sec["Trap"]), solution=md(sec["Solution"]),
                              extra=[[k, md(v)] for k, v in sec.items() if k not in SECTIONS],
                              followups=[[md(q), md(" ".join(a.split()))] for q, a in ups], refs=md(sec["References"]))
        cards_out += [dict(id=f"{mid}-{i:02d}", module=mid, type=t, q=q, a=a) for i, (t, q, a) in enumerate(cards, 1)]
    cases, case_answers = [], {}
    for path in sorted((HERE / "cases").glob("*.md")):
        meta, phases, cards, labs, refs = parse_case(path)
        cid = meta["id"]
        pic = getattr(visuals, meta["visual"])(metric)
        cases.append(dict(id=cid, title=meta["title"], area=meta["area"], minutes=int(meta["minutes"]), summary=meta["summary"], labs=labs,
                          deck=f"decks/{cid.lower()}.pptx", phases=[dict(title=t, competency=c, points=n, ask=md(a)) for (t, c, n), (a, _) in zip(PHASES, phases)]))
        case_answers[cid] = dict(claim=pic.claim, svg=pic.svg(cid.lower()), answers=[md(b) for _, b in phases], refs=md(refs))
        cards_out += [dict(id=f"{cid}-{i:02d}", module=cid, type=t, q=q, a=a) for i, (t, q, a) in enumerate(cards, 1)]
    ids = [m["id"] for m in modules + cases]
    mocks, mock_answers = [], {}
    for path in sorted((HERE / "mocks").glob("*.md")):
        meta, qs = parse_mock(path, set(ids))
        ids.append(meta["id"])
        mocks.append(dict(id=meta["id"], title=meta["title"], level=meta["level"], minutes=int(meta["minutes"]), summary=meta["summary"],
                          questions=[dict(competency=q["competency"], ask=md(q["ask"])) for q in qs]))
        mock_answers[meta["id"]] = [dict(checks=[md(c) for c in q["checks"]], strong=md(q["Strong"]), revise=q["revise"], probe=md(q["Probe"]),
                                         probe_answer=md(q["Probe answer"]), hard=md(q["Hard"]), hard_answer=md(q["Hard answer"])) for q in qs]
    books, listing = notebooks.outputs(set(ids))
    sheets = [parse_worksheet(p) for p in sorted((HERE / "worksheets").glob("*.md"))]
    ids += [x["id"] for x in listing + sheets]
    challenges = json.loads((HERE / "mocks" / "challenges.json").read_text(encoding="utf-8"))
    for c in challenges: re.compile(c["pattern"], re.I)
    assert len(ids) == len(set(ids)), "duplicate id"
    dump = lambda o: json.dumps(o, ensure_ascii=False, indent=1) + "\n"
    return {"modules.json": dump(modules), "solutions.json": dump(solutions), "cards.json": dump(cards_out),
            "cases.json": dump(cases), "case_answers.json": dump(case_answers), "mocks.json": dump(mocks),
            "mock_answers.json": dump({"challenges": challenges, "answers": mock_answers}), "notebooks.json": dump(listing), "worksheets.json": dump(sheets),
            **{f"../notebooks/{n}": t for n, t in books.items()}}


def main(argv):
    files = outputs()
    if "--check" in argv:
        stale = [n for n, t in files.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8") != t]
        decks = [m["deck"] for m in json.loads(files["modules.json"]) + json.loads(files["cases.json"]) if not (DECKS.parent / m["deck"]).exists()]
        stale += [f"unknown {p.name}" for p in BOOKS.glob("*") if f"../notebooks/{p.name}" not in files]
        if stale or decks:
            sys.exit(f"academy: stale {stale}, missing decks {decks}. Run python3 interview/academy/build.py --decks")
    else:
        OUT.mkdir(parents=True, exist_ok=True); BOOKS.mkdir(exist_ok=True)
        for n, t in files.items(): (OUT / n).write_text(t, encoding="utf-8")
        if "--decks" in argv:
            import decks
            decks.write(DECKS, parse, metric, parse_case, PHASES)
    n = {k: len(json.loads(files[f"{k}.json"])) for k in ("modules", "cases", "mocks", "notebooks", "worksheets", "cards")}
    print("academy: " + ", ".join(f"{v} {k}" for k, v in n.items()) + " OK")


if __name__ == "__main__":
    main(sys.argv[1:])
