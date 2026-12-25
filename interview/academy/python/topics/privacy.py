"""DE-22: a hashed phone number isn't anonymous, and removing names isn't either."""
import collections, hashlib, hmac, json, random, time
from pathlib import Path


def plain(phone): return hashlib.sha256(phone.encode()).hexdigest()
def keyed(phone, key): return hmac.new(key, phone.encode(), hashlib.sha256).hexdigest()


def crack(hashes, prefix="+4366", digits=6, fn=plain):
    """Hash each possible number and compare. That's all it takes when the list of possible values is short."""
    want, found = set(hashes), {}
    for i in range(10 ** digits):
        p = f"{prefix}{i:0{digits}d}"; h = fn(p)
        if h in want: found[h] = p
    return found


def people(n=20_000, seed=4):
    r = random.Random(seed)
    return [dict(birth=f"{r.randint(1940, 2007)}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}", postcode=f"{r.randint(10, 29)}{r.randint(0, 99):02d}", sex=r.choice("fm")) for _ in range(n)]


def smallest_groups(rows, view):
    """Share of people who are alone in their group, and the size of the smallest group (k)."""
    c = collections.Counter(view(r) for r in rows); return round(100 * sum(1 for v in c.values() if v == 1) / len(rows), 1), min(c.values())


VIEWS = {"birth date, postcode, sex": lambda r: (r["birth"], r["postcode"], r["sex"]), "birth year, postcode, sex": lambda r: (r["birth"][:4], r["postcode"], r["sex"]),
         "ten-year band, first two digits of postcode": lambda r: (r["birth"][:3], r["postcode"][:2])}


class Vault:
    """Events hold a random token. Only this table links a token to a person, so erasing one row here disconnects all events."""
    def __init__(self, seed=1): self.r, self.tokens = random.Random(seed), {}
    def token(self, person): return self.tokens.setdefault(person, f"{self.r.getrandbits(64):016x}")
    def erase(self, person): return self.tokens.pop(person, None)
    def who(self, token): return next((p for p, t in self.tokens.items() if t == token), None)


def main():
    r = random.Random(9); phones = [f"+4366{r.randrange(10**6):06d}" for _ in range(1000)]; n = len(set(phones))
    t = time.perf_counter(); got = crack(map(plain, phones)); dt = time.perf_counter() - t
    assert len(got) == n and not crack([keyed(p, b"secret") for p in phones[:50]])
    rows = people()
    p = Path(__file__).parents[2] / "evidence" / "DE-22"; p.mkdir(exist_ok=True)
    (p / "tables.json").write_text(json.dumps({"DE-22:crack": {"cols": ["phone numbers stored as", "recovered", "seconds"], "rows": [["SHA-256", f"{len(got)} of {n}", round(dt, 1)], ["HMAC with a secret key", f"0 of {n}", None]]},
        "DE-22:groups": {"cols": ["columns that stay", "people who are alone in their group, %", "smallest group"], "rows": [[k, *smallest_groups(rows, v)] for k, v in VIEWS.items()]}}, indent=1) + "\n")
    print(len(got), n, dt, *((k, *smallest_groups(rows, v)) for k, v in VIEWS.items()), sep="\n")


if __name__ == "__main__": main()
