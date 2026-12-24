---
id: PY-09
title: Time and money: the 23-hour day and the missing cent
area: Production Python
minutes: 40
visual: py09
labs: python/topics/timemoney.py, python/tests/test_topics.py
evidence: EXECUTED (CPython, pytest; 300 random allocations; every day of 2026)
summary: A business day is not 24 hours, some local times never happen, and three thirds of $100 are not $100.
---
## Candidate
A shop in New York reports sales per local day. Timestamps are stored in UTC.

1. Write a function that returns the start and end of a local day in UTC. What does it return for 8 March 2026?
2. A source sends local times without a zone, such as `2026-11-01 01:30`. Convert to UTC.
3. Split a $100.00 discount equally over three order lines.

## Learn
### Three different things called "time"
| Kind | Example | Store as |
|---|---|---|
| An instant | A payment happened | UTC timestamp |
| A local date | Birthday, business day | `date`, without a zone |
| A future local event | Meeting at 09:00 in Paris next June | Local time **and** zone name; the rules may change |

An offset such as `-05:00` isn't a zone. New York uses `-05:00` in winter and `-04:00` in summer. Only the name `America/New_York` knows when it changes.

### Two bad hours a year
- In spring, clocks jump from 02:00 to 03:00. Local times between them **don't exist**.
- In autumn, 01:00 to 02:00 happens **twice**. `01:30` alone is ambiguous. Python marks the second one with `fold=1`.

### Money isn't a float
A binary float can't represent 0.10 exactly. `0.1 + 0.2 == 0.3` is false. Use `Decimal`, or integer cents. Create decimals from strings, since `Decimal(0.1)` copies the float's error.

`round` has a second surprise: Python rounds halves to the even digit, so `round(Decimal("0.125"), 2)` is `0.12`. That's a valid rule, but perhaps not your tax office's.

## Trap
`start + timedelta(hours=24)` for the end of the day. On 8 March 2026 it's one hour too late, so the first hour of 9 March is counted twice. In November it's one hour too early, and an hour of sales belongs to no day.

The total for the year can still look right, because one error hides the other.

## Solution
**Day bounds.** Build both midnights in the local zone, then convert:

{{py:python/topics/timemoney.py:day_bounds_utc}}

For 8 March 2026 it returns 05:00 UTC to 04:00 UTC the next day: **23 hours**. The test covers every day of the year: each day ends exactly where the next begins.

Use `>= start and < end`. With `between ... and 23:59:59`, the last second is lost.

**Local times without a zone.** Don't guess:

{{py:python/topics/timemoney.py:local_to_utc}}

`2026-11-01 01:30` is refused as ambiguous. Then decide with the source: ask for the offset, or agree on a rule and record that it was applied.

**The discount.** Rounding each third gives 33.33 three times, and a cent is missing. Give out the remaining cents deliberately:

{{py:python/topics/timemoney.py:allocate}}

$100 becomes 33.34, 33.33 and 33.33. Over 300 random splits, including refunds, the parts always add up. Ties go to the first line, so a rerun gives the same result.

### 60–90 second answer
"I build local midnight today and tomorrow with the zone name, and convert both to UTC. I never add 24 hours, because the eighth of March has 23. I filter from start inclusive to end exclusive. For local times without a zone, 01:30 on the first of November happened twice, so I reject it or use a rule agreed with the source, and record it. For money I use Decimal or integer cents. Splitting 100 by three leaves a cent, so I allocate the remainder by a fixed rule and test that the parts equal the total."

## Followups
1. Q: Which date does a sale at 00:30 local time belong to, if the shop closes at 02:00?
   A: Perhaps the previous day. "Business day" is a definition owned by Finance. I'd store the instant and derive the business date with a named rule, so it can be recalculated.
2. Q: How do you compare hourly sales on the day the clock changes?
   A: The missing hour isn't zero sales; it doesn't exist. In autumn, one hour holds two hours of sales. I'd group by UTC hour, label with local time and offset, and mark the day.
3. Q: How do you join an order in euros to a rate table?
   A: By currency and an agreed rate date: order, settlement or month end. Store the rate and its date with the converted amount. Rates for weekends are missing, so carry the last one forward and record that.
4. Q: Is it better to round per line or on the total?
   A: They can differ by several cents. Tax rules often prescribe one. Choose once, use it everywhere and reconcile against that rule; otherwise two correct systems never match.
5. Q: Your day calculation in Spark gives other results than Python. Why?
   A: Spark uses `spark.sql.session.timeZone` for casts and dates. If it's UTC on the cluster and local on a laptop, the same query moves sales between days. Set it explicitly and convert with `from_utc_timestamp`, or define the date once, upstream.
6. Q: A government changes the time zone rules. What breaks?
   A: Instants in UTC stay right. Local representations need new zone data, so update the `tzdata` package in every environment. Future events stored only in UTC are now wrong, which is why I'd store local time and zone for those.

## Cards
- Q: [Trap] Why is start + 24 hours wrong for the end of a local day? | A: Days with a clock change last 23 or 25 hours. Compute the next local midnight and convert it.
- Q: [Definition] Offset or zone name: which do you store for future events? | A: The zone name with local time. An offset doesn't know when the rules change.
- Q: [Correctness] 2026-11-01 01:30 in New York: which instant is it? | A: Unknown. It occurs twice. Ask for the offset, or apply an agreed, recorded rule.
- Q: [Trap] What's wrong with Decimal(0.1)? | A: It copies the float's binary error. Use Decimal("0.1").
- Q: [Code] Split $100.00 into three. | A: 33.34, 33.33, 33.33. Work in cents and give out the remainder by a fixed rule, so the parts equal the total.
- Q: [Definition] What does Python do with round(Decimal("0.125"), 2)? | A: 0.12. Halves go to the even digit. Name the rounding rule if the business needs another.
- Q: [Trap] BETWEEN day AND day 23:59:59: what's lost? | A: The last second's fraction. Use >= start and < next start.
- Q: [Diagnosis] The same Spark query gives different daily totals on two clusters. | A: The session time zones differ. Set spark.sql.session.timeZone explicitly.
- Q: [Scenario] An hourly chart shows zero sales at 02:00 one day in March. Outage? | A: Perhaps not. That local hour may not exist because of the clock change.
- Q: [Trade-off] Round per line or on the total? | A: They can differ by cents. Follow the tax rule and use one method everywhere.

## References
- [Python: zoneinfo](https://docs.python.org/3/library/zoneinfo.html)
- [Python: decimal](https://docs.python.org/3/library/decimal.html)
- [PEP 495: local time disambiguation](https://peps.python.org/pep-0495/)
