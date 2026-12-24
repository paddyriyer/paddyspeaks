---
id: SQL-03
title: Join fan-out and historical attribution
area: Analytical SQL
minutes: 50
visual: sql03
labs: sql/01_retail_model.sql, sql/02_historical_attribution.sql, sql/03_inventory_semiadditive.sql, sql/04_cdc_latest.sql
evidence: EXECUTED on DuckDB (relational correctness only)
summary: Predict the row count before you run the join; pick the dimension version that was true at the time.
---
## Candidate
`order_line(order_line_id, customer_id, order_date, amount)`, `shipment_line(shipment_id, order_line_id)`, `refund_line(refund_id, order_line_id, refund_amount)`, and `dim_customer(customer_sk, customer_id, region, valid_from, valid_to, is_current)`.

1. Return gross sales, refunds and shipped quantity per order line.
2. Return sales by the customer's region **at the time of the order**, and by the **current** region.

C1 moved from West to East on 2026-03-10 and placed an order that same day. C9 has orders but no dimension row. Both reports must add up to the same company total.

## Learn
### Join multiplicity is arithmetic
For one key value, a join returns *left rows × right rows*. Chain two independent one-to-many joins and the counts multiply:

`rows for a line = max(1, shipments) × max(1, refunds)` with left joins, and `shipments × refunds` with inner joins, so zero of either deletes the line.

Work it out before running anything. If the observed count disagrees with your arithmetic, a key isn't as unique as you believed.

### The actual rows for L1
| order_line | shipment | refund | amount | refund_amount |
|---|---|---|---:|---:|
| L1 | S1 | R1 | 100 | 10 |
| L1 | S1 | R2 | 100 | 10 |
| L1 | S2 | R1 | 100 | 10 |
| L1 | S2 | R2 | 100 | 10 |
| | | **Sum** | **400** | **40** |

True values: 100 and 20.

### Fixes that don't fix it
| Attempt | Why it fails |
|---|---|
| `SUM(DISTINCT amount)` | De-duplicates *values*, not rows. The two real $10 refunds become one. Two different lines that both cost $50 also collapse |
| `SELECT DISTINCT` | All four rows are distinct, since their shipment and refund ids differ |
| `ROW_NUMBER() = 1` per line | Keeps an arbitrary shipment and an arbitrary refund and drops the rest |
| Bigger cluster | Computes the wrong answer sooner |
| Broadcasting the dimension | Changes the join *algorithm*. Every correct algorithm returns the same rows |

### Half-open intervals
Store validity as `[valid_from, valid_to)` and test `d >= valid_from and d < valid_to`. A day then belongs to exactly one version. With `BETWEEN`, the move date matches both versions, and C1's $80 on 10 March is counted twice: West 250 and East 80, against a true total of 275.

### Temporal joins across engines
| Engine | As-of support |
|---|---|
| Spark SQL | No `ASOF JOIN` keyword in open-source SQL that I verified; write the range predicate, always with an equality on the business key, so a shuffle or hash join is possible |
| Snowflake | `ASOF JOIN … MATCH_CONDITION` |
| DuckDB | `ASOF JOIN` |
| BigQuery, Trino | Range predicate or a window function |

Check the current documentation for your version before relying on this table; this row set was not executed here.

## Trap
```sql
select c.region, sum(o.amount)
from order_line o
join dim_customer c
  on c.customer_id = o.customer_id
 and o.order_date between c.valid_from and c.valid_to   -- closed at both ends
group by 1;
```
Two defects that partly hide each other: the boundary day is doubled (+80), and C9's $25 is lost by the inner join.

## Solution
```sql
-- 1. Bring every "many" side to the line grain first
with s as (select order_line_id, sum(qty) qty from shipment_line group by 1),
     r as (select order_line_id, sum(refund_amount) refunded from refund_line group by 1)
select o.order_line_id, o.amount, coalesce(r.refunded, 0) refunded, coalesce(s.qty, 0) shipped
from order_line o
left join s using (order_line_id)
left join r using (order_line_id);

-- 2. Region at the time of the order
select coalesce(c.region, 'Unknown') region, sum(o.amount) sales
from order_line o
left join dim_customer c
  on c.customer_id = o.customer_id
 and o.order_date >= c.valid_from and o.order_date < c.valid_to
group by 1;
```

| Region | At order time | Current |
|---|---:|---:|
| West | 170 | 70 |
| East | 80 | 180 |
| Unknown | 25 | 25 |
| **Total** | **275** | **275** |

The equal totals are the test: attribution may move money between regions but must never create it.

### Assertions to ship with the query
```sql
-- no overlapping versions
select a.customer_id from dim_customer a join dim_customer b
  on a.customer_id = b.customer_id and a.customer_sk < b.customer_sk
 and a.valid_from < b.valid_to and b.valid_from < a.valid_to;
-- the join preserved the grain: these two must be equal
select count(*), count(distinct order_line_id) from joined;
```

### 60–90 second answer
"Before writing the join I check the multiplicity of each side. Shipments and refunds are both many-per-line and unrelated to each other, so joining both gives the product: this line has four rows and $400. I aggregate each to the line grain first, which makes every join one-to-one, and I use left joins because unshipped lines are still sales. For region, I join on the business key plus a half-open date range, so the day of the move belongs to the new version only. Unmatched customers go to Unknown rather than disappearing. Then I prove it: row count equals distinct line count, and both regional reports add up to the same total as the source."

## Followups
1. Q: `COUNT(*)` of the joined set equals the number of order lines. Is there no fan-out?
   A: Not proven. An inner join can drop one line while another line doubles. In our data L1 becomes four rows and L4 one, while three lines vanish: five rows from five lines. I compare count with distinct key count, and check for missing keys.
2. Q: Your overlap check finds nothing, but region totals are still too low.
   A: Then I look for gaps between versions and for missing members. A left join puts both in Unknown, so I'd inspect that bucket. I'd also check type and time zone: a timestamp compared with a date can miss the first day.
3. Q: Two CDC records tie on the ordering timestamp. How do you pick the latest?
   A: Not with that timestamp alone; `ROW_NUMBER` would then be free to return either row. I order by the source's commit position (LSN or binlog offset), then a deterministic rule. If two different payloads share a position, that's a defect to raise, not a tie to break.
4. Q: Why does filtering out deletes before choosing the latest row bring customers back?
   A: The delete was the newest fact. Remove it and the older update wins. Rank first, then drop keys whose winner is a delete.
5. Q: Sum of daily inventory for March is 34 for P1. What does 34 mean?
   A: Unit-days, not units. Inventory is semi-additive: add over warehouses, but take a closing or average value over time. If products have different last snapshot dates, use the last known value per product and location and show how stale it is.
6. Q: The range join on validity is slow in Spark. What do you check?
   A: That there's an equality on customer id; without one Spark can fall back to a nested-loop join. Then whether the dimension is small enough to broadcast. The better fix is upstream: resolve the surrogate key once at load, so every report uses an equality join.

## Cards
- Q: [Scenario] A line has 3 shipments and 0 refunds. How many rows do inner joins to both return? | A: Zero. 3 × 0. The sale disappears, which is harder to notice than duplication.
- Q: [Trap] Why is SUM(DISTINCT amount) wrong even when it returns the right number today? | A: It de-duplicates values. The day two different lines share a price, one of them disappears.
- Q: [Trap] What is wrong with BETWEEN valid_from AND valid_to when versions touch? | A: The boundary date satisfies both versions and is counted twice. Use >= from and < to.
- Q: [Mechanism] Does changing sort-merge to broadcast hash join change the result? | A: No. It changes how matches are found, not which rows match. Fan-out is a data and predicate problem.
- Q: [Diagnosis] Historical-region and current-region totals differ. What does that prove? | A: At least one join drops or duplicates rows. Re-attribution can only move amounts between groups.
- Q: [Code] LEFT JOIN refund r … WHERE r.refund_date >= '2026-01-01'. What happens? | A: The WHERE clause rejects NULLs, so lines with no refund disappear and it acts as an inner join. Put the condition in ON.
- Q: [Mechanism] How does NULL behave in NOT IN (subquery)? | A: If the subquery returns any NULL, no row can evaluate to TRUE, so the result is empty. Use NOT EXISTS.
- Q: [Recovery] A backfill introduced overlapping SCD2 rows. First action? | A: Stop publishing. Detect overlaps, rebuild valid_to from the next valid_from per key, then recompute the affected facts and reconcile totals.
- Q: [Trap] Latest record by arrival time: when is it wrong? | A: When events arrive out of order or are replayed. An older update can overwrite a newer delete. Order by source commit position.
- Q: [Trap] MAX(snapshot_date) across the whole table for current stock: what can go missing? | A: Every product whose own last snapshot is older. Choose the last snapshot per product and location.
- Q: [Follow-up] What single test catches most fan-out? | A: After each join, COUNT(*) = COUNT(DISTINCT grain key), plus an anti-join for lost keys.

## References
- [Spark SQL: JOIN syntax](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-join.html)
- [Snowflake: ASOF JOIN](https://docs.snowflake.com/en/sql-reference/constructs/asof-join)
- [DuckDB: AsOf join](https://duckdb.org/docs/stable/guides/sql_features/asof_join)
- [Red Gate: warehouse design with historical dimensions](https://www.red-gate.com/simple-talk/homepage/clarifying-data-warehouse-design-with-historical-dimensions)
