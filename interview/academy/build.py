#!/usr/bin/env python3
"""Build /interview.app/academy/data/ from interview/academy/ (sources: modules/*.md, evidence/, visuals.py).

  python3 interview/academy/build.py            write the page data
  python3 interview/academy/build.py --check    fail if the data is stale or a rule is broken (CI, stdlib only)
  python3 interview/academy/build.py --decks    also write the editable .pptx decks (needs python-pptx)

Measured numbers are never typed. A module writes {{SP-01:1_baseline_aqe_off:median}} and the build reads the value
from evidence/SP-01/metrics.json. An unknown token fails the build.
"""
import importlib.util
import json
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "interview.app" / "academy" / "data"
DECKS = ROOT / "interview.app" / "academy" / "decks"
sys.path.insert(0, str(HERE))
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
    st, mb = r["stages"], (lambda b: f"{b / 1048576:.1f}")
    total = lambda k: sum(s[k] for s in st)
    if key == "median": return f"{statistics.median(r['seconds']):.2f}"
    if key == "task_s": return f"{total('run_ms') / 1000:.1f}"
    if key == "gc_ms": return f"{total('gc_ms'):,}"
    if key in ("shuffle_write", "mem_spill", "disk_spill", "input_bytes"): return mb(total(key))
    if key == "tasks_total": return f"{total('tasks'):,}"
    if key.startswith("result"): return str(r["result"][0][int(key[6:])])
    if key.startswith("scan_"):
        name = {"files": "number of files read", "partitions": "number of partitions read", "rows": "number of output rows", "size": "size of files read"}[key[5:]]
        return next(n["metrics"][name] for n in r["nodes"] if n["node"].startswith("Scan") and "number of partitions read" in n["metrics"])
    # everything else describes the stage that reads the most shuffle data
    hot = max(st, key=lambda s: (s["shuffle_read"], s["run_ms"]))
    if key in ("rec_p50", "rec_max"): return f"{hot['s' + key]:,}"
    if key in ("sread_p50", "sread_max"): return mb(hot[key])
    if key == "stage_spill": return mb(hot["disk_spill"])
    return f"{hot[{'stage_tasks': 'tasks'}.get(key, key)]:,}"


def fill(text):
    return re.sub(r"\{\{([^}]+)\}\}", lambda m: metric(m.group(1).strip()), text)


def split_sections(body):
    parts = re.split(r"^## (.+)$", body, flags=re.M)
    return {parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts), 2)}


def parse(path):
    text = path.read_text(encoding="utf-8")
    _, head, body = text.split("---\n", 2)
    meta = dict(l.split(": ", 1) for l in head.strip().splitlines())
    sec = split_sections(fill(body))
    missing = [s for s in SECTIONS if s not in sec]
    assert not missing, f"{path.name}: missing sections {missing}"
    ups = re.findall(r"^\d+\. Q: (.+?)\n\s+A: (.+?)(?=\n\d+\. Q:|\Z)", sec["Followups"], flags=re.M | re.S)
    cards = re.findall(r"^- Q: \[([^\]]+)\] (.+?) \| A: (.+)$", sec["Cards"], flags=re.M)
    assert len(ups) >= 5, f"{path.name}: {len(ups)} follow-ups, need 5"
    assert len(cards) >= 10, f"{path.name}: {len(cards)} cards, need 10"
    assert len(cards) == sec["Cards"].count("- Q:"), f"{path.name}: a card did not parse"
    assert not BANNED.search(body), f"{path.name}: provenance claim"
    labs = [l.strip() for l in meta["labs"].split(",")]
    for l in labs: assert (HERE / l).exists(), f"{path.name}: lab {l} does not exist"
    return meta, sec, ups, cards, labs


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
    ids = [m["id"] for m in modules]
    assert len(ids) == len(set(ids)), "duplicate module id"
    dump = lambda o: json.dumps(o, ensure_ascii=False, indent=1) + "\n"
    return {"modules.json": dump(modules), "solutions.json": dump(solutions), "cards.json": dump(cards_out)}


def main(argv):
    files = outputs()
    if "--check" in argv:
        stale = [n for n, t in files.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8") != t]
        decks = [m["deck"] for m in json.loads(files["modules.json"]) if not (DECKS.parent / m["deck"]).exists()]
        if stale or decks:
            sys.exit(f"academy: stale {stale}, missing decks {decks}. Run python3 interview/academy/build.py --decks")
    else:
        OUT.mkdir(parents=True, exist_ok=True)
        for n, t in files.items(): (OUT / n).write_text(t, encoding="utf-8")
        if "--decks" in argv:
            import decks
            decks.write(DECKS, parse, metric)
    mods, cards = json.loads(files["modules.json"]), json.loads(files["cards.json"])
    print(f"academy: {len(mods)} modules, {len(cards)} cards OK")


if __name__ == "__main__":
    main(sys.argv[1:])
