---
id: CASE-07
title: Healthcare: full rooms that stand empty, and a patient you can calculate
area: Healthcare
minutes: 75
visual: case07
labs: sql/81_case_healthcare.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-07/EVIDENCE.md
summary: Booked minutes aren't used minutes. And a small number that's hidden can be found again with one subtraction.
---
## Phase 1
A hospital group has 40 clinics. Management says: "The rooms are 95% full, so we need a new building." The nurses say that rooms are often empty. You're also asked to publish the number of patients per district and diagnosis for a health report.

The appointment system knows the room, start, end and status. What do you ask, and which rules apply to the data?

### Answer
**About utilisation:**

| Question | Why |
|---|---|
| Booked or really used? | Cancelled visits and no-shows block a room only on paper |
| What are opening hours, and who maintains them? | It's the denominator |
| Can two appointments overlap? | A group session, or double booking |
| Are planned or actual times recorded? | A visit planned for 30 minutes may take 50 |
| Does cleaning time count as use? | Between operations, it's a lot |

**About privacy:** health data is specially protected, in the EU by the GDPR and in the US by HIPAA. So, before any table:
- Which *purpose* is allowed? Planning rooms needs no diagnosis.
- Who may see single patients? For planning: nobody.
- Below which number of patients is a cell hidden? I'll assume 5, and have the data protection officer confirm it.

**KPIs:** utilisation, no-show rate, waiting time until the next free appointment.

**Freshness:** daily. **Reconciliation:** visits that took place equal the bills.

**A side remark:** a decision about a building needs months of data by hour of the week. An average of 95% may be 100% on Monday mornings and 40% on Friday afternoons.

## Phase 2
Design the model. Then handle this: **a patient visits three doctors on one day in one long appointment, and has four diagnoses.** And the planning team must not see diagnoses.

### Answer
| Table | One row is | Who may read it |
|---|---|---|
| `fact_visit` | one appointment | Planning: room, times, status, patient *key* |
| `fact_room_use` | one uninterrupted use of a room | Planning |
| `dim_room_hours` | opening hours per room and weekday, with validity | Everybody |
| `bridge_visit_diagnosis` | one diagnosis of one visit | Only medical analysis |
| `bridge_visit_doctor` | one doctor in one visit | Planning |
| `patient_identity` | patient key to name and insurance number | Hospital administration, a separate system |

**The complication** is many-to-many, twice. If the visit were joined to four diagnoses, it would have four times as many minutes. In the bridge, it stays one visit. Counts per diagnosis then add up to more than the number of visits, and the report says so.

**Separation is the protection:** diagnoses aren't a hidden column but a different table with its own rights. A hidden column will be visible at some point, through an export or a new view.

**The patient key is random,** not a hash of the insurance number. There are so few possible insurance numbers that somebody can hash them all and compare (DE-22).

Used minutes can be added. Utilisation in percent can't.

## Phase 3
Write two things: utilisation per room for a day with opening hours of 9 to 12, with overlapping visits, a no-show and a visit past closing time. And a table of patients per district and diagnosis, in which no small group can be recovered.

### Answer
**Booked minutes:**

{{table:81_case_healthcare:wrong_sum_of_minutes}}

R2 seems to be full.

**Only visits that took place, cut to opening hours, with overlaps merged:**

{{sql:81_case_healthcare:busy_minutes}}

{{table:81_case_healthcare:busy_minutes}}

In R2, one visit was cancelled, and two ran at the same time. It was in use for one hour of three. No new building.

**The no-show rate** has its own denominator:

{{table:81_case_healthcare:no_shows}}

Cancelled visits don't belong in it. The slot could have been given to somebody else.

**Now the publication. Hiding the small number isn't enough:**

{{table:81_case_healthcare:wrong_small_groups}}

21 − 12 − 7 = 2. Everybody can calculate it.

**So a second number is hidden:**

{{table:81_case_healthcare:protected}}

Now only the sum of both hidden values is known: 9. Which diagnosis has 2 isn't.

## Phase 4
Appointments change constantly: moved, cancelled, extended. Write the step for a room-day and the one that protects small numbers. What do you have to watch for with tests and logs?

### Answer
{{py:python/cases/rules_3.py:room_use}}

{{py:python/cases/rules_3.py:protect}}

`room_use` goes through the visits by start time and only counts what's *after* the last end. This is the interval union from CASE-18, in three lines.

A test for `protect` goes through 300 random tables: there's never exactly one hidden value, and no small one is visible.

**An honest limit:** this protects *one* table with *one* total. If a second report shows the same numbers by age group, the hidden value can perhaps be calculated from both. With many tables, special methods or added noise (differential privacy) are needed. That's for specialists, and I'd say so.

**When a visit moves to another room,** both rooms have to be calculated again. The runtime handles this, because it remembers the old key.

**Tests and logs:**
- No real patient data in tests, never. All data here is invented.
- An error message contains the visit's id, not its content. Logs are read by many people.
- Quarantine contains complete records, so it needs the same protection as the source.

## Phase 5
Before publishing, a job looks for patients who are too easy to recognise: fewer than 5 people with the same postcode, age and sex. It uses `count(*) over (partition by …)` on 3 million rows. It's slow. Improve it.

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Window over all rows | {{CASE-07:1_window_over_all_rows:median}} | {{CASE-07:1_window_over_all_rows:task_s}} | {{CASE-07:1_window_over_all_rows:input_bytes}} | {{CASE-07:1_window_over_all_rows:shuffle_write}} |
| Count groups, then join | {{CASE-07:2_count_groups_then_join:median}} | {{CASE-07:2_count_groups_then_join:task_s}} | {{CASE-07:2_count_groups_then_join:input_bytes}} | {{CASE-07:2_count_groups_then_join:shuffle_write}} |

**The window** sends each complete row through the network, with all columns, so that rows of a group are together. It then sorts them. That's more than 200 MB.

**The alternative** first counts: only the three columns are needed, and they're aggregated before the shuffle. A list of small groups remains, and it's small enough to be sent to all tasks. The second read then only filters.

The shuffle fell to about a tenth. The time only fell by about a third, since the table has to be read twice and there are many small groups in our data (about a fifth of all patients).

**When the window is better:** if every row needs the number, and not only a few. Or if the table is already partitioned by these columns.

**Beyond speed:** the wide details never leave their place in the second version. With sensitive data that's an advantage in itself. Less copying means fewer temporary files with health data on the disks of the cluster.

## Phase 6
Design the page for clinic managers. It should help them to use rooms better. The last version only showed a percentage per room, and nobody knew what to do with it.

### Answer
**A grid:** weekday across, hour down, colour by utilisation. It shows at once that Monday 9–11 is full and Friday afternoon is empty. An average hides exactly this.

**Below, where the time goes:** of 180 open minutes, used, booked but not attended, cancelled too late, never booked. Each has another remedy: reminders for no-shows, a waiting list for cancellations, other hours for what's never booked.

**One measure to act on:** "minutes that could have been given away", by reason.

**What's missing on purpose:** patient names, diagnoses, and no-show rates per *doctor*. The last would be read as a judgement on people, and no-shows depend mostly on the weekday and waiting time.

**100% isn't the goal.** A clinic without reserve has long waiting times for each emergency. The target could be 80%, and the clinic decides it.

Every value under 5 visits is shown as "fewer than 5", in the export too.

## Phase 7
A researcher reports that your published table reveals a patient. It has been on the website for three days. How do you proceed?

### Answer
1. **Take it down now,** within minutes. Also the download file and older versions. Discuss later.
2. **Inform the data protection officer at once.** Under the GDPR there may be a duty to notify the authority within 72 hours. The clock runs from when we know, and it's their decision and not mine.
3. **Secure evidence:** which version, from when to when, how many downloads? Keep the logs.
4. **Understand it:** how was the person recognised? By subtraction in one table, or together with another source, such as a newspaper article?
5. **Extent:** does the same method work for other cells? Check them all.
6. **Repair:** hide additional cells, or coarser groups, such as age in tens. Have somebody *attack* the new version before it goes out.
7. **Prevent:** the check is a step in the pipeline, and without it nothing is published. A second person approves. And a list of everything ever published, because tables can be combined.
8. **Don't** ask the researcher to be quiet. Thank them.

## Phase 8
Defend it. "Anonymise the data, then we can use it for everything. Why so complicated? And why doesn't planning get the diagnosis? It would help to estimate how long visits take."

### Answer
- **"Anonymised"** is a strong claim. Date of birth, postcode and sex are enough to recognise many people. Without a name, it's *pseudonymised*, and all rules still apply. Really anonymous are only sums that are large enough.
- **Duration by diagnosis:** a good wish with another solution. The medical side calculates an *expected duration* per appointment type and gives planning only that number. The purpose is met, and no diagnosis leaves its area.
- **Complicated?** Two tables more, and one check. An incident as in Phase 7 costs more, and above all trust.
- **Cloud:** possible, with encryption, a region in the right country and a contract. The question of *who may read what* remains the same.
- **Limits:** utilisation relies on staff entering the real end. If everybody enters the planned times, the number is only a plan. Check a week in one clinic by observation.
- **My advice to management:** no new building yet. First three months of the grid, and a test with a waiting list for cancelled visits.

## Cards
- Q: [Metric] Room utilisation: why not simply add booked minutes? | A: Cancelled visits and no-shows didn't use the room, and overlaps count twice.
- Q: [Privacy] One small number in a table is hidden, and the total is shown. Safe? | A: No. It can be calculated from the total. Hide a second value.
- Q: [Privacy] Name removed: is the data anonymous? | A: No, it's pseudonymised. Postcode, birth date and sex can identify a person.
- Q: [Privacy] Why isn't a hash of the insurance number a good patient key? | A: All possible numbers can be hashed and compared. Use random keys.
- Q: [Metric] Which visits belong in the denominator of a no-show rate? | A: Those that took place and the no-shows. Not cancelled ones.
- Q: [Model] A visit has four diagnoses. How do you keep its minutes right? | A: Diagnoses go into a bridge table, and minutes stay on the visit.
- Q: [Performance] You need rows from small groups. Alternative to count(*) over()? | A: Count groups first, then broadcast the list of small groups and join.

## References
- [45 CFR 164.514: de-identification of health information](https://www.law.cornell.edu/cfr/text/45/164.514)
- [GDPR, article 33: notification of a breach](https://gdpr-info.eu/art-33-gdpr/)
- [k-anonymity (Wikipedia)](https://en.wikipedia.org/wiki/K-anonymity)
