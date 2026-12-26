import copy, json, sqlite3, subprocess, sys
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

TOPICS = Path(__file__).parents[1] / "topics"
sys.path.insert(0, str(TOPICS))
import contracts, files, modular, mutability, ordering, pipeline, profiling, settings, structures, transform  # noqa: E402


def test_only_real_copies_protect_the_defaults(): assert [r[2] for r in mutability.leaks()] == ["yes", "yes", "no", "no"]
def test_late_binding(): assert mutability.late_binding() == ([30, 30, 30], [10, 20, 30])
def test_new_list_per_call(): assert mutability.add_error("a") == ["a"] and mutability.add_error("b") == ["b"]


def test_dict_join_equals_loop_join_even_without_a_match():
    o, c = [{"id": 1, "customer": 5}, {"id": 2, "customer": 9}], [{"id": 5, "name": "Ada"}]
    assert structures.enrich_loop(o, c) == structures.enrich_dict(o, c) and structures.enrich_dict(o, c)[1]["name"] is None


def test_zero_is_a_value():
    assert transform.clean({"id": "1", "amount": "0", "discount": "", "country": None}) == {"id": "1", "country": "??", "net": Decimal(0)}
    assert "BR" in transform.report_after(transform.RAW)[0] and "BR" not in transform.report_before(transform.RAW)[0]


def test_input_rows_stay_as_they_were(): rows = copy.deepcopy(transform.RAW); transform.report_after(rows); assert rows == transform.RAW
def test_latest_does_not_depend_on_arrival(): assert ordering.answers(ordering.latest, ordering.EVENTS) == 1 and ordering.latest(ordering.EVENTS) == {"A": "paid", "B": "paid", "C": "sent"}


def test_external_sort_is_stable(tmp_path):
    lines = [f"{i % 7} {i}\n" for i in range(500)]; key = lambda l: int(l.split()[0])
    assert list(ordering.external_sort(iter(lines), key, 37, tmp_path)) == sorted(lines, key=key)


def test_atomic_write_keeps_the_old_file_and_leaves_no_rubbish(): assert files.crash_test(files.write_atomic) == (100, 1, 1)
def test_direct_write_does_not(): assert files.crash_test(files.write_direct)[0] < 100


def test_atomic_write_refuses_nan(tmp_path):
    with pytest.raises(ValueError): files.write_atomic(tmp_path / "x", [{"a": float("nan")}])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("change", [c for _, c in contracts.BAD if c] + [{"amount": 12.5}, {"amount": None}, {"order_id": "x"}])
def test_contract_rejects(change):
    with pytest.raises(ValueError): contracts.Order.parse(contracts.GOOD | change)


def test_contract_object_cannot_change():
    o = contracts.Order.parse(contracts.GOOD)
    with pytest.raises(FrozenInstanceError): o.amount = 1
    with pytest.raises(ValueError, match="missing: amount"): contracts.Order.parse({k: v for k, v in contracts.GOOD.items() if k != "amount"})


def test_settings_order_and_errors():
    s = settings.Settings.load({"db_url": "a", "batch_size": 5}, {"JOB_DB_PASSWORD": "example-only", "JOB_BATCH_SIZE": "7"})
    assert (s.batch_size, s.dry_run, s.sources["batch_size"]) == (7, True, "environment") and "example-only" not in repr(s) and s.db_password.reveal() == "example-only"
    with pytest.raises(ValueError) as e: settings.Settings.load({"batchsize": 1}, {"JOB_DRY_RUN": "flase", "JOB_BATCH_SIZE": "0"})
    assert all(x in str(e.value) for x in ("db_url", "db_password", "batchsize", "dry_run", "at least 1"))


def test_plan_waits_for_young_orders_and_keeps_the_mark_after_a_failure():
    now = datetime(2026, 3, 1, 10, tzinfo=timezone.utc); row = lambda i, m: {"id": i, "updated": now - timedelta(minutes=m)}
    assert modular.plan([row(1, 5), row(2, 4)], now) == ([row(1, 5)], now - timedelta(minutes=5)) and modular.plan([], now) == ([], None)
    st = modular.FakeStore(fail=True)
    with pytest.raises(ConnectionError): modular.run(modular.FakeSource([row(1, 9)]), st, lambda: now)
    assert st.at is None and st.rows == {}


def test_faster_versions_give_the_same_answer(): d = profiling.lines(500); assert profiling.job(d) == profiling.job_stream(d) == profiling.job(d, add=profiling.total_comprehension)


@pytest.mark.parametrize("args,code,event", [([], 0, "done"), (["--bad", "1"], 2, "failed"), (["--down"], 75, "failed")])
def test_exit_codes_and_log(args, code, event):
    p = subprocess.run([sys.executable, str(TOPICS / "job.py"), "--run-id", "t", *args], capture_output=True, text=True)
    lines = [json.loads(l) for l in p.stderr.splitlines()]; assert p.returncode == code and lines[-1]["event"] == event and {l["run"] for l in lines} == {"t"}


@pytest.mark.parametrize("at", [0, 3, 6])
@pytest.mark.parametrize("when", ["before commit", "after commit"])
def test_pipeline_survives_a_crash_anywhere(at, when):
    con = sqlite3.connect(":memory:"); api = pipeline.Api()
    with pytest.raises(KeyboardInterrupt): pipeline.run(api, con, lambda s: None, at, when)
    pipeline.run(api, con, lambda s: None); calls = api.calls; pipeline.run(api, con, lambda s: None)
    assert pipeline.state(con) == ([(1, 1, 1000), (2, 1, 2000), (3, 1, 3000), (4, 2, 4500), (6, 1, 6000), (7, 1, 10)], 1) and api.calls == calls


def test_pipeline_gives_up_after_four_tries_without_losing_progress():
    con = sqlite3.connect(":memory:"); api = pipeline.Api(); api.failures = {3: 99}; waits = []
    with pytest.raises(pipeline.Transient): pipeline.run(api, con, waits.append)
    assert waits == [1, 2, 4] and con.execute("select cursor from progress").fetchone() == (3,)
