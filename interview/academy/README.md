# Senior Data Engineering & Architecture Interview Academy: sources

The page is `/interview.app/academy/`. Everything it shows is built from this folder.
How it works, the rules and the honest curriculum status: `docs/ACADEMY.md`.

| Folder | Contents | Run |
|---|---|---|
| `modules/` | One Markdown file per module: question, explanation, trap, solution, follow-ups, cards, references | `python3 interview/academy/build.py` |
| `cases/` | One file per integrated case, eight phases | same |
| `mocks/` | Mock interviews, plus `challenges.json` (what the interviewer pushes back on) | same |
| `notebooks/` | Self-checking notebooks: exercise, checks, solution, tempting wrong answer. `notebooks.py` builds the `.ipynb` files | `python interview/academy/notebooks_run.py --write` (needs nbclient, ipykernel, DuckDB, Spark) |
| `worksheets/` | Printable worksheets | same as `modules/` |
| `spark/hudi_lab.py` | Hudi keys, ordering, races and files (DE-26) | `python spark/hudi_lab.py keys` (also `order`, `races`, `files`), then `tables`; pyspark 4.1 |
| `python/` | Ingestion, validation, CDC, checkpoint and reconciliation labs; `python/cases/` holds the case pipelines, `python/topics/` the topic labs, `bench_parquet.py` DE-10, `bench_frames.py` PY-19 | `python3 -m pytest interview/academy/python/tests` |
| `sql/` | Runnable SQL with expected results | `python3 interview/academy/sql/lab_sql.py` (`--write` records results for the pages); `bench_layouts.py` for DM-16, `bench_partitions.py` for SQL-13, `cross_engine.py` for SQL-23 |
| `spark/` | Spark investigations; each writes `evidence/<case>/` | `python3 interview/academy/spark/sp01_skew.py`, `case_plans.py CASE-05`, `topics.py DE-05`, `engine.py DE-01`, `sql_tuning.py SQL-01`, `lakehouse.py delta conflicts` (Delta and Iceberg; versions in the file) |
| `kafka/` | One real broker, crashes and transactions | `KAFKA_HOME=… python3 interview/academy/kafka/lab.py` |
| `postgres/` | CDC: polling against the log; estimates and CTEs (`stats.py`); bulk loading (`load.py`). Each starts and removes its own server | `PG_BIN=… python3 interview/academy/postgres/lab.py` (PostgreSQL 14+) |
| `airflow/` | Reruns, retries and dates in real DAG runs | `<airflow venv>/bin/python interview/academy/airflow/lab.py` (Airflow 3, in its own environment) |
| `vectors/` | Recall, filters and a changed model with FAISS | `python3 interview/academy/vectors/lab.py` |
| `evidence/` | Generated: metrics, plans, EVIDENCE.md. Never edit | |
| `visuals.py`, `decks.py` | One diagram source for SVG and PowerPoint; the deck generator | `python3 interview/academy/build.py --decks` |

Setup for the SQL and Spark labs (Java 17 or 21 is needed for Spark):

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r interview/academy/requirements.txt
```

`ACADEMY_DATA` sets where synthetic data goes; allow 3 GB. Run Spark labs **one at a time**: two at
once compete for the same cores and spoil both sets of timings.
