---
id: PY-20
title: Schema changes: the dangerous ones keep name and type
area: Python for data
minutes: 40
visual: py20
labs: python/topics/schema_gate.py, python/tests/test_topics_2.py
evidence: EXECUTED on Python 3.13; tests run in CI
summary: Dollars become cents and every type check passes. A gate has to compare meaning, and look at the values.
---
## Candidate
Another team owns the `orders` feed. You read it with these columns:

| Column | Type | Agreed meaning |
|---|---|---|
| order_id | long | required |
| amount | decimal | required, in **dollars** |
| status | string | `new` or `paid` |
| customer_id | long | required |

Next month they plan six changes: add an optional `channel`; rename `customer_id` to `buyer_id`; send `amount` in cents; add the status `refunded`; allow an empty `customer_id`; make `order_id` a string.

Which ones break your pipeline? Which break it **without an error**? Design a check that runs before their release.

## Learn
### A schema is more than names and types
| Part | Checked by most tools |
|---|---|
| Names, types, order | Yes |
| May it be empty? | Sometimes |
| Allowed values | Rarely |
| Unit, currency, time zone | Almost never |
| One row is what? | Never |

A **contract** writes down all of it, with an owner and a notice period.

### Compatible for whom?
- **Backward:** new readers can read old data. Needed for a backfill.
- **Forward:** old readers can read new data. Needed when the producer releases first.

A new optional column is both. A new *required* column isn't backward compatible: old rows have no value for it.

### Loud and silent
A renamed column stops the job: loud, annoying, fixed the same day. Cents instead of dollars gives a report that is 100 times too high, or, if only one of five sources changes, a report that's slightly wrong for months.

## Trap
"We compare names and types, so breaking changes are blocked."

{{table:PY-20:changes}}

Four of six pass. Among them are the two that silently damage numbers. An empty `customer_id` disappears in the next inner join, together with its revenue. An unknown status falls through a `case when` into "other", or into nothing.

## Solution
**Before the release**, in the producer's build, compare the two contracts:

{{py:python/topics/schema_gate.py:compare}}

Three levels: `ok` passes, `warn` needs a yes from the consumers, `breaking` needs a new version. A wider type is a warning and not ok, since `long` to `decimal` may change joins and file formats downstream.

**At run time**, because contracts are also broken by accident, look at the values:

{{py:python/topics/schema_gate.py:shape_check}}

If the median order was 50 and is now 5,000, the unit changed or something else did. Either way a person should look before it's published.

**For a change that must break**, use expand and contract:

1. Add `amount_cents` next to `amount`. Fill both.
2. Move the readers one after the other. Measure who still reads the old one.
3. Remove `amount` when nobody does.

Never change the meaning of an existing name.

### 60–90 second answer
"Rename and type change break loudly. The bad ones are silent: cents under the same name, an id that may now be empty and gets lost in a join, and a new status that no rule covers. So I'd use a contract that includes unit, allowed values and emptiness, and compare the old and new version in the producer's build. Optional additions pass, new values need our yes, and the rest needs a new version. At run time I also check the values, such as the median amount and the share of NULLs, because someone will forget the contract. For real breaking changes, we add the new column, move the readers, and only then drop the old one."

## Followups
1. Q: The table format has schema evolution. Doesn't that solve it?
   A: It solves the storage: columns get ids, so adding or renaming doesn't rewrite files. It doesn't know what your queries expect. Automatic merging of new columns can even hide a mistake: a typo in the producer becomes a new column, and the right one turns NULL.
2. Q: Should unknown extra fields stop the job?
   A: No. Ignore them, but count and report them. If they stop the job, the producer can never add anything. The exception is a field that looks like a renamed one of ours: one missing plus one new at the same time is suspicious.
3. Q: What do you do with rows that have the new status before you support it?
   A: Load them with the original value, and map it to "unknown" in the report, visible as a category of its own. Then the total still agrees. Alert when "unknown" is above zero. Don't drop the rows, and don't guess.
4. Q: The producer says that contracts slow them down.
   A: Then keep it small: only the columns that are really read, checked in their own build in seconds, with one named contact. Show them the incident it would have prevented. Most changes are additions, and those pass without anyone being asked.
5. Q: The unit changed yesterday at 14:00, and you find out today.
   A: Stop publishing. Find the border using the value distribution, and ask the producer to confirm the exact time or version. Then correct only the rows after it, rebuild what depends on them, and compare totals with the source. Dividing "everything large" by 100 would also hit real large orders.
6. Q: How do you version a feed on Kafka?
   A: A schema registry checks compatibility when the producer registers a schema, and each message carries the schema's id. It checks structure and not meaning. For a breaking change I'd use a new topic and run both for a while, so that consumers can move and also replay.

## Cards
- Q: [Trap] A producer changes amount from dollars to cents. Which schema check notices? | A: None that compares names and types. The contract needs the unit, or a check must look at the values.
- Q: [Definition] Backward or forward compatible: old readers can read new data? | A: Forward. Backward means new readers can read old data.
- Q: [Scenario] A required id becomes optional. How does that lose revenue? | A: Rows with an empty id disappear in the next inner join, without an error.
- Q: [Technique] How do you change the meaning of a column safely? | A: Add a new column, fill both, move the readers, then remove the old one.
- Q: [Data quality] Which simple run-time check finds a change of unit? | A: Compare the median with its usual value.
- Q: [Design] Should an unknown extra field stop the load? | A: No. Ignore and report it, otherwise nobody can ever add a field.
- Q: [Trap] Why can automatic schema merging be dangerous? | A: A misspelled column becomes a new column, and the right one turns NULL.
- Q: [Correctness] A new status value arrives that no rule covers. What should a report do? | A: Show it as its own unknown category, so the total still agrees, and alert.
- Q: [Definition] What does a data contract contain beyond types? | A: Unit, allowed values, emptiness, grain, freshness, an owner and a notice period.
- Q: [Recovery] The unit changed at an unknown time yesterday. How do you repair? | A: Find the exact border with the producer, correct only rows after it, rebuild dependents and reconcile.

## References
- [Confluent: schema evolution and compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)
- [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/)
- [Apache Iceberg: evolution](https://iceberg.apache.org/docs/latest/evolution/)
