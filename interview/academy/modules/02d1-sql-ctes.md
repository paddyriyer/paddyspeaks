---
id: SQL-06
title: CTEs and subqueries: the zero that became a one
area: Analytical SQL
minutes: 40
visual: sql06
labs: sql/60_sql_ctes.sql, postgres/stats.py
evidence: EXECUTED on DuckDB (results) and PostgreSQL 16 (timings)
summary: Turning a correlated subquery into a join makes it about 20 times faster here, and silently wrong if you do it the obvious way.
---
## Candidate
List every customer with the number of **paid** orders. Ben has one open order, Cy has none.

```sql
select name, (select count(*) from orders o
              where o.customer_id = c.id and status = 'paid') as paid_orders
from customer c
```

It's correct and slow. A colleague rewrites it as a join and gets a different result for two customers.

1. Write the join version correctly.
2. Why was the first one slow?
3. Is a CTE (`with …`) calculated once, or each time it's used?

## Learn
### Three kinds of subquery
| Kind | Runs, in principle |
|---|---|
| Not correlated: `(select avg(x) from t)` | once |
| Correlated: refers to the outer row | once per outer row |
| CTE: a name for a subquery | depends on the engine |

"In principle", because many optimizers turn a correlated subquery into a join. DuckDB and Spark always do so, or refuse the query. PostgreSQL does it for `exists` and `in`, but not for a scalar `count`.

### What a CTE is
First of all, it makes a query readable: each step has a name. Whether the result is stored (**materialized**) is a second question:
- **PostgreSQL:** used once, it's merged into the query. Used more than once, it's stored. You can overrule both.
- **Spark:** usually merged in. Identical parts of a plan can be reused.
- **Snowflake, BigQuery:** the engine decides; check the profile.

## Trap
**An inner join** loses everybody without a paid order:

{{table:60_sql_ctes:wrong_inner_join}}

**A left join with `count(*)`** brings them back, with 1 instead of 0:

{{table:60_sql_ctes:wrong_left_join}}

After a left join, a customer without a match still has one row, full of NULLs. `count(*)` counts rows, so it counts that one.

## Solution
{{sql:60_sql_ctes:right_join}}

{{table:60_sql_ctes:right_join}}

Group first, then join, then turn NULL into 0. `count(o.id)` after a plain left join gives the same, since it ignores NULL. I prefer to group first: the join then has one row per customer, and it stays right if a second table is added (SQL-03).

**Why the original was slow,** measured in PostgreSQL without an index on `customer_id`:

{{table:SQL-06:correlated}}

For each customer, the whole orders table is read again. The grouped version reads it once, so 100 times as many customers cost practically the same.

**What a CTE does:**

{{table:SQL-06:cte}}

- Used **once** with a filter: merged in, the planner looks up one customer. When stored, all customers are calculated first, and one is kept.
- Used **twice**: stored, the big table is read once. When merged in, it's read twice.

So "CTEs are slow" and "CTEs are cached" are both wrong. It depends on the use.

### Physical cost
Count how often the big table is read, in the plan or profile. That number explains most surprises with CTEs.

### 60–90 second answer
"The subquery runs per customer, so in PostgreSQL the orders are read again and again. I'd count the paid orders per customer in a CTE, left join it, and turn NULL into zero. The trap is count(*) after a left join: a customer without a match still has one row, so they'd get 1. An inner join would drop them completely. As for CTEs: a CTE is a name, not a cache. PostgreSQL merges it in if it's used once and stores it if it's used more often. Spark usually merges it. I look in the plan at how often the big table is read, and store the result myself if that's needed."

## Followups
1. Q: `exists` or `in`?
   A: For a positive check, they mean the same, and good optimizers treat them alike. For the negative one, use `not exists`: `not in` returns nothing at all if the list contains a NULL (SQL-02).
2. Q: A CTE uses `random()` or `now()` and is used twice. What can happen?
   A: If it's merged in, `random()` can be calculated twice, and both uses see different rows. A sample joined with itself then doesn't fit. Store it in a table first. `now()` is the same within a transaction in PostgreSQL, but check other engines.
3. Q: The query has 14 CTEs. Good or bad?
   A: Readable is good. But if the same CTEs appear in five reports, they should be a table or a dbt model with tests. And for finding errors, I need to be able to run each step on its own.
4. Q: Get the three latest orders per customer without a window.
   A: With a `lateral` join: for each customer, `order by created desc limit 3`. With an index on customer and date and few customers, it's very fast. For all customers, `row_number` in one pass is better. In a warehouse, I'd use the window.
5. Q: How does the average comparison work: customers above the average total?
   A: A CTE with the total per customer, used twice: once for the rows, once for `avg(total)`. This is the average *per customer*. Taking the average of all orders would answer another question. In our data, only Ada is above it.
6. Q: When do you use a temporary table instead of a CTE?
   A: If the step is expensive and used several times, if the planner needs statistics on it, or if I want to look at it. A temp table can be analyzed; a stored CTE usually can't. The price is an extra write.

## Cards
- Q: [Trap] Left join, then count(*). What do customers without orders get? | A: 1, because one row full of NULLs remains. Count a column of the right side.
- Q: [Pattern] Safest way to turn a correlated count into a join? | A: Group in a CTE, left join it, then coalesce to 0.
- Q: [Definition] What is a correlated subquery? | A: One that refers to the outer row, so in principle it runs once per row.
- Q: [Trap] Is a CTE calculated once and cached? | A: Not necessarily. It depends on the engine and on how often it's used.
- Q: [Engine] When does PostgreSQL store a CTE? | A: When it's used more than once, or if you write MATERIALIZED.
- Q: [Diagnosis] How do you see that a CTE is calculated twice? | A: The big table appears twice in the plan.
- Q: [Trap] A CTE with random() is used twice. Risk? | A: It may be calculated twice and give different rows.
- Q: [Correctness] Why prefer not exists to not in? | A: not in returns nothing if the list contains a NULL.
- Q: [Decision] When is a temporary table better than a CTE? | A: When it's expensive and reused, or the planner needs statistics on it.
- Q: [Technique] What does a lateral join do? | A: It runs a subquery per outer row, for example the latest three orders of each customer.

## References
- [PostgreSQL: WITH queries](https://www.postgresql.org/docs/current/queries-with.html)
- [DuckDB: subqueries](https://duckdb.org/docs/stable/sql/expressions/subqueries)
- [Spark: common table expression](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-cte.html)
