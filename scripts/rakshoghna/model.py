"""The data model of the Rakṣoghna Sūktam edition (stdlib only).

load() joins, for each of the forty mantras:
  edition/text.json                 the Saṃhitā and the pada-pāṭha, as the witness prints them
  edition/witnesses/morphology.json Zurich grammar (CC BY 4.0), one token per pada word
  edition/morph-overrides.json      corrections to it, each with a reason
  edition/analysis/rv-*.txt         everything written for this edition (format below)
  edition/witnesses/*.json          variants, commentaries, cited passages

analysis/rv-*.txt: a mantra starts with "# N"; then one field per line,
"key: value". Repeatable keys hold "a | b | c".
  t title · th theme · w contextual meaning of every pada word, in order
  g case resolutions "index feats" · va Sanskrit anvaya ([ ] = supplied)
  an syntax note · lit literal · read readable · c compound | vigraha | type | sense
  sy Sāyaṇa (RV) «quote» | English · sb Bhaṭṭa Bhāskara (TS) likewise
  sc scholarly note · bh/da/ad the three readings · im image | sense
  mo modern relevance · q question · x ref | kind | note · st status | note
The IAST, the grammar and the sandhi are derived here, never typed.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ED = ROOT / "rakshoghna-suktam" / "edition"
sys.path.insert(0, str(ROOT / "scripts" / "rudram"))
from translit import dev2iast, iast2dev, strip_accents  # noqa: E402
import sandhi as S  # noqa: E402

MULTI = {"c", "sy", "sb", "sc", "im", "x", "st"}
SINGLE = {"t", "th", "w", "g", "va", "an", "lit", "read", "bh", "da", "ad", "mo", "q"}
STATUS = {"verified": "Textually verified", "variant": "Variant reading", "tradition": "Traditional interpretation",
          "inference": "Interpretive inference", "review": "Requires scholarly review"}
KINDS = {"exact": "Exact textual parallel", "variant": "Recensional parallel", "related": "Related Vedic passage",
         "ritual": "Ritual connection", "philosophical": "Philosophical parallel",
         "vedanta": "Later Vedāntic interpretation", "contemplative": "Contemporary contemplative application"}
THEMES = {
    "pursuit": ("Pursuit", "Fire goes out to meet the danger: net, arrow, flame and jaw."),
    "shield": ("Shield", "Protection drawn around people, on every side."),
    "watch": ("Watch", "Watchers who see, stay awake and do no harm."),
    "vision": ("Vision", "Seeing the danger truly before acting on it."),
    "speech": ("Speech", "Truth and untruth, hymn and curse."),
    "root": ("Root", "Dealing with a harm down to its root, and with what it feeds on."),
    "grace": ("Grace", "Favour, friendship and well-being for the one who serves."),
    "offer": ("Offering", "Kindling, sprinkling and serving the fire."),
}


def j(name):
    return json.loads((ED / name).read_text(encoding="utf-8"))


def plain(s):
    """Devanagari without svara, kampa numerals or stray joiners."""
    return re.sub("[१३](?=[॒॑])|(?<=[्॒॑याािीुू])[१३]", "", re.sub(r"[‌‍]", "", s)).replace("॒", "").replace("॑", "")


def lets(s):
    """Letters only, nasals and accents levelled: for finding a quotation."""
    s = re.sub(r"\+\+\+\(.*?\)\+\+\+", "", s)
    s = re.sub("[ँं]", "म्", plain(s))       # nasals are spelled many ways
    s = re.sub("(म्|न्|ङ्|ञ्|ण्)(?=[क-ह])", "म्", s)
    return re.sub("[^\u0904-\u0939\u093e-\u094d\u0958-\u0963]", "", s)


def units(pada):
    """Pada words with X-इव divided, as the morphology counts them."""
    out = []
    for t in pada:
        out += re.split(r"ऽ(?=इ[॒॑]?व)", t) if re.search("ऽइ[॒॑]?व", t) else [t]
    return out


def bare(p):
    """A pada word without avagraha and without the pada-text's iti."""
    w = plain(p)
    w = re.sub(r"\s*इति\s*.*$", "", w)
    w = w.replace("ऽ", "")
    sign = dict(zip("आइईउऊऋएऐओऔ", "ािीुूृेैोौ"))     # सम्ऽइधा → समिधा
    return re.sub("्([अआइईउऊऋएऐओऔ])", lambda m: sign.get(m[1], ""), w)


# ---------- grammar ----------
CASE = {"NOM": ("nominative", "प्रथमा"), "ACC": ("accusative", "द्वितीया"), "INS": ("instrumental", "तृतीया"), "DAT": ("dative", "चतुर्थी"),
        "ABL": ("ablative", "पञ्चमी"), "GEN": ("genitive", "षष्ठी"), "LOC": ("locative", "सप्तमी"), "VOC": ("vocative", "सम्बोधन")}
GEND = {"M": ("masc.", "पुं."), "F": ("fem.", "स्त्री."), "N": ("neut.", "नपुं.")}
NUM = {"SG": ("sing.", "एक."), "DU": ("dual", "द्वि."), "PL": ("plural", "बहु.")}
PERS = {"1": ("1st person", "उत्तम."), "2": ("2nd person", "मध्यम."), "3": ("3rd person", "प्रथम.")}
VOICE = {"ACT": "active", "MED": "middle", "PASS": "passive"}
TENSE = {"PRS": "present", "AOR": "aorist", "PRF": "perfect", "IPRF": "imperfect", "FUT": "future"}
MOOD = {"IND": "indicative", "IMP": "imperative", "IMPV": "imperative", "OPT": "optative", "SBJV": "subjunctive", "INJ": "injunctive"}


def lakara(f):
    if "IMP" in f or "IMPV" in f:
        return "लोट्"
    if "OPT" in f:
        return "लिङ्"
    if "SBJV" in f:
        return "लेट्"
    if "INJ" in f:
        return "लुङ्" if "AOR" in f else "लङ्"
    if "PRF" in f:
        return "लिट्"
    if "AOR" in f:
        return "लुङ्"
    if "IPRF" in f:
        return "लङ्"
    return "लट्"


def grammar(feats, root):
    f = list(feats)
    if not f:
        return "indeclinable", "अव्ययम्"
    if f == ["ADV"]:
        return "used as an adverb", "क्रियाविशेषणम्"
    if f == ["CONJ"]:
        return "used as a conjunction", "अव्ययम्"
    if f == ["GERUND"]:
        return "gerund (absolutive)", "क्त्वान्तम् / ल्यबन्तम्"
    cs = [x for x in f if x in CASE]
    pers = next((x for x in f if x in PERS), None)
    en, sa = [], []
    if pers:
        num = next((x for x in f if x in NUM), None)
        en.append(PERS[pers][0]); sa += [lakara(f), PERS[pers][1]]
        if num:
            en.append(NUM[num][0]); sa.append(NUM[num][1])
        en += [TENSE[x] for x in f if x in TENSE] + [MOOD[x] for x in f if x in MOOD] + [VOICE[x] for x in f if x in VOICE]
        if "DES" in f:
            en.append("desiderative"); sa.append("सन्नन्तम्")
    elif cs:
        en.append(" or ".join(CASE[x][0] for x in cs)); sa.append("/".join(CASE[x][1] for x in cs))
        g = [x for x in f if x in GEND]
        if g:
            en.append("/".join(GEND[x][0] for x in g)); sa.append("/".join(GEND[x][1] for x in g))
        en += [NUM[x][0] for x in f if x in NUM]; sa += [NUM[x][1] for x in f if x in NUM]
        if root:
            part = [TENSE[x] for x in f if x in TENSE] + [VOICE[x] for x in f if x in VOICE] + (["desiderative"] if "DES" in f else [])
            en.append("participle" + (f" ({' '.join(part)})" if part else " (past passive)"))
            sa.append("कृदन्तम्")
    return ", ".join(en), " ".join(sa)


# ---------- sandhi: proof and record ----------
LENG = {"a": "ā", "i": "ī", "u": "ū"}


def options(x, y):
    """The junctions of scripts/rudram/sandhi.py plus those this text needs:
    Vedic lengthening of a final vowel, and n/s/t made cerebral across words."""
    opts = [(l, r, None) for l, r in S.junction(x, y)]
    t = S.toks(x)
    y0 = S.toks(y)[0]
    if t[-1] in LENG and y0 not in S.VOWELS:
        opts.append((x[:-1] + LENG[t[-1]] + " ", y, "Vedic lengthening of the final vowel (सांहितिको दीर्घः)"))
    if x == "saḥ" and y0 in S.VOWELS:                     # so'ci lope cet pādapūraṇam (6.1.134)
        opts += [("s", a + S.LONG.get(y, "") + "".join(S.toks(y)[1:]), "saḥ drops its visarga and joins the vowel (सन्धिः, पा. ६.१.१३४)")
                 for a in {"i": ["e"], "a": ["ā"], "u": ["o"]}.get(y0, [])]
    if x.endswith("iḥ") and y0 in ("k", "p"):
        opts.append((x[:-1] + "ṣ", y, "visarga becomes ṣ before k/p (षत्वम्)"))
    if x in ("doṣāvastaḥ", "hotaḥ") and (y0 in S.VOWELS or y0 in S.VOICED):
        opts.append((x[:-1] + "r", y, "original final r returns (रेफः)"))
    more = []
    for l, r, k in opts:
        if r.startswith("n") and re.search("[rṣṛ]", x):
            more.append((l, "ṇ" + r[1:], "n becomes ṇ after r/ṣ (णत्वम्)"))
        if r.startswith("s") and t[-1] in ("i", "ī", "u", "ū"):
            more.append((l, "ṣ" + r[1:], "s becomes ṣ after i/u (षत्वम्)"))
        if r.startswith("t") and x.endswith("iḥ"):
            more.append((x[:-1] + "ṣ", "ṭ" + r[1:], "visarga becomes ṣ and t becomes ṭ (षत्वं ष्टुत्वं च)"))
    return opts + more


RULES = [
    (lambda x, y: x in "iīuūṛ" and y in S.VOWELS and S.SAVARNA.get(x) != S.SAVARNA.get(y), "vowel becomes semivowel (यण्)"),
    (lambda x, y: x in S.SAVARNA and S.SAVARNA.get(x) == S.SAVARNA.get(y), "like vowels merge into the long vowel (सवर्णदीर्घः)"),
    (lambda x, y: x in ("a", "ā") and y in ("i", "ī", "u", "ū", "ṛ"), "a + i/u/ṛ becomes e/o/ar (गुणः)"),
    (lambda x, y: x in ("a", "ā") and y in ("e", "o", "ai", "au"), "a + e/o becomes ai/au (वृद्धिः)"),
    (lambda x, y: x in ("e", "o") and y == "a", "after e/o, initial a is elided or kept (पूर्वरूपम् / प्रकृतिभावः)"),
    (lambda x, y: x in ("e", "o", "ai", "au") and y in S.VOWELS, "final e/ai loses its glide before a vowel (यलोपः)"),
    (lambda x, y: x == "ḥ", "visarga sandhi (विसर्गसन्धिः)"),
    (lambda x, y: x == "m", "m becomes anusvāra or joins the vowel (अनुस्वारः)"),
    (lambda x, y: x == "n", "final n assimilates or nasalises (नकारसन्धिः)"),
    (lambda x, y: True, "consonant assimilation (व्यञ्जनसन्धिः)"),
]


def prove(words, samhita, exc=None):
    """(ok, junctions). words: bare Devanagari; '।' = pause. exc: {i: (left, right, note)}."""
    exc = exc or {}
    target = S.norm(dev2iast(samhita))
    ws = [S.PAUSE if w == "।" else dev2iast(w) for w in words]
    sys.setrecursionlimit(10000)
    seen, best = set(), [0]

    def go(i, settled, cur, rec):
        key = (i, settled.replace(" ", ""), cur)
        if key in seen:
            return None
        seen.add(key)
        n = S.norm(settled)[:-2]
        if not target.startswith(n):
            return None
        best[0] = max(best[0], i)
        if i == len(ws) - 1:
            return rec if S.norm(settled + cur) == target else None
        nxt = ws[i + 1]
        if nxt == S.PAUSE:
            if i + 2 >= len(ws):
                return rec if S.norm(settled + cur) == target else None
            return go(i + 2, settled + cur + S.PAUSE, ws[i + 2], rec)
        opts = options(cur, nxt)
        if i in exc:
            l, r, note = exc[i]
            opts = [(l, r, note)] + opts
        for l, r, why in opts:
            changed = l.strip() != cur or r != nxt or not l.endswith(" ")
            res = go(i + 1, settled + l, r, rec + ([(i, cur, nxt, l, r, why)] if changed else []))
            if res is not None:
                return res
        return None

    rec = go(0, "", ws[0], [])
    if rec is None:
        return False, best[0]
    out = []
    flat = dev2iast(samhita).replace(" ", "")
    for i, cur, nxt, l, r, why in rec:
        a, b = ws[i], ws[i + 1]
        x, y = S.toks(a)[-1], S.toks(b)[0]
        if (a + b) in flat:
            continue                              # only written together
        # the pair joined on its own, spelled as the text spells it
        cands = [((ll + rr).replace("  ", " "), w) for ll, rr, w in options(a, b)] + ([(l + r, why)] if i in exc else [])
        core = [c for c in cands if S.norm(c[0])[1:-2] in target]
        core.sort(key=lambda c: (c[0].replace(" ", "")[1:-2] not in flat, c[1] is None and why is not None))
        joined, w = core[0] if core else (l + r, why)
        if joined.replace(" ", "") == a + b:
            continue
        out.append({"i": i, "a": a, "b": b, "joined": joined, "rule": why or w or next(n for t, n in RULES if t(x, y))})
    return True, out


# ---------- the analysis files ----------
def parse(path):
    recs, cur = {}, None
    for ln, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        line = line.strip()
        if not line:
            continue
        if line.startswith("# "):
            cur = recs.setdefault(int(line[2:]), {k: [] for k in MULTI})
            continue
        k, _, v = line.partition(": ")
        if k in MULTI:
            cur[k].append([p.strip() for p in v.split(" | ")])
        elif k in SINGLE and k not in cur:
            cur[k] = v.strip()
        else:
            raise SystemExit(f"{path.name}:{ln}: unknown or repeated field {k!r}")
    return recs


def glossary():
    out, cur = [], None
    for ln, line in enumerate((ED / "glossary.txt").read_text(encoding="utf-8").split("\n"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, sep, v = line.partition(": ")
        if sep and k in ("ety", "dic", "ctx", "com", "spi", "rel"):
            if k == "com":
                cur["com"].append([p.strip() for p in v.split(" | ")])
            else:
                cur[k] = v
        else:
            i, dev, iast, lem = [p.strip() for p in line.split(" | ")]
            cur = {"id": i, "dev": dev, "iast": iast, "lemmas": [x.strip() for x in lem.split(",")], "com": []}
            out.append(cur)
    return out


def load():
    text, morph, over = j("text.json"), j("witnesses/morphology.json")["mantras"], j("morph-overrides.json")
    par, refs = j("witnesses/parallels.json"), j("refs.json")
    colla = {c["id"]: c for c in j("witnesses/collation.json")}
    ts = j("witnesses/ts-1-2-14.json")["verses"]
    out = []
    for h in text["hymns"]:
        recs = parse(ED / "analysis" / f"rv-{h['id']}.txt")
        for m in h["mantras"]:
            r = recs[m["n"]]
            us = units(m["pada"])
            gl = [x.strip() for x in r["w"].split("|")]
            res = {}
            for part in filter(None, (r.get("g") or "").split(";")):
                a, b = part.split()
                res[int(a)] = [x.upper().replace("IMPV", "IMP") for x in b.split(".")]
            ws = []
            for i, u in enumerate(us):
                tk = morph[m["id"]][i] if i < len(morph[m["id"]]) else {"lemma": "", "feats": []}
                ov = over["tokens"].get(f"{m['id']}:{i}", {})
                feats = res.get(i, ov.get("feats", tk["feats"]))
                lemma = ov.get("lemma", tk["lemma"]).split("- ~")[0].split(" ~")[0].replace("ⁱ", "").strip()
                lemma = over["lemmas"].get(lemma, lemma)
                b = over["forms"].get(bare(u), bare(u))
                en, sa = grammar(feats, lemma.startswith("√"))
                ws.append({"i": i, "pada": u, "form": b, "iast": dev2iast(b), "split": plain(u).replace("ऽ", "-") if "ऽ" in u else "",
                           "lemma": lemma, "gram": en, "gram_sa": sa, "mean": gl[i] if i < len(gl) else "", "resolved": i in res or bool(ov)})
            sam = " ".join(m["lines"])
            exc = {int(k): v for k, v in over["junctions"].get(m["id"], {}).items()}
            # the danda between the two lines is a pause
            ok, jn = False, None
            lines_plain = [plain(x) for x in m["lines"]]
            forms = [w["form"] for w in ws]
            for cut in range(1, len(forms)):
                good, jj = prove(forms[:cut] + ["।"] + forms[cut:], " ".join(lines_plain), exc)
                if good:
                    ok, jn = True, jj
                    break
            for q in (jn or []):          # indices after the pause are shifted by the "।" entry
                q["i"] = q["i"] if q["i"] < cut else q["i"] - 1
            if ok:
                m = dict(m, half=cut)
            out.append({"id": m["id"], "hymn": h["id"], "n": m["n"], "ref": f"{h['ref']}.{m['n']}", "lines": m["lines"],
                        "plain": lines_plain, "iast": [dev2iast(x) for x in lines_plain], "pada": m["pada"], "half": m.get("half"),
                        "metre": "Triṣṭubh" if h["id"] == "4-4" or m["n"] <= 21 else "Anuṣṭubh",
                        "words": ws, "proved": ok, "junctions": jn or [], "gl": len(gl), "a": r,
                        "par": par.get(m["id"], {}), "col": colla[m["id"]],
                        "ts": (ts[m["n"] - 1] if h["id"] == "4-4" else ts[15] if m["n"] == 1 else None)})
    return {"mantras": out, "refs": refs, "over": over}
