"""PY-09: business days, clock changes and money."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo


def day_bounds_utc(day: date, zone: str) -> tuple[datetime, datetime]:
    """[start, end) of a local calendar day, in UTC. The day may last 23, 24 or 25 hours."""
    tz = ZoneInfo(zone)
    start = datetime.combine(day, time(), tzinfo=tz)
    end = datetime.combine(day + timedelta(days=1), time(), tzinfo=tz)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def local_to_utc(naive: datetime, zone: str) -> datetime:
    """Refuse a local time that never existed or that existed twice, instead of guessing."""
    tz = ZoneInfo(zone)
    first, second = naive.replace(tzinfo=tz, fold=0), naive.replace(tzinfo=tz, fold=1)
    if first.utcoffset() != second.utcoffset():
        exists = first.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None) == naive
        raise ValueError(f"{naive} is {'ambiguous' if exists else 'not a valid time'} in {zone}")
    return first.astimezone(timezone.utc)


def allocate(total: Decimal, weights: list[int], unit: Decimal = Decimal("0.01")) -> list[Decimal]:
    """Split money so that the parts always add up to the total (largest remainder; ties go to the first)."""
    units = int((total / unit).to_integral_exact())
    if units * unit != total:
        raise ValueError(f"{total} has more precision than {unit}")
    whole = sum(weights)
    shares = [divmod(units * w, whole) for w in weights]
    missing = units - sum(q for q, _ in shares)
    order = sorted(range(len(weights)), key=lambda i: (-shares[i][1], i))
    extra = set(order[:missing])
    return [(q + (i in extra)) * unit for i, (q, _) in enumerate(shares)]


def tax(amount: Decimal, rate: Decimal) -> Decimal:
    """The rounding rule is a business decision, so it is written down and not left to a default."""
    return (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
