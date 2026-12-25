import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "topics"))
import capacity, observe, privacy, quality, warehouse  # noqa: E402


def test_readers_never_see_a_stopped_batch():
    t = quality.Table(); good = quality.batches()[0][1]
    assert t.load(good) == [] and t.load([]) and t.read() == good


def test_audit_outcomes():
    got = {r[0]: r[2] for r in quality.results()}
    assert [k for k, v in got.items() if v == "published"] == ["a normal day", "one customer missing", "a normal day again"]


def test_quarantine_keeps_the_row_and_the_reason():
    good, bad = quality.split([{"order_id": 1, "customer_id": 1, "amount": 5}, {"order_id": 1, "customer_id": 2, "amount": 6}, {"order_id": 2, "customer_id": None, "amount": 1}])
    assert len(good) == 1 and [w for w, _ in bad] == ["duplicate key", "customer_id is missing"]


def test_weekday_alarm_finds_all_incidents():
    hit, false = observe.score(observe.same_weekday, observe.history()); assert hit == sorted(observe.INCIDENTS) and len(false) <= 2


def test_lineage():
    assert observe.reached("customers_raw") == ["customers", "sales_daily", "crm_export", "CFO dashboard", "sales report"]
    assert observe.first_broken(observe.FLOW, {"orders", "sales_daily", "CFO dashboard"}) == ["orders"]


def test_billing_minimum_and_idle_time():
    assert warehouse.simulate([(0, 1)], 0, cold=0)[0] == round(60 / 3600, 1)
    assert warehouse.simulate([(0, 1800), (3600, 1800)], 0, cold=0) == (1.0, 2, 1.0)
    assert warehouse.simulate([(0, 1800), (3600, 1800)], 3600, cold=0) == (2.5, 1, 1.0)


def test_scan_price_ignores_limit():
    c = {"a": 10, "b": 90}; assert warehouse.scanned_gb(1e9, c) == 100 and warehouse.scanned_gb(1e9, c, {"a"}, 1, 10) == 1


def test_short_lists_can_be_reversed_but_not_with_a_key():
    phones = ["+4366000042", "+4366009999"]
    assert set(privacy.crack(map(privacy.plain, phones), digits=6).values()) == set(phones)
    assert privacy.crack([privacy.keyed(p, b"k") for p in phones], digits=4) == {}


def test_erasing_the_link_disconnects_events():
    v = privacy.Vault(); t = v.token("ann"); assert v.token("ann") == t and v.who(t) == "ann"
    v.erase("ann"); assert v.who(t) is None and v.token("ann") != t


def test_groups_grow_when_columns_get_coarser():
    r = privacy.people(5000); alone = [privacy.smallest_groups(r, f)[0] for f in privacy.VIEWS.values()]; assert alone == sorted(alone, reverse=True) and alone[-1] == 0


@pytest.mark.parametrize("load", [.5, .8])
def test_simulation_agrees_with_the_formula(load): assert capacity.simulate(load)[0] == pytest.approx(capacity.erlang_wait(load), rel=.1)


def test_catch_up(): assert capacity.catch_up_hours(2, .5) == 2 and capacity.catch_up_hours(2, .8) == pytest.approx(8) and capacity.catch_up_hours(1, 1) == float("inf")


def test_size():
    s = capacity.size(86_400_000, 1000, peak=5, headroom=.5, mb_per_partition=5); assert (s["avg_per_s"], s["peak_mb_s"], s["partitions"], s["day_gb"]) == (1000, 5.0, 2, 86)
