# Senior Data Engineering & Architecture Interview Academy: sources

The page is `/interview.app/academy/`. Everything it shows is built from this folder.
How it works, the rules and the honest curriculum status: `docs/ACADEMY.md`.

| Folder | Contents | Run |
|---|---|---|
| `modules/` | One Markdown file per module: question, explanation, trap, solution, follow-ups, cards, references | `python3 interview/academy/build.py` |
| `cases/` | One file per integrated case, eight phases | same |
| `mocks/` | Mock interviews, plus `challenges.json` (what the interviewer pushes back on) | same |
| `python/` | Ingestion, validation, CDC, checkpoint and reconciliation labs; `python/cases/` holds the case pipelines, `python/topics/` the topic labs | `python3 -m pytest interview/academy/python/tests` |
| `sql/` | Runnable SQL with expected results | `python3 interview/academy/sql/lab_sql.py` (`--write` records results for the pages); `bench_layouts.py` for DM-16, about 30 s |
| `spark/` | Spark investigations; each writes `evidence/<case>/` | `python3 interview/academy/spark/sp01_skew.py`, `case_plans.py CASE-05`, `topics.py DE-05`, `lakehouse.py delta conflicts` (Delta and Iceberg; versions in the file) |
| `kafka/` | One real broker, crashes and transactions | `KAFKA_HOME=… python3 interview/academy/kafka/lab.py` |
| `evidence/` | Generated: metrics, plans, EVIDENCE.md. Never edit | |
| `visuals.py`, `decks.py` | One diagram source for SVG and PowerPoint; the deck generator | `python3 interview/academy/build.py --decks` |

Setup for the SQL and Spark labs (Java 17 or 21 is needed for Spark):

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r interview/academy/requirements.txt
```

`ACADEMY_DATA` sets where synthetic data goes; allow 3 GB. Run Spark labs **one at a time**: two at
once compete for the same cores and spoil both sets of timings.
