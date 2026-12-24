"""Every case: any order, any batching, any replay gives the same answer as one clean load, and the same answer as the SQL lab."""
import json, random, sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
from cases import rules as R
from cases.runtime import Pipeline

SQL = json.loads((HERE.parents[2] / "evidence" / "sql.json").read_text())
sql = lambda name: SQL[name]["rows"]
v = lambda **k: {"version": 1, **k}

SAAS = [v(id=i, customer_id=c, valid_from=f, valid_to=t, mrr=m * 100) for i, c, f, t, m in [
    ("S1", "C1", "2026-01-05", "2026-03-10", 100), ("S2", "C1", "2026-03-10", None, 250), ("S3", "C2", "2026-01-10", None, 200),
    ("S4", "C3", "2026-01-20", "2026-02-15", 80), ("S5", "C3", "2026-04-03", None, 80), ("S6a", "C4", "2026-02-01", "2026-03-01", 300),
    ("S6b", "C4", "2026-03-01", None, 240), ("S7", "C5", "2026-03-12", None, 50)]]
ADS = [v(id=i, user_id=u, type="touch", channel=c, kind=k, ts=t) for i, u, c, k, t in [
    ("T1", "U1", "search", "click", "2026-03-01T10:00"), ("T2", "U1", "social", "click", "2026-03-03T09:00"), ("T3", "U1", "display", "view", "2026-03-03T20:00"),
    ("T4", "U2", "display", "view", "2026-03-05T12:00"), ("T5", "U3", "search", "click", "2026-03-01T08:00")]] + [
    v(id=i, user_id=u, type="conversion", ts=t, value=x * 100) for i, u, t, x in [
    ("V1", "U1", "2026-03-04T08:00", 100), ("V2", "U2", "2026-03-05T22:00", 60), ("V3", "U3", "2026-03-08T08:00", 40), ("V4", "U4", "2026-03-06T09:00", 50), ("V5", "U1", "2026-03-20T08:00", 30)]]
BANK = [v(id=i, account_id=a, value_date=d, amount=x * 100) for i, a, d, x in [
    ("P1", "A3", "2026-02-20", 300), ("P2", "A1", "2026-03-01", 1000), ("P3", "A2", "2026-03-05", 500), ("P4", "A1", "2026-03-10", -400), ("P5", "A1", "2026-03-08", -100)]]
FRAUD = [v(id=i, card_id=c, ts=t, amount=x * 100) for i, c, t, x in [
    ("T1", "K1", "2026-03-01T10:00", 20), ("T2", "K1", "2026-03-01T10:05", 30), ("T3", "K1", "2026-03-01T10:05", 40), ("T4", "K1", "2026-03-01T23:00", 500),
    ("T5", "K1", "2026-03-03T09:00", 15), ("T6", "K2", "2026-03-01T12:00", 60)]]
PLAY = [v(id=i, profile_id=p, start=s, end=e) for i, p, s, e in [
    ("S1", "P1", "2026-03-01T20:00", "2026-03-01T21:00"), ("S2", "P1", "2026-03-01T20:30", "2026-03-01T21:30"), ("S3", "P1", "2026-03-01T20:45", "2026-03-01T20:50"),
    ("S4", "P1", "2026-03-01T21:20", "2026-03-01T21:40"), ("S5", "P1", "2026-03-01T22:00", "2026-03-01T22:30"), ("S6", "P2", "2026-03-01T23:50", "2026-03-02T00:20")]]

CASES = {
    "saas": (SAAS, "customer_id", R.check_subscription, R.movements, dict(mrr=-1)),
    "ads": (ADS, "user_id", R.check_ad_event, R.attribute, dict(ts="yesterday")),
    "bank": (BANK, "account_id", R.check_posting, R.balance_intervals, dict(amount=10.5)),
    "fraud": (FRAUD, "card_id", R.check_txn, R.features, dict(amount=None)),
    "play": (PLAY, "profile_id", R.check_play, R.viewing_intervals, dict(end="2026-03-01T00:00")),
}


def load(name, path=":memory:"):
    _, key, check, rebuild, _ = CASES[name]
    return Pipeline(str(path), "id", key, check, rebuild)


def clean(name):
    p = load(name); p.run("all", CASES[name][0]); return p.output()


def test_saas_matches_sql():
    got = {}
    for r in clean("saas"):
        k = (r["month"], r["movement"]); n, a = got.get(k, (0, 0)); got[k] = (n + 1, a + r["amount"])
    assert [[m, k, n, a / 100] for (m, k), (n, a) in sorted(got.items())] == sql("20_saas_mrr:movements")

def test_ads_matches_sql():
    assert sorted([r["conversion"], r["channel"], r["value"] / 100] for r in clean("ads")) == sql("21_ads_attribution:last_touch")

def test_bank_matches_sql():
    rows = clean("bank")
    assert [[r["account"], r["from"], r["balance"] / 100] for r in rows] == sql("22_bank_balances:balance_rows")
    adb = [[a, round(R.average_daily_balance([r for r in rows if r["account"] == a], "2026-03-01", "2026-04-01") / 100, 2)] for a in ("A1", "A2", "A3")]
    assert adb == sql("22_bank_balances:average_daily_balance")

def test_fraud_matches_sql():
    assert sorted([r["txn"], r["n_24h"], r["amount_24h"] / 100] for r in clean("fraud")) == sql("23_fraud_features:point_in_time")

def test_play_matches_sql():
    rows = clean("play")
    assert [[p, R.minutes([r for r in rows if r["profile"] == p])] for p in ("P1", "P2")] == sql("24_streaming_watch:viewing_minutes")


@pytest.mark.parametrize("name", CASES)
def test_any_order_batching_and_replay_converge(name):
    facts, want, rng = CASES[name][0], clean(name), random.Random(7)
    for _ in range(40):
        feed = facts + rng.sample(facts, 3); rng.shuffle(feed)
        p = load(name); i = n = 0
        while i < len(feed):
            k = rng.randint(1, 4); p.run(f"b{n}", feed[i:i + k])
            if rng.random() < .3: p.run(f"b{n}", feed[i:i + k])      # the same batch delivered twice
            i += k; n += 1
        assert p.output() == want

@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("point", ["facts written", "before commit"])
def test_crash_leaves_nothing_and_restart_recovers(name, point, tmp_path):
    p = load(name, tmp_path / "db"); half = len(CASES[name][0]) // 2
    p.run("b1", CASES[name][0][:half]); before = p.output()
    def crash(at):
        if at == point: raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt): p.run("b2", CASES[name][0][half:], crash)
    p.db.close(); p = load(name, tmp_path / "db")
    assert p.output() == before
    p.run("b2", CASES[name][0][half:])
    assert p.output() == clean(name)

@pytest.mark.parametrize("name", CASES)
def test_bad_record_is_quarantined_with_a_reason_and_good_ones_load(name):
    facts, bad = CASES[name][0], CASES[name][4]
    p = load(name)
    r = p.run("b", facts + [{**facts[0], "id": "BAD", **bad}, {**facts[0], "id": None}])
    assert r["quarantined"] == 2 and p.output() == clean(name)
    assert all(reason for (reason,) in p.db.execute("select reason from quarantine"))

def test_correction_moves_a_fact_and_rebuilds_both_keys():
    p = load("bank"); p.run("a", BANK)
    p.run("b", [{**BANK[2], "account_id": "A3", "version": 2}])
    out = p.output()
    assert not [r for r in out if r["account"] == "A2"] and out[-1]["balance"] == 80000

def test_cancelled_fact_disappears_and_an_old_version_cannot_restore_it():
    p = load("bank"); p.run("a", BANK); p.run("b", [{**BANK[4], "deleted": True, "version": 2}]); p.run("c", [BANK[4]])
    assert [r["balance"] for r in p.output() if r["account"] == "A1"] == [100000, 60000]

def test_only_affected_keys_are_rebuilt():
    p = load("bank"); p.run("a", BANK[:4])
    assert p.run("b", BANK[4:])["keys"] == 1
