"""PY-05: one long function and its rewrite as small ones. The rewrite made a hidden bug visible: zero counts as missing."""
from decimal import Decimal
from evidence import write

RAW = [{"id": "1", "amount": "10.00", "discount": "0", "country": " at"}, {"id": "2", "amount": "0", "discount": "", "country": "BR"},
       {"id": "3", "amount": "20.00", "discount": "5.00", "country": None}, {"id": "4", "amount": "", "discount": "1.00", "country": "BR"}]


def report_before(rows):
    out = {}; skipped = 0
    for r in rows:
        if r["amount"]:
            a = Decimal(r["amount"])
            d = Decimal(r["discount"]) if r["discount"] else None
            if a:
                if d:
                    a = a - d
                c = r["country"].strip().upper() if r["country"] else "??"
                if c in out:
                    out[c]["n"] = out[c]["n"] + 1; out[c]["net"] = out[c]["net"] + a
                else:
                    out[c] = {"n": 1, "net": a}
            else:
                skipped = skipped + 1
        else:
            skipped = skipped + 1
    return out, skipped


def number(text): return None if text in (None, "") else Decimal(text)
def country(text): return (text or "").strip().upper() or "??"


def clean(row):
    """One row in, one row out. None means: not known. Zero is a value."""
    amount = number(row["amount"])
    return {"id": row["id"], "country": country(row["country"]), "net": None if amount is None else amount - (number(row["discount"]) or 0)}


def by_country(rows):
    out = {}
    for r in rows:
        t = out.setdefault(r["country"], {"n": 0, "net": Decimal(0)}); t["n"] += 1; t["net"] += r["net"]
    return out


def report_after(rows):
    cleaned = [clean(r) for r in rows]; known = [r for r in cleaned if r["net"] is not None]
    return by_country(known), len(cleaned) - len(known)


def main():
    a, b = report_before(RAW), report_after(RAW); show = lambda r: "; ".join(f"{k}: {v['n']} orders, {v['net']}" for k, v in sorted(r[0].items()))
    write("PY-05", result=(["version", "by country", "skipped"], [["one long function", show(a), a[1]], ["small functions", show(b), b[1]]]))


if __name__ == "__main__": main()
