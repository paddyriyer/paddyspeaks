---
id: DM-08
title: Keys and identity: customer 17 is two people
area: Dimensional modeling
minutes: 50
visual: dm08
labs: sql/36_dm_keys.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Source keys collide, people turn out to be duplicates, and a wrong merge has to be undone. Keep the facts out of it.
---
## Candidate
After a takeover, two systems feed the warehouse: the shop and the acquired company's CRM. Both number their customers from 1. The report shows customer 17 with sales of 130.

| Sale | System | Customer number | Amount |
|---|---|---|---:|
| 1 | shop | 17 | 100 |
| 2 | shop | 42 | 50 |
| 3 | crm | 17 | 30 |
| 4 | crm | 88 | 20 |

On 20 March the shop finds that its customers 17 and 42 are the same person. In April it turns out that they aren't: they're a father and son with one e-mail address.

Design the keys so that all three situations can be handled.

## Learn
### Three kinds of key
| Key | Who makes it | What it's for |
|---|---|---|
| Natural (source) key | the source system | finding the row in the source again |
| Surrogate key | the warehouse | joining facts to a dimension row |
| Durable key | the warehouse | naming one customer across versions and systems |

A source key is only unique **within its source**. And sources reuse numbers, reformat them and move to new systems. The warehouse shouldn't inherit any of that.

### Identity is an opinion
"17 and 42 are the same person" is a decision, made on a date, for a reason. It can be wrong. So store it as data that can be changed, and not as an edit to your facts.

## Trap
**Use the source number as the key:**

{{table:36_dm_keys:wrong_natural_key}}

Two strangers have become one customer with 130.

**Then merge duplicates by rewriting the facts:**

{{table:36_dm_keys:wrong_rewrite}}

It looks right: customer 1 now has 150. But the table no longer knows which sale came from 42. When the merge turns out to be wrong, it can't be undone from here.

## Solution
**1. One warehouse key per source and number:**

{{table:36_dm_keys:surrogate}}

**2. A separate table says who is the same person.** One row: customer 2 belongs to person 1, decided on 20 March, because of e-mail and phone:

{{table:36_dm_keys:merged}}

**3. To undo it, delete that row.** No fact is touched:

{{table:36_dm_keys:undone}}

**4. Follow chains to the end.** If 2 belongs to 1, and later 3 is matched to 2, then 3 is also person 1. A single lookup misses that:

{{table:36_dm_keys:chain}}

Store the result with each customer pointing straight to its person, and rebuild it after each change.

### The model
| Table | One row is | Key |
|---|---|---|
| `fact_sale` | one sale | `sale_id`; holds `customer_key` |
| `customer_key` | one customer number in one system | `customer_key`; unique: `source, source_customer_id` |
| `same_person` | one matching decision | `customer_key`; `person_key`, date, reason |

Person 1 → many customer keys 1 → many sales.

**Lineage:** source number → `customer_key` at load → facts. Matching runs apart from the load, and reports join through `person`.

### 60–90 second answer
"A source number is unique only within its source, so the warehouse gives each pair of source and number its own key. That fixes the 130. Merging duplicates is a decision and can be wrong, so I don't rewrite facts. I keep a table that maps customer keys to a person, with date and reason. Reports group by person. Undoing a merge means deleting one row. If matches form a chain, I follow it to the end and store the final person. For numbers that were already published, I'd keep the mapping's history too, so that we can explain why the customer count changed between two reports."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| The shop reuses number 42 for a new customer | Two people share one key | Validity dates in `customer_key`; a new key when the source says "created" again |
| A source changes 17 to 000017 | A new customer appears | Normalise the format once, before the lookup |
| The CRM moves to a new system with new numbers | All customers look new | A mapping file from the migration, loaded into `customer_key` |
| Published customer counts must be explained | A merge changes the past | Keep valid dates on `same_person` |

## Followups
1. Q: Sequence numbers or hashes as surrogate keys?
   A: A sequence is small and joins fast, but one process must hand it out. A hash of source and number can be computed anywhere, in any order, without a lookup, and a rerun gives the same key. It's bigger. For parallel loads from many sources I'd use a hash. For a classic warehouse, a sequence is fine.
2. Q: What happens to the version key of a Type 2 dimension here?
   A: It's one level below. Person, then customer key, then version. The fact points to the version. Version rows hold the customer key, and that leads to the person.
3. Q: Matching finds that 40,000 customers are "the same person". What do you do?
   A: It's nearly always a default value, such as a shared phone number or `test@test.com`. Limit how many customers one attribute may connect, keep a list of values to ignore, and send large groups to a person for review.
4. Q: A privacy request asks you to delete customer 42. What about the person?
   A: The request concerns the human, so I look at all customer keys of that person. Erase the personal columns, keep the keys and the amounts, and record that it was done. If the match was uncertain, someone has to check it first: you'd delete somebody else's data.
5. Q: Can't the source system fix its own duplicates?
   A: It should, and I'd send it the list. But the warehouse sees several systems, and the shop can't know that its customer is also in the CRM. And history stays in the warehouse after the source has cleaned up.
6. Q: Reports suddenly show 3% fewer customers. How do you explain it?
   A: By comparing the mapping on both dates. The number of customer keys is the same, and the number of persons went down by the matches made in between. If the mapping has no history, you can't answer that, so I'd store valid dates from the start.

## Cards
- Q: [Definition] Natural key against surrogate key? | A: The natural key comes from the source and is unique only there. The surrogate key is made by the warehouse and is used for joins.
- Q: [Definition] What is a durable key? | A: One warehouse key for a customer that stays the same across versions and systems.
- Q: [Trap] Two systems both have a customer 17. What must the key contain? | A: The source as well as the number.
- Q: [Architecture] How do you merge duplicate customers so that it can be undone? | A: With a mapping table from customer to person. Facts keep their original key.
- Q: [Trap] What's lost when you rewrite facts to the surviving customer? | A: Which fact belonged to whom before. The merge can't be undone.
- Q: [Correctness] 2 is matched to 1, and 3 to 2. What does a single lookup give for 3? | A: Person 2, which is wrong. Follow the chain to person 1.
- Q: [Trade-off] When are hash keys better than sequences? | A: When several loads run in parallel or must be repeatable without a central lookup.
- Q: [Data quality] Thousands of customers match one person. Likely cause? | A: A default value, such as a shared phone number or test address.
- Q: [Scenario] The source reuses an old customer number. What protects history? | A: Validity dates on the key mapping, so the new person gets a new warehouse key.
- Q: [Governance] What belongs to each matching decision? | A: The date, the reason and who or what decided.

## References
- [Kimball Group: surrogate keys](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/dimension-surrogate-key/)
- [Kimball Group: natural, durable and supernatural keys](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/natural-durable-supernatural-key/)
