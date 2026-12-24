---
id: PY-08
title: Identity: is it the same event, or an equal one?
area: Python for data
minutes: 40
visual: py08
labs: python/topics/identity.py, python/tests/test_topics_2.py
evidence: EXECUTED on Python 3.13; tests run in CI
summary: hash() gives a new answer in every process, joined strings lose their borders, and two equal purchases can both be real.
---
## Candidate
Events come at least once, so some arrive twice. Before writing, a colleague creates a key:

```python
key = hash(str(user_id) + str(product_id) + str(amount))
if key not in seen: write(event)
```

`seen` is loaded from a table, where earlier runs stored their keys.

Find at least four problems. Then design the key.

## Learn
### Two questions that sound the same
- **Is it the same event?** The producer sent it twice. Keep one.
- **Is it an equal event?** Somebody bought the same coffee twice in a minute. Keep both.

Content alone can't tell them apart. Only an id created **where the event happened** can.

### Where the id comes from
| Source of the id | Good for | Weakness |
|---|---|---|
| The producer's own event id | Everything | The producer must reuse it when it sends again |
| Position: topic, partition, offset, or file and line | Repeated reading by us | If the producer sends twice, there are two positions |
| Business key, such as order and line number | Current state | Needs a version for changes |
| Hash of the content | Files without any id | Treats equal events as one |

### What a hash must fulfil
Same input, same result: on any machine, after an upgrade, next year. So the *bytes* that go in must be defined exactly.

## Trap
Three starts of Python, the same text:

{{table:PY-08:runs}}

`hash()` of a string is random for each process, for security reasons. Within one run, all tests pass. After a restart, no stored key matches, and every event is written again.

The other three problems:

- **Lost borders.** User 1 with product 23 and user 12 with product 3 both give `123`.
- **Unstable text.** `10.0` and `10.00` are the same amount and different strings.
- **Equal events.** The second coffee disappears.

## Solution
{{py:python/topics/identity.py:stable_id}}

JSON keeps the borders, and it keeps `null`, `""` and `"None"` apart. Floats are refused, because their text isn't a stable identity.

Then accept each id once, and look at the content too:

{{py:python/topics/identity.py:Inbox}}

The same id with **different** content isn't a duplicate. It's a bug in the producer or a missing version. If you drop it silently, you lose a correction.

In production `seen` is a unique key in the target, written in the same transaction as the row. A separate set in memory is lost in a crash.

**How long must the hash be?** Chance that any two ids are equal by accident:

{{table:PY-08:odds}}

32 bits isn't enough for anything. 64 bits is acceptable for some millions of rows. At a billion rows use 128 or more: a collision would merge two customers without an error.

### 60–90 second answer
"First, hash() on strings is different in each process, so stored keys never match again. Second, joining strings without a separator lets different values collide. Third, amounts have several text forms. Fourth, and most important, the content can't tell a repeated message from a second, equal purchase. I'd ask the producer for an event id that's created once and reused on every retry. If there isn't one, I use the source position, which protects against our own rereads. Where I need a hash, I take SHA-256 over canonical JSON. I enforce uniqueness in the target, in the same transaction, and I report the same id with other content as a conflict."

## Followups
1. Q: The producer creates a new UUID for each attempt to send.
   A: Then the id names the attempt and not the event, and retries look new. The id must be created before the first attempt and stored with the event. Until that's fixed, use a business key such as order number and event type.
2. Q: How long do you remember ids?
   A: At least as long as a repeat can come: the retention of the source plus the longest replay. With a unique key in the target table that's automatic. In a stream, state is limited, so I'd state the window, and let the final table catch older repeats.
3. Q: The table has 20 billion rows. Checking each id is expensive.
   A: Limit the search. If the event date is part of the key and the repeat has the same date, only that partition is read. A merge with the partition in the condition does this. A Bloom filter can rule out most new ids, and a hit still needs a real check.
4. Q: You use a UUID as the key. Any performance concern?
   A: A random UUID spreads neighbouring rows over all files, so min and max statistics are useless. Version 7 starts with a timestamp, so new ids lie together. And don't use the id for clustering if queries filter by date.
5. Q: Privacy: is the SHA-256 of an e-mail address anonymous?
   A: No. Anyone can hash a list of known addresses and compare. It's still personal data. Use a keyed hash with a secret that's stored elsewhere, and plan what happens when somebody asks for deletion.
6. Q: Does Spark have the same problem with `hash()`?
   A: Spark's `hash` and `xxhash64` are stable between runs. But `hash` has only 32 bits, so collisions are normal, and `hash(a, b)` ignores NULLs in a way that can make different rows equal. For ids I use `sha2` over a canonical text.

## Cards
- Q: [Trap] Why can't you store Python's hash() of a string as a key? | A: It is randomised per process. After a restart the same string has a different hash.
- Q: [Trap] What is wrong with hashing a + b? | A: The border is lost: "1" + "23" equals "12" + "3". Use a separator that can't occur, or canonical JSON.
- Q: [Correctness] Two events have equal content. Duplicate? | A: Not necessarily. They may be two real events. Only an id from the source can tell.
- Q: [Design] When must a producer create the event id? | A: Before the first attempt to send, and reuse it for every retry.
- Q: [Data quality] The same id arrives with different content. What do you do? | A: Report a conflict. Dropping it may lose a correction.
- Q: [Definition] Which repeats does topic, partition and offset protect against? | A: Our own rereads. Not a producer that sends the event twice.
- Q: [Performance] Is a 32-bit hash enough for a key? | A: No. With 100,000 rows a collision is already more likely than not.
- Q: [Recovery] Where should the set of seen ids live? | A: As a unique key in the target, in the same transaction as the row.
- Q: [Trap] Is a hashed e-mail address anonymous? | A: No. Known addresses can be hashed and compared. Use a keyed hash, and treat it as personal data.
- Q: [Performance] Why can random UUIDs hurt a large table? | A: Neighbouring rows spread over all files, so file statistics can't skip anything.

## References
- [Python: hash randomisation](https://docs.python.org/3/using/cmdline.html#envvar-PYTHONHASHSEED)
- [Python: hashlib](https://docs.python.org/3/library/hashlib.html)
- [RFC 9562: UUIDs](https://www.rfc-editor.org/rfc/rfc9562)
