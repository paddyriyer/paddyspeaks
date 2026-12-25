"""PY-12: type hints don't check anything while the program runs. Check once, at the border."""
from dataclasses import dataclass, fields
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal, get_args
from evidence import write

Status = Literal["new", "paid", "sent"]


@dataclass
class LooseOrder:
    order_id: int
    amount: Decimal
    status: Status


@dataclass(frozen=True, slots=True, kw_only=True)
class Order:
    order_id: int
    amount: Decimal
    status: Status
    created: datetime

    def __post_init__(self):
        if self.amount < 0: raise ValueError("amount is negative")
        if self.status not in get_args(Status): raise ValueError(f"unknown status {self.status!r}")
        if self.created.tzinfo is None: raise ValueError("created has no time zone")

    @classmethod
    def parse(cls, raw: dict) -> "Order":
        """The only way in from outside. Unknown fields are reported, not dropped silently."""
        names = {f.name for f in fields(cls)}
        if missing := names - raw.keys(): raise ValueError(f"missing: {', '.join(sorted(missing))}")
        if extra := raw.keys() - names: raise ValueError(f"unknown field: {', '.join(sorted(extra))}")
        if isinstance(raw["amount"], float): raise ValueError("amount came as a float")
        try: amount = Decimal(raw["amount"])
        except (InvalidOperation, TypeError) as e: raise ValueError(f"amount {raw['amount']!r}") from e
        if not amount.is_finite(): raise ValueError(f"amount {raw['amount']!r}")
        return cls(order_id=int(raw["order_id"]), amount=amount, status=raw["status"], created=datetime.fromisoformat(raw["created"]))


GOOD = {"order_id": "7", "amount": "12.50", "status": "paid", "created": "2026-03-01T10:00:00+00:00"}
BAD = [("good row", {}), ("amount as text 'NaN'", {"amount": "NaN"}), ("negative amount", {"amount": "-1"}), ("status 'payed'", {"status": "payed"}), ("no time zone", {"created": "2026-03-01T10:00:00"}), ("new field", {"channel": "web"})]


def loose(raw):
    o = LooseOrder(raw["order_id"], raw["amount"], raw["status"]); return f"accepted, amount is {type(o.amount).__name__}"


def strict(raw):
    try: Order.parse(raw); return "accepted"
    except ValueError as e: return f"rejected: {e}"


def main(): write("PY-12", rows=(["input", "dataclass with type hints only", "Order.parse"], [[n, loose(GOOD | c), strict(GOOD | c)] for n, c in BAD]))


if __name__ == "__main__": main()
