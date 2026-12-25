---
id: DE-19
title: Data contracts and quality gates: test before publishing
area: Distributed data engineering
minutes: 45
visual: de19
labs: python/topics/quality.py, python/tests/test_topics_3.py
evidence: EXECUTED on Python 3.13, tests run in CI on 3.12
summary: Seven batches, four of them bad. All pass the usual test. Write, audit, publish keeps the bad ones away from readers.
---
## Candidate
`orders` is loaded every day, about 100 rows in this small example. There's one test: `order_id` must not be empty. It has never failed. In one week, these arrived:

- one row without a customer
- 30 rows without a customer
- half of the files
- the same file twice
- all amounts in cents, not dollars

Every time, a manager noticed it first.

1. Which checks would have found each?
2. When should a check stop the load, and when not?
3. The checks run *after* the load. What's wrong with that?

## Learn
### Three kinds of check
| Kind | Looks at | Finds |
|---|---|---|
| Row | one row | empty fields, impossible values |
| Set | all rows together | duplicates, missing partners in another table |
| Comparison | today against usual | half the data, changed units, a sudden jump |

Most teams have only the first. The expensive errors are in the third.

### What to do with a failure
| Reaction | When |
|---|---|
| **Stop** | using the data would do harm |
| **Quarantine** | a few rows are bad and the rest is useful |
| **Warn** | strange but possible |

A check without a decided reaction is only a log entry.

### A data contract
An agreement between producer and consumer: fields and types, **meaning and units**, keys, how fresh, how complete, who's responsible, and how changes are announced. The useful part is what's tested automatically, best in the producer's own build, before the change goes live (PY-20).

## Trap
"Load, then test, and send an alert."

Between the load and the alert, dashboards have read the data, the export to the partner has run, and somebody has decided something. A test after publishing tells you *that* you published an error.

## Solution
**Write, audit, publish:**
1. **Write** the new version where readers don't look: a staging table, a branch in Iceberg, a new version.
2. **Audit** it there.
3. **Publish** by moving a pointer or swapping, in one step. If the audit fails, readers keep yesterday's version.

{{py:python/topics/quality.py:audit}}

The week again:

{{table:DE-19:batches}}

- **One missing customer:** quarantined, and the rest is published. Stopping 99 good rows for one bad one would be wrong.
- **30 missing:** too many. Something is broken at the source.
- **Half the files, file sent twice, cents:** each single row was perfect. Only the comparison finds them.

Readers never saw a wrong number. For four batches they saw an **old** one. So the page has to show the date of the data.

### Limits need care
The volume may lie between 70% and 150% of the last batch. Too narrow, and it stops each holiday. Too wide, and it finds nothing. Start with warnings, look at a few weeks, then allow it to stop the load. DE-20 compares ways to set limits.

### 60–90 second answer
"I'd have three kinds of check: single rows, the set as a whole, and a comparison with what's usual. The half delivery and the cents are only visible in the third, because each row on its own is fine. Each check gets a reaction. A few bad rows go to quarantine with a reason, and the rest is published. Too many bad rows, half the volume or a jump in the typical amount stop the load. And I'd test before publishing: write to staging, audit there, then switch in one step. If it fails, readers keep yesterday's data, and see its date. With the producer I'd agree on a contract, including units, and test it in their build."

## Followups
1. Q: The audit stops the load on the day of a big sale, because volume is up 80%. What now?
   A: Someone looks, confirms, and publishes by hand. That override must exist, and it's logged with a name and a reason. If it happens often, the limit is wrong. Known events can go into a calendar that widens the limits.
2. Q: How do you get a producer to accept a contract?
   A: Show them what a break costs, with a real example, and make it cheap for them: a check in their build that says "this breaks the revenue dashboard". Start with the three fields that matter most. A forty-page document that nobody tests isn't a contract.
3. Q: Rows in quarantine: what happens to them?
   A: Somebody owns them. They have a reason, a date and a count on the dashboard. After the source is fixed, they go through the same load again. If a row is still there after 30 days, decide: correct it, or accept the loss and write it down.
4. Q: How many checks do you put on a table?
   A: Few and meaningful. Key is unique, required fields, volume, freshness, and one or two sums that must agree with another system. Generated checks on each column lead to hundreds of alerts that nobody reads.
5. Q: Two tables have to fit together. One passes the audit and the other fails.
   A: Then publish neither, if they're read together. Iceberg and Delta commit per table, so you need a pointer above both: a view that names the versions, a catalog that can commit several tables, or one "valid up to" date that reports respect.
6. Q: Can the producer change the unit and still pass every type check?
   A: Yes, and that's why units belong in the contract, and best in the name: `amount_cents`. On our side, comparing the median found it. A change of 5% in the exchange rate wouldn't be found like that. For that you need a sum to compare with the source.

## Cards
- Q: [Pattern] What is write, audit, publish? | A: Load where readers don't look, test there, then make it visible in one step.
- Q: [Trap] What's wrong with testing after the load? | A: Readers and exports have already used the data.
- Q: [Concept] Name the three kinds of data check. | A: Single rows, the set as a whole, and a comparison with what's usual.
- Q: [Scenario] Half of the files are missing and every row is valid. Which check finds it? | A: Volume against the usual.
- Q: [Scenario] Amounts arrive in cents. Which check finds it? | A: The typical amount against the last one. Better: the unit in the contract and in the name.
- Q: [Decision] Stop or quarantine? | A: Quarantine a few bad rows. Stop when there are many, or when the whole batch is doubtful.
- Q: [Definition] What belongs in a data contract besides types? | A: Meaning, units, keys, freshness, completeness, an owner, and how changes are announced.
- Q: [Trade-off] The audit fails and readers see yesterday's data. What must they be told? | A: The date of the data.
- Q: [Operations] How do you introduce a check that can stop a load? | A: As a warning first. After a few weeks without false alarms, let it stop.
- Q: [Governance] Where should a contract be tested first? | A: In the producer's build, before the change goes live.

## References
- [Iceberg: branching, write-audit-publish](https://iceberg.apache.org/docs/latest/branching/)
- [dbt: data tests](https://docs.getdbt.com/docs/build/data-tests)
- [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/)
