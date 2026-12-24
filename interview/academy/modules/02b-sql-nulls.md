---
id: SQL-02
title: NULL logic: the query that returns nothing and reports no error
area: Analytical SQL
minutes: 35
visual: sql02
labs: sql/08_nulls_logic.sql
evidence: EXECUTED on DuckDB
summary: One NULL empties a NOT IN. A WHERE undoes a LEFT JOIN. Know when each clause runs and what unknown does to it.
---
## Candidate
`customer(customer_id, region)` has four customers: 1 and 4 in West, 2 in East, 3 with no region.

`orders(order_id, customer_id, status, discount)` has four orders. Customer 1 has a paid and a cancelled order, customer 3 has a paid one, and one paid order has no customer at all.

1. Marketing wants customers who never ordered. A colleague used `customer_id not in (select customer_id from orders)`, and it returned no rows. Why?
2. Return *every* customer with the number of paid orders, including zero.

## Learn
### Three values, not two
A comparison with NULL is neither true nor false. It's **unknown**.

| Expression | Result |
|---|---|
| `NULL = NULL` | unknown |
| `TRUE OR unknown` | true |
| `FALSE OR unknown` | unknown |
| `FALSE AND unknown` | false |
| `NOT unknown` | unknown |

Each clause treats unknown in its own way:

| Place | Unknown means |
|---|---|
| `WHERE`, `ON`, `HAVING` | Row doesn't qualify |
| `CHECK` constraint | Row is **accepted** |
| `CASE WHEN` | Falls through to the next branch |
| `GROUP BY`, `DISTINCT`, `UNION` | NULLs are treated as equal, in one group |

### Logical order
`FROM` and `JOIN` → `WHERE` → `GROUP BY` → `HAVING` → window functions → `SELECT` → `DISTINCT` → `ORDER BY` → `LIMIT`.

This is the order that defines the *meaning*. The engine may execute in any order that gives the same result. It explains three common facts: `WHERE` can't see a window function, a filter in `WHERE` acts after the outer join has filled in NULLs, and `HAVING` can filter on an aggregate.

### Aggregates skip NULL
{{table:08_nulls_logic:average_two_ways}}

`avg(discount)` answers "when there was a discount, how large?" With `coalesce` it's "what's the average over all orders?" Both are valid. They're different questions.

And a sum over no rows isn't zero:

{{table:08_nulls_logic:empty_sum}}

## Trap
Filtering the right side of a `LEFT JOIN` in `WHERE`:

{{sql:08_nulls_logic:wrong_filter_after_left_join}}

{{table:08_nulls_logic:wrong_filter_after_left_join}}

Customers 2 and 4 vanished. The join kept them with a NULL status, then `NULL = 'paid'` was unknown, and `WHERE` removed them. The `LEFT JOIN` has become an inner join.

## Solution
**Question 1.** `NOT IN` expands to `id <> 1 AND id <> 1 AND id <> 3 AND id <> NULL`. The last comparison is unknown, so the whole condition can be false or unknown, never true. One order without a customer empties the entire result.

{{sql:08_nulls_logic:not_exists}}

{{table:08_nulls_logic:not_exists}}

`NOT EXISTS` asks whether a matching row exists. A NULL never matches, so it does no harm.

**Question 2.** Put the condition in `ON`, where it decides what *matches* and not what *survives*:

{{sql:08_nulls_logic:filter_inside_on}}

{{table:08_nulls_logic:filter_inside_on}}

Note `count(o.order_id)`. `count(*)` would give customers 2 and 4 a count of one, for the row the outer join filled in.

### The quiet one
`where region <> 'West'` returns only customer 2. Customer 3 disappears from both the West list and the "not West" list:

{{table:08_nulls_logic:not_equal_null_safe}}

That's the result with `region is distinct from 'West'`. Splitting a table into X and not-X must cover all rows; check it with counts.

### 60–90 second answer
"The subquery returns a NULL, because one order has no customer. `NOT IN` compares each id with every value, and the comparison with NULL is unknown, so no row can ever be true. It returns nothing, without an error. I'd use `NOT EXISTS`, which only looks for a match. For the second question, I'd left join and put the status condition in the ON clause. In WHERE it would run after the join and remove the customers I want to keep. I count the order id, not star. And I'd ask why an order has no customer, because that's a data problem worth a test of its own."

## Followups
1. Q: Is `NOT EXISTS` also faster than `NOT IN`?
   A: Often. An engine can turn `NOT EXISTS` into a normal anti-join on the key. `NOT IN` on a nullable column must honour the NULL rule. Spark uses a special null-aware anti-join, which it can run well only in the simple single-column broadcast case; otherwise it may need a nested loop. If both columns are declared `NOT NULL`, the difference can disappear.
2. Q: You add `where o.order_id is null` to a left join. Does that violate your rule?
   A: No, it uses the rule on purpose. It keeps only rows without a match, so it's an anti-join. It's safe only if the tested column can't be NULL in a real row, so I use the key.
3. Q: Can two rows with a NULL key be joined?
   A: Not with `=`. `IS NOT DISTINCT FROM`, or `<=>` in Spark, matches NULL with NULL. I'd first ask whether they mean the same thing: two unknown customers are usually not one customer.
4. Q: You replace NULL keys with -1 to keep the rows. What's the risk?
   A: If both sides have -1, they join to each other and multiply. It also makes one hot key. In a star schema, -1 is fine when the dimension has exactly one "Unknown" row and the fact is never joined to another fact on it.
5. Q: How do you stop this kind of error before it reaches a report?
   A: Declare and test `NOT NULL` on keys, compare row counts before and after each join, and check that a split into groups adds up to the total. A query that suddenly returns zero rows should fail a volume check.
6. Q: Does the engine really run WHERE before SELECT?
   A: It must give the same result as if it did, but it's free to reorder. That matters for errors: `where type = 'num' and cast(x as int) > 5` may evaluate the cast first and fail. Use `try_cast` and don't rely on order.

## Cards
- Q: [Trap] A NOT IN subquery returns one NULL. What does the outer query return? | A: No rows. Each comparison with NULL is unknown, so the condition is never true.
- Q: [Code] Every customer with their count of paid orders: where does status = 'paid' go? | A: In the ON clause of the left join. In WHERE it removes customers without a match.
- Q: [Definition] TRUE OR unknown? FALSE AND unknown? | A: True, and false. The known value decides. FALSE OR unknown and TRUE AND unknown stay unknown.
- Q: [Trap] After a left join, count(*) or count(right_key)? | A: The key. count(*) gives 1 for a customer without orders.
- Q: [Code] Which predicate finds region not West, including missing regions? | A: region IS DISTINCT FROM 'West'. With <> the NULL rows are lost.
- Q: [Definition] Does a CHECK constraint reject NULL? | A: No. Unknown passes a CHECK. Add NOT NULL.
- Q: [Correctness] What is SUM over zero rows? | A: NULL, not 0, while COUNT gives 0. Use coalesce only if zero is truly meant.
- Q: [Trade-off] avg(x) or avg(coalesce(x, 0))? | A: The first averages known values, the second all rows. Ask what a missing value means before you choose.
- Q: [Definition] Why can't WHERE filter on row_number()? | A: Window functions are evaluated after WHERE, GROUP BY and HAVING. Use a subquery, or QUALIFY where supported.
- Q: [Performance] Why can NOT IN be slower than NOT EXISTS? | A: On nullable columns the engine must respect the NULL rule, which can prevent a normal hash anti-join.

## References
- [Spark SQL: NULL semantics](https://spark.apache.org/docs/latest/sql-ref-null-semantics.html)
- [PostgreSQL: subquery expressions and NOT IN](https://www.postgresql.org/docs/current/functions-subquery.html)
