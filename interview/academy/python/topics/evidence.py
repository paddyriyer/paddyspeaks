"""One helper for the topic labs: write the tables that the pages show."""
import json
from pathlib import Path


def write(case, **tables):
    p = Path(__file__).parents[2] / "evidence" / case; p.mkdir(parents=True, exist_ok=True)
    (p / "tables.json").write_text(json.dumps({f"{case}:{k}": {"cols": c, "rows": r} for k, (c, r) in tables.items()}, indent=1) + "\n")
    for k, (c, r) in tables.items(): print(case, k, *r, sep="\n   ")
