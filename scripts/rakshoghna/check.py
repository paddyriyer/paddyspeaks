#!/usr/bin/env python3
"""Prove the Rakṣoghna Sūktam edition (run by Validate Content; no network).

    python3 scripts/rakshoghna/check.py [--report]

Fails unless: RV 4.4 has exactly 15 and RV 10.87 exactly 25 mantras, in order,
none repeated; every pada word has a gloss, a grammar line and a lemma; every
word division rejoins by sandhi into the Saṃhitā; the IAST round-trips to the
Devanagari; every difference of the other witnesses is classified in
corrections.json; every « » quotation is in the commentary it is credited to;
every cross-reference is in refs.json; every record is complete; every glossary
lemma occurs; and no page source makes a claim the edition forbids.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402
lets = M.lets
from translit import roundtrip_ok  # noqa: E402

ED = M.ED
errs = []
stat = {}


def err(*a):
    errs.append(" ".join(str(x) for x in a))


REQUIRED = ["t", "th", "w", "va", "an", "lit", "read", "bh", "da", "ad", "mo", "q"]
BANNED = [r"\bquantum\b", r"\bDNA\b", r"vibrational frequenc", r"\bimmunity\b", r"\bcures?\b", r"guarantee",
          r"scientifically proven", r"must be chanted \d+", r"\d+ times (a|per) day", r"peer[- ]reviewed by",
          r"reviewed by (a )?Vedic scholars?", r"\bmiracle"]
NEGATED = re.compile(r"\b(no|not|never|nor|none|without|avoid|neither|cannot|don't|does not|makes no|nothing)\b", re.I)


def quote_ok(q, src):
    hay = lets(src)
    return all(lets(p) in hay for p in re.split("…|\\.\\.\\.", q) if lets(p))


def main():
    D = M.load()
    ms = D["mantras"]
    com = M.j("witnesses/commentary.json")
    corr = M.j("corrections.json") if (ED / "corrections.json").exists() else {"witness_differences": []}
    ids = [m["id"] for m in ms]
    if ids != [f"rv-4-4-{i}" for i in range(1, 16)] + [f"rv-10-87-{i}" for i in range(1, 26)]:
        err("mantra list is not 4.4.1–15 + 10.87.1–25")
    seen = {}
    for m in ms:
        k = lets("".join(m["lines"]))
        if k in seen:
            err(m["id"], "repeats", seen[k])
        seen[k] = m["id"]
        r = m["a"]
        for f in REQUIRED:
            if not r.get(f):
                err(m["id"], "missing", f)
        for f in ("im", "x", "st", "sy", "c"):
            if not r[f]:
                err(m["id"], "has no", f)
        if r.get("th") not in M.THEMES:
            err(m["id"], "theme", r.get("th"))
        if m["gl"] != len(m["words"]):
            err(m["id"], "glosses", m["gl"], "words", len(m["words"]))
        for w in m["words"]:
            if not w["mean"] or not w["lemma"] or not w["gram"]:
                err(m["id"], "unexplained word", w["i"], w["iast"])
            if not roundtrip_ok(w["form"]):
                err(m["id"], "IAST round trip", w["form"])
        for ln in m["plain"]:
            if not roundtrip_ok(ln) and not roundtrip_ok(ln.replace("रृ", "र्ऋ")):
                err(m["id"], "IAST round trip", ln)
        if not m["proved"]:
            err(m["id"], "word division does not rejoin into the Saṃhitā")
        for f, src, name in (("sy", "sayana_rv", "Sāyaṇa"), ("sb", "bhaskara_ts", "Bhaṭṭa Bhāskara")):
            for q in r[f]:
                g = re.findall("«(.*?)»", q[0])
                if len(q) != 2 or not g:
                    err(m["id"], f, "needs «quote» | English:", q[0][:40])
                for one in g:
                    stat["quotes"] = stat.get("quotes", 0) + 1
                    if not quote_ok(one, com[m["id"]].get(src, "")):
                        err(m["id"], name, "quotation not found:", one)
        for x in r["x"]:
            if len(x) != 3 or x[1] not in M.KINDS:
                err(m["id"], "cross-reference form", x)
            elif x[0] not in D["refs"] and not re.match(r"RV (4\.4|10\.87)\.\d+$", x[0]):
                err(m["id"], "cross-reference not in refs.json:", x[0])
            stat["refs"] = stat.get("refs", 0) + 1
        for s in r["st"]:
            if s[0] not in M.STATUS:
                err(m["id"], "status", s[0])
        for c in r["c"]:
            if len(c) != 4:
                err(m["id"], "compound needs 4 parts", c[0])
        for i in r["im"]:
            if len(i) != 2:
                err(m["id"], "imagery needs 2 parts", i[0])
    for rid, x in D["refs"].items():
        if not all(x.get(k) for k in ("work", "url", "sa", "en", "source")):
            err("refs", rid, "incomplete")
    # witness differences: each one classified, nothing classified that is not there
    want = set()
    for c in M.j("witnesses/collation.json"):
        for w in ("W2_letters", "W2_svara", "W3_letters", "P2_letters"):
            if c.get(w) is False:
                want.add(f"{c['id']}:{w}")
    have = {f"{d['id']}:{d['witness']}" for d in corr["witness_differences"]}
    for k in sorted(want - have):
        err("witness difference not classified:", k)
    for k in sorted(have - want):
        err("classified difference does not exist:", k)
    # glossary
    g = ED / "glossary.txt"
    if g.exists():
        lem = {w["lemma"] for m in ms for w in m["words"]}
        for e in M.glossary():
            for l in e["lemmas"]:
                if l not in lem:
                    err("glossary", e["iast"], "lemma does not occur:", l)
            for c in e["com"]:
                ref, _, q = c[0].partition(" ")
                h, n = ref.rsplit(".", 1)
                if len(c) != 2 or not quote_ok(q.strip("«»"), com[f"rv-{h.replace('.', '-')}-{n}"]["sayana_rv"]):
                    err("glossary", e["iast"], "Sāyaṇa quotation not found:", c[0])
            for r in (e.get("rel") or "").split(", "):
                if r and r not in {x["id"] for x in M.glossary()}:
                    err("glossary", e["iast"], "related entry missing:", r)
            for f in ("dev", "iast", "ety", "dic", "ctx", "spi"):
                if not e.get(f):
                    err("glossary", e["iast"], "missing", f)
    # prose
    for p in sorted((ED / "pages").glob("*.txt")) + sorted((ED / "analysis").glob("*.txt")):
        for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            for b in BANNED:
                for h in re.finditer(b, line, re.I):
                    ctx = line[max(0, h.start() - 140):h.end() + 60]
                    if not NEGATED.search(ctx):
                        err(f"{p.name}:{n}: unsupported claim wording:", h.group(0))
            for rid in re.findall(r"\{\{ref:([^}]+)\}\}", line):
                if rid not in D["refs"]:
                    err(f"{p.name}:{n}: ref not in refs.json", rid)
    ev = ED / "evidence.json"
    if ev.exists():
        for e in M.j("evidence.json")["items"]:
            for f in ("id", "work", "sa", "en", "source"):
                if not e.get(f):
                    err("evidence", e.get("id"), "missing", f)
    if errs:
        print("\n".join(errs))
        print(f"✗ {len(errs)} problems")
        return 1
    n = sum(len(m["words"]) for m in ms)
    print(f"✓ Rakṣoghna Sūktam: 15 + 25 mantras, {n} words explained, all word divisions rejoin, "
          f"{stat['quotes']} commentary quotations found, {stat['refs']} cross-references resolved, {len(want)} witness differences classified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
