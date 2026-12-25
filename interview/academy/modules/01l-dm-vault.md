---
id: DM-13
title: Data Vault: hubs, links, satellites, and the customer who came back
area: Dimensional modeling
minutes: 55
visual: dm13
labs: sql/41_dm_vault.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Load many sources without redesign. Two loading errors that lose data silently, and what the reader pays.
---
## Candidate
A bank is integrating several systems. More will follow, and auditors want to see each value with its origin. Somebody proposes Data Vault.

Three loads arrive:

| Load | CRM: region | Billing: credit limit |
|---:|---|---|
| 1 | C1 West, C2 North | C1 500 |
| 2 | C1 East, C2 North | C1 900 |
| 3 | **C1 West** | **C3 100** |

1. Which tables do you create?
2. The team's satellite shows C1 in East today. Why?
3. A colleague joins the hub with both satellites and gets 6 rows for C1. How do you read this model?
4. When would you *not* use Data Vault?

## Learn
### Three kinds of table
| Table | Holds | One row is |
|---|---|---|
| **Hub** | business keys | one customer, first time seen |
| **Link** | relationships | one pair of keys, such as customer and account |
| **Satellite** | attributes with history | one state of one hub or link, from one source |

A new source brings its own satellite. Existing tables don't change. Loads only insert, so they can run in parallel and be repeated.

### Hash keys
The key of a hub is often a hash of the business key. Each load can compute it alone, with no lookup and no waiting.

### Where it belongs
Data Vault is a model for **integrating**. It isn't a model for reading. Reports get a star built from it.

## Trap
**1. "Insert only what isn't there yet"** for the satellite:

{{table:41_dm_vault:wrong_satellite}}

In load 3, C1 returned to West. "C1, West" already existed from load 1, so nothing was inserted, and the last row says East. The check compared with **any** older row. It must compare with the **latest** one.

**2. Hash parts without a separator:**

{{table:41_dm_vault:wrong_hash}}

`12` and `3` give the same text as `1` and `23`, so two different links get one key.

## Solution
**1. Compare with the latest state only:**

{{sql:41_dm_vault:satellite}}

{{table:41_dm_vault:satellite}}

C2 sent the same value three times and has one row. C1 has three.

**2. Read with a point-in-time table.** Joining the hub to both satellites directly multiplies C1's three regions with two limits: {{cell:41_dm_vault:wrong_join:0:1}} rows. A **PIT table** says, for each customer and load, which row of each satellite was valid. After that, all joins are simple:

{{table:41_dm_vault:point_in_time}}

C3 has no region: only billing knows it. The hub shows that, and an inner join to the CRM satellite would hide it.

**3. Build stars on top.** `dim_customer` comes from the PIT table, with a surrogate key and valid dates. Analysts never see a satellite.

### When not to use it
| Situation | Better |
|---|---|
| One or two stable sources | Load the star directly |
| A small team | Fewer tables; each entity here means four or more |
| No audit requirement | Keep raw files with load dates, plus Type 2 dimensions |

### The model
| Table | One row is | Key |
|---|---|---|
| `hub_customer` | one business key | `customer_hk` |
| `sat_customer_crm` | one region of one customer from one load on | `customer_hk, load_no` |
| `sat_customer_billing` | one credit limit of one customer from one load on | `customer_hk, load_no` |
| `pit_customer` | one customer at one load | `customer_hk, load_no` |

Hub 1 → many rows in each satellite. Satellites never join to each other.

**Lineage:** sources → hub and satellites, insert only → PIT → `dim_customer` → reports.

### 60–90 second answer
"I'd have a customer hub with the business key, and one satellite per source: region from the CRM, credit limit from billing. A new system adds a satellite and changes nothing else. C1 shows East because the load skipped values that had existed before. It has to compare with the latest row only, so a return to West is a new row. For reading, joining both satellites multiplies their histories, so I'd build a point-in-time table that picks one row per satellite and date, and publish a star from it. With one or two stable sources I wouldn't do this. The extra tables only pay off with many sources, frequent changes and audits."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| A customer is deleted in the CRM | Nothing arrives, so nothing changes | Compare with the full list, and write a "deleted" status row |
| Two systems use different customer numbers | Two hub rows for one person | A same-as link between them (DM-08) |
| An account changes its owner | Both links look valid | A satellite on the link with valid dates |
| Region and phone change at different speeds | Many rows that repeat the region | Split the satellite by rate of change |

## Followups
1. Q: Which date do you use in a satellite, load date or business date?
   A: The load date in the key, because it's always there and shows when we knew it. The business date is an attribute if the source sends one. With both you can answer "what was true" and "what did we know".
2. Q: Is MD5 good enough for hash keys?
   A: Against accidents, yes: with billions of keys a collision is extremely unlikely. It isn't secure against somebody who wants to produce a collision, so for keys built from outside input, SHA-256 is safer. The real errors are elsewhere: a missing separator, spaces, upper and lower case, or NULL handled in different ways.
3. Q: How do you prove to an auditor that nothing was lost?
   A: Rebuild a source table for one load from hub, link and satellites, and compare it row by row with the raw file. If that works for each load, the model has kept everything. I'd run it as a regular test.
4. Q: The vault has 300 tables, and queries take minutes. What now?
   A: Nobody should query it directly. I'd build PIT tables and stars for the common subjects, and look at which satellites are never used. If 80% of the questions need three subjects, these three come first.
5. Q: Couldn't you do the same with raw files in a lakehouse and dbt?
   A: Largely. Raw files with load dates give you the audit trail, and Type 2 snapshots give history. What the vault adds is an agreed way to integrate keys from many sources and to load in parallel. If that isn't your problem, you're paying for it anyway.
6. Q: What is the difference between a business vault and a raw vault?
   A: The raw vault holds what the sources sent, unchanged. The business vault adds rules: cleaned values, matches, calculated fields. Keeping them apart means that a rule can be changed and recomputed without loading the sources again.

## Cards
- Q: [Definition] Hub, link and satellite in one line each? | A: Hub: business keys. Link: relationships between keys. Satellite: attributes with history, per source.
- Q: [Trap] C1 goes West, East, West, and the satellite ends with East. Why? | A: The load skipped a value that existed in an older row. Compare only with the latest row.
- Q: [Trap] Why put a separator between hashed parts? | A: Without it, 12+3 and 1+23 give the same hash.
- Q: [Trap] Why does a hub joined to two satellites return too many rows? | A: Each history is multiplied with the other. Pick one row per satellite and date.
- Q: [Definition] What is a PIT table? | A: One row per key and date that names the valid row of each satellite, so reading needs only simple joins.
- Q: [Mechanism] Why can vault loads run in parallel? | A: Hash keys need no lookup, and loads only insert.
- Q: [Decision] When is Data Vault worth it? | A: Many sources, frequent change and a need for audit. With one or two stable sources it's overhead.
- Q: [Architecture] Should analysts query the vault? | A: No. Build stars from it.
- Q: [Correctness] How does a vault notice a deleted customer? | A: Only by comparing with a full list, then writing a status row. No message means no change.
- Q: [Verification] How do you test that a vault lost nothing? | A: Rebuild a source table for a load date and compare it with the raw file.

## References
- [Data Vault modeling (Wikipedia)](https://en.wikipedia.org/wiki/Data_vault_modeling)
- [AutomateDV: documentation](https://automate-dv.readthedocs.io/en/latest/)
- [Databricks: what is a data vault?](https://www.databricks.com/glossary/data-vault)
