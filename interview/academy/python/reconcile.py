"""PY-LAB-05: layered reconciliation. Each layer catches what the one above cannot see."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Mapping, Sequence


@dataclass(frozen=True)
class Finding:
    check: str
    key: str
    detail: str


Row = Mapping[str, object]


def reconcile(src: Sequence[Row], tgt: Sequence[Row], *, key: str, amount: str, required: Sequence[str],
              schema: Mapping[str, type], watermark: datetime, now: datetime, max_lag: timedelta) -> list[Finding]:
    out: list[Finding] = []
    if len(src) != len(tgt):
        out.append(Finding("ROW_COUNT", "*", f"{len(src)} vs {len(tgt)}"))
    ts, tt = sum((r[amount] for r in src), Decimal(0)), sum((r[amount] for r in tgt), Decimal(0))
    if ts != tt:
        out.append(Finding("GRAND_TOTAL", "*", f"{ts} vs {tt}"))
    out += [Finding("DUPLICATE_KEY", str(k), f"{n} rows") for k, n in sorted(Counter(r[key] for r in tgt).items()) if n > 1]
    s, t = {r[key]: r for r in src}, {r[key]: r for r in tgt}
    out += [Finding("MISSING_IN_TARGET", str(k), str(s[k][amount])) for k in sorted(s.keys() - t.keys())]
    out += [Finding("UNEXPECTED_IN_TARGET", str(k), str(t[k][amount])) for k in sorted(t.keys() - s.keys())]
    out += [Finding("AMOUNT_DIFF", str(k), f"{s[k][amount]} vs {t[k][amount]}") for k in sorted(s.keys() & t.keys()) if s[k][amount] != t[k][amount]]
    for r in tgt:
        out += [Finding("INCOMPLETE", str(r[key]), c) for c in required if r.get(c) is None]
        out += [Finding("SCHEMA", str(r[key]), c) for c, ty in schema.items() if r.get(c) is not None and not isinstance(r[c], ty)]
        if isinstance(r.get("refunded"), Decimal) and r["refunded"] > r[amount]:
            out.append(Finding("INVARIANT_REFUND_GT_SALE", str(r[key]), f"{r['refunded']} > {r[amount]}"))
    if now - watermark > max_lag:
        out.append(Finding("STALE", "*", str(now - watermark)))
    return out
