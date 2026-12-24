"""PY-08: which two records are the same? Run directly to record evidence/PY-08/."""
import hashlib, json, math, os, subprocess, sys
from decimal import Decimal
from pathlib import Path


def stable_id(*parts) -> str:
    """Same parts, same id: on every machine, in every run. JSON keeps the borders between parts and the difference between null and ""."""
    def plain(v):
        if isinstance(v, float): raise TypeError("float has no single text form; use Decimal or str")
        if isinstance(v, Decimal): return {"decimal": format(v.normalize(), "f")}        # 10.0 and 10.00 are one amount
        if v is None or isinstance(v, (str, int, bool)): return v
        raise TypeError(type(v).__name__)
    return hashlib.sha256(json.dumps([plain(p) for p in parts], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def glued_id(*parts) -> str:                                 # wrong: ("AB", "C") and ("A", "BC") are the same text
    return hashlib.sha256("".join(map(str, parts)).encode()).hexdigest()


class Inbox:
    """Accepts each id once. The same id with other content is an error, not a duplicate."""
    def __init__(self): self.seen, self.rows = {}, []

    def accept(self, event_id: str, body: dict) -> str:
        print_ = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        if event_id in self.seen: return "duplicate" if self.seen[event_id] == print_ else "conflict"
        self.seen[event_id] = print_; self.rows.append(body)
        return "new"


def collision_odds(rows: int, bits: int) -> float:
    """Chance that at least two of `rows` random ids are equal."""
    return -math.expm1(-rows * (rows - 1) / 2 / 2 ** bits)


def main():
    run = lambda code: [subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=Path(__file__).parent, env={k: v for k, v in os.environ.items() if k != "PYTHONHASHSEED"}).stdout.strip() for _ in range(3)]
    a, b = run("print(hash('order-1'))"), run("from identity import stable_id; print(stable_id('order-1')[:12])")
    assert len(set(a)) == 3 and len(set(b)) == 1
    odds = [[f"{n:,}", *(f"{collision_odds(n, bits):.2g}" for bits in (32, 64, 128))] for n in (100_000, 10_000_000, 1_000_000_000)]
    out = Path(__file__).parents[2] / "evidence" / "PY-08"; out.mkdir(exist_ok=True)
    (out / "tables.json").write_text(json.dumps({"environment": {"classification": "EXECUTED"},
        "PY-08:runs": {"cols": ["Python started", "hash('order-1')", "stable_id('order-1')"], "rows": [[f"run {i + 1}", x, y + "…"] for i, (x, y) in enumerate(zip(a, b))]},
        "PY-08:odds": {"cols": ["rows", "32 bits", "64 bits", "128 bits"], "rows": odds}}, indent=1) + "\n")
    print(a, b, *odds, sep="\n")


if __name__ == "__main__": main()
