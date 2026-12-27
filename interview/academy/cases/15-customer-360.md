---
id: CASE-15
title: Customer 360: how one e-mail address merged four strangers
area: Customer data
minutes: 75
visual: case15
labs: sql/85_case_customer360.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-15/EVIDENCE.md
summary: Records with the same e-mail belong together. Then somebody enters info@firm.org. Merge carefully, and be able to undo it.
---
## Phase 1
A company with a shop, an app and a CRM wants "one view of each customer". Three earlier attempts have failed. The last one sent a letter to a customer with somebody else's order history.

Records have names, e-mail addresses and phone numbers, all of them incomplete. What do you ask before you match a single record?

### Answer
**What's it for?** This question decides everything. The two possible mistakes cost very different amounts:

| Use | Worse mistake | So |
|---|---|---|
| Counting customers, statistics | Neither is dramatic | Matching may be generous |
| Advertising | Letters sent twice | Generous |
| Showing order history, credit check, deletion | Mixing up two people | Only certain matches |

**Further questions:**
- Which identifiers are *verified*, such as an e-mail with a confirmation link?
- Is a "customer" a person, a household or a company?
- Who decides in unclear cases?
- Must a merge be reversible? (Yes.)
- What does the law say about combining the data? For which purposes have people agreed?

**My proposal:** two levels. A *certain* identity from verified identifiers, for everything a customer sees. And a *probable* one with a score, only for statistics.

**KPIs:** share of wrongly merged pairs, measured on a checked sample; share of missed pairs; number of records per person (the maximum is a good alarm).

**Reconciliation:** revenue over all people equals revenue over all records. Merging must not change money.

## Phase 2
Design the model. Then handle this: **the household moves in June, and in September the couple separates.** To whom do orders from before belong?

### Answer
| Table | One row is | Notes |
|---|---|---|
| `source_record` | one version of a record in one system | Never changed by us |
| `identifier` | one e-mail or phone number of a record | Verified yes or no |
| `person_map` | record → person, **from–to, reason, rule version** | The heart of it. A merge changes only this table |
| `dim_person` | one person | The best values from all records, derived |
| `household_member` | person → household, from–to | |
| `fact_order` | one order | Contains the *record*, not the person |

**Facts keep the source record.** The person is found through `person_map`. So a merge can be undone in a second: change the map, and all orders are right again. If the person's id were written into the orders, separating them would be impossible.

**The complication** is time. An order belongs to the household *in which the person lived then*. If the household changes in September, orders from June stay with the old one. A report "revenue by household" needs a join with a date.

**Person ids are stable.** If A1 and A7 are merged, one id survives and the other becomes an alias. Other systems have stored the old id somewhere.

Golden values are a *view* and not the truth. Each value knows its source.

## Phase 3
Write the matching. A1–A3 are the same person, found through an e-mail and then a phone number. A4–A7 have used `info@firm.org`. Then create the best values for each person. First show what happens without care.

### Answer
**Everything that shares a value is connected:**

{{table:85_case_customer360:wrong_all_links}}

Tom Lind, Eva Roth and Leo Falk become one person. With real data it's worse: a chain runs from the address to each phone number and on, until thousands are one "customer".

**First look for values that too many different names use:**

{{sql:85_case_customer360:shared_values}}

{{table:85_case_customer360:shared_values}}

**Then connect only through the rest:**

{{sql:85_case_customer360:people}}

{{table:85_case_customer360:people}}

A1 and A3 have *nothing* in common. A2 connects them: same e-mail as A1, same phone as A3. That's why it needs recursion, or repeated steps, and no single join.

**Best values. "The latest wins" isn't always right:**

{{table:85_case_customer360:wrong_latest_wins}}

"M. Berg" is newer and worse. So each field has its own rule: for the name, the most trusted source; for e-mail, phone and city, the latest.

{{table:85_case_customer360:golden}}

**Check: revenue per person.** The sum is still 310.

{{table:85_case_customer360:spend}}

And by household *at the time*: Mia moved in June.

{{table:85_case_customer360:household_then}}

## Phase 4
Write the matching in Python and the best values as a step in the pipeline. A new record can connect two existing people. How does your pipeline cope, since its key is the person?

### Answer
{{py:python/cases/rules_3.py:people}}

{{py:python/cases/rules_3.py:golden}}

`people` is *union-find*: each record points to another one, and in the end to the smallest in its group. The order of the input doesn't matter; a test shuffles it.

**Two steps, with the key changing between them:**
1. Matching works on the *identifiers*. If a new record arrives, load all groups that its e-mail or phone touches, and calculate only those.
2. The result is new rows for `person_map`. For each record whose person changed, the best values of the old *and* the new person are calculated again.

The runtime does the second: if a record moves to another key, both are rebuilt.

**Protection:**
- A group that would become larger than, say, 20 records isn't merged automatically. It goes to a person.
- "Never merge": a list of pairs that were separated by hand. Otherwise the job merges them again the next night.
- Clean first: lower case, no spaces, one format for phone numbers. But don't be too clever: removing dots from e-mail addresses is right for one provider and wrong for others.
- Placeholders such as `none@none.com` or 000000 are put on a list.

## Phase 5
1 million records. The step "find all pairs with the same e-mail" creates almost 20 million pairs. 4,000 records have the same shared address. Explain the number. What's better?

### Answer
**4,000 × 4,000 = 16 million.** A single value makes most of the pairs. With 40,000 it would be 1.6 billion. The work grows with the square of the largest group.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| All pairs | {{CASE-15:1_all_pairs:median}} | {{CASE-15:1_all_pairs:task_s}} | {{CASE-15:1_all_pairs:input_bytes}} | {{CASE-15:1_all_pairs:shuffle_write}} |
| Everyone to the first | {{CASE-15:2_everyone_to_the_first:median}} | {{CASE-15:2_everyone_to_the_first:task_s}} | {{CASE-15:2_everyone_to_the_first:input_bytes}} | {{CASE-15:2_everyone_to_the_first:shuffle_write}} |

**All pairs aren't needed.** For connecting people, it's enough if each record points to *one* shared point: the smallest record of the group. A star instead of a net. 4,000 connections and not 16 million, and the result is the same.

**In this test, the gain in time is small.** 20 million small rows are quick on one machine. The shuffle fell to less than half. The reason to do it is what happens with a group ten times as large: a hundred times the work for the pairs, ten times for the star.

**But the real repair is a different one:** this address mustn't connect anybody (Phase 3). So exclude shared values *before* the join. Speed and correctness ask for the same thing.

For long chains, the step is repeated until nothing changes. In Spark, write the intermediate result to a table after each round. Otherwise the plan gets longer with each one, until planning takes more time than calculating.

## Phase 6
Design two pages: one for the support agent on the phone, and one for the data team that watches the quality of matching.

### Answer
**Support agent:** name, confirmed contacts, last orders. Beside each block: from which system, and when. If something is only *probable*, it's **not** shown, or only as "possibly another account; please verify". The agent asks a security question before reading anything aloud.

Two buttons: "belongs together" and "doesn't belong together". The people on the phone know it best. Each click is stored with name and reason and goes into the list of rules.

**Data team:**
- Distribution of group sizes. The largest groups of the day, by name
- Merges and separations per day
- Error rate on a sample of 200 pairs a week, checked by hand
- Share of records without any usable identifier

**Not a target:** "number of duplicates removed". That's easy to raise by merging too much.

**Management:** number of customers, with the rule's version. If the rule changes, the number of customers changes, though nobody came or left. That has to be written there.

## Phase 7
A customer calls: "Your app shows me someone else's address and orders." Support finds a person with 1,300 records. What do you do in the first hour?

### Answer
1. **Protect:** block the display for this person's account, now. Then for *all* groups with more than 20 records. Better no history than a wrong one.
2. **Report it:** personal data was visible to strangers. The data protection officer decides on notification, and the deadline is running (CASE-07).
3. **Find the connection:** which value connects these 1,300? Usually there's one: a new placeholder, a store's phone number, an empty text that wasn't NULL.
4. **Since when?** `person_map` has dates. So you know who saw what in this time.
5. **Separate:** put the value on the list, calculate the group again. Because orders contain the source record, nothing is lost.
6. **Check downstream:** letters, recommendations, credit limits. What was sent while they were merged?
7. **Inform those affected,** as decided with the data protection officer.
8. **Prevent:** a maximum size *before* the merge. An alarm if a value suddenly connects many names. And new rules run a week beside the old ones, with the differences being checked.

## Phase 8
Defend it. "There are products that do this with AI. Why rules? Why not simply make everyone use one login? And do we need this at all?"

### Answer
- **Products and models:** good for *probable* matches with misspelled names, and I'd buy rather than build for that. They return a score. The questions "from which score on do we merge?" and "how do we undo it?" are still ours.
- **Rules first,** because they can be explained. "Same confirmed e-mail" is something a customer and a regulator understand.
- **One login:** the best solution of all. Each verified sign-in is worth more than any algorithm. But it doesn't repair the past, and people without an account remain.
- **Do we need it?** Ask for the first use. If it's "count customers", a rough number is enough. If it's "support sees everything", start with confirmed e-mails; that may already cover 80%.
- **Limits:** families share an e-mail address. People change their number, and it's given to somebody else after a year. So phone numbers need an expiry date.
- **Order:** the map and the ability to undo first, matching afterwards. The three earlier attempts probably began with the algorithm.

## Cards
- Q: [Trap] Records with the same e-mail are merged. What breaks it? | A: Shared addresses such as info@. A chain of matches then joins strangers.
- Q: [Model] Where do you store that a record belongs to a person? | A: In a map with dates and reason. Facts keep the source record, so a merge can be undone.
- Q: [Technique] A1 and A3 share nothing, but A2 shares a value with each. How do you connect them? | A: Connected components: recursion, repeated steps or union-find.
- Q: [Performance] 4,000 records share a value. How many pairs are created, and what's the alternative? | A: 16 million. Point each record to the smallest one: 4,000 links.
- Q: [Survivorship] Does the latest value always win? | A: No. Choose per field, for example the most trusted source for a name.
- Q: [Decision] Which is worse: a missed match or a false one? | A: It depends on the use. If customers see the data, a false match is far worse.
- Q: [Process] Two people were separated by hand. What prevents the next run from merging them? | A: A stored "never merge" rule for this pair.

## References
- [Splink: probabilistic record linkage](https://moj-analytical-services.github.io/splink/)
- [DuckDB: recursive queries](https://duckdb.org/docs/stable/sql/query_syntax/with)
- [Disjoint-set data structure (Wikipedia)](https://en.wikipedia.org/wiki/Disjoint-set_data_structure)
