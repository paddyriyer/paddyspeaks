"""Every case: any order, any batching, any replay gives the same answer as one clean load, and the same answer as the SQL lab."""
import json, random, sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent)]
from cases import rules as R
from cases import rules_2 as R2, rules_3 as R3
from cases.runtime import Pipeline
import case_data_2, case_data_3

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
    **case_data_2.CASES,
    **case_data_3.CASES,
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


def test_market_ledger_matches_sql():
    due = {}
    for r in clean("market"):
        s = {"I1": "S1", "I2": "S1"}.get(r["item"], "S2"); due[s, r["posted"][:7]] = due.get((s, r["posted"][:7]), 0) + r["amount"]
    assert [[s, m, x / 100] for (s, m), x in sorted(due.items())] == [[r[0], r[1], r[5]] for r in sql("70_case_marketplace:payouts")]

def test_market_refund_before_sale_waits_and_too_much_is_flagged():
    p = load("market"); p.run("a", case_data_2.MARKET[4:5]); assert [r["kind"] for r in p.output()] == ["waiting for the sale"]
    p.run("b", case_data_2.MARKET[:1]); assert sum(r["amount"] for r in p.output()) == 6300
    p.run("c", [{**case_data_2.MARKET[5], "amount": 7100}]); assert p.output()[-1]["kind"] == "refund too high, check"

def test_claims_match_sql():
    assert sorted([r["as_of"], r["claim"], r["paid"] / 100, r["reserve"] / 100, (r["paid"] + r["reserve"]) / 100] for r in clean("claims")) == sql("71_case_insurance:at_valuation")

def test_parcels_match_sql():
    day = lambda t: t and R.D(t[:10]).strftime("%a %d %b")
    assert [[r["parcel"], *[day(r[k]) for k in ("picked", "due", "first_try", "delivered")]] for r in clean("scans")] == sql("72_case_logistics:milestones")

def test_stock_matches_sql():
    out = clean("stock")
    assert [[r["product"], r["days_empty"], r["sold"]] for r in out] == [[r[0], r[2], r[3]] for r in sql("73_case_inventory:stockout_days")]
    assert [r["reorder_point"] for r in out] == [r[4] for r in sql("73_case_inventory:demand")]

def test_payments_match_sql():
    c = lambda x: x if x is None else x / 100
    assert [[r["payment"], c(r["ours"]), c(r["theirs"]), r["status"]] for r in clean("payments") if r["status"] not in ("equal", "not captured")] == sql("74_case_payments:reconcile")

def test_payment_states_that_must_never_happen_are_named():
    e = lambda k, a: dict(payment_id="X", kind=k, day="2026-03-01", amount=a)
    assert R2.reconcile([e("authorised", 50), e("captured", 60)])[0]["status"] == "captured more than authorised"
    assert R2.reconcile([e("authorised", 50), e("captured", 50), e("refunded", 60)])[0]["status"] == "refunded more than captured"

def test_opportunities_match_sql():
    got = {}
    for r in clean("opps"):
        if not r["movement"].startswith("created and"): n, a = got.get(r["movement"], (0, 0)); got[r["movement"]] = (n + 1, a + r["amount"])
    assert [[k, n, a] for k, (n, a) in sorted(got.items())] == sql("75_case_b2b:movements")
    assert [r["opp"] for r in clean("opps") if r["movement"].startswith("created and")] == ["O7"]

def test_trips_match_sql():
    assert [[r["booking"], r["leg"], r["flight"], r["amount"] / 100] for r in clean("trips") if r["booking"] in ("B1", "B3")] == sql("76_case_travel:allocate")

def test_journal_entry_is_posted_as_a_whole_or_not_at_all():
    out = clean("journal"); assert {(r["entry"], r["status"]) for r in out} == {("J1", "posted"), ("J2", "posted"), ("J3", "suspense")}
    p = load("journal"); p.run("a", case_data_2.JOURNAL[:1]); assert p.output()[0]["status"] == "suspense"
    p.run("b", case_data_2.JOURNAL[1:2]); assert {r["status"] for r in p.output()} == {"posted"}

def test_cloud_cost_matches_sql_and_adds_up():
    out = clean("cloud"); assert [[r["team"], r["amount"] / 100] for r in out if r["cluster"] == "K1"] == [["ads", 30.0], ["ml", 10.0], ["web", 30.0], ["idle", 30.0]]
    assert {r[0]: r[2] for r in sql("78_case_finops:allocated")}["idle"] == 30.0 and sum(r["amount"] for r in out) == 15000

def test_split_never_loses_a_cent():
    rng = random.Random(1)
    for _ in range(500):
        w = [rng.randint(0, 9) for _ in range(rng.randint(1, 7))] + [1]; total = rng.randint(0, 9999); assert sum(R2.split(total, w)) == total

def test_iot_matches_sql():
    want = {r[0]: r[1:] for r in sql("79_case_iot:weighted")}
    for s in ("T1", "T2"):
        rows = [r for r in clean("iot") if r["sensor"] == s]; m = sum(r["minutes"] for r in rows)
        assert [round(sum(r["minutes"] * r["temp"] for r in rows) / m, 1), m] == want[s][:2]


def test_retail_matches_sql():
    out = clean("retail"); assert sum(r["net_cents"] for r in out) / 100 == sum(r[4] for r in sql("80_case_retail:order_events"))
    assert [[r["line"], r["ordered"], r["shipped"]] for r in out if r["status"] == "open"] == [["O4-1", 3, 0]] and [r[2:] for r in sql("80_case_retail:open_orders")] == [[3, 0]]
    assert R3.order_line([dict(line_id="X", kind="refunded", qty=1, amount=5)])[0]["status"] == "no order yet"

def test_rooms_match_sql():
    assert [[r["room"], r["used"], r["percent"]] for r in clean("visits")] == sql("81_case_healthcare:busy_minutes")

def test_small_groups_cannot_be_calculated_back():
    counts = {}
    for area, code, n, _ in sql("81_case_healthcare:wrong_small_groups"): counts.setdefault(area, {})[code] = n
    counts["North"]["rare"] = 2; want = {(a, c): n for a, c, n, _ in sql("81_case_healthcare:protected")}
    assert {(a, c): n for a in counts for c, n in R3.protect(counts[a]).items()} == want
    rng = random.Random(2)
    for _ in range(300):
        c = {str(i): rng.randint(1, 12) for i in range(rng.randint(2, 6))}; hidden = [k for k, x in R3.protect(c).items() if x is None]
        assert len(hidden) != 1 and all(c[k] >= 5 for k in c if k not in hidden)

def test_units_match_sql():
    out = clean("tests")
    for st, units, first, _, final, _ in sql("82_case_manufacturing:station_yield"):
        r = [x for x in out if x["station"] == st]; assert (len(r), sum(x["first_ok"] for x in r), sum(x["final_ok"] for x in r)) == (units, first, final)
    assert R3.unit_result([dict(id="a", unit="U", station=1, attempt=2, passed=True)])[0] == {"unit": "U", "station": 1, "attempts": 2, "first_ok": None, "final_ok": True, "gap": True}

def test_sessions_match_sql():
    got = {}
    for r in clean("plays"): got.setdefault(r["player"], []).append((R.T(r["ends"]) - R.T(r["starts"])).total_seconds() / 60)
    assert [[p, len(m), round(sum(m) / len(m), 1)] for p, m in sorted(got.items())] == sql("83_case_gaming:sessions")

def test_stitching_matches_sql():
    out = clean("actions"); assert [[int(r["action"][1:]) + 1, r["person"]] for r in sorted(out, key=lambda r: r["action"]) if r["how"] != "signed in"] == [[r[0], r[4]] for r in sql("84_case_social:stitched")]

def test_people_and_golden_records_match_sql():
    groups = {}
    for rec, p in case_data_3.PEOPLE.items(): groups.setdefault(p, []).append(rec)
    assert [[p, len(r), " ".join(sorted(r))] for p, r in sorted(groups.items())] == sql("85_case_customer360:people")
    assert [list(r.values()) for r in clean("records")] == sql("85_case_customer360:golden")
    shuffled = case_data_3.RECORDS[:]; random.Random(3).shuffle(shuffled); assert R3.people(shuffled) == case_data_3.PEOPLE

def test_three_way_match_matches_sql():
    assert [list(r.values()) for r in clean("buy")] == sql("86_case_procurement:three_way")
    assert R3.three_way([dict(po_line="X", type="invoice", qty=1, price=5)])[0]["decision"] == "no order"

def test_exits_match_sql():
    assert [list(r.values()) for r in clean("jobs")] == sql("87_case_hr:exits")

def test_rag_outcomes_match_sql():
    got = {}
    for r in clean("trace"): got.setdefault(r["outcome"], []).append(r["q"])
    assert [[k, len(q), " ".join(q)] for k, q in sorted(got.items())] == sql("88_case_rag:where_it_fails")

def test_migration_findings_match_sql():
    got = {}
    for r in clean("move"): got.setdefault(r["finding"], []).append(r["id"])
    assert [[k, len(i), " ".join(i)] for k, i in sorted(got.items())] == sql("89_case_migration:classified")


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
