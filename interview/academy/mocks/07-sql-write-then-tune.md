---
id: MOCK-07
title: "SQL under load: write it, then make it fast"
level: Senior to Staff
minutes: 50
summary: Correct first, then quick. The numbers come from plans that were executed for this course.
---
## Q: Advanced SQL correctness
For each question in a search log you need the three best hits, together with the text of the document. `hit(question, doc, score)` has a million rows, `doc(doc, body)` has 50,000. Write it.
### Checks
- `row_number()` per question, by score descending
- A second sort key for equal scores
- Filter on the rank outside the window
- Joined the text, without losing hits
- Said what happens with fewer than three hits
### Probe
Would `rank()` be right as well?
### Probe answer
Only if you want all hits with an equal score. With `rank()`, ties can give four or more rows. With `row_number()`, there are at most three.
### Hard
Where do you join the text: before ranking or after?
### Hard answer
After. Before, the text travels through the shuffle and the sort for every hit, though nearly all are thrown away.
### Strong
"I number hits per question by score descending, then by doc, so that the same run gives the same result. I keep numbers 1 to 3, and only then join the text. The result is the same as joining first, and the wide column is carried by 60,000 rows and not by a million."
### Revise
SQL-05, PY-07, CASE-24

## Q: Execution-plan interpretation and performance
These are both versions in Spark, executed on the same data. Text first: {{CASE-24:1_text_joined_first:shuffle_write}} MB shuffled. Text last: {{CASE-24:2_text_joined_last:shuffle_write}} MB. The amount read is the same. Explain both facts.
### Checks
- The wide text column went through the shuffle for all hits
- Late: only ids and scores are shuffled
- The document table is read completely in both cases
- Said that the optimiser doesn't make this change by itself
- Mentioned when reading could shrink too
### Probe
Spark removes unused columns by itself. Why not here?
### Probe answer
The text *is* used, at the end. Dropping it before the window and fetching it again would mean changing the order of join and window, and Spark doesn't do that.
### Hard
Would a broadcast of the document table solve it?
### Hard answer
It saves the shuffle of the join and not that of the window. The text would still be attached to a million rows before they're sorted. The order of the steps matters more here than the join strategy.
### Strong
"The window needs all hits of a question in one place, so everything that's attached to a hit moves with it. If I attach 2,000 characters first, that's what I pay for. The read volume stays, because I scan the document table for the final join in both cases. If it could be looked up by key, that would shrink too."
### Revise
DE-04, CASE-24, DE-02

## Q: Advanced SQL correctness
A view combines sales of three channels with `UNION`. You're asked to make it faster and *guarantee* the same numbers. What do you do?
### Checks
- Knows that UNION removes duplicates over all columns
- Proposes UNION ALL
- Checks whether duplicates exist before changing it
- Distinguishes duplicates within a channel and between channels
- Says that UNION may already have lost real sales
### Probe
The row count is 14 lower with `UNION` than with `UNION ALL`. Which is right?
### Probe answer
Unknown until you look at the 14. If they have a receipt number and it's the same, they're repeats. If there's no number, they may be real sales of equal goods.
### Hard
They're real repeats from the source. Do you keep `UNION`?
### Hard answer
No. Remove them where they arise, with a key and a rule. Then `UNION ALL`. Otherwise the view pays for a comparison of all columns forever, and hides the source's problem.
### Strong
"I count both versions first. If they're equal, I switch to `UNION ALL` and add a test on the key. If they aren't, the difference is a finding: either repeats that belong removed at the source, or real sales that the view has been deleting. I show it to the owner before I change the number."
### Revise
CASE-01, SQL-22, SQL-03

## Q: Execution-plan interpretation and performance
In the executed lab, `UNION` shuffled {{CASE-01:1_union:shuffle_write}} MB and `UNION ALL` {{CASE-01:2_union_all:shuffle_write}} MB. The amount read fell too, from {{CASE-01:1_union:input_bytes}} to {{CASE-01:2_union_all:input_bytes}} MB. Why does *reading* fall?
### Checks
- UNION has to compare every column, so every column is read
- UNION ALL lets the optimiser drop unused columns
- Knows columnar storage
- Knows that the final aggregation happens partly before the shuffle
- Can say where it's visible in the plan
### Probe
Where in the plan do you see it?
### Probe answer
In the scan's `ReadSchema`: all columns in one, only the needed ones in the other. And a `HashAggregate` with all columns as keys in the first.
### Hard
Someone adds `select *` around the view. What changes?
### Hard answer
If all columns are really returned, both have to read them. The gain in reading disappears. The one in the shuffle stays.
### Strong
"To find duplicates, Spark needs all columns, including a long receipt text that nobody uses afterwards. With `UNION ALL`, only channel, day and amount matter, so only these are read from Parquet. The amounts are then added up within each task, and only a few hundred rows per task are shuffled."
### Revise
DE-10, DE-02, CASE-01

## Q: Dashboard and communication
A colleague says in the code review: "Your version is right, but mine is easier to read, and it's only 2 seconds slower." What do you answer?
### Checks
- Takes readability seriously
- Asks how often it runs and how the data will grow
- Separates speed from correctness
- Proposes a compromise, such as a named CTE and a comment
- Doesn't make it a matter of pride
### Probe
It runs once a month. Do you still insist?
### Probe answer
No. If both are right, readability wins for a monthly query of 2 seconds. I'd note at which size it should be reconsidered.
### Hard
Their version is only right as long as a column has no NULLs. They say: "It never has any."
### Hard answer
Then it's about correctness and not taste. I'd ask for a test or a constraint that guarantees it. With that, their version is fine.
### Strong
"I'd ask two questions: how often does it run, and what happens at ten times the data? If the answer is 'monthly' and 'nothing', I take the readable one. If it runs every five minutes, 2 seconds matter. And if a silent assumption is in there, I want it as a test. I'd rather have a simple query with a test than a clever one with a comment."
### Revise
SQL-06, PY-05, SQL-25
