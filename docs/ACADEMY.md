# Senior Data Engineering & Architecture Interview Academy

Page: `/interview.app/academy/`. Sources: `interview/academy/`. For people with senior, staff or
principal experience: answer first, meet the interviewer's follow-ups one at a time, then compare with a
reference built on code that ran.

## Rules

- **Sources are `interview/academy/{modules,cases,mocks}/`, `evidence/` and `visuals.py`; the page data and the decks are
  GENERATED** by `python3 interview/academy/build.py --decks` (CI runs `--check`, standard library only).
  Never edit `interview.app/academy/data/` or `decks/`.
- **Never type a measured number.** Write `{{SP-01:1_baseline_aqe_off:median}}`; the build reads it from
  `evidence/SP-01/metrics.json`, and an unknown token fails the build.
  SQL results, SQL text and Python source in a case are tokens too (`{{table:…}}`, `{{sql:…}}`, `{{py:…}}`), so a page
  cannot differ from the code that was tested. After changing SQL, run `python interview/academy/sql/lab_sql.py --write`.
- **Evidence labels:** Executed (we ran it; the lab is in the repo), Published (cited), Reconstructed,
  Hypothetical (invented for practice). DuckDB proves that SQL is *correct*. It is never evidence of Spark performance.
- Every Spark variant must return the same result as its siblings, or the lab says explicitly that it is wrong.
- Spark evidence comes from `local[4]` on one machine: no network shuffle, no executor loss, warm page cache.
  Say so. Quote mechanisms and ratios, not seconds. Run the Spark labs one at a time.
- Original practice problems. Never call one real, verbatim or company-attributed (the build fails on it).
- Answers never enter `modules.json`, `cases.json` or `mocks.json`, the candidate files; the page fetches the answer
  files only after the visitor answers. In the decks, model answers to follow-ups are in the speaker notes.
- Module ids never change: they are deep links (`#sp-01`), deck names and flashcard ids.
- Scores are the visitor's own (`ps.academy.v1`, on the device). Mastery needs three unaided attempts on three
  different days. Reading never counts, and nothing here predicts an interview result.

## Adding a module

One file in `modules/`: frontmatter, then `Candidate`, `Learn`, `Trap`, `Solution`, `Followups` (five or more),
`Cards` (ten or more), `References`; a function in `visuals.py`; at least one lab that exists. The file-name
prefix sets the order. Then run the build and look at the page and the deck.

## Adding a case or a mock interview

- **Case:** `cases/NN-name.md` with `Phase 1` to `Phase 8` (each an ask, then `### Answer`), `Cards` (five or more) and
  `References`; a visual; a `sql/2x_*.sql`, `7x_` or `8x_` file with asserted results; a pure rule in `python/cases/rules.py`, `rules_2.py` or `rules_3.py` that must equal
  the SQL; and a two-variant comparison in `spark/case_plans.py`. Phase names and points (100 in total) are fixed in `build.py`.
- **Mock:** `mocks/NN-name.md`, five or more questions, each with a checklist (4 to 6), a clarifying probe, a harder probe,
  a strong answer and revision links. The visitor marks the checklist: 70% or more brings the harder probe.
- **The page never grades free text.** `mocks/challenges.json` only matches words such as "broadcast" to choose a challenge.
- A lab can write `evidence/<ID>/tables.json`; `{{table:ID:name}}` shows it, `{{plan:ID:run:first:last}}` quotes a recorded plan.
- Measure before you write. Spark 4.3 truncates a mistyped UDF result where older settings gave NULL; the lab caught it.
- **Table formats:** `spark/lakehouse.py` runs Delta on Spark 4.3 and Iceberg on Spark 4.1, in a second environment, because Iceberg has
  no runtime for 4.3 yet. Run `lake_tables.py` afterwards. `{{cell:ID:table:row:column}}` quotes one recorded value.
- **Hudi:** `spark/hudi_lab.py` (DE-26) runs in the same second environment. If Maven Central answers 429, download the bundle once, compare its sha1 and set `HUDI_JAR`.
  Renaming a column and CDC queries failed there. The CDC failure was a Jackson version clash with Spark 4.1.4; the rename wasn't explained. The pages claim nothing about either.
- **A check on an empty list passes.** The first Kafka ordering check had read nothing. `drain()` now fails if it reads nothing.
- **Test the advice, too.** "Merge on a key" was in the SQL-16 text until the lab showed that Iceberg wrote the key twice.
- **Modeling modules** (`01*-dm-*.md`) also have `### The model` (one row is, key), `**Lineage:**` and `## Complications`. Their labs are `sql/3x_dm_*` and `sql/4x_dm_*`:
  tiny tables, a wrong query and a right one. `sql/bench_layouts.py` (DM-16) writes `evidence/DM-16/`.
- If a "better" Spark variant is not faster, say so. CASE-02 keeps such a result on purpose.

## Notebooks and worksheets

- **Notebook:** `notebooks/NN-name.md`, three or more exercises, each with checks, a hint, a solution and a tempting wrong answer.
  `notebooks.py` turns it into a practice notebook and a solution notebook in `interview.app/academy/notebooks/` (GENERATED).
- **Run it before you commit:** `python interview/academy/notebooks_run.py --write NB-01`. The solution must pass every check, the wrong answer must fail one, and an untouched
  notebook must run without an error. The outputs go to `evidence/notebooks/` and are shown in the solution notebook. CI repeats this for the Python ones; SQL and Spark are run by hand.
- A check never compares seconds. Spark checks count shuffles, rows and files in the executed plan.
- The Colab links point to `main`, so a new notebook opens there only after the merge.
- **Worksheet:** `worksheets/NN-name.md` with `[field: …]`, `[lines: n]`, `[grid: … ; n]`, `[box: mm]` and `[blank]`. Must fit on two printed pages; `print()` prints only the sheet.

## Two measurement traps we fell into

- **`inputBytes` read almost zero** for a six-million-row scan. Parquet's vectored reads on the local filesystem
  bypass Hadoop's counter, so `forensics.py` disables them. Cross-check any metric that looks too good.
- **The first spill lab did not spill where expected.** Filtering `row_number() = 1` lets Spark drop rows before
  the shuffle (`WindowGroupLimit`). The lab now uses `lag()`, which needs every row.

## Curriculum status (2026-12-28)

Nine batches are done; the academy is not finished. A module counts only when it has everything listed above.

| Area | Target | Done | Which |
|---|---:|---:|---|
| Dimensional modeling modules | 15 | 16 | DM-01 omnichannel retail, 02 grain, 03 three kinds of fact, 04 factless, 05 conformed, 06 dates and flags, 07 change types, 08 keys, 09 late data, 10 bridges, 11 hierarchies, 12 measures, 13 Data Vault, 14 bitemporal, 15 semantic model, 16 star, snowflake or wide |
| SQL topic decks | 25 | 25 | SQL-01 tuning, 02 NULLs, 03 joins and fan-out, 04 windows, 05 latest record, 06 CTEs, 07 rollup, 08 sessions, 09 funnels and cohorts, 10 as-of joins, 11 Type 2, 12 moving filters, 13 partitions, 14 join algorithms, 15 estimates, 16 concurrent commits, 17 materialized views, 18 MERGE, 19 incremental, 20 recursion, 21 JSON, 22 sets, 23 other engines, 24 reconciliation, 25 timed interview |
| Python and PySpark topic decks | 25 | 25 | PY-01 GIL, 02 mutability, 03 structures, 04 generators, 05 transformations, 06 parsing, 07 ordering, 08 identity, 09 time and money, 10 files, 11 retries, 12 contracts, 13 settings and secrets, 14 modular design, 15 testing, 16 profiling, 17 asyncio, 18 checkpoints, 19 pandas, Polars, Arrow, 20 schema changes, 21 pagination, 22 databases, 23 UDFs, 24 operations, 25 pipeline interview |
| Data engineering topic decks | 25 | 26 | DE-01 skipping, 02 plans, 03 stages, 04 shuffle, 05 joins, 06 skew, 07 partitions, 08 caching, 09 memory, 10 Parquet, 11 table formats, 12 clustering, 13 layers, 14 CDC, 15 Kafka, 16 watermarks, 17 exactly once, 18 orchestration, 19 quality, 20 incidents, 21 cost, 22 privacy, 23 vector search, 24 capacity, 25 system design, 26 Apache Hudi |
| Spark investigations | 5, then more | 5 | SP-01 to SP-05 |
| Dashboard and BI | | 1 | BI-01 executive dashboard validation |
| Integrated business cases | 25 | 25 | CASE-01 to CASE-25: every domain on the brief's list |
| Mock interviews | 25 | 25 | MOCK-01 to 25: SQL (01, 06, 07), modeling (08, 09), Python (03, 10, 11), Spark (02, 23), streaming, tables, quality, orchestration, cost, privacy, generative AI, metrics, system design (04, 14, 15), incident, migration, leadership, final round |
| Notebooks | | 12 | NB-01 to 12, 43 exercises: SQL and modeling (5), Python (4), Spark (3); each with a solution notebook |
| Printable worksheets | | 10 | WS-01 to 10: scoping, model, SQL, Spark plan, failures, incident, design, scorecard, story, study week |
| Flashcards | 750 | 1,151 | `cards.json` |
| Labs | 50 | 177 | 57 Python, 64 SQL files, 2 layout benchmarks, 1 comparison of four engines, 46 Spark, 2 Kafka, 3 PostgreSQL, 1 Airflow, 1 FAISS (each case adds one Python, SQL and Spark lab) |

Not started: warehouse-specific runs
(Snowflake, BigQuery, Databricks, Trino). No cluster or warehouse account was available, so statements about those
engines come from their documentation and are not labelled Executed.
