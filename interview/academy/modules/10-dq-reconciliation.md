---
id: SQL-24
title: Reconciliation when the totals already match
area: Data quality
minutes: 40
visual: sql24
labs: sql/05_financial_reconciliation.sql, python/reconcile.py, python/validate.py
evidence: EXECUTED on DuckDB and CPython
summary: Matching totals can hide errors that cancel out. Compare keys, classify breaks, and age them.
---
## Candidate
Payments total **$315.00**. The processor's settlement file also totals **$315.00**. Finance is ready to sign off.

`payment(order_id, currency, amount)` and `settlement(settlement_id, order_id, currency, amount)`. One order can settle in several parts.

Would you sign? Write the query that decides.

## Learn
### A ladder of evidence
| Check | Catches | Blind to |
|---|---|---|
| Row counts | Truncated loads | One lost plus one duplicated |
| Grand total | Missing value | Errors that offset each other |
| Totals per day and currency | Offsets across groups | Offsets inside a group |
| **Key-level full join** | Missing, extra and different amounts | Both sides wrong in the same way |
| Business invariants | Refund above sale, captured above authorised | Rules nobody wrote down |
| Independent source (bank statement) | Shared upstream error | Little, but slow and coarse |

Each level is cheap insurance for the one above. The bottom two are what auditors care about.

### What the totals hid
| Order | Payment | Settlement | Class | Difference |
|---|---:|---:|---|---:|
| O1 | 100 | 100 | matched | 0 |
| O2 | 80 | 85 | AMOUNT_MISMATCH | −5 |
| O3 | 70 | 65 | AMOUNT_MISMATCH | +5 |
| O4 | 25 | (none) | MISSING_IN_SETTLEMENT | +25 |
| O5 | (none) | 25 | MISSING_IN_PAYMENT | −25 |
| O6 | 40 | 20 + 20 | matched after grouping | 0 |

Net difference **$0**. Gross difference **$60** across four orders. Report both; the net figure alone is how problems survive for quarters.

## Trap
Joining `payment` to `settlement` directly. O6 has two settlement rows, so its payment doubles, and an inner join hides O4 and O5: precisely the two breaks that matter most.

## Solution
```sql
with p as (select order_id, currency, sum(amount) amt from payment group by 1, 2),
     s as (select order_id, currency, sum(amount) amt from settlement group by 1, 2)
select coalesce(p.order_id, s.order_id) order_id,
       case when s.order_id is null then 'MISSING_IN_SETTLEMENT'
            when p.order_id is null then 'MISSING_IN_PAYMENT'
            else 'AMOUNT_MISMATCH' end reason,
       coalesce(p.amt, 0) - coalesce(s.amt, 0) diff
from p full join s on p.order_id = s.order_id and p.currency = s.currency
where p.amt is distinct from s.amt;
```
`IS DISTINCT FROM` treats NULL as a value. With `<>`, the two missing orders evaluate to NULL and drop out of the exceptions report.

### A break has a life
Open → explained (timing, fee, FX) → corrected, or written off by a named person. Give each an owner, an age and a value. A processor that settles in two days makes yesterday's missing settlements *expected*; the same break at ten days is an incident. The alert belongs on age and value, not on existence.

### 60–90 second answer
"I wouldn't sign on equal totals. They show only that the errors add up to zero. I'd bring both sides to order and currency, because settlements can be split, then full join and classify: missing on either side, or a different amount. Here the net is zero but the gross is $60 over four orders, including one payment never settled and one settlement we can't explain. Then I separate timing from real breaks by age, and give each an owner. For the pipeline I'd run this before publishing, block on breaks above an agreed threshold, and show the net, gross and oldest open item next to the finance dashboard."

## Followups
1. Q: Key-level comparison on 2 billion rows is expensive. What do you do?
   A: Hash each row, sum the hashes per bucket on both sides, compare the buckets and go into only those that differ. I partition by business date so closed days aren't recomputed. A plain XOR can cancel duplicates in pairs, so I add a count.
2. Q: Totals and keys all match, and the CFO still says revenue is wrong.
   A: Then both sides probably share the error: a wrong FX rate, tax included, a missing store upstream of both. I need an independent source and the metric definition, not another comparison of the same data.
3. Q: Do you allow a tolerance?
   A: For FX rounding, per row and with a limit on the aggregate, agreed with Finance. Otherwise ten million half-cent differences pass individually and add up to $50,000.
4. Q: A quality check fails at 05:50 and the deadline is 06:00.
   A: Follow what was agreed beforehand. For finance: keep yesterday's certified numbers, labelled with their date, rather than publish known-wrong ones. For an operational view: publish with a visible warning. Deciding that at 05:50 is the actual failure.
5. Q: Who watches the checks?
   A: Seed a known break and confirm it's caught, alert if a check reports zero rows examined, and track how often each one fires. A check that never fires may be broken.

## Cards
- Q: [Trap] Source and target totals are equal. What have you proven? | A: Only that the differences sum to zero. Missing, extra and wrong amounts may offset.
- Q: [Code] WHERE p.amt <> s.amt after a full join: what is lost? | A: Every row missing on one side, since comparing with NULL gives NULL. Use IS DISTINCT FROM.
- Q: [Definition] Net versus gross difference? | A: Net is the signed sum, gross is the sum of absolute values. Large gross with zero net means offsetting errors.
- Q: [Trap] Counts match, but one key is missing. How? | A: Another key is duplicated. Test uniqueness and anti-join in both directions.
- Q: [Scenario] A payment has no settlement one day later. Incident? | A: Not if the processor normally takes two days. Classify by age against the expected lag.
- Q: [Performance] Compare two billion-row tables cheaply. | A: Per-bucket counts and hash sums, then row-level comparison only in buckets that differ.
- Q: [Trade-off] Why do per-row tolerances need an aggregate limit? | A: Small one-directional differences accumulate. Each passes; the sum is material.
- Q: [Architecture] Where should the quality gate sit? | A: Between writing and publishing: write to a staging version, validate, then swap or tag it as current.
- Q: [Trap] Why group settlements before joining? | A: Split settlements are many rows per order. A direct join repeats the payment amount.
- Q: [Recovery] A gate has been silent for a year. Reassuring? | A: Not by itself. Inject a known failure; confirm it examines rows and fires.

## References
- [PostgreSQL: IS DISTINCT FROM](https://www.postgresql.org/docs/current/functions-comparison.html)
- [Spark SQL: NULL semantics](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html)
- [Google SRE workbook: data processing pipelines](https://sre.google/workbook/data-processing/)
