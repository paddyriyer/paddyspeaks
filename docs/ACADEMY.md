# Senior Data Engineering & Architecture Interview Academy

Page: `/interview.app/academy/`. Sources: `interview/academy/`. For people with senior, staff or
principal experience: answer first, meet the interviewer's follow-ups one at a time, then compare with a
reference built on code that ran.

## Rules

- **Sources are `interview/academy/modules/*.md`, `evidence/` and `visuals.py`; the page data and the decks are
  GENERATED** by `python3 interview/academy/build.py --decks` (CI runs `--check`, standard library only).
  Never edit `interview.app/academy/data/` or `decks/`.
- **Never type a measured number.** Write `{{SP-01:1_baseline_aqe_off:median}}`; the build reads it from
  `evidence/SP-01/metrics.json`, and an unknown token fails the build.
- **Evidence labels:** Executed (we ran it; the lab is in the repo), Published (cited), Reconstructed,
  Hypothetical (invented for practice). DuckDB proves that SQL is *correct*. It is never evidence of Spark performance.
- Every Spark variant must return the same result as its siblings, or the lab says explicitly that it is wrong.
- Spark evidence comes from `local[4]` on one machine: no network shuffle, no executor loss, warm page cache.
  Say so. Quote mechanisms and ratios, not seconds. Run the Spark labs one at a time.
- Original practice problems. Never call one real, verbatim or company-attributed (the build fails on it).
- Answers never enter `modules.json`, the candidate file. In the decks, model answers to follow-ups are in the speaker notes.
- Module ids never change: they are deep links (`#sp-01`), deck names and flashcard ids.
- Scores are the visitor's own (`ps.academy.v1`, on the device). Mastery needs three unaided attempts on three
  different days. Reading never counts, and nothing here predicts an interview result.

## Adding a module

One file in `modules/`: frontmatter, then `Candidate`, `Learn`, `Trap`, `Solution`, `Followups` (five or more),
`Cards` (ten or more), `References`; a function in `visuals.py`; at least one lab that exists. The file-name
prefix sets the order. Then run the build and look at the page and the deck.

## Two measurement traps we fell into

- **`inputBytes` read almost zero** for a six-million-row scan. Parquet's vectored reads on the local filesystem
  bypass Hadoop's counter, so `forensics.py` disables them. Cross-check any metric that looks too good.
- **The first spill lab did not spill where expected.** Filtering `row_number() = 1` lets Spark drop rows before
  the shuffle (`WindowGroupLimit`). The lab now uses `lag()`, which needs every row.

## Curriculum status (2026-12-24)

This is the first batch, not the finished academy. A module counts only when it has everything listed above.

| Area | Target | Done | Which |
|---|---:|---:|---|
| Dimensional modeling modules | 15 | 1 | DM-01 omnichannel retail |
| SQL topic decks | 25 | 2 | SQL-03 joins and fan-out (with historical attribution), SQL-24 reconciliation |
| Python and PySpark topic decks | 25 | 2 | PY-11 retries and ingestion, PY-18 checkpoints (with CDC) |
| Data engineering topic decks | 25 | 0 | The Spark cases cover parts of DE-01, DE-04, DE-06 and DE-07; the decks are not written |
| Spark investigations | 5, then more | 5 | SP-01 to SP-05 |
| Dashboard and BI | | 1 | BI-01 executive dashboard validation |
| Integrated business cases | 25 | 0 | |
| Mock interviews | 25 | 0 | |
| Flashcards | 750 | 117 | `cards.json` |
| Labs | 50 | 17 | 5 Python, 7 SQL files, 5 Spark |

Not started: notebooks, printable assessment worksheets, streaming, lakehouse table formats, warehouse-specific runs
(Snowflake, BigQuery, Databricks, Trino). No cluster or warehouse account was available, so statements about those
engines come from their documentation and are not labelled Executed.
