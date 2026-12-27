"""Sample facts for cases 04 to 22: the same rows as in sql/70 to sql/79, so both labs must agree."""
from cases import rules_2 as R

v = lambda **k: {"version": 1, **k}
E = lambda key, names, rows: [v(id=f"{key[0]}{i:02}", **dict(zip(names.split(), r))) for i, r in enumerate(rows)]
MARKET = [v(id=i, item_id=i, seller=s, type="sale", day=d, amount=a * 100, pct=p) for i, s, d, a, p in [("I1", "S1", "2026-03-02", 100, 10), ("I2", "S1", "2026-03-20", 200, 15), ("I3", "S2", "2026-03-05", 50, 12), ("I4", "S2", "2026-03-28", 80, 12)]] + [
    v(id=i, item_id=t, type="refund", day=d, amount=a * 100) for i, t, d, a in [("R1", "I1", "2026-03-10", 30), ("R2", "I1", "2026-03-15", 20), ("R3", "I4", "2026-04-02", 80)]]
CLAIMS = [v(id=f"{c}-{n}", claim_id=c, seq=n, day=d, kind=k, amount=a * 100) for c, n, d, k, a in [
    ("C1", 1, "2024-03-20", "reserve", 1000), ("C1", 2, "2024-06-01", "payment", 400), ("C1", 3, "2024-06-01", "reserve", 600), ("C1", 4, "2025-04-01", "payment", 700), ("C1", 5, "2025-04-01", "reserve", 0),
    ("C2", 1, "2025-02-01", "reserve", 5000), ("C2", 2, "2025-09-01", "reserve", 8000), ("C2", 3, "2026-02-01", "payment", 3000), ("C2", 4, "2026-02-01", "reserve", 4500),
    ("C3", 1, "2025-06-02", "reserve", 2000), ("C3", 2, "2025-08-01", "payment", 1500), ("C3", 3, "2025-08-01", "reserve", 0), ("C4", 1, "2026-01-15", "reserve", 900)]]
SCANS = E("scan", "parcel_id kind ts", [("P1", "pickup", "2026-03-02T10:00"), ("P1", "delivered", "2026-03-03T15:00"), ("P2", "pickup", "2026-03-02T11:00"), ("P2", "attempt", "2026-03-04T12:00"), ("P2", "delivered", "2026-03-05T12:00"),
    ("P3", "pickup", "2026-03-02T12:00"), ("P3", "hub", "2026-03-03T02:00"), ("P4", "pickup", "2026-03-06T16:00"), ("P4", "delivered", "2026-03-10T09:00"), ("P4", "delivered", "2026-03-10T09:00"), ("P5", "pickup", "2026-03-10T09:00"),
    ("P6", "hub", "2026-03-03T03:00"), ("P6", "delivered", "2026-03-04T10:00")])
STOCK = E("move", "product day kind qty", [("A", "2026-03-01", "count", 30), *[("A", f"2026-03-{d:02}", "sale", -10) for d in (1, 2, 3, 8, 9, 10)], ("A", "2026-03-08", "receipt", 30),
    ("B", "2026-03-01", "count", 100), ("B", "2026-03-02", "sale", -6), ("B", "2026-03-05", "sale", -6), ("B", "2026-03-09", "sale", -8)])
PAY = [{**r, "amount": r["amount"] * 100} for r in E("pay", "payment_id kind day amount", [("P1", "authorised", "2026-03-01", 100), ("P1", "captured", "2026-03-02", 60), ("P1", "captured", "2026-03-03", 40), ("P1", "refunded", "2026-03-05", 10), ("P1", "refunded", "2026-03-06", 15),
    ("P2", "authorised", "2026-03-01", 50), ("P3", "authorised", "2026-03-02", 80), ("P3", "captured", "2026-03-02", 80), ("P4", "authorised", "2026-03-03", 30), ("P4", "captured", "2026-03-03", 30), ("P5", "authorised", "2026-03-05", 45), ("P5", "captured", "2026-03-06", 45),
    ("P7", "authorised", "2026-03-03", 70), ("P7", "captured", "2026-03-04", 70), ("P1", "settled", "2026-03-03", 60), ("P1", "settled", "2026-03-04", 40), ("P1", "settled", "2026-03-06", -10), ("P1", "settled", "2026-03-07", -15), ("P3", "settled", "2026-03-03", 80),
    ("P4", "settled", "2026-03-04", 35), ("P6", "settled", "2026-03-04", 65)])]
OPPS = E("opp", "opp changed_on stage amount", [("O1", "2026-01-10", "open", 100), ("O1", "2026-04-02", "open", 150), ("O2", "2026-02-01", "open", 200), ("O2", "2026-03-18", "won", 180), ("O3", "2026-02-10", "open", 90), ("O3", "2026-04-10", "lost", 90),
    ("O4", "2026-03-05", "open", 300), ("O4", "2026-04-20", "open", 240), ("O5", "2026-04-15", "open", 70), ("O6", "2026-01-20", "open", 60), ("O6", "2026-05-10", "won", 60), ("O7", "2026-04-05", "open", 40), ("O7", "2026-05-20", "lost", 40)])
TRIPS = [v(id=b, booking_id=b, price=p, cancelled_on=c, legs=[dict(flight=f, km=k) for f, k in l]) for b, p, c, l in [("B1", 30000, None, [("F1", 800), ("F2", 400), ("F9", 1200)]), ("B2", 20000, "2026-04-20", [("F1", 800)]),
    ("B3", 10000, None, [("F1", 800), ("F9", 1200), ("F3", 1000)]), ("B4", 25000, None, [("F1", 800)])]]
JOURNAL = [v(id=f"{e}-{i}", entry=e, lines=n, dept=d, day=day, amount=a) for e, n, i, d, day, a in [("J1", 2, 1, "Sales", "2026-03-02", 30000), ("J1", 2, 2, "bank", "2026-03-02", -30000), ("J2", 3, 1, "Ops", "2026-03-05", 90000), ("J2", 3, 2, "Lab", "2026-03-05", 15000), ("J2", 3, 3, "bank", "2026-03-05", -105000),
    ("J3", 2, 1, "Sales", "2026-03-20", 20000), ("J3", 2, 2, "bank", "2026-03-20", -2000)]]
CLOUD = [v(id="c1", cluster="K1", type="cost", amount=10000), v(id="c2", cluster="K1", type="capacity", core_hours=100), v(id="c3", cluster="K1", type="usage", team="ads", core_hours=30), v(id="c4", cluster="K1", type="usage", team="web", core_hours=30), v(id="c5", cluster="K1", type="usage", team="ml", core_hours=10), v(id="c6", cluster="K2", type="cost", amount=5000)]
IOT = E("read", "sensor ts temp", [("T1", f"2026-03-01T00:{m:02}", t) for m, t in ((0, 4), (10, 4), (20, 9), (21, 10), (22, 10), (22, 10), (23, 9), (24, 4), (34, 4))] + [("T2", f"2026-03-01T00:{m:02}", 5) for m in (0, 10, 50)])

CASES = {
    "market": (MARKET, "item_id", R.check_item_event, R.ledger, dict(amount=-5)), "claims": (CLAIMS, "claim_id", R.check_claim_event, R.valuations, dict(kind="estimate")),
    "scans": (SCANS, "parcel_id", R.check_scan, R.milestones, dict(ts="soon")), "stock": (STOCK, "product", R.check_movement, R.demand, dict(qty="ten")),
    "payments": (PAY, "payment_id", R.check_payment_event, R.reconcile, dict(kind="voided")), "opps": (OPPS, "opp", R.check_opp, R.pipeline_movement, dict(stage="maybe")),
    "trips": (TRIPS, "booking_id", R.check_booking, R.leg_revenue, dict(legs=[])), "journal": (JOURNAL, "entry", R.check_line, R.post, dict(amount=1.5)),
    "cloud": (CLOUD, "cluster", R.check_usage, R.allocate, dict(type="credit")), "iot": (IOT, "sensor", R.check_reading, R.spans, dict(temp=999)),
}
