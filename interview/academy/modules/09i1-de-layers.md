---
id: DE-13
title: From raw data to the star: which layers earn their place?
area: Distributed data engineering
minutes: 45
visual: de13
labs: sql/50_de_layers.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: A refund was counted as a sale for months. Whether you can repair it depends on one table that nobody reads.
---
## Candidate
Events arrive as JSON. Finance and Marketing each read the raw events directly. They report 140 and 230 for the same day.

A new team wants to clean this up with "bronze, silver, gold". Their cleaned table has `id`, `country` and `amount`. After four months somebody notices that **refunds were counted as sales**. The raw files are deleted after 30 days.

1. Why do the two teams differ?
2. Which layers do you want, and what's the job of each?
3. Can the four months be repaired?

## Learn
### Three jobs
| Layer | Its one job | One row is | Who reads it |
|---|---|---|---|
| **Raw** (bronze) | keep what was sent, unchanged | one received message | engineers |
| **Clean** (silver) | one version of each event, with types and rules | one event | engineers, data scientists |
| **Star** (gold) | answer business questions | as declared (DM-02) | everyone |

The names don't matter. The jobs do. A layer without a job of its own is just another copy that costs money and time.

### Two directions
- Data flows **down**: raw → clean → star.
- Repairs also start **at the top**: change the rule, and rebuild everything below it. That only works if raw is still there.

### Warehouse, lake or lakehouse?
A *warehouse* manages storage and engine together. A *lake* is files that many engines read. A *lakehouse* is files plus a table format (DE-11), so that updates and versions work. The three layers make sense in all of them.

## Trap
**Let each team read raw:**

{{table:50_de_layers:wrong_two_marts_from_raw}}

Finance removed duplicates and subtracted refunds. Marketing did neither. Both queries run without an error.

**Clean once, and throw raw away:**

{{table:50_de_layers:clean_v1}}

Duplicates are gone and the country is tidy. But a refund of 30 was added to the sales. And it can't be found any more, because the cleaned table keeps only these columns: {{cell:50_de_layers:lost_without_raw:0:0}}. The type was dropped.

## Solution
**1. Raw stays:** append only, with load number and time of arrival. Keep it for as long as you may need to repeat something, and for as long as the law allows.

**2. Clean applies each rule once, and drops nothing silently:**

{{sql:50_de_layers:clean_v2}}

{{table:50_de_layers:clean_v2}}

Austria goes from 180 to 120: the refund is now subtracted. The rule was changed in one place, and everything below was rebuilt from raw.

**3. What can't be used is visible:**

{{table:50_de_layers:rejected}}

**4. The books balance:**

{{table:50_de_layers:accounted}}

6 received, 1 of them a repeat, so 5 events: 4 in the star and 1 rejected.

**Can the four months be repaired?** The last 30 days, yes. Before that, only if the source can send the data again, or if another copy exists. That's why you decide how long to keep raw *before* the first mistake.

### Do you always need three layers?
No. A small, clean source can go from raw to the star directly. Add a layer if two or more tables below would otherwise repeat the same rule. More than four or five steps between the source and a report should make you suspicious.

### 60–90 second answer
"The teams differ because each wrote its own cleaning rules on raw data. I'd have three layers with one job each. Raw keeps exactly what was sent, append only. Clean applies types, removes repeats and applies the rules once, and keeps rejected rows visible. The star is modelled for questions, with a declared grain. If a rule was wrong, I change it in clean and rebuild from raw. Here, raw is deleted after 30 days, so only the last 30 days can be repaired, unless the source can send the rest again. I'd set the time for keeping raw by asking how far back we'd ever need to correct. And I wouldn't add layers for their own sake: each needs a job that no other layer does."

## Followups
1. Q: Raw contains personal data, and people have a right to be erased. How does "keep raw forever" fit?
   A: It doesn't. Replace personal fields with tokens on arrival, and keep the link in one protected table. Erasing means deleting the link (DE-22). Then raw can stay. If that isn't possible, give raw a time limit and accept that older periods can't be recomputed.
2. Q: Rebuilding clean from raw takes three days. Is the design still useful?
   A: Yes, but plan for it. Rebuild by partition, only the days concerned, in parallel to the running load, into a new version of the table. Then compare and switch. And test it once a year. A rebuild that nobody has ever tried doesn't exist.
3. Q: Where do business rules belong, such as "active customer"?
   A: Rules about the data, like types and duplicates, belong in clean. Rules about the business belong in the star or the semantic layer (DM-15), because they change with the business and need an owner there.
4. Q: A data scientist wants raw, since clean "loses information".
   A: They may be right. Ask what's missing. If it's a column, add it to clean. If it's the original text, give them read access to raw with a warning: no promises about format, duplicates included. What I'd refuse is a second cleaning process whose results go into reports.
5. Q: Is a data mesh an alternative?
   A: It answers another question: *who* owns the tables. Each domain owns its own flow from raw to published tables. The layers exist inside each domain, and only the published ones have a contract. Without shared keys and a platform, you get many small silos.
6. Q: Finance wants yesterday's report unchanged, although the rule was corrected. How?
   A: Keep the published version: a snapshot per month end, or table versions kept for that purpose. New numbers get a note that says what changed and by how much. Rebuilding silently is technically correct and destroys trust.

## Cards
- Q: [Definition] What is the one job of the raw layer? | A: Keep what was received, unchanged, so that everything below can be rebuilt.
- Q: [Definition] What is the one job of the clean layer? | A: One version of each event with types and shared rules, and rejected rows kept visible.
- Q: [Trap] Two teams read raw data and report different revenue. Why? | A: Each wrote its own rules for duplicates and refunds.
- Q: [Recovery] A cleaning rule was wrong for months. What do you need to repair it? | A: The raw data of these months. Change the rule and rebuild from there.
- Q: [Decision] How long do you keep raw data? | A: As long as you may have to correct the past, within the limits of the law.
- Q: [Decision] When is an extra layer worth it? | A: When several tables below would otherwise repeat the same rule.
- Q: [Control] Which count proves that no event was lost? | A: Received = repeats + loaded + rejected.
- Q: [Trap] A type column is dropped during cleaning because nobody uses it. Risk? | A: A later correction may need it, and it's gone.
- Q: [Architecture] Where does "active customer" belong? | A: In the star or the semantic layer. It's a business rule with an owner.
- Q: [Operations] How do you rebuild a large table without stopping reports? | A: Into a new version, by partition, compare, then switch.

## References
- [Databricks: medallion architecture](https://docs.databricks.com/aws/en/lakehouse/medallion)
- [Martin Fowler: data mesh principles](https://martinfowler.com/articles/data-mesh-principles.html)
- [Kimball Group: dimensional modeling techniques](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/)
