"""Joins evidence/{DE-11,DE-12,SQL-16}/{delta,iceberg}.json into the tables the pages show. Run after lakehouse.py."""
import json
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"
load = lambda case, fmt: json.loads((E / case / f"{fmt}.json").read_text())
def write(case, tables): (E / case / "tables.json").write_text(json.dumps(tables, indent=1) + "\n")

d, i = load("SQL-16", "delta")["races"], {r[1]: r for r in load("SQL-16", "iceberg")["races"]}
word = lambda r: "–" if r is None else "commits" if r[3] == "commits" else f"fails: {r[3]}"
assert all(r[2] == "commits" for r in d + list(i.values()))
write("SQL-16", {"SQL-16:races": {"cols": ["slow job + quick job", "slow job on Delta", "slow job on Iceberg"], "rows": [[r[1], word(r), word(i.get(r[1]))] for r in d]},
                 "SQL-16:totals": {"cols": ["format", "rows after both jobs (id: balance)"], "rows": [["Delta", d[4][4]], ["Iceberg", i[d[4][1]][4]]]},
                 "SQL-16:merges": {"cols": ["format", "merge", "slow job", "rows after both jobs (id: balance)"], "rows": [[r[0].capitalize(), r[1].split(", ")[1], word(r), r[4]] for r in d + list(i.values()) if r[1].startswith("merge")]}})
steps = load("DE-11", "delta")["steps"] + load("DE-11", "iceberg")["steps"]
cols = ["format", "step", "new data files", "MB", "delete files", "KB", "metadata files"]
row = lambda s: [s[0].capitalize(), s[2], *s[3:]]
write("DE-11", {f"DE-11:{k}": {"cols": cols, "rows": [row(s) for s in steps if s[1] == m]} for k, m in (("cow", "copy-on-write"), ("mor", "merge-on-read"))} |
      {"DE-11:log": {"cols": ["format", "check", "result"], "rows": [[r[0].capitalize(), *r[1:]] for f in ("delta", "iceberg") for r in load("DE-11", f)["log"]]}})
t = load("DE-12", "delta")["DE-12:layouts"]
keep = [0, 1, 2, 4, 6, 7]
write("DE-12", {"DE-12:layouts": {"cols": [t["cols"][k] for k in keep], "rows": [[r[k] for k in keep] for r in t["rows"]]}})
