---
id: PY-06
title: Parsing bad input: reject it, never repair it by accident
area: Python for data
minutes: 40
visual: py06
labs: python/topics/parsing.py, python/tests/test_topics_2.py
evidence: EXECUTED on Python 3.13; tests run in CI
summary: Removing everything except digits turns (45.00) into +45. One regular expression needs four times longer for every two extra letters.
---
## Candidate
Partners send CSV files with an `amount` column. A colleague cleans it like this:

{{py:python/topics/parsing.py:wrong_amount}}

Real values from last week:

`1,234.50` · `(45.00)` · `-12.30` · `1.234,50` · `1e3` · `NaN` · `12,50`

1. What does the function return for each?
2. Write a safe version, and a reader for the file. Fields may contain line breaks and quotes. Some lines are broken, and one bad line must not stop the file.

## Learn
### Three levels of wrong
| Level | Example | Reaction |
|---|---|---|
| The file | Header changed, wrong delimiter | Stop. Every row would be wrong |
| The row | Too few columns, broken character | Put it in quarantine with line number and reason |
| The value | `N/A` in an amount | Quarantine the row, or NULL if the contract allows it |

### Say what is allowed
A parser that *removes* unknown characters accepts everything. A parser that *matches the whole text* against a known form accepts only that. With `fullmatch`, a surprise becomes an error with a reason, and not a number.

### Some text can't be decided
`1,234` is one thousand in New York and about one in Berlin. No code can know. The file's contract must state the decimal mark.

### CSV is not `split(",")`
A quoted field may contain commas, quotes and line breaks. So a *line* isn't a *row*, and cutting a file at any line break to read it in parallel can cut a row in half.

## Trap
{{table:PY-06:amounts}}

Nothing fails except `NaN`. A refund of 45 becomes a sale of 45, so the total is wrong by 90. `1.234,50` becomes about one, and `1e3` becomes 13.

The danger is the *plausible* number. An exception would have been found on the first day.

## Solution
{{py:python/topics/parsing.py:parse_amount}}

- The caller says which decimal mark applies.
- `Decimal`, because money must not be rounded in binary.
- `1e3` and `NaN` are rejected. `Decimal("NaN")` would work, and that's the problem: one NaN makes a whole sum NaN.

{{py:python/topics/parsing.py:read_rows}}

- `utf-8-sig` removes the invisible mark that Excel writes. Otherwise the first column has a name that looks right and doesn't match.
- Unknown bytes become a visible sign, and the row is rejected as `encoding`.
- `strict=True` reports broken quotes instead of guessing.

**A slow regular expression.** Check this pattern: `^(\w+\s?)*$`. Text of only `a`, followed by `!`:

{{table:PY-06:regex}}

A repeat inside a repeat can split the same letters in very many ways, and each is tried before the answer is no. One long, bad value stops the job without an error. Write patterns in which each character has only one possible role, and limit the length before you match.

### 60–90 second answer
"The function deletes what it doesn't understand, so a bracketed negative becomes positive and a European number becomes tiny. I'd match the complete text against the format we agreed on, with the decimal mark as a parameter, and reject everything else with a reason. For the file, I use the csv module, not split, because fields can contain commas and line breaks. A changed header stops the file; a bad row goes to quarantine with its line number, and the load goes on. I'd watch the rejection rate and stop above a limit. And I check regular expressions for nested repeats, because one bad value can keep them busy for hours."

## Followups
1. Q: The partner says: "Just treat bad amounts as zero."
   A: Then a missing amount and a free product look the same, and averages are wrong without a trace. I'd offer NULL plus a reason column, and a daily list back to the partner. If the business insists, it's their written rule, with a counter next to it.
2. Q: 3% of rows are rejected today. Usually it's 0.1%. Do you publish?
   A: No. Such a jump normally means the format changed, not that the data got worse. Stop before the commit, show the most frequent reasons with samples, and keep yesterday's table. The limit belongs in the configuration, per source.
3. Q: How do you correct quarantined rows later?
   A: Store the raw line, file name, line number, reason and parser version. After a fix, run the same file again. Because the target is keyed, good rows change nothing and the repaired ones are added. Never edit quarantine by hand.
4. Q: The file has 80 GB. How do you read it in parallel?
   A: Only if I know that no field contains a line break; then I can split at line ends. Otherwise one reader finds the row borders, or I ask for Parquet or many smaller files. In Spark, `multiLine` for CSV has the same price: one file is one task.
5. Q: A field starts with `=HYPERLINK(...)`. Do you care?
   A: Yes, if anyone opens our export in a spreadsheet, where it would run as a formula. I store the original text and escape it on export to CSV for people. It's an output problem, so I don't change the stored data.
6. Q: How would you test this parser?
   A: A table of real examples with expected values, including those that must fail. Then a property: format any valid Decimal, parse it, and get the same value. And each new surprise from production becomes one more row in the table.

## Cards
- Q: [Trap] re.sub(r"[^0-9.]", "", "(45.00)") returns what, and why is it bad? | A: 45.00. The brackets meant negative, so a refund becomes a sale.
- Q: [Technique] match, search or fullmatch for validating a value? | A: fullmatch. The whole text must have the allowed form.
- Q: [Correctness] Is 1,234 a thousand? | A: It depends on the country. The contract must state the decimal mark; code can't decide it.
- Q: [Trap] Why is line.split(",") not a CSV parser? | A: Quoted fields may contain commas, quotes and line breaks.
- Q: [Diagnosis] The first column exists but lookups by its name fail. Likely cause? | A: A byte order mark at the start of the file. Read with utf-8-sig.
- Q: [Performance] What makes a regular expression take exponential time? | A: A repeat inside a repeat over the same characters, when the text finally does not match.
- Q: [Design] When do you stop the file and when only the row? | A: Stop the file when the header or format is wrong. Quarantine the row when only that row is bad.
- Q: [Trap] Decimal("NaN") does not raise. Why does that matter? | A: One NaN turns the whole sum into NaN. Reject non-finite values explicitly.
- Q: [Recovery] What must a quarantine record contain? | A: Raw text, file, line number, reason and parser version, so that it can be replayed.
- Q: [Operations] The rejection rate jumps from 0.1% to 3%. First thought? | A: The source changed its format. Stop before publishing and look at the top reasons.

## References
- [Python: csv](https://docs.python.org/3/library/csv.html)
- [Python: re](https://docs.python.org/3/library/re.html)
- [OWASP: regular expression denial of service](https://owasp.org/www-community/attacks/Regular_expression_Denial_of_Service_-_ReDoS)
