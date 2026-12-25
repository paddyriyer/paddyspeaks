---
id: SQL-20
title: Recursive SQL: how many screws does a bike need?
area: Analytical SQL
minutes: 40
visual: sql20
labs: sql/64_sql_recursive.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Walk down a parts list, multiply on the way, and add at the end. UNION instead of UNION ALL loses eight screws.
---
## Candidate
A parts list. One row says: this part contains that part, so many times.

| parent | child | qty |
|---|---|---|
| bike | wheel | 2 |
| bike | frame | 1 |
| wheel | spoke | 30 |
| wheel | screw | 4 |
| frame | screw | 6 |
| frame | tube | 3 |

1. How many of each part do you need for **one bike**?
2. A colleague uses `union` instead of `union all`, "to be safe". What can go wrong?
3. Somebody enters by mistake that a tube contains a frame. What happens, and how do you protect yourself?

## Learn
### How a recursive query works
```sql
with recursive t as (
  first rows              -- the start
  union all
  next rows, from t       -- repeated with the rows of the last round, until none is left
)
```

Each round sees only the rows of the **previous** round. It isn't a loop over single rows: a whole level is handled at once.

### Tree or graph?
| | Each part has | Danger |
|---|---|---|
| Tree | one parent | none |
| Graph without cycles | several parents: the screw | the same part on several paths |
| Graph with cycles | a way back to itself | never ends |

DM-11 stores all pairs of a hierarchy in advance. That's better if it's read often. Recursion is better for changing data and for calculating along the way.

## Trap
Walk down and add up `qty`:

{{table:64_sql_recursive:wrong_no_multiply}}

30 spokes for a bike? It has two wheels. The quantity must be **multiplied** on each level.

## Solution
{{sql:64_sql_recursive:explode}}

{{table:64_sql_recursive:explode}}

The screw is found in two places: 2 × 4 in the wheels, and 1 × 6 in the frame. Multiply along a path, add over the paths:

{{table:64_sql_recursive:steps}}

**`union` or `union all`?** We add a bell with 8 screws. In the wheels, there are also 8:

{{table:64_sql_recursive:union_loses_equal_rows}}

`union` removes equal rows. (screw, 8) from the wheels and (screw, 8) from the bell look the same, so one is gone. With the first data, `union` gave the right result by luck.

**Cycles:** `path` collects the parts on the way. A part that's already in it isn't visited again. For reporting the mistake, mark it instead of hiding it:

{{table:64_sql_recursive:cycle}}

Best of all, check it when the data is entered. A cycle in a parts list is always a mistake. In a network of people or roads, it's normal.

### Physical cost
One join per level. In a distributed engine, that's one shuffle per level, and all rows in between are kept. For deep or very wide graphs, SQL is the wrong tool. Spark supports `with recursive` from version 4 on, with a limit on levels and rows.

### 60–90 second answer
"I start with the direct parts of the bike and join the parts list again and again. On each level, I multiply the quantity with that of the parent. At the end, I add up per part, because a screw appears in the wheels and in the frame: 8 plus 6 is 14. It has to be union all. With union, two paths that give the same part and the same quantity become one row, and screws are missing. Against cycles, I carry the path along and stop at a part that's already in it. I'd report the cycle, since in a parts list it's a data error. If the list is read often and changes rarely, I'd store the exploded result."

## Followups
1. Q: Now with costs: only bought parts have a price. What does a bike cost?
   A: Take only the parts that have no children themselves, multiply needed quantity by price, and add. If a wheel also had a price, I'd have to ask: is it bought or built? Counting both would be double.
2. Q: Which products are affected if the supplier of screws fails?
   A: The same, upwards: start with the screw and join on `child`. This is called *where used*. Here, multiplying isn't needed, and I may remove duplicates in the final result.
3. Q: The list changes over time: from March, a wheel has 32 spokes.
   A: Add `valid_from` and `valid_to`, and filter by the production date on **every** level, in the recursive part too. If you filter only at the end, wrong paths have already been multiplied (DM-14).
4. Q: How deep can it get, and how do you limit it?
   A: Count the level, and stop at a number that can't be right, for example 20. If the limit is reached, fail loudly. A limit that cuts silently gives a wrong quantity. Engines have limits of their own, and each behaves differently.
5. Q: Find the shortest route in a network of flights with SQL.
   A: For small networks: recursion with path and total distance, then the minimum. The number of paths grows explosively, though, because each city can be reached in many ways. For real networks, I'd use a graph library or database with Dijkstra's algorithm.
6. Q: Your engine has no recursion.
   A: If the depth is known and small, write one join per level and combine them. Otherwise a loop outside: a temporary table for the current level, repeated until it stays empty. That's what the engine does inside, too.

## Cards
- Q: [Mechanism] What does each round of a recursive query see? | A: Only the rows of the previous round.
- Q: [Technique] Parts list: what do you do along a path, and what over the paths? | A: Multiply along a path, add over the paths.
- Q: [Trap] Why is UNION wrong in a parts explosion? | A: Two paths with the same part and quantity become one row, and parts are missing.
- Q: [Protection] How do you stop at a cycle? | A: Carry the path, and don't visit a part that's already in it.
- Q: [Data quality] A parts list contains a cycle. Hide it or report it? | A: Report it. It's always a data error there.
- Q: [Definition] What is a "where used" query? | A: The same recursion upwards: which products contain this part?
- Q: [Correctness] The list has validity dates. Where do you filter? | A: On every level, also in the recursive part.
- Q: [Decision] Recursion or stored closure table? | A: Closure for frequent reading, recursion for changing data and for calculating along the way.
- Q: [Cost] What does recursion cost in a distributed engine? | A: One join, usually with a shuffle, per level.
- Q: [Trap] A depth limit is reached. What should the query do? | A: Fail. Cutting silently gives a wrong quantity.

## References
- [PostgreSQL: recursive queries](https://www.postgresql.org/docs/current/queries-with.html#QUERIES-WITH-RECURSIVE)
- [DuckDB: recursive CTEs](https://duckdb.org/docs/stable/sql/query_syntax/with)
- [Spark: common table expression](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-cte.html)
