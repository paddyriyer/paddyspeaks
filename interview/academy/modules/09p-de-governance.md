---
id: DE-22
title: Privacy: a hashed phone number is still a phone number
area: Distributed data engineering
minutes: 45
visual: de22
labs: python/topics/privacy.py, python/tests/test_topics_3.py
evidence: EXECUTED on Python 3.13 with invented people; legal points are general, not legal advice
summary: A thousand hashed phone numbers, recovered in about a second. What protects people, and how to erase someone from an append-only lake.
---
## Candidate
Analysts need customer behaviour. The security team says: "No personal data in the lake." The proposal:

- the phone number is stored as SHA-256, "so it's anonymous"
- names are removed; birth date, postcode and sex stay for analysis
- raw events are kept for ever, append only

Then a customer asks to be **erased**.

1. Is the hash anonymous?
2. Is a table without names anonymous?
3. How do you erase one person from ten billion events?
4. Who may see what, and how do you know who did?

## Learn
### Words that get mixed up
| Word | Meaning | Still personal data? |
|---|---|---|
| Pseudonym | the name is replaced, and someone can get back | yes |
| Anonymous | nobody can get back, even with other data | no |
| Masked | some readers see `…42`, the data is unchanged | yes |
| Encrypted | readable with the key | yes |

### Quasi-identifiers
Birth date, postcode and sex are harmless one by one. Together they often point to one person. **k-anonymity** asks: how many people share the same combination? If k is 1, someone is alone.

### Four levels of access
1. **Table:** who may use it at all?
2. **Column:** who sees the phone number?
3. **Row:** who sees which country?
4. **Purpose:** what may they use it for? This one is the hardest for technology.

## Trap
"A hash can't be reversed."

That's true for the function, and it doesn't matter. There are only so many phone numbers. Hash them all and compare:

{{table:DE-22:crack}}

In this example the prefix is known and six digits are open, so a million attempts were enough. For all numbers of a country you need a few minutes or hours. The same goes for birth dates, postcodes and e-mail addresses from a list.

**And names removed isn't anonymous either.** 20,000 invented people:

{{table:DE-22:groups}}

With the full birth date, everybody is alone. Whoever knows your birthday and postcode finds your row, and with it everything else in it.

## Solution
**1. Tokens instead of hashes.** Each person gets a random token. Only one protected table links it to the person:

{{py:python/topics/privacy.py:Vault}}

If a value must be computed the same way everywhere, use an HMAC with a secret key, kept in a key service. Without the key, trying all numbers gives nothing. It's still a pseudonym.

**2. Make columns coarser.** Birth year or ten-year bands instead of the date, two digits of the postcode. In the last row, the smallest group has {{cell:DE-22:groups:2:2}} people. Analysts rarely need the birthday.

**3. Erase in one place.** Delete the row in the token table. The events remain for statistics, and no longer lead to a person. This works only if the events contain **no other** personal data: no free text, no address, no combination as above.

If personal data does lie in the lake:
- delete it in Delta or Iceberg, **and** then run cleanup, since old versions still contain the row (DE-11)
- or encrypt per person, and destroy that person's key
- remember copies: exports, backups, training data, a colleague's notebook

**4. Rules at one point.** Policies in the catalog (Unity Catalog, Lake Formation, Snowflake policies), tied to tags such as `phone` and not to single tables. Then a new table with a tagged column is protected from the start. Record each access.

### Lineage makes it possible
"Where is the phone number?" can only be answered with column-level lineage: from which column does each column come? It also shows where a deletion has to reach.

### 60–90 second answer
"No to both. There are few possible phone numbers, so anybody can hash them all and compare. We did that for a thousand in about a second. And birth date, postcode and sex together identify most people, even without a name. I'd use random tokens, and keep the link in one protected table. Birth date becomes a band, postcode two digits, and I'd measure the smallest group. To erase someone, I delete the link, so the events no longer lead to a person, as long as they hold nothing else that's personal. Where real personal data is in the lake, I'd delete and also run cleanup, because old versions keep it. Access rules sit in the catalog, attached to tags, and every access is logged."

## Followups
1. Q: Is adding a salt to the hash enough?
   A: A salt that lies next to the data only stops prepared lists. Whoever has the data has the salt, and can try all numbers again. It must be secret, like a key in an HMAC, and be stored elsewhere.
2. Q: Analysts have to join customers across two companies without exchanging phone numbers. How?
   A: In a clean room, or with a protocol where both sides compare encrypted values. A hash agreed between the two is common, and it's weak for the reason above. I'd ask what they really need. Often it's only the size of the overlap.
3. Q: Your smallest group has 92 people. Safe?
   A: Safer, not safe. If all 92 have the same diagnosis, I know yours without finding your row. Several published tables can also be combined. For public statistics, look at differential privacy, which adds measured noise.
4. Q: A person must be erased, but the tax office requires invoices for ten years.
   A: Both can hold. The legal duty covers the invoice, not the browsing history. Move what's required to a restricted area with an end date, and erase the rest. The rule comes from the legal team. We make sure that it can be carried out and proven.
5. Q: Developers want production data for tests.
   A: Invented data with the same shapes and edge cases is best. If it must be real, use tokens and coarser columns, in a protected environment, for a limited time. A copy of production on laptops is how many leaks begin.
6. Q: How do you find personal data that nobody has declared?
   A: Scan samples of all columns for patterns such as e-mail or phone, and look at names and lineage. The result is a suggestion for the table's owner to confirm. Free text fields are the worst: people write anything into them. Treat them as personal by default.

## Cards
- Q: [Trap] Why isn't a hashed phone number anonymous? | A: There are few possible numbers. Hash them all and compare.
- Q: [Definition] Pseudonymous against anonymous? | A: Pseudonymous: someone can get back to the person. Anonymous: nobody can, even with other data.
- Q: [Definition] What is a quasi-identifier? | A: A harmless column that identifies people together with others, such as birth date with postcode.
- Q: [Definition] What does k-anonymity measure? | A: The size of the smallest group of people with the same combination of values.
- Q: [Technique] How do you erase a person from an append-only lake? | A: Events hold only a random token. Delete the link between token and person.
- Q: [Trap] You deleted a row from a Delta or Iceberg table. Is it gone? | A: Not from old versions. Cleanup has to remove the old files.
- Q: [Trap] Does a salt stored next to the data help? | A: Only against prepared lists. It must be secret and stored elsewhere.
- Q: [Architecture] Why tie access rules to tags? | A: New tables with a tagged column are protected without another rule.
- Q: [Use] What does column-level lineage give privacy? | A: It shows where a personal value went, and where a deletion must reach.
- Q: [Technique] When is an HMAC the right choice? | A: When several systems must compute the same pseudonym, with a key kept in a key service.

## References
- [GDPR, article 17: right to erasure](https://gdpr-info.eu/art-17-gdpr/)
- [NIST SP 800-188: de-identifying government datasets](https://csrc.nist.gov/pubs/sp/800/188/final)
- [Databricks: row filters and column masks](https://docs.databricks.com/aws/en/data-governance/unity-catalog/filters-and-masks/)
