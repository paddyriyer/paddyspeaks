---
id: DM-06
title: Date roles, order numbers and flags: the small dimensions
area: Dimensional modeling
minutes: 45
visual: dm06
labs: sql/34_dm_dates_flags.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: One date table in two roles, a number that needs no table, flags that need one, and a fiscal calendar that changes.
---
## Candidate
An order has an order date and a ship date. The March report has shown three different totals in one week: **320**, **300** and **200**. Each came from the same four orders:

| Order | Ordered | Shipped | Amount |
|---|---|---|---:|
| N1 | 27 February | 2 March | 100 |
| N2 | 5 March | 6 March | 200 |
| N3 | 30 March | not yet | 50 |
| N4 | 31 March | 2 April | 70 |

Which number is right? The source also has an order number, `gift`, `express` and `channel`. Where does each belong? And Finance will move the start of its fiscal year from January to March.

## Learn
### Role-playing dimensions
There's one date table, used in several **roles**. In SQL each role is a separate join with its own alias: `order_date`, `ship_date`. Give the columns different names too, or a report ends up with two columns called "month".

### Degenerate dimension
An order number identifies, but describes nothing. A table for it would have as many rows as the fact and one column. Keep the number in the fact, with no table behind it.

### Junk dimension
Three small flags could be three columns in the fact, three tiny tables, or **one** table with each combination that occurs. The last is called a junk dimension. The fact holds one small key, and new flags don't widen it.

### A row for "not yet"
N3 hasn't shipped. If its ship date key is NULL, an inner join drops it. Point it to a special row instead, named "not yet".

## Trap
{{table:34_dm_dates_flags:wrong_one_date}}

- **200:** one date table was joined to both keys. Only orders placed **and** shipped in March are left.
- **370:** "all orders", but joined on the ship date. The order that hasn't shipped has disappeared. No date filter was used at all.

Both queries run without an error.

## Solution
**1. Two roles, two columns:**

{{sql:34_dm_dates_flags:roles}}

{{table:34_dm_dates_flags:roles}}

So 320 is **ordered** in March and 300 is **shipped** in March. Both are right. The error was calling both "March sales". Ask Finance when a sale counts, make that the default, and name the other one.

**2. Flags in one small table:**

{{table:34_dm_dates_flags:junk}}

Only combinations that occur are stored. {{cell:34_dm_dates_flags:degenerate:0:2}} rows here, and in a big shop with ten flags perhaps a few hundred. An order table would have had one row per order.

**3. The fiscal calendar is data.** Both calendars are columns of the date table:

{{table:34_dm_dates_flags:fiscal}}

February moves from Q1 to Q4. No fact row changes. Keep the old columns, since old reports must stay reproducible.

### The model
| Table | One row is | Notes |
|---|---|---|
| `fact_order` | one order | `order_date_key`, `ship_date_key`, `flags_key`, `order_number` |
| `dim_date` | one day, and one row "not yet" | calendar and both fiscal calendars |
| `dim_order_flags` | one combination of flags that occurs | gift, express, channel |

`dim_date` to `fact_order` is one to many, **twice**.

**Lineage:** order system → keys looked up at load, NULL date → "not yet" → report picks a role by name.

### 60–90 second answer
"320 is ordered in March, and 300 is shipped in March. Both are correct, with different names. 200 is wrong: one date table was joined on both keys, so only orders with both dates in March were left. The date dimension plays two roles, so it's joined twice, and each role gets its own column names. An unshipped order points to a 'not yet' row, so no join can lose it. The order number stays in the fact as a degenerate dimension. The flags go into one junk dimension with the combinations that occur. The new fiscal year is two more columns in the date table; no fact changes."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| A third date, delivered | A third join | One more key and one more role; no new table |
| Customers in several time zones | "March" depends on the zone | Store the instant in UTC and the local date as well; agree which one reports use |
| A new flag | A combination key per row changes | Add a column to the junk table; old rows get "unknown" |
| Order header gets ten more attributes | The order number now describes something | Now an order dimension, or a fact at order grain, is justified |

## Followups
1. Q: In Power BI only one relationship between two tables can be active. How do you handle two roles?
   A: Either load the date table twice, as Order Date and Ship Date, which is easy for users to understand. Or keep one table with one active relationship, and write measures that switch to the other with `USERELATIONSHIP`. I'd use two tables if users build their own reports.
2. Q: Why use a number such as 20260305 as the date key and not a date?
   A: Tradition, and the special rows: "not yet" and "unknown" need keys. A real date column works as well in modern engines, and it lets them skip files directly. I'd store the date in the fact in any case.
3. Q: Is a junk dimension worth it in a columnar database?
   A: Less than before. Low-cardinality columns in the fact compress to almost nothing. It still helps when there are many flags, or when users should find them in one place. I'd start with columns in the fact and not argue about it.
4. Q: Could you create all combinations of flags in advance?
   A: With three yes/no flags, that's 8 rows, fine. With ten flags of four values each, it's over a million, and most never occur. Insert a combination when it's first seen.
5. Q: Two fiscal calendars in one report. How do you compare the first quarter with last year's?
   A: Choose one calendar for both years, normally the new one, and restate last year with it. Say so in the title. Comparing the old Q1 with the new Q1 compares different months.
6. Q: What goes wrong if "not yet" is stored as 9999-12-31?
   A: Averages. A lag of ship date minus order date gives almost eight thousand years. With a special key and a NULL date, the lag is NULL, and averages ignore it.

## Cards
- Q: [Definition] What is a role-playing dimension? | A: One dimension table used several times by the same fact, for example date as order date and as ship date. Each role is its own join.
- Q: [Trap] One date table is joined to both the order key and the ship key. What's left? | A: Only orders where both dates meet the filter.
- Q: [Definition] What is a degenerate dimension? | A: An identifier such as an order number, kept in the fact without a table of its own.
- Q: [Definition] What is a junk dimension? | A: One small table with the combinations of several unrelated flags. The fact holds one key.
- Q: [Trap] An order hasn't shipped, and its ship date key is NULL. What can happen? | A: An inner join to the date table drops it. Point it to a "not yet" row.
- Q: [Scenario] Two teams report different March sales, 320 and 300. First question? | A: Which date they use. Ordered and shipped are different measures.
- Q: [Architecture] Finance moves the start of its fiscal year. What changes? | A: Columns in the date dimension. No fact row.
- Q: [Trap] Why is 9999-12-31 a bad value for "not shipped yet"? | A: It ruins every average of days between two dates.
- Q: [Tool] How do you use an inactive date relationship in a DAX measure? | A: With USERELATIONSHIP inside CALCULATE.
- Q: [Trade-off] When are flags fine as columns in the fact? | A: Nearly always in a columnar store: few distinct values compress very well.

## References
- [Kimball Group: role-playing dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/role-playing-dimension/)
- [Kimball Group: junk dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/junk-dimension/)
- [Kimball Group: degenerate dimensions](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/degenerate-dimension/)
- [Microsoft: active and inactive relationships](https://learn.microsoft.com/en-us/power-bi/guidance/relationships-active-inactive)
