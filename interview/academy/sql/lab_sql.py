"""SQL-03 / SQL-10 / finance labs. Runs every statement in sql/*.sql on DuckDB and checks declared results.

DuckDB verifies *relational correctness only*; it is not Spark performance evidence.
File format:  -- @name <id>   then   -- @expect <json rows>   then one SQL statement.
"""
import json, re, sys
from pathlib import Path
import duckdb

def blocks(text):
    for part in re.split(r"^-- @name ", text, flags=re.M)[1:]:
        name, body = part.split("\n", 1)
        m = re.search(r"^-- @expect (.*)$", body, flags=re.M)
        yield name.strip(), json.loads(m.group(1)) if m else None, re.sub(r"^-- .*$", "", body, flags=re.M)

def norm(v): return v if isinstance(v, (int, bool, str, type(None))) else (float(v) if hasattr(v, "as_tuple") or isinstance(v, float) else str(v))

def run(path, engine=None):
    con, out = engine or duckdb.connect(), []
    for name, expect, sql in blocks(path.read_text()):
        cur = None
        for stmt in filter(str.strip, sql.split(";")): cur = con.execute(stmt)
        if expect is None: continue
        rows = [[norm(v) for v in r] for r in cur.fetchall()]
        cols = [d[0] for d in cur.description]
        assert rows == expect, f"{path.name}:{name}\n got {rows}\n want {expect}"
        out.append((name, cols, rows))
    return out

if __name__ == "__main__":
    n, shown = 0, {}
    for p in sorted(Path(__file__).parent.glob("*.sql")):
        for name, cols, rows in run(p):
            n += 1; print(f"PASS {p.stem}:{name}")
            shown[f"{p.stem}:{name}"] = {"cols": cols, "rows": rows}
            if "-v" in sys.argv: print("   ", cols, *rows, sep="\n    ")
    evidence = Path(__file__).parents[1] / "evidence" / "sql.json"   # results the pages show, so none is typed there
    if "--write" in sys.argv: evidence.write_text(json.dumps(shown, indent=1) + "\n")
    print(n, "checks passed")
