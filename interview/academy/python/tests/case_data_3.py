"""Sample facts for cases 01 to 25, second half: the same rows as in sql/80 to sql/89, so both labs must agree."""
from cases import rules_3 as R
from case_data_2 import E, v

L = [("O1-1", "2026-03-01", "ordered", 2, 100), ("O1-2", "2026-03-01", "ordered", 1, 20), ("O2-1", "2026-03-02", "ordered", 1, 50), ("O3-1", "2026-03-30", "ordered", 1, 120), ("O4-1", "2026-03-31", "ordered", 3, 60), ("O1-1", "2026-03-02", "shipped", 1, 50),
     ("O1-1", "2026-03-05", "shipped", 1, 50), ("O1-2", "2026-03-02", "shipped", 1, 20), ("O2-1", "2026-03-02", "shipped", 1, 50), ("O3-1", "2026-04-02", "shipped", 1, 120), ("O1-1", "2026-03-10", "refunded", 1, 50), ("O1-1", "2026-03-12", "refunded", 1, 45), ("O3-1", "2026-04-20", "refunded", 1, 120)]
RETAIL = E("retail", "line_id day kind qty amount", [(a, b, c, d, e * 100) for a, b, c, d, e in L])
VISITS = E("visit", "room starts ends status", [("R1", 540, 570, "done"), ("R1", 560, 600, "done"), ("R1", 600, 630, "no show"), ("R1", 690, 750, "done"), ("R2", 540, 600, "cancelled"), ("R2", 600, 660, "done"), ("R2", 600, 660, "done")])
TESTS = E("test", "unit station attempt passed", [("U1", 1, 1, True), ("U1", 2, 1, True), ("U2", 1, 1, False), ("U2", 1, 2, True), ("U2", 2, 1, True), ("U3", 1, 1, True), ("U3", 2, 1, False), ("U3", 2, 2, False), ("U3", 2, 3, True), ("U4", 1, 1, False), ("U4", 1, 2, False), ("U5", 1, 1, True), ("U5", 2, 1, True)])
PLAYS = E("play", "player ts cents", [("G1", "2026-03-01T10:00", 0), ("G1", "2026-03-01T10:20", 0), ("G1", "2026-03-01T11:30", 199), ("G1", "2026-03-02T09:00", 0), ("G1", "2026-03-08T09:00", 0), ("G4", "2026-03-01T23:50", 0), ("G4", "2026-03-02T00:10", 0)])
ACTIONS = E("act", "device ts member kind", [("D1", "2026-03-01T08:00", None, "view"), ("D1", "2026-03-01T08:05", "ana", "login"), ("D1", "2026-03-01T08:10", "ana", "like"), ("D2", "2026-03-01T09:00", "ana", "view"), ("D3", "2026-03-01T10:00", "ben", "login"), ("D3", "2026-03-01T10:05", "ben", "view"),
    ("D3", "2026-03-01T10:30", None, "view"), ("D3", "2026-03-01T12:00", "cleo", "login"), ("D3", "2026-03-01T12:05", "cleo", "like"), ("D3", "2026-03-01T12:30", None, "view"), ("D4", "2026-03-01T13:00", None, "view"), ("D4", "2026-03-01T13:05", None, "view")])
RECORDS = E("rec", "rec source name email phone city updated_on", [("A1", "shop", "Mia Berg", "mia@x.org", None, "Kiel", "2025-01-10"), ("A2", "app", None, "mia@x.org", "111", "Bonn", "2025-06-01"), ("A3", "crm", "M. Berg", None, "111", None, "2025-09-01"), ("A4", "shop", "Tom Lind", "info@firm.org", "222", "Ulm", "2025-02-01"),
    ("A5", "crm", "Eva Roth", "info@firm.org", "333", "Ulm", "2025-03-01"), ("A6", "app", "Leo Falk", "info@firm.org", "444", "Ulm", "2025-04-01"), ("A7", "app", "Leo Falk", None, "444", "Jena", "2025-08-01")])
PEOPLE = R.people(RECORDS); RECORDS = [{**r, "person": PEOPLE[r["rec"]]} for r in RECORDS]
BUY = E("buy", "po_line type qty price", [(p, t, q, None if t == "receipt" else c * 100) for p, t, q, c in [("P1", "order", 100, 10), ("P2", "order", 50, 20), ("P3", "order", 10, 200), ("P4", "order", 40, 5), ("P5", "order", 20, 30), ("P1", "receipt", 60, 0), ("P1", "receipt", 40, 0), ("P2", "receipt", 50, 0), ("P4", "receipt", 30, 0), ("P5", "receipt", 20, 0),
    ("P1", "invoice", 60, 10), ("P1", "invoice", 40, 10), ("P2", "invoice", 50, 22), ("P3", "invoice", 10, 200), ("P4", "invoice", 40, 5), ("P5", "invoice", 20, 30), ("P5", "invoice", 20, 30)]])
END = "9999-12-31"
JOBS = E("job", "employee dept fte valid_from valid_to", [("E1", "Sales", 1, "2024-01-01", END), ("E2", "Sales", 1, "2024-01-01", "2025-04-01"), ("E2", "Ops", 1, "2025-04-01", END), ("E3", "Sales", .5, "2024-06-01", "2025-07-01"), ("E4", "Ops", 1, "2025-02-01", "2025-10-01"), ("E5", "Ops", 1, "2025-09-01", END),
    ("E6", "Ops", 1, "2024-01-01", "2025-03-01"), ("E6", "Ops", .8, "2025-06-01", END), ("E7", "Ops", 1, "2025-10-01", END)])
Q = [("Q1", "D1", True, True, "D1 D2 D3"), ("Q2", "D4", True, False, "D5 D6 D8"), ("Q3", "D7", False, None, "D2 D7 D1"), ("Q4", "D9", True, True, "D3 D5 D9"), ("Q5", None, True, False, "D2 D3 D5"), ("Q6", None, False, None, "D8 D6 D2")]
TRACE = [f for q, d, a, g, hits in Q for f in [v(id=q + "-l", q=q, type="label", doc=d), v(id=q + "-a", q=q, type="answer", answered=a, grounded=g), *[v(id=f"{q}-{i}", q=q, type="hit", rank=i, doc=h) for i, h in enumerate(hits.split(), 1)]]]
OLD = [(1, "ana", "2026-03-01T10:00", 10.10, ""), (2, "ben", "2026-03-02T00:30", 20.25, "gift"), (3, "cleo", "2026-03-02T09:00", 30.004, "x"), (4, "dan", "2026-03-02T10:00", 40, None), (5, "eva", "2026-03-03T11:00", 50, "y"), (6, "fay", "2026-03-03T12:00", 60, "z")]
NEW = [(1, "ana", "2026-03-01T09:00", 10.10, None), (2, "ben", "2026-03-01T23:30", 20.25, "gift"), (3, "cleo", "2026-03-02T08:00", 30.00, "x"), (4, "dan", "2026-03-02T09:00", 44, None), (5, "eva", "2026-03-03T10:00", 50, "y"), (7, "gil", "2026-03-03T13:00", 56, "n")]
MOVE = E("move", "key side customer sold_at amount note", [(str(r[0]), s, *r[1:]) for s, t in (("old", OLD), ("new", NEW)) for r in t])

CASES = {
    "retail": (RETAIL, "line_id", R.check_retail, R.order_line, dict(qty=0)), "visits": (VISITS, "room", R.check_visit, R.room_use, dict(ends=1)), "tests": (TESTS, "unit", R.check_test, R.unit_result, dict(passed="yes")),
    "plays": (PLAYS, "player", R.check_play, R.sessions, dict(cents=-1)), "actions": (ACTIONS, "device", R.check_action, R.stitch, dict(kind="poke")), "records": (RECORDS, "person", R.check_record, R.golden, dict(email="mia")),
    "buy": (BUY, "po_line", R.check_purchase, R.three_way, dict(qty=-1)), "jobs": (JOBS, "employee", R.check_job, R.exits, dict(fte=2)), "trace": (TRACE, "q", R.check_trace, R.outcome, dict(type="guess")), "move": (MOVE, "key", R.check_side, R.compare, dict(amount="ten")),
}
