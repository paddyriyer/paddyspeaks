"""DE-18: what a rerun, a retry and a backfill do. Runs real Airflow DAG runs in one process.

  <airflow venv>/bin/python interview/academy/airflow/lab.py      about a minute; writes evidence/DE-18/tables.json

Airflow needs its own environment (Python 3.12, installed with its constraints file). It uses a throwaway AIRFLOW_HOME.
"""
import json, logging, os, sqlite3, subprocess, sys, tempfile
from pathlib import Path

CHILD = "ACADEMY_LAB_HOME" in os.environ                                # Airflow imports this file again as the DAG file
HOME = Path(os.environ["ACADEMY_LAB_HOME"] if CHILD else tempfile.mkdtemp(prefix="academy-airflow-"))
os.environ |= {"ACADEMY_LAB_HOME": str(HOME), "AIRFLOW_HOME": str(HOME), "AIRFLOW__CORE__LOAD_EXAMPLES": "False", "AIRFLOW__CORE__DAGS_FOLDER": str(HOME / "dags"), "AIRFLOW__LOGGING__LOGGING_LEVEL": "ERROR"}
if not CHILD:
    (HOME / "dags").mkdir(); (HOME / "dags" / "sales.py").write_text(f"from airflow.sdk import dag\nimport sys; sys.path.insert(0, {str(Path(__file__).parent)!r})\nfrom lab import DAGS\nglobals().update(DAGS)\n")
    cli = lambda *a: subprocess.run([str(Path(sys.executable).parent / "airflow"), *a], check=True, capture_output=True)
    cli("db", "migrate")

import pendulum                                                      # noqa: E402
from airflow import __version__                                      # noqa: E402
from airflow.sdk import dag, task                                    # noqa: E402

logging.disable(logging.CRITICAL)
DB = HOME / "lab.db"
OUT = Path(__file__).resolve().parents[1] / "evidence" / "DE-18"
SETUP = """create table sale(day text, amount int); create table report(style text, day text, amount int); create table tries(k text);
insert into sale values ('2026-03-01', 100), ('2026-03-02', 70), ('2026-03-03', 50);"""


def load(style, day, crash):
    """One task. `crash` raises after the write, on the first try only."""
    c = sqlite3.connect(DB)
    if style == "overwrite": c.execute("delete from report where style = ? and day = ?", (style, day))
    c.execute("insert into report select ?, day, amount from sale where day = ?", (style, day)); c.commit()
    if crash and not c.execute("select 1 from tries where k = ?", (style,)).fetchone():
        c.execute("insert into tries values (?)", (style,)); c.commit(); raise RuntimeError("worker lost")


def make(style, today=None, crash=False):
    @dag(dag_id=f"sales_{style}", schedule="@daily", start_date=pendulum.datetime(2026, 3, 1, tz="UTC"), catchup=False)
    def sales():
        @task(retries=1, retry_delay=pendulum.duration(seconds=0))
        def report(data_interval_start=None):
            load(style, today or data_interval_start.strftime("%Y-%m-%d"), crash)
        report()
    return sales()


STYLES = {"clock": dict(today="2026-03-03"), "append": dict(crash=True), "overwrite": dict(crash=True)}
DAGS = {f"sales_{style}": make(style, **kw) for style, kw in STYLES.items()}


def main():
    con = sqlite3.connect(DB); con.executescript(SETUP); con.commit()
    cli("dags", "reserialize")
    days = [pendulum.datetime(2026, 3, d, tz="UTC") for d in (1, 2, 3)]
    def run(d, day):
        return str(d.test(logical_date=day).state).split(".")[-1].lower()
    states = {}
    for style in STYLES:
        d = DAGS[f"sales_{style}"]
        states[style] = [run(d, day) for day in days]
        states[style].append(run(d, days[1]))                               # somebody clears 2 March and runs it again
    rows = []
    for style, name in (("clock", "date from the clock"), ("append", "date from the run, append"), ("overwrite", "date from the run, replace the day")):
        got = dict(con.execute("select day, sum(amount) from report where style = ? group by 1", (style,)).fetchall())
        rows.append([name, *(got.get(f"2026-03-0{i}", 0) for i in (1, 2, 3))])
    truth = ["the source", *(r[0] for r in con.execute("select amount from sale order by day"))]
    assert rows[2][1:] == truth[1:] and rows[0][1:] != truth[1:] and rows[1][1:] != truth[1:], (rows, states)
    OUT.mkdir(parents=True, exist_ok=True)
    T = {"styles": (["how the task is written", "1 March", "2 March", "3 March"], [truth] + rows),
         "states": (["task", "run 1 March", "run 2 March", "run 3 March", "2 March again"], [[k, *v] for k, v in states.items()]), "run": (["Airflow"], [[__version__]])}
    (OUT / "tables.json").write_text(json.dumps({f"DE-18:{k}": {"cols": c, "rows": r} for k, (c, r) in T.items()}, indent=1) + "\n")
    for k, (c, r) in T.items(): print(k, *r, sep="\n   ")


if __name__ == "__main__":
    main()
