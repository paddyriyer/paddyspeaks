---
id: SQL-21
title: JSON in SQL: two lists, twice the revenue
area: Analytical SQL
minutes: 40
visual: sql21
labs: sql/65_sql_json.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Four events with nested data. Unfolding two lists at once doubles one order and drops the other three.
---
## Candidate
Events arrive as JSON, one document per order:

```json
{"user": {"id": 9007199254740993},
 "items": [{"sku": "A", "qty": 2, "price": 10}, {"sku": "B", "qty": 1, "price": 5}],
 "coupons": ["X", "Y"]}
```

Others have an empty list of coupons, `null`, or no such field. One has no items. In one, `qty` is the text `"3"`.

1. Write a query for the revenue per order. Some users also want the coupons.
2. What's the difference between an empty list, `null` and a missing field?
3. What can happen to the user's id?

## Learn
### Unfolding a list
`unnest` (or `explode`, `flatten`) makes one row per element. The grain changes: from one row per order to one row per **item**. Three consequences:
- Two lists at once: each element of one with each of the other
- An empty list: no row, so the order disappears
- Everything from the order itself is repeated

### Three kinds of nothing
| JSON | Means |
|---|---|
| field missing | the sender doesn't know this field, perhaps an older version |
| `null` | known, but without a value |
| `[]` | known, and it's none |

And there's a fourth thing: SQL's NULL. After extracting, the first two often become the same.

### Text or JSON
In many engines, `->` returns JSON, and `->>` returns text. JSON `null` with `->` is a value, the word `null`. With `->>`, it becomes SQL's NULL.

## Trap
Both lists in one query:

{{sql:65_sql_json:wrong_two_unnests}}

{{table:65_sql_json:wrong_two_unnests}}

- Order 1 has 2 items and 2 coupons, so 4 rows, and its revenue is counted twice: 50 instead of 25.
- Orders 2, 3 and 4 are missing completely, because one of their lists is empty.

It's the fan-out of SQL-03 in new clothes. A list is a table inside a row.

## Solution
**One list at a time, and keep the order if it's empty:**

{{sql:65_sql_json:revenue}}

{{table:65_sql_json:revenue}}

`left join lateral … on true` keeps order 3, with a revenue of 0. In Spark it's `lateral view outer explode` or `explode_outer`, and in Snowflake `flatten(…, outer => true)`.

**Coupons separately,** with the difference between the kinds of nothing:

{{table:65_sql_json:coupons}}

If both are needed in one report, reduce each list to one row per order first, then join them.

**Large numbers.** The id has 16 digits:

{{table:65_sql_json:big_ids}}

JSON itself has no limit for numbers. But many parsers, above all in browsers, turn every number into a float, and that's exact only up to 2⁵³. The id then belongs to **another user**. Ids should be sent as text. If not, read them as text or as 64-bit integers.

**`null` as a word:**

{{table:65_sql_json:null_or_text}}

`where doc->'user'->'id' is not null` would let this row pass.

### How to store it
Keep the raw document (DE-13). For the clean layer, extract the fields that people use into typed columns, and items into a table of their own, one row per item. Then nobody has to unfold anything in a report.

### Physical cost
A text column with JSON is read and parsed completely, for a single field. Typed structs in Parquet store each field as its own column, so only that one is read (DE-10). *Variant* types lie in between.

### 60–90 second answer
"Unfolding changes the grain to one row per item. If I unfold items and coupons together, each item is combined with each coupon, so revenue doubles, and orders with an empty list disappear. I'd unfold one list at a time, with an outer unnest to keep orders without items, and sum up per order before joining anything. An empty list means there were none, null means no value, and a missing field often means an older version of the sender. I'd keep them apart in the clean layer. The id is larger than 2 to the 53, so any step that goes through a float changes it to another user's id. It should be text. And in reports nobody should parse JSON: I'd extract it once into typed tables."

## Followups
1. Q: `qty` came as text `"3"` and worked. Is that good?
   A: Convenient today. Next week it's `"3 pcs"`, and the query fails at night. In the clean layer, I'd convert with `try_cast`, and put rows that fail into quarantine, with a count. In our lab, the text was converted without a sound. I want to know about it.
2. Q: How do you find out which fields exist at all?
   A: Collect the keys over a sample and count how often each appears, with its types. By day, this also shows when a field came or went. Engines offer functions for it, such as `json_structure` or `schema_of_json_agg`. A sample can miss rare fields.
3. Q: Do you need the order of the items?
   A: Then ask for the position too: `with ordinality`, `posexplode`, or `index` in `flatten`. After unfolding, SQL promises no order. The position is also useful as a part of the key: order and position.
4. Q: Two items in one document have the same sku. Duplicate?
   A: Not necessarily. Two lines with the same product are allowed in many shops. Without a line id, the position is the only thing that separates them. Ask before removing one.
5. Q: Should the final table be nested or flat?
   A: Nested is good if items are always read with their order, as BigQuery recommends: no join is needed. Flat is better for BI tools and for questions that start at the item. I'd keep items flat with the order's key, unless the join is really the problem.
6. Q: A new version of the app renames `coupons` to `promotions`.
   A: Without a check, it looks as if nobody uses coupons any more. A missing field gives NULL and no error. Track the share of documents with each field per day, and alert if it falls. For a time, read both: `coalesce(promotions, coupons)`.

## Cards
- Q: [Trap] You unnest two lists of the same row together. What comes out? | A: Every element of one with every element of the other. Sums are multiplied.
- Q: [Trap] What happens to an order with an empty list in a normal unnest? | A: It disappears. Use the outer version.
- Q: [Concept] Empty list, null, missing field: meanings? | A: None; no value; the sender may not know this field.
- Q: [Trap] An id above 2^53 goes through a float. Result? | A: It's rounded, and may belong to someone else.
- Q: [Syntax] -> or ->> for a comparison with NULL? | A: ->>. With ->, a JSON null is a value and not SQL's NULL.
- Q: [Pattern] How do you report items and coupons in one row per order? | A: Aggregate each list to one row per order first, then join.
- Q: [Modeling] Where should JSON be parsed? | A: Once, in the clean layer, into typed columns and a table per list.
- Q: [Monitoring] How do you notice a renamed field? | A: Watch the share of documents that contain each field.
- Q: [Technique] How do you keep the position of a list element? | A: with ordinality or posexplode.
- Q: [Performance] Why is a struct in Parquet faster than JSON text? | A: Only the needed field is read, and nothing is parsed.

## References
- [DuckDB: JSON functions](https://duckdb.org/docs/stable/data/json/json_functions)
- [PostgreSQL: JSON functions](https://www.postgresql.org/docs/current/functions-json.html)
- [RFC 8259: JSON, numbers](https://www.rfc-editor.org/rfc/rfc8259#section-6)
