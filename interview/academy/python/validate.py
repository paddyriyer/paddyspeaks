"""PY-LAB-02: validate raw JSON lines, routing every input to exactly one of accepted / quarantined."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Iterable

CURRENCY_EXPONENT = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
REQUIRED = {"order_id": str, "event_ts": str, "currency": str, "amount": str}
OPTIONAL = {"channel"}


@dataclass(frozen=True)
class Order:
    order_id: str
    event_ts: datetime
    currency: str
    amount: Decimal


@dataclass(frozen=True)
class Reject:
    line_no: int
    reasons: tuple[str, ...]
    raw: str
    raw_sha256: str


def _unique(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key")
    return dict(pairs)


def parse(line: str) -> tuple[Order | None, list[str]]:
    try:
        d = json.loads(line, object_pairs_hook=_unique)
    except ValueError:
        return None, ["INVALID_JSON"]
    if not isinstance(d, dict):
        return None, ["NOT_AN_OBJECT"]
    errs = [f"UNEXPECTED_FIELD:{k}" for k in sorted(d.keys() - REQUIRED.keys() - OPTIONAL)]
    for k, t in REQUIRED.items():
        if d.get(k) is None or d.get(k) == "":
            errs.append(f"MISSING:{k}")
        elif not isinstance(d[k], t):
            errs.append(f"WRONG_TYPE:{k}")  # a JSON number for money has already lost its scale
    if errs:
        return None, errs
    amount = ts = None
    try:
        amount = Decimal(d["amount"])
        if not amount.is_finite():
            errs.append("NONFINITE:amount")
        elif d["currency"] not in CURRENCY_EXPONENT:
            errs.append("UNKNOWN_CURRENCY")
        elif -amount.as_tuple().exponent > CURRENCY_EXPONENT[d["currency"]]:
            errs.append("PRECISION:amount")
    except InvalidOperation:
        errs.append("NOT_DECIMAL:amount")
    try:
        ts = datetime.fromisoformat(d["event_ts"])
        if ts.tzinfo is None:
            errs.append("NAIVE_TIMESTAMP")  # guessing a zone would silently move the business date
    except ValueError:
        errs.append("BAD_TIMESTAMP")
    if errs:
        return None, errs
    return Order(d["order_id"], ts.astimezone(timezone.utc), d["currency"], amount), []


def validate(lines: Iterable[str]) -> tuple[list[Order], list[Reject]]:
    """Fine for one bounded batch (say up to 1e6 lines); stream to files beyond that."""
    good: dict[str, Order] = {}
    bad: list[Reject] = []
    for n, raw in enumerate(lines, 1):
        order, errs = parse(raw)
        if order and order.order_id in good:
            errs = ["DUPLICATE_IDENTICAL" if good[order.order_id] == order else "DUPLICATE_CONFLICT"]
        if errs:
            bad.append(Reject(n, tuple(errs), raw, hashlib.sha256(raw.encode()).hexdigest()))
        else:
            good[order.order_id] = order
    return list(good.values()), bad


def gate(accepted: int, rejected: int, max_reject_rate: float = 0.02) -> None:
    total = accepted + rejected
    if total == 0:
        raise RuntimeError("empty batch: treat as a failure until the source confirms it")
    if rejected / total > max_reject_rate:
        raise RuntimeError(f"reject rate {rejected / total:.1%} exceeds {max_reject_rate:.1%}: stop, do not publish")
