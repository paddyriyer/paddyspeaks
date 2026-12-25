---
id: DM-14
title: Bitemporal: what was true, and what did we know?
area: Dimensional modeling
minutes: 55
visual: dm14
labs: sql/42_dm_bitemporal.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: A raise is recorded late and then corrected. Payroll, back pay and the auditor each need a different answer from the same four rows.
---
## Candidate
Eva earns 5,000 from 1 January. Then:

- **20 March:** HR records a raise to 5,500, valid from **1 February**.
- **10 April:** HR corrects it: the raise was to 5,400.

Payroll ran on 31 January, 28 February and 31 March.

1. How much did we pay Eva each month?
2. How much do we owe Eva, or does Eva owe us?
3. The auditor asks: "On 25 March, what did the system say about February?"

Your dimension is Type 2. Can it answer?

## Learn
### Two clocks
| Clock | Question | Columns |
|---|---|---|
| **Valid time** | When was it true in the world? | `valid_from`, `valid_to` |
| **Known time** (system time) | When did our system say so? | `known_from`, `known_to` |

Type 2 has the first clock only. A table with both is **bitemporal**.

### The rule for changes
Never change what a row says. Only end it: set `known_to` to now, and insert what we believe from now on. So each past belief can still be read.

### Reading
Any question needs **two** dates: "for February, as known on 25 March". If someone gives you only one, ask for the other.

## Trap
A Type 2 table after both corrections:

{{table:42_dm_bitemporal:wrong_type_2}}

It says that we paid 5,400 in February. We paid 5,000. The table is right about Eva's salary, and wrong about what we did, because the correction has overwritten what we believed at the time.

## Solution
**The four rows.** The first belief was ended on 20 March and replaced by two rows. Then the 5,500 was ended and replaced by 5,400:

{{table:42_dm_bitemporal:rows}}

**One lookup with two dates:**

{{sql:42_dm_bitemporal:both_clocks}}

{{table:42_dm_bitemporal:both_clocks}}

1. **Paid:** use the payday as the known date. 5,000, 5,000 and 5,500.
2. **Still owed:** today's knowledge minus what was paid. 400 for February, minus 100 for March. So we owe Eva 300.
3. **The auditor:** on 25 March, February was 5,500. That number was never paid and isn't true today, but it's the right answer.

**Two tests:**

{{table:42_dm_bitemporal:tests}}

### When a snapshot is enough
Two clocks make each query harder. If the only question is "what did we report at month end?", keep a **copy of the closed month**. It's simpler, and it's exactly what was signed. Bitemporal pays off when corrections go back in time often and somebody has to explain any day: pay, insurance, prices, credit risk.

### The model
| Table | One row is | Key |
|---|---|---|
| `salary` | one belief about one period of one employee | employee, `valid_from`, `known_from` |
| `fact_payslip` | one payment | employee, month, run |

The payslip is a fact of its own. What we paid is an event and should be recorded, not worked out again.

**Lineage:** HR system → end the old belief, insert the new → payroll reads with (month, payday) → back pay reads with (month, today).

### 60–90 second answer
"Type 2 tells us when something was true. It doesn't tell us when we knew it, so after a correction it claims that we paid 5,400. I'd add a second pair of dates, known from and known to. A correction ends the old row in known time and inserts the new belief. Nothing is overwritten. Each question then has two dates: payroll asks for February as known on 28 February and gets 5,000. Back pay is today's knowledge minus what was paid: 400 for February, minus 100 for March, so 300. The auditor's question is February as known on 25 March. If all they need is month-end reports, I'd store closed snapshots, because they're simpler."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| Two corrections on the same day | The order isn't clear | A timestamp and a sequence for known time, not a date |
| Reports for normal users | They forget the second clock | A view with "as known now", which looks like Type 2 |
| Joining to a department table with two clocks | Four conditions per join | Fix both dates first, then join the two results |
| Personal data must be erased | The past must not change, but it has to | Erase the personal columns; keep dates and keys, and log it |

## Followups
1. Q: Can Delta Lake or Iceberg time travel replace known time?
   A: For a few days, yes. But old versions are removed by cleanup, and a version belongs to the whole table, not to one fact. A reload creates versions that mean nothing to the business. If you need to answer for years, store the dates in the data.
2. Q: How do you load this from a source that only sends current values?
   A: Known time is when we loaded it. Valid time has to come from the source. Without an effective date, I can only say when we first saw it, and I'd document that. You can't invent the first clock.
3. Q: How many rows does one correction in the middle create?
   A: Up to three new ones: the part before, the corrected part and the part after. And the old row is ended. That's why I'd write one well-tested procedure for changes and never edit by hand.
4. Q: Why do you keep payslips, if you can work out what was paid?
   A: Because they can differ: a manual payment, a bug in the payroll run, a different rounding. The calculation says what we should have paid with the knowledge of that day. Comparing the two is a good control.
5. Q: Does the SQL standard help?
   A: SQL:2011 defines both application-time periods and system-versioned tables. Support differs: SQL Server and MariaDB have system versioning, for example, and MariaDB also has application-time periods. In most warehouses you write the columns and conditions yourself, so put them into a view or a function.
6. Q: How do you make it fast?
   A: Most queries want today's knowledge. Keep these rows apart, by partition or clustering on "known_to is open", and the history of corrections isn't read. The history grows with corrections, not with time, so it's usually small.

## Cards
- Q: [Definition] What are the two times in a bitemporal table? | A: Valid time: when it was true. Known (system) time: when our system said so.
- Q: [Limit] What can Type 2 not tell you after a correction? | A: What we believed before the correction.
- Q: [Rule] How do you correct a bitemporal row? | A: End it in known time and insert the new belief. Never overwrite the value.
- Q: [Pattern] What did payroll use for February? | A: Valid date in February, known date on the payday.
- Q: [Pattern] How do you compute back pay? | A: The value as known today minus the value as known on the payday, per month.
- Q: [Trap] An auditor asks what we said about February. What's missing? | A: The second date: as known on which day?
- Q: [Decision] When is a stored month-end copy better than bitemporal? | A: When the only question is what was reported at each close.
- Q: [Limit] Why isn't table time travel a replacement for known time? | A: Old versions are cleaned up, and a version covers the whole table, not one fact.
- Q: [Data quality] Which two tests does a bitemporal table need? | A: No overlap in both times at once, and exactly one value for each valid date and known date.
- Q: [Usability] How do you protect normal users from the second clock? | A: With a view that shows only what's known now.

## References
- [Temporal database (Wikipedia)](https://en.wikipedia.org/wiki/Temporal_database)
- [Martin Fowler: bitemporal history](https://martinfowler.com/articles/bitemporal-history.html)
- [MariaDB: bitemporal tables](https://mariadb.com/docs/server/reference/sql-structure/temporal-tables/bitemporal-tables)
