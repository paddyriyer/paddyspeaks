import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "topics"))
import identity, mutants, pagination, parsing, schema_gate  # noqa: E402


@pytest.mark.parametrize("text,mark,want", [("1,234.50", ".", "1234.50"), ("(45.00)", ".", "-45.00"), (" -12.30 ", ".", "-12.30"), ("1.234,50", ",", "1234.50"), ("1,234", ",", "1.234"), ("1,234", ".", "1234")])
def test_amounts(text, mark, want): assert parsing.parse_amount(text, mark) == Decimal(want)


@pytest.mark.parametrize("text", ["NaN", "1e3", "", "12,50", "1,23,456", "$5", "--5", "5-"])
def test_amounts_rejected(text):
    with pytest.raises(ValueError): parsing.parse_amount(text)


def test_rows_survive_newlines_marks_and_bad_lines():
    raw = b'\xef\xbb\xbfid,note\r\n1,"two\nlines, one field"\r\n2\r\n3,"he said ""hi"""\r\n4,caf\xe9\r\n5,ok\r\n'
    got = list(parsing.read_rows(raw, ["id", "note"]))
    assert [r["id"] for _, r, _ in got if r] == ["1", "3", "5"]
    assert got[0][1]["note"] == "two\nlines, one field" and got[2][1]["note"] == 'he said "hi"'
    assert [(n, e) for n, r, e in got if e] == [(4, "columns: 1 instead of 2"), (6, "encoding")]


def test_changed_header_stops_the_file():
    with pytest.raises(ValueError): list(parsing.read_rows(b"note,id\nx,1\n", ["id", "note"]))


def test_fast_pattern_accepts_the_same_text():
    for t in ("one", "one two", "one two ", "one!", " one", "one  two"): assert bool(parsing.SLOW.match(t)) == bool(parsing.FAST.match(t)), t


def test_borders_nulls_and_scale_in_ids():
    assert identity.glued_id("AB", "C") == identity.glued_id("A", "BC") and identity.stable_id("AB", "C") != identity.stable_id("A", "BC")
    assert len({identity.stable_id(None), identity.stable_id(""), identity.stable_id("None")}) == 3
    assert identity.stable_id(Decimal("10.0")) == identity.stable_id(Decimal("10.00")) != identity.stable_id("10")
    with pytest.raises(TypeError): identity.stable_id(0.1)
    assert identity.stable_id("order-1") == identity.hashlib.sha256(b'["order-1"]').hexdigest()


def test_inbox_separates_repeats_from_conflicts():
    box = identity.Inbox()
    assert [box.accept("e1", {"a": 1, "b": 2}), box.accept("e1", {"b": 2, "a": 1}), box.accept("e1", {"a": 9, "b": 2}), box.accept("e2", {"a": 1, "b": 2})] == ["new", "duplicate", "conflict", "new"]
    assert len(box.rows) == 2                                # e1 and e2 have equal content and are two real events


def test_collision_odds():
    assert identity.collision_odds(100_000, 32) > .5 and identity.collision_odds(1_000_000_000, 128) < 1e-15


def test_only_the_state_suite_finds_every_bug():
    rows = mutants.results()
    assert all(r[2] == "found" for r in rows) and any(r[1] == "missed" for r in rows)
    assert mutants.spec_demo()


def test_contract_gate():
    r = {row[0]: row[1:] for row in schema_gate.results()}
    assert r["amount now in cents"] == ["passes", "breaking"] and r["customer_id may be empty"] == ["passes", "breaking"]
    assert r["add an optional column"] == ["passes", "ok"] and r["rename customer_id to buyer_id"] == ["blocked", "breaking"]
    assert schema_gate.compare(schema_gate.V1, schema_gate.V1) == []


def test_values_show_a_change_of_unit():
    assert schema_gate.shape_check([{"a": 40}, {"a": 55}, {"a": None}], "a", 50) and not schema_gate.shape_check([{"a": 4000}, {"a": 5500}], "a", 50)


def test_only_the_full_key_reads_everything():
    r = {row[0]: row[1:] for row in pagination.results()}
    assert all(v[2] == "complete" for v in r.values())
    assert r["row 1 is deleted after page 1"][0] == "misses 5" and r["rows 3 to 6 share one timestamp"][1].startswith("misses")


def test_waiting():
    w = pagination.wait_seconds
    assert w(400, {}, 1, 0, 1) is None and w(429, {"Retry-After": "7"}, 1, 0, 1) == 7
    assert w(503, {"Retry-After": "Thu, 01 Jan 1970 00:01:40 GMT"}, 1, 40, 1) == 60 and w(503, {}, 3, 0, .5) == 4 and w(503, {}, 30, 0, 1) == 60
