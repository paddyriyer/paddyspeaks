---
id: SQL-22
title: Sets: who has done all the required courses?
area: Analytical SQL
minutes: 40
visual: sql22
labs: sql/66_sql_sets.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Finding people who did all of it is harder than finding those who did some. And EXCEPT says that two different tables are equal.
---
## Candidate
`done(person, course)` lists completed courses. Some rows appear twice. `required(role, course)` says that an analyst needs `sql` and `python`.

1. Who has done **all** the required courses for an analyst?
2. Who has done exactly those and nothing else?
3. Two tables should be equal after a migration. A colleague checks with `except` in both directions and gets 0 rows. Are they equal?

## Learn
### Set operations
| Operation | Returns | Duplicates |
|---|---|---|
| `union` | in A or B | removed |
| `intersect` | in both | removed |
| `except` | in A, not in B | removed |
| `… all` | the same | **counted** |

They compare whole rows, by position and not by name. And here NULL is equal to NULL, unlike with `=`.

### Relational division
"All of them" is called **division**: persons ÷ required courses. SQL has no word for it. There are two ways to write it:
- **Count:** the number of different required courses that someone has done equals the number of required ones.
- **Double negation:** there's no required course that they haven't done.

## Trap
**"In the list"** means *one of them*:

{{table:66_sql_sets:wrong_in}}

Ben has done `sql`, but not `python`.

**Counting rows** goes wrong as soon as there are duplicates. Ben has `sql` in there twice:

{{table:66_sql_sets:wrong_count}}

2 rows, 2 required courses, passed. In an access system, he'd have rights that he shouldn't have.

## Solution
**Count different courses:**

{{sql:66_sql_sets:division_count}}

{{table:66_sql_sets:division_count}}

**Or with double negation:**

{{sql:66_sql_sets:division_not_exists}}

Same result. The two differ if **nothing is required**, as for the role "guest":

{{table:66_sql_sets:empty_requirement}}

By logic, everybody fulfils an empty list. The count version finds nobody, because the join has no rows. Which one is right is a question for the business. For access rights, I'd want "nobody", and an alert that a role has no requirements.

**Exactly those:** all required, and no other. Ada has also done `spark`, so only Cy remains:

{{table:66_sql_sets:exact_division}}

**Comparing two tables:**

{{table:66_sql_sets:wrong_except}}

`except` removes duplicates before it compares. In table a, (2, 20) is there twice, and in b, (3, 30) is. With `all`, every row counts:

{{sql:66_sql_sets:except_all}}

{{table:66_sql_sets:except_all}}

The number of rows is the same in both tables, too. So a count wouldn't have found it either.

### Physical cost
Each of these is a shuffle by the whole row, or by the key. For large tables, first compare count and sums per day, then only the days that differ, row by row (SQL-24). `not exists` becomes an anti join, which is efficient. The double one can be expensive for many persons and many courses; the count is usually faster.

### 60–90 second answer
"IN only means that somebody has done one of them. For all, I'd join with the required courses, group by person, and compare the number of distinct courses with the number required. Distinct matters: Ben has the same course twice, and would pass otherwise. The other way is double not exists: no required course that they haven't done. They differ for an empty list, so I'd ask what should happen there. For the migration: except removes duplicates first, so tables with different duplicates look equal. I'd use except all in both directions. For big tables, I'd first compare counts and sums per day."

## Followups
1. Q: Does `except` find a difference where one side has NULL?
   A: Yes, and correctly: set operations treat NULL as equal to NULL. A join on `a.amount = b.amount` would report such rows as different, or lose them. That's a good reason to use set operations for comparing.
2. Q: "Customers who bought all products of a category", with 50 million customers.
   A: The count version. First, reduce to distinct pairs of customer and product, then count per customer, one shuffle by customer. Filter early for customers with at least that many purchases. And ask if products that were added yesterday count.
3. Q: Which pairs of products are bought together most often?
   A: Join the order lines with themselves on the order, with `a.product < b.product`, so that each pair appears once and never with itself. Orders with 1,000 lines produce half a million pairs, so exclude or treat them separately.
4. Q: `union` or `union all`, as a habit?
   A: `union all`. It's cheaper and changes nothing. `union` removes duplicates, also real ones: two sales of the same product for the same price are two sales. If I use `union`, I want to be able to say why.
5. Q: The columns of the second table are in another order. What does `union all` do?
   A: It combines by position. If the types fit, the first name and the last name are mixed up without an error. Write the columns explicitly, or use `union all by name`, where the engine has it.
6. Q: How do you find rows that are in A but not in B by key, and also show the changed columns?
   A: With a full outer join on the key: only left, only right, and both with a difference. Compare each column with `is distinct from`, so that NULL is handled correctly. This gives one row per key, with old and new value.

## Cards
- Q: [Definition] What is relational division? | A: Finding those who have a match for all rows of a list, not only one.
- Q: [Pattern] "Has done all required courses" with a count? | A: Join, group by person, having count(distinct course) = number required.
- Q: [Trap] Why is count(*) wrong in a division? | A: A duplicate row counts as a second course.
- Q: [Pattern] Division with double negation? | A: No required course exists for which no completed row exists.
- Q: [Edge case] Nothing is required. What do the two versions return? | A: Double not exists returns everybody, the count returns nobody.
- Q: [Trap] except in both directions returns 0 rows. Are the tables equal? | A: Not necessarily. Duplicates were removed first. Use except all.
- Q: [Semantics] NULL in set operations? | A: NULL counts as equal to NULL.
- Q: [Rule] union or union all by default? | A: union all. union also removes real repeated rows.
- Q: [Trap] How does union all match columns? | A: By position, not by name.
- Q: [Technique] How do you compare two columns that may be NULL? | A: a is distinct from b.

## References
- [PostgreSQL: combining queries](https://www.postgresql.org/docs/current/queries-union.html)
- [DuckDB: set operations](https://duckdb.org/docs/stable/sql/query_syntax/setops)
- [Relational algebra: division (Wikipedia)](https://en.wikipedia.org/wiki/Relational_algebra#Division_(%C3%B7))
