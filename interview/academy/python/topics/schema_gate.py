"""PY-20: what may change in a schema, and who breaks? Run directly to record evidence/PY-20/."""
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Field:
    type: str
    required: bool = True
    unit: str | None = None
    values: frozenset | None = None


WIDER = {("int", "long"), ("int", "decimal"), ("long", "decimal"), ("date", "timestamp")}


def compare(old: dict[str, Field], new: dict[str, Field]) -> list[tuple[str, str, str]]:
    """(level, field, change). Breaking stops the release; warn needs an owner's yes; ok passes."""
    out = []
    for name in sorted(old.keys() | new.keys()):
        a, b = old.get(name), new.get(name)
        if a is None: out.append(("warn" if b.required else "ok", name, "new required field: old rows have no value" if b.required else "new optional field")); continue
        if b is None: out.append(("breaking", name, "field removed or renamed")); continue
        if a.type != b.type: out.append(("warn", name, f"wider type: {a.type} to {b.type}") if (a.type, b.type) in WIDER else ("breaking", name, f"type changed: {a.type} to {b.type}"))
        if a.unit != b.unit: out.append(("breaking", name, f"meaning changed: {a.unit} to {b.unit}"))
        if a.required and not b.required: out.append(("breaking", name, "may now be empty"))
        if a.values and b.values and b.values - a.values: out.append(("warn", name, "new values: " + ", ".join(sorted(b.values - a.values))))
    return out


def names_and_types(old, new):                               # what many gates check: nothing else
    return "blocked" if any(n not in new or new[n].type != f.type for n, f in old.items()) else "passes"


def shape_check(rows: list[dict], field: str, usual_median: float, factor: float = 10) -> bool:
    """A change of unit keeps the name and the type. Only the values show it."""
    v = sorted(r[field] for r in rows if r[field] is not None)
    return bool(v) and 1 / factor < v[len(v) // 2] / usual_median < factor


V1 = {"order_id": Field("long"), "amount": Field("decimal", unit="dollars"), "status": Field("string", values=frozenset({"new", "paid"})), "customer_id": Field("long")}
CHANGES = {"add an optional column": V1 | {"channel": Field("string", required=False)},
           "rename customer_id to buyer_id": {k: v for k, v in V1.items() if k != "customer_id"} | {"buyer_id": Field("long")},
           "amount now in cents": V1 | {"amount": Field("decimal", unit="cents")},
           "status gets the value refunded": V1 | {"status": Field("string", values=frozenset({"new", "paid", "refunded"}))},
           "customer_id may be empty": V1 | {"customer_id": Field("long", required=False)},
           "order_id becomes text": V1 | {"order_id": Field("string")}}


def results():
    order = {"breaking": 0, "warn": 1, "ok": 2}
    return [[what, names_and_types(V1, new), min((c[0] for c in compare(V1, new)), key=order.get)] for what, new in CHANGES.items()]


def main():
    out = Path(__file__).parents[2] / "evidence" / "PY-20"; out.mkdir(exist_ok=True)
    (out / "tables.json").write_text(json.dumps({"environment": {"classification": "EXECUTED"},
        "PY-20:changes": {"cols": ["change by the producer", "gate on names and types", "gate on the contract"], "rows": results()}}, indent=1) + "\n")
    print(*results(), sep="\n")


if __name__ == "__main__": main()
