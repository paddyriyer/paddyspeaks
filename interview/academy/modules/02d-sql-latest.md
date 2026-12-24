---
id: SQL-05
title: Latest record: the address nobody ever had
area: Analytical SQL
minutes: 40
visual: sql05
labs: sql/10_latest_record.sql
evidence: EXECUTED on DuckDB
summary: Four plausible ways to keep the latest row, and four wrong answers. Order by the source's own sequence, and make the order total.
---
## Candidate
`address(row_id, customer_id, city, phone, updated_at, source_seq, loaded_at)` holds every version we received. `source_seq` is the commit position in the source system.

- C1 moved from Oslo to Bergen and removed the phone number. That change was delivered twice.
- C2 has two versions with the *same* `updated_at`.
- C3's newer version arrived first, and the older one two days later.

Return one current row per customer. Then tell me what you'd ask before you remove a single row.

## Learn
### Three kinds of "duplicate"
| Kind | Example | Right action |
|---|---|---|
| Same event delivered twice | C1, sequence 140 | Keep one. Nothing is lost |
| Several versions of one entity | C1, 101 and 140 | Keep the latest, or keep all as history |
| Two entities that look alike | Two people with one name | **Don't remove.** This is matching, not deduplication |

`SELECT DISTINCT` handles only the first kind, and only if every column is equal. Here `row_id` and `loaded_at` differ, so it removes nothing.

### Which clock?
| Order by | Measures | Fails when |
|---|---|---|
| `loaded_at` | When we received it | Data arrives late or is replayed |
| `updated_at` | The application's clock | Ties, clock differences, a forgotten update |
| `source_seq` | Commit order in the source | Rows come from several sources, each with its own sequence |

### A total order
"Latest" needs an order in which no two different rows are equal. Otherwise the engine may choose either, and a rerun may choose differently. Finish the `ORDER BY` with a unique column.

## Trap
One maximum per column:

{{sql:10_latest_record:wrong_max_per_column}}

{{table:10_latest_record:wrong_max_per_column}}

C1 now lives in Oslo with phone 111 and an update time from Bergen. **No such version ever existed.** Each column is right on its own, and the row is invented. The removed phone number is back too, because `max` ignores NULL.

Joining back to the maximum timestamp keeps real rows, but too many of them:

{{table:10_latest_record:wrong_join_to_max}}

And ordering by arrival gives C3 the old city:

{{table:10_latest_record:wrong_latest_load}}

## Solution
{{sql:10_latest_record:latest}}

{{table:10_latest_record:latest}}

C1's phone is NULL, and that's correct: the customer removed it.

Without `QUALIFY`, put `row_number()` in a subquery and filter `rn = 1`. An aggregate form is `max_by(struct(city, phone), struct(source_seq, row_id))`. It selects a *whole* row, so it can't mix versions.

### Find the conflicts you just resolved
{{sql:10_latest_record:conflict_check}}

{{table:10_latest_record:conflict_check}}

The query always returns one row per customer, so it also hides a source that creates ties. Count them, and alert when the number rises.

### 60–90 second answer
"First I'd ask what a duplicate is here: the same event delivered twice, several versions, or two customers who look alike. For versions, I rank per customer and keep the first. I order by the source's commit sequence, not the load time, because late data would win, and not only by updated_at, because it has ties. I end with a unique column, so a rerun gives the same row. I wouldn't take the maximum per column: that builds a row that never existed. Then I assert one row per customer, and I count the ties, since they tell me something about the source."

## Followups
1. Q: The data comes from two source systems, each with its own sequence. Now?
   A: Sequences can't be compared across systems. Decide by business rule: which system owns which attribute. Take the latest per system, then combine by ownership. That creates a merged row on purpose, with a documented rule per column.
2. Q: The table has 3 billion rows and gets 5 million new ones a day. Do you rank everything?
   A: No. Keep a current table, reduce the new batch to one row per key, and merge with a version guard; see SQL-18. Rank everything only for a rebuild or an audit.
3. Q: The latest version is a delete.
   A: Rank first, then filter deletes. If you filter deletes before ranking, the version before the delete becomes the latest, and the customer returns from the dead.
4. Q: Can you limit deduplication to the last seven days of data?
   A: Only if I know how late a duplicate can arrive. Outside that window, duplicates pass. I'd measure the arrival delay, choose the window by that, and run a full check regularly to count what got through.
5. Q: One customer id has 40 million versions and the job is slow.
   A: That's a hot key. All its rows go to one task to be sorted. An aggregate such as `max_by` reduces it before the shuffle. And I'd ask whether that id is a default value.
6. Q: Why not hash the row and remove equal hashes?
   A: That's right for exact redeliveries, if I exclude technical columns such as the load time, and separate the fields so that "ab"+"c" and "a"+"bc" differ. It says nothing about which version is the latest.

## Cards
- Q: [Trap] What's wrong with max(city), max(phone), max(updated_at) per customer? | A: It mixes versions into a row that never existed, and brings back values that were set to NULL.
- Q: [Trap] Joining to max(updated_at) returns two rows for one customer. Why? | A: Two versions share the timestamp. Use row_number with a unique tie-breaker.
- Q: [Correctness] Why not order by load time? | A: Late or replayed old versions arrive last and would win.
- Q: [Definition] What is a total order, and why do you need it? | A: No two different rows compare as equal. Without it, a rerun may keep a different row.
- Q: [Correctness] Filter deletes before or after ranking? | A: After. Before, the previous version becomes the latest and the deleted record returns.
- Q: [Definition] Name three things people call a duplicate. | A: The same event redelivered, several versions of one entity, and two similar entities. Only the first two are deduplication.
- Q: [Code] An aggregate alternative to row_number for the latest row? | A: max_by(struct of all columns, struct of ordering columns). It keeps a whole row.
- Q: [Architecture] Two systems both hold the customer. Whose version is latest? | A: Their sequences aren't comparable. Define which system owns each attribute, then combine.
- Q: [Trade-off] What do you risk by deduplicating only the last seven days? | A: Later duplicates pass. Set the window from the measured arrival delay and audit the rest.
- Q: [Diagnosis] Why count ties that your query already resolves? | A: The output always looks clean. A rising number of ties shows a problem in the source.

## References
- [Spark SQL built-in functions: max_by](https://spark.apache.org/docs/latest/api/sql/index.html#max_by)
- [Debezium: source position in change events](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
