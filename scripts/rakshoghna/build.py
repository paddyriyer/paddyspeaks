#!/usr/bin/env python3
"""Build the Rakṣoghna Sūktam study edition.

    python3 scripts/rakshoghna/build.py            write every page and the data files
    python3 scripts/rakshoghna/build.py --check    fail if anything is stale or missing (CI)

Writes /rakshoghna-suktam/*.html, edition/mantras.json (the structured edition)
and edition/search.json. Never edit those: edit the sources (see model.py and
docs/RAKSHOGHNA-EDITION.md) and rebuild.
"""
import hashlib
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402

BASE = M.ROOT / "rakshoghna-suktam"
ED = M.ED
URL = "https://paddyspeaks.com"
R = "/rakshoghna-suktam/"
D = M.load()
MS = D["mantras"]
BY = {m["id"]: m for m in MS}
REFS = D["refs"]
EV = {e["id"]: e for e in M.j("evidence.json")["items"]}
GL = M.glossary()
GID = {g["id"]: g for g in GL}
GLEM = {}
for g in GL:
    for l in g["lemmas"]:
        GLEM.setdefault(l, g["id"])
CORR = M.j("corrections.json")
COM = M.j("witnesses/commentary.json")
TS = M.j("witnesses/ts-1-2-14.json")["verses"]
HY = {"4-4": {"page": "rigveda-4-4.html", "ref": "RV 4.4", "dev": "कृणुष्व पाजः", "first": "Kṛṇuṣva pājaḥ", "name": "Ṛgveda 4.4", "ord": "प्रथमं सूक्तम्",
              "rishi": "Vāmadeva Gautama", "rishi_sa": "वामदेवो गौतमः", "ch": "Triṣṭubh throughout", "sum": "Agni spreads his light like a net, sends out watchers, and guards the home of the one who honours him.",
              "use": "Kindling verses of the offering to Agni Rakṣohan; the first five in the Pravargya and the fire-altar rite", "loc": "Śākala śākhā, maṇḍala 4, sūkta 4"},
      "10-87": {"page": "rigveda-10-87.html", "ref": "RV 10.87", "dev": "रक्षोहणं वाजिनम्", "first": "Rakṣohaṇaṃ vājinam", "name": "Ṛgveda 10.87", "ord": "द्वितीयं सूक्तम्",
                "rishi": "Pāyu Bhāradvāja", "rishi_sa": "पायुर्भारद्वाजः", "ch": "1–21 Triṣṭubh, 22–25 Anuṣṭubh", "sum": "Agni, the slayer of rakṣas, is sharpened with songs to strike what lives by untruth and by the lives of others.",
                "use": "Recitation for pacification; its first verse at the tying of the protective thread; verse 22 in the Soma rite", "loc": "Śākala śākhā, maṇḍala 10, sūkta 87"}}
STUDIES = ["who-is-agni", "what-are-rakshasas", "fire-that-protects", "external-and-internal-enemies", "why-do-we-chant-mantras", "mantras-across-traditions", "yajnagni-to-jnanagni"]
NAV = [("index", "Home"), ("introduction", "Introduction"), ("why-we-chant", "Why we chant"), ("rigveda-4-4", "RV 4.4"), ("rigveda-10-87", "RV 10.87"),
       ("vedic-parallels", "Parallels"), ("esoteric-meaning", "Deeper meaning"), ("glossary", "Glossary"), ("references", "References")]
CLASSN = {"primary": "Primary scripture", "traditional": "Traditional commentary", "scholarly": "Scholarly interpretation", "contemplation": "Contemporary contemplation"}
LISTEN = "https://vedicheritage.gov.in/samhitas/rigveda/shakala-samhita/rigveda-shakala-samhita-mandal-"
esc = lambda s: html.escape(str(s), quote=True)
DEVA = re.compile(r"[ऀ-ॿ᳐-᳿ꣲ-ꣻ‌‍]+(?:[ ]+[ऀ-ॿ᳐-᳿ꣲ-ꣻ‌‍]+)*")


def sa(s):
    return DEVA.sub(lambda m: f'<span lang="sa">{m[0]}</span>', s)


def mlink(h, n, text=None):
    return f'<a class="mref" href="{R}{HY[h]["page"]}#mantra-{n}">{text or HY[h]["ref"] + "." + str(n)}</a>'


def reflinks(s):
    """RV 4.4.5 and the like become links to the mantra; other known references to their source."""
    def f(m):
        r = m[0]
        x = re.match(r"RV (4\.4|10\.87)\.(\d+)$", r)
        if x and int(x[2]) <= (15 if x[1] == "4.4" else 25):
            return mlink(x[1].replace(".", "-"), x[2])
        return f'<a class="xref" href="{esc(REFS[r]["url"])}">{r}</a>' if r in REFS else r
    return re.sub(r"\b(?:RV|BG|TS|KaU|MuU|MNU|BU) \d+(?:\.\d+)+(?![\d–])", f, s)


def inl(s):
    s = esc(s).replace("&#x27;", "’").replace("&quot;", '"')
    keep = []

    def stash(h):
        keep.append(h)
        return f"\x00{len(keep) - 1}\x00"
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: stash(f'<a href="{m[2] if m[2][0] in "/h" else R + (m[2] if m[2] != "index.html" and not m[2].startswith("index.html#") else m[2].replace("index.html", ""))}">{sa(m[1])}</a>'), s)
    s = reflinks(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", lambda m: f'<i{" lang=\"sa-Latn\"" if re.search("[āīūṛṣśṭḍṇṅñṃḥĀĪŪṚṢŚ]", m[1]) else ""}>{m[1]}</i>', s)
    s = sa(s)
    return re.sub("\x00(\\d+)\x00", lambda m: keep[int(m[1])], s)


def cls_tag(c):
    return f'<p class="cls cls-{c}">{CLASSN[c]}</p>'


def refq(rid, note="", kind=""):
    x = REFS[rid]
    ext = "" if x["url"].startswith("/") else ' rel="noopener"'
    return (f'<figure class="quote q-primary"><blockquote><p class="q-sa" lang="sa">{esc(x["sa"])}</p><p class="q-en">{esc(x["en"])}</p></blockquote>'
            f'<figcaption><a href="{esc(x["url"])}"{ext}>{esc(x["work"])}</a>{kind}{f"<span class=q-note>{inl(note)}</span>" if note else ""}</figcaption></figure>')


LAYERN = {"vedic": "Vedic text", "sutra": "Sūtra", "vidhana": "Vidhāna text", "manual": "Later manual", "commentary": "Traditional commentary", "lexical": "Traditional index or etymology", "custom": "Contemporary custom", "notfound": "No source found"}


def evq(i):
    e = EV[i]
    return (f'<figure class="quote q-ev"><blockquote><p class="q-sa" lang="sa">{esc(e["sa"])}</p><p class="q-en">{inl(e["en"])}</p></blockquote>'
            f'<figcaption>{esc(e["work"])} <span class="layer">{LAYERN[e["layer"]]}</span></figcaption></figure>')


# ---------- diagrams (HTML and SVG; all text is real text) ----------
def fig(name, cap, body):
    return f'<figure class="dia dia-{name}">{body}<figcaption>{inl(cap)}</figcaption></figure>'


def f_dimensions():
    rows = [("Adhibhautika", "आधिभौतिकम्", "The world of beings", "Protection from real harm: violence, theft, lies, cruelty."),
            ("Adhidaivika", "आधिदैविकम्", "The world of the powers", "Agni, the rite, and the order (ṛta) they keep."),
            ("Adhyātmika", "आध्यात्मिकम्", "The inner world", "What in us consumes the good, and what in us sees it.")]
    return fig("dim", "One verse, three questions. The framework is traditional; its use on every verse is this edition's.", '<ol class="dims">' + "".join(
        f'<li><span class="dm-sa" lang="sa">{s}</span><strong>{e}</strong><span>{w}</span><p>{t}</p></li>' for e, s, w, t in rows) + "</ol>")


def f_agni():
    roles = [("Guardian", "पायुः", "RV 4.4.3"), ("Witness", "नृचक्षाः", "RV 10.87.8"), ("Priest", "होता", "RV 4.4.11"), ("Friend and guest", "सखा", "RV 4.4.10"), ("Lord of the house", "दमूनाः", "RV 4.4.11"),
             ("Slayer of rakṣas", "रक्षोहा", "RV 10.87.1"), ("Knower of what is born", "जातवेदाः", "RV 10.87.2"), ("Fire in the body", "वैश्वानरः", "BG 15.14"), ("Fire of knowledge", "ज्ञानाग्निः", "BG 4.37")]
    return fig("agni", "Agni's roles, each with a verse where it can be seen. The last two are from the Gītā.", '<div class="roles"><p class="ro-c"><span lang="sa">अग्निः</span><b>Agni</b></p><ul>' + "".join(
        f'<li><span lang="sa">{s}</span><b>{e}</b>{reflinks(r)}</li>' for e, s, r in roles) + "</ul></div>")


def f_enemies():
    rows = [("Strikes in secret, by night", "The motive one hides from oneself", "RV 10.87.1"), ("Strikes truth with untruth", "Self-deception", "RV 10.87.11"),
            ("Steals by speech", "Slander; cruel inner commentary", "RV 10.87.15"), ("Feeds on others' lives", "Greed, exploitation", "RV 10.87.14"),
            ("Aims with an angry mind", "Anger (krodha)", "RV 10.87.13"), ("Clouds and bewilders", "Delusion (moha)", "RV 4.4.12")]
    return fig("enemies", "What the harmful do in the hymns, and what a contemplative reader may look for within. The right-hand column is contemporary contemplation.",
               '<div class="tblw"><table class="tb"><thead><tr><th scope="col">In the hymn</th><th scope="col">Looking inward</th><th scope="col">Verse</th></tr></thead><tbody>' + "".join(
                   f"<tr><td>{a}</td><td>{b}</td><td>{reflinks(r)}</td></tr>" for a, b, r in rows) + "</tbody></table></div>")


def f_yajna():
    st = [("यज्ञाग्निः", "Yajñāgni", "The fire on the altar", "Fuel: wood, ghee, the spoken verse", "RV 4.4.15"), ("वैश्वानरः", "Vaiśvānara", "The fire in the body", "Fuel: food and breath", "BG 15.14"),
          ("ज्ञानाग्निः", "Jñānāgni", "The fire of knowledge", "Fuel: action and its traces", "BG 4.37")]
    return fig("yajna", "Three fires. None replaces the one before it.", '<ol class="steps">' + "".join(
        f'<li><span class="dm-sa" lang="sa">{s}</span><strong>{e}</strong><span>{w}</span><p>{t}</p>{reflinks(r)}</li>' for s, e, w, t, r in st) + "</ol>")


def f_themes():
    rows = []
    for k, (name, d) in M.THEMES.items():
        ch = "".join(f'<a href="{R}{HY[m["hymn"]]["page"]}#mantra-{m["n"]}" class="hy{m["hymn"]}" title="{esc(m["ref"] + ": " + m["a"]["t"])}">{m["ref"][3:]}</a>' for m in MS if m["a"]["th"] == k)
        rows.append(f'<div class="th-row"><dt><b>{name}</b><span>{d}</span></dt><dd>{ch}</dd></div>')
    return fig("themes", "A map of the forty mantras by leading theme. The grouping is this edition's; many verses could stand in two places.", '<dl class="thmap">' + "".join(rows) + "</dl>")


WIT = [("TS", "Taittirīya", lambda m: bool(m["ts"]) or "TS 1.5.6" in m["par"]), ("VS", "Vājasaneyi", lambda m: "VSM" in m["par"] or "VSK" in m["par"]), ("KS", "Kāṭhaka", lambda m: "KS" in m["par"]),
       ("MS", "Maitrāyaṇī", lambda m: "MS" in m["par"]), ("AVŚ", "Atharva, Śaunaka", lambda m: "AVŚ 8.3" in m["par"]), ("AVP", "Atharva, Paippalāda", lambda m: "AVP" in m["par"])]


def f_concordance():
    out = ""
    for h in ("4-4", "10-87"):
        ms = [m for m in MS if m["hymn"] == h]
        out += (f'<div class="tblw" role="region" tabindex="0" aria-label="Concordance of {HY[h]["name"]}"><table class="cmx"><caption>{HY[h]["name"]}</caption><thead><tr><th scope="col">School</th>'
                + "".join(f'<th scope="col"><a href="{R}{HY[h]["page"]}#mantra-{m["n"]}">{m["n"]}</a></th>' for m in ms) + "</tr></thead><tbody>"
                + "".join(f'<tr><th scope="row">{n}</th>' + "".join('<td class="on"><span aria-hidden="true">●</span><span class="sr">yes</span></td>' if t(m) else '<td><span aria-hidden="true">–</span><span class="sr">none recorded</span></td>' for m in ms) + "</tr>"
                          for _, n, t in WIT if any(t(m) for m in ms)) + "</tbody></table></div>")
    return fig("conc", "Which school has which mantra. A filled mark means the source transcribes a parallel.", out)


def f_sandhi():
    m = BY["rv-4-4-1"]
    q = [x for x in m["junctions"]][:5]
    return fig("sandhi", "How the recited line of RV 4.4.1 is built from its words. Every joint on the mantra pages is computed in this way and proven to give the recited text.",
               '<div class="sd"><p class="sd-l"><b>Words</b> ' + " · ".join(f'<span lang="sa-Latn">{esc(w["iast"])}</span>' for w in m["words"][:m["half"]]) + "</p><ul>" + "".join(
                   f'<li><span lang="sa-Latn">{esc(x["a"])}</span> + <span lang="sa-Latn">{esc(x["b"])}</span> → <b lang="sa-Latn">{esc(x["joined"])}</b></li>' for x in q)
               + f'</ul><p class="sd-l"><b>Recited</b> <span lang="sa-Latn">{esc(m["iast"][0].rstrip(" |"))}</span></p></div>')


def f_glossary():
    import math
    n = len(GL)
    W, C, r = 900, 450, 330
    pos = {g["id"]: (C + r * math.cos(2 * math.pi * i / n - math.pi / 2), C + r * math.sin(2 * math.pi * i / n - math.pi / 2), 2 * math.pi * i / n - math.pi / 2) for i, g in enumerate(GL)}
    seen, ed = set(), ""
    for g in GL:
        for t in filter(None, (g.get("rel") or "").split(", ")):
            k = tuple(sorted((g["id"], t)))
            if k not in seen:
                seen.add(k)
                a, b = pos[k[0]], pos[k[1]]
                ed += f'<path d="M{a[0]:.0f} {a[1]:.0f}Q{C} {C} {b[0]:.0f} {b[1]:.0f}"/>'
    nd = ""
    for g in GL:
        x, y, a = pos[g["id"]]
        deg = math.degrees(a)
        flip = math.cos(a) < -1e-6
        nd += (f'<a href="#g-{g["id"]}"><circle cx="{x:.0f}" cy="{y:.0f}" r="5"/><text x="{x + (12 if not flip else -12) * 1:.0f}" y="{y:.0f}" text-anchor="{"end" if flip else "start"}" dominant-baseline="middle" '
               f'transform="rotate({deg + (180 if flip else 0):.1f} {x:.0f} {y:.0f})">{esc(g["iast"])}</text></a>')
    return fig("gloss", "How the key terms are linked. Each term leads to its entry, and every entry lists the same links as text.",
               f'<div class="tblw" role="region" tabindex="0" aria-label="Network of glossary terms"><svg viewBox="0 0 {W} {W}" role="group" aria-label="Glossary terms and the links between them"><g class="edges" aria-hidden="true">{ed}</g><g class="nodes">{nd}</g></svg></div>')


FIGS = {"dimensions": f_dimensions, "agni": f_agni, "enemies": f_enemies, "yajna": f_yajna, "themes": f_themes, "concordance": f_concordance, "sandhi": f_sandhi, "glossary": f_glossary}


# ---------- page parts filled from data ----------
def hymn_cards():
    out = ""
    for h, x in HY.items():
        n = sum(m["hymn"] == h for m in MS)
        rows = [("Veda and śākhā", "Ṛgveda, " + x["loc"]), ("Mantras", n), ("Seer (ṛṣi)", f'{x["rishi"]} <span lang="sa">{x["rishi_sa"]}</span>'), ("Deity (devatā)", 'Agni Rakṣohan, “slayer of rakṣas” <span lang="sa">रक्षोहाग्निः</span>'),
                ("Metre (chandas)", x["ch"]), ("Use (viniyoga)", x["use"]), ("Also known as", "Kṛṇuṣva pāja sūkta; Rākṣoghna sūkta" if h == "4-4" else "Rakṣohaṇaṃ sūkta; Rākṣoghna sūkta")]
        out += f'<table class="tb meta"><caption><a href="{R}{x["page"]}">{x["name"]}</a> · <span lang="sa">{x["dev"]}</span></caption><tbody>' + "".join(f'<tr><th scope="row">{a}</th><td>{b}</td></tr>' for a, b in rows) + "</tbody></table>"
    return out


def rituals():
    rows = [[c.strip() for c in l.split(" | ")] for l in (ED / "rituals.txt").read_text(encoding="utf-8").split("\n") if l.strip() and not l.startswith("#")]
    hd = ["Ritual", "Purpose", "Mantras", "Source", "Context", "Variations", "Evidence"]
    return ('<div class="tblw"><table class="tb stack"><thead><tr>' + "".join(f'<th scope="col">{h}</th>' for h in hd) + "</tr></thead><tbody>" + "".join(
        "<tr>" + f'<th scope="row">{inl(r[0])}</th>' + "".join(f'<td data-l="{hd[i]}">{inl(r[i])}</td>' for i in range(1, 6)) + f'<td data-l="Evidence"><span class="layer l-{r[6]}">{LAYERN[r[6]]}</span></td></tr>' for r in rows) + "</tbody></table></div>")


def clean_par(s):
    return re.sub("[᳓᳒]", "", s).strip()


def conc(h):
    out = ""
    for m in (m for m in MS if m["hymn"] == h):
        items = []
        if m["ts"]:
            items.append(("Taittirīya Saṃhitā 1.2.14", m["ts"]))
        for k, n in (("AVŚ 8.3", "Atharvaveda, Śaunaka 8.3"), ("AVP", "Atharvaveda, Paippalāda"), ("TS 1.5.6", "Taittirīya Saṃhitā 1.5.6"), ("VSM", "Vājasaneyi Saṃhitā, Mādhyandina"), ("VSK", "Vājasaneyi Saṃhitā, Kāṇva"), ("MS", "Maitrāyaṇī Saṃhitā"), ("KS", "Kāṭhaka Saṃhitā")):
            if k in m["par"]:
                items.append((n, clean_par(m["par"][k])))
        body = "".join(f'<div class="cc-i"><dt>{n}</dt><dd lang="sa">{esc(t)}</dd></div>' for n, t in items) or '<div class="cc-i"><dt>Other schools</dt><dd>No parallel recorded in our source.</dd></div>'
        out += f'<details class="cc" id="p-{m["id"]}"><summary>{m["ref"]} <span lang="sa">{esc(" ".join(m["plain"][0].split()[:3]))}</span> <span class="cc-n">{len(items)} parallel{"" if len(items) == 1 else "s"}</span></summary><dl><div class="cc-i cc-rv"><dt>Ṛgveda</dt><dd lang="sa">{"<br>".join(map(esc, m["lines"]))}</dd></div>{body}</dl><p>{mlink(h, m["n"], "Study this mantra")}</p></details>'
    return out


def ts_added():
    out = f'<p>Verse 16 is {mlink("10-87", 1)}. Verses 17 and 18 are RV 5.2.9 and 5.2.10, whose seer the index gives as Kumāra Ātreya, or Vṛśa Jāna, or both.</p>'
    for r in ("RV 5.2.9", "RV 5.2.10"):
        out += refq(r)
    return out


def adhy_index():
    return '<div class="tblw"><table class="tb"><thead><tr><th scope="col">Mantra</th><th scope="col">Title</th><th scope="col">A question to carry</th></tr></thead><tbody>' + "".join(
        f'<tr><td>{mlink(m["hymn"], m["n"])}</td><td>{inl(m["a"]["t"])}</td><td>{inl(m["a"]["q"])}</td></tr>' for m in MS) + "</tbody></table></div>"


def collation():
    W = {"W2_letters": "W2, letters", "W2_svara": "W2, accents", "W3_letters": "W3, letters", "P2_letters": "P2, pada text"}
    return '<div class="tblw"><table class="tb"><thead><tr><th scope="col">Mantra</th><th scope="col">Witness</th><th scope="col">Kind</th><th scope="col">Difference</th></tr></thead><tbody>' + "".join(
        f'<tr><td>{mlink(BY[d["id"]]["hymn"], BY[d["id"]]["n"])}</td><td>{W[d["witness"]]}</td><td>{d["class"]}</td><td>{inl(d["note"])}</td></tr>' for d in CORR["witness_differences"]) + "</tbody></table></div>"


def overrides():
    out = ""
    for k, o in D["over"]["tokens"].items():
        i, n = k.split(":")
        m = BY[i]
        w = m["words"][int(n)]
        out += f'<tr><td>{mlink(m["hymn"], m["n"])}</td><td><span lang="sa">{w["form"]}</span> <i lang="sa-Latn">{w["iast"]}</i></td><td>{inl(o["why"])}</td></tr>'
    return f'<div class="tblw"><table class="tb"><thead><tr><th scope="col">Mantra</th><th scope="col">Word</th><th scope="col">Correction</th></tr></thead><tbody>{out}</tbody></table></div>'


def evidence():
    return '<div class="tblw"><table class="tb stack"><thead><tr><th scope="col">Work</th><th scope="col">Sanskrit</th><th scope="col">Class</th><th scope="col">Found in</th></tr></thead><tbody>' + "".join(
        f'<tr><th scope="row">{esc(e["work"])}</th><td data-l="Sanskrit" lang="sa">{esc(e["sa"])}</td><td data-l="Class">{LAYERN[e["layer"]]}</td><td data-l="Found in" class="path">{esc(e["source"])}</td></tr>' for e in EV.values()) + "</tbody></table></div>"


NW = sum(len(m["words"]) for m in MS)
NQ = sum(len(re.findall("«", q[0])) for m in MS for k in ("sy", "sb") for q in m["a"][k])
NX = sum(len(m["a"]["x"]) for m in MS)


def proofs():
    n4, n10 = (sum(m["hymn"] == h for m in MS) for h in ("4-4", "10-87"))
    li = [f"RV 4.4 has {n4} mantras and RV 10.87 has {n10}, in order, with none missing and none repeated.",
          f"All {NW} words of the pada-pāṭha have a meaning, a grammatical description and a base form.",
          "The separate words of every mantra, joined by the rules of sandhi, give back the recited text letter for letter.",
          "Every line of IAST converts back to the Devanagari it came from.",
          f"All {NQ} Sanskrit quotations from the commentaries on the mantra pages occur in that commentator's text on that verse; so do those in the glossary.",
          f"All {len(EV)} ritual and lexical quotations were found in a source file.",
          f"All {NX} cross-references lead to a passage whose Sanskrit was cut from a source.",
          f"All {len(CORR['witness_differences'])} differences between the witnesses are listed and explained."]
    return "<ul>" + "".join(f"<li>{inl(x)}</li>" for x in li) + "</ul>"


STATEX = {"verified": "The text, word division and grammar are checked against the witnesses.", "variant": "Another school or witness reads differently, and the difference is given.",
          "tradition": "The sense follows a named commentator, where the text alone would allow another.", "inference": "A reading of this edition, labelled as such.", "review": "The sources disagree or are obscure. A specialist's judgement is wanted."}


def statuslist():
    return '<dl class="stl">' + "".join(f'<div><dt><span class="st st-{k}">{v}</span></dt><dd>{STATEX[k]}</dd></div>' for k, v in M.STATUS.items()) + "</dl>"


def reviewlist():
    return "<ul>" + "".join(f'<li>{mlink(m["hymn"], m["n"])}: {inl(s[1])}</li>' for m in MS for s in m["a"]["st"] if s[0] == "review") + "</ul>"


PARTS = {"hymns": hymn_cards, "rituals": rituals, "ts-added": ts_added, "adhyatma-index": adhy_index, "collation": collation, "overrides": overrides, "evidence": evidence, "proofs": proofs, "statuslist": statuslist, "reviewlist": reviewlist}


# ---------- prose pages ----------
def prose(txt):
    out, i, L = [], 0, txt.split("\n")
    para, lst = [], []

    def flush():
        if para:
            out.append(f"<p>{inl(' '.join(para))}</p>")
            para.clear()
        if lst:
            out.append("<ul>" + "".join(f"<li>{inl(x)}</li>" for x in lst) + "</ul>")
            lst.clear()
    while i < len(L):
        s = L[i].strip()
        h = re.match(r"(##+) (.*?)(?: \{#([\w-]+)\})?$", s)
        t = re.fullmatch(r"\{\{([^}]+)\}\}", s)
        if h:
            flush()
            n = len(h[1])
            out.append(f'<h{n}{f" id=\"{h[3]}\"" if h[3] else ""}>{inl(h[2])}</h{n}>')
        elif t:
            flush()
            k, _, v = t[1].partition(":")
            out.append(evq(v) if k == "ev" else refq(v) if k == "ref" else FIGS[v]() if k == "fig" else conc(v) if k == "conc" else PARTS[t[1]]())
        elif s.startswith(":::") and s != ":::":
            flush()
            j = i + 1
            while L[j].strip() != ":::":
                j += 1
            c = s[3:]
            out.append(f'<section class="box box-{c}" aria-label="{CLASSN[c]}">{cls_tag(c)}{prose(chr(10).join(L[i + 1:j]))}</section>')
            i = j
        elif s.startswith("| "):
            flush()
            rows = []
            while i < len(L) and L[i].strip().startswith("| "):
                rows.append([c.strip() for c in L[i].strip().strip("|").split(" | ")])
                i += 1
            i -= 1
            hd = rows[0]
            out.append('<div class="tblw"><table class="tb stack"><thead><tr>' + "".join(f'<th scope="col">{inl(c)}</th>' for c in hd) + "</tr></thead><tbody>" + "".join(
                f'<tr><th scope="row">{inl(r[0])}</th>' + "".join(f'<td data-l="{esc(hd[k])}">{inl(c)}</td>' for k, c in enumerate(r) if k) + "</tr>" for r in rows[1:]) + "</tbody></table></div>")
        elif s.startswith("- "):
            if para:
                flush()
            lst.append(s[2:])
        elif not s:
            flush()
        else:
            if lst:
                flush()
            para.append(s)
        i += 1
    flush()
    return "\n".join(out)


def read_page(name):
    head, body = (ED / "pages" / f"{name}.txt").read_text(encoding="utf-8").split("\n---\n", 1)
    return dict(l.split(": ", 1) for l in head.split("\n") if l.strip()), body


# ---------- shell ----------
def ver(f):
    return hashlib.sha256((BASE / f).read_bytes()).hexdigest()[:10]


def shell(slug, title, desc, body, typ="article", ld=None, cls="", bar="", crumbs=None):
    path = R if slug == "index" else f"{R}{slug}.html"
    full = f"{title} | PaddySpeaks"
    cr = [("Sacred Texts", "/sacred/"), ("Vedic Hymns", None), ("Rakṣoghna Sūktam", R)] + ([(crumbs or title, path)] if slug != "index" else [])
    cr_ld = [c for c in cr if c[1]]
    lds = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": a, "item": URL + b} for i, (a, b) in enumerate(cr_ld)]}]
    if ld:
        lds.insert(0, ld)
    nav = "".join(f'<a href="{R if k == "index" else R + k + ".html"}"{" aria-current=\"page\"" if k == slug else ""}>{n}</a>' for k, n in NAV)
    crumb = "".join(f'<li><a href="{b}"{" aria-current=\"page\"" if i == len(cr) - 1 else ""}>{esc(a)}</a></li>' if b else f"<li>{esc(a)}</li>" for i, (a, b) in enumerate(cr))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{URL}{path}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{typ}">
<meta property="og:url" content="{URL}{path}">
<meta property="og:site_name" content="PaddySpeaks">
<meta property="og:image" content="{URL}/images/og-sacred-texts.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#7a3b1d">
<meta name="author" content="Paddy Iyer">
{chr(10).join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>" for x in lds)}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Tiro+Devanagari+Sanskrit:ital@0;1&family=Noto+Serif+Devanagari:wght@400;600&family=EB+Garamond:ital,wght@0,400;0,500;0,600;1,400&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{R}edition/edition.css?v={ver('edition/edition.css')}">
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<meta name="ps:continue" content="sacred" data-title="{esc(title)}">
</head>
<body class="rk {cls}">
<a class="skip-link" href="#main">Skip to the text</a>
<header class="site-bar">
<a class="brand" href="{R}"><span class="brand-dev" lang="sa">रक्षोघ्न सूक्तम्</span><span class="brand-en">Rakṣoghna Sūktam</span></a>
<nav class="site-nav" aria-label="Edition">{nav}<a class="to-sacred" href="/sacred/">All sacred texts</a></nav>
</header>
{bar}<nav class="crumbs" aria-label="Breadcrumb"><ol>{crumb}</ol></nav>
<main id="main">
{body}
</main>
<footer class="site-foot">
<p class="orn" aria-hidden="true"><span>✲</span></p>
<p class="gov">From <i lang="sa-Latn">śabda</i> to <i lang="sa-Latn">artha</i>. From <i lang="sa-Latn">artha</i> to <i lang="sa-Latn">tattva</i>. From <i lang="sa-Latn">tattva</i> to <i lang="sa-Latn">anubhava</i>.</p>
<p>Rakṣoghna Sūktam · Study Edition · Ṛgveda 4.4 and 10.87, Śākala recension. Grammar based on the Zurich annotated corpus (VedaWeb), CC BY 4.0, revised. Not yet reviewed by an independent scholar.</p>
<p><a href="{R}references.html">Sources, verification and open questions</a> · <a href="/sacred/">Sacred texts</a> · <a href="{URL}/">PaddySpeaks</a></p>
</footer>
<script defer src="{R}edition/reader.js?v={ver('edition/reader.js')}"></script>
<script defer src="/lib/ps.js"></script>
<script defer src="/lib/ps-sources.js" data-provenance="rakshoghna-suktam"></script>
<script defer src="/lib/ps-platform.js"></script>
</body>
</html>
"""


# ---------- one mantra ----------
def nb(s):
    """Keep the closing danda on the line of its last word."""
    return re.sub(r" +([।॥|]+)$", "\u00a0\\1", s)


def lines_html(m):
    return "".join(f'<span class="ln"><span class="sv-acc">{esc(nb(a))}</span><span class="sv-plain">{esc(nb(b))}</span></span>' for a, b in zip(m["lines"], m["plain"]))


def det(key, title, sub, body, lay, op=False):
    return f'<details class="sec {lay}" data-sec="{key}"{" open" if op else ""}><summary><h3>{title}</h3><span>{sub}</span></summary><div class="sec-b">{body}</div></details>'


def quote_rows(m):
    a, out = m["a"], ""
    for k, who, loc in (("sy", "Sāyaṇa", f"on Ṛgveda {m['ref'][3:]}"), ("sb", "Bhaṭṭa Bhāskara", "on Taittirīya Saṃhitā 1.2.14" if m["hymn"] == "4-4" or m["n"] == 1 else "on Taittirīya Saṃhitā 1.5.6")):
        for q in a[k]:
            out += f'<div class="tq"><p class="q-sa" lang="sa">{esc(q[0])}</p><p>{inl(q[1])}</p><p class="tq-w">{who}, {loc}</p></div>'
    return out


def anvaya(s):
    return re.sub(r"\[([^\]]*)\]", r'<span class="sup" title="supplied">[\1]</span>', esc(s))


def mantra_html(m, prev, nxt):
    a, h = m["a"], HY[m["hymn"]]
    theme = M.THEMES[a["th"]][0]
    url = f'{URL}{R}{h["page"]}#mantra-{m["n"]}'
    padas = " ".join(f'<button type="button" class="pw" data-w="{w["i"]}" lang="sa">{esc(w["pada"])}</button>' for w in m["words"])
    rows = ""
    for w in m["words"]:
        g = GLEM.get(w["lemma"])
        lem = f'<a href="{R}glossary.html#g-{g}">{esc(w["lemma"])}</a>' if g else f'<a href="{R}glossary.html#w-{lemma_id(w["lemma"])}">{esc(w["lemma"])}</a>'
        rows += (f'<tr id="{m["id"]}-w{w["i"]}"><th scope="row" lang="sa">{esc(w["pada"])}</th><td data-l="Split"{" lang=\"sa\"" if w["split"] else ""}>{esc(w["split"]) or "<span class=none><span aria-hidden=true>–</span><span class=sr>undivided</span></span>"}</td><td data-l="IAST" lang="sa-Latn">{esc(w["iast"])}</td>'
                 f'<td data-l="Root or base" lang="sa-Latn">{lem}</td><td data-l="Grammar">{esc(w["gram"])}<span class="g-sa" lang="sa">{esc(w["gram_sa"])}</span></td><td data-l="Meaning here">{inl(w["mean"])}</td></tr>')
    words = ('<div class="tblw"><table class="tb stack words"><thead><tr><th scope="col">Word (pada)</th><th scope="col">Split</th><th scope="col">IAST</th><th scope="col">Root or base</th><th scope="col">Grammar</th><th scope="col">Meaning here</th></tr></thead><tbody>' + rows + "</tbody></table></div>")
    padap = (f'<p class="lab">Pada-pāṭha, the traditional word text</p><p class="v-pada" lang="sa">{" । ".join(map(esc, m["pada"]))} ॥</p>'
             f'<p class="lab">Padaccheda, a reading aid</p><p class="v-pada plain" lang="sa">{esc(" ".join(w["form"] for w in m["words"]))}</p><p class="v-pada-i" lang="sa-Latn">{esc(" ".join(w["iast"] for w in m["words"]))}</p>'
             '<p class="note">The first is transcribed from a published source, with its accents, and its mark ऽ between the parts of a compound. The second is ours: the same words without those marks.</p>').replace("mark ऽ", 'mark <span lang="sa">ऽ</span>')
    sand = '<div class="tblw"><table class="tb"><thead><tr><th scope="col">Words</th><th scope="col">Joined</th><th scope="col">Rule</th></tr></thead><tbody>' + "".join(
        f'<tr><td lang="sa-Latn">{esc(q["a"])} + {esc(q["b"])}</td><td lang="sa-Latn"><b>{esc(q["joined"])}</b></td><td>{sa(esc(q["rule"]))}</td></tr>' for q in m["junctions"]) + "</tbody></table></div>"
    comp = "".join(f'<div class="cp"><dt lang="sa">{esc(c[0])}</dt><dd><span lang="sa">{esc(c[1])}</span> <b>{inl(c[2])}</b> {inl(c[3])}</dd></div>' for c in a["c"])
    im = "".join(f"<div><dt>{inl(i[0])}</dt><dd>{inl(i[1])}</dd></div>" for i in a["im"])
    xs = ""
    for r, k, note in a["x"]:
        mm = re.match(r"RV (4\.4|10\.87)\.(\d+)$", r)
        kd = f' <span class="kind k-{k}">{M.KINDS[k]}</span>'
        if mm:
            t = next(q for q in MS if q["ref"] == r)
            xs += f'<figure class="quote q-primary"><blockquote><p class="q-sa" lang="sa">{esc(" ".join(t["plain"]))}</p><p class="q-en">{inl(t["a"]["lit"])}</p></blockquote><figcaption>{mlink(t["hymn"], t["n"], "Ṛgveda " + r[3:])}{kd}<span class="q-note">{inl(note)}</span></figcaption></figure>'
        else:
            xs += refq(r, note, kd)
    others = [n for _, n, t in WIT if t(m)]
    if others:
        xs = f'<p>Other schools with this verse: {", ".join(others)}. <a href="{R}vedic-parallels.html#p-{m["id"]}">Compare the texts</a>.</p>' + xs
    st = "".join(f'<li><span class="st st-{s[0]}">{M.STATUS[s[0]]}</span> {inl(s[1])}</li>' for s in a["st"])
    sc = f'<section class="box box-scholarly" aria-label="{CLASSN["scholarly"]}">{cls_tag("scholarly")}<ul>' + "".join(f"<li>{inl(s[0])}</li>" for s in a["sc"]) + "</ul></section>" if a["sc"] else ""
    cop = " ".join(m["lines"])
    return f"""<article class="mantra" id="mantra-{m['n']}" data-id="{m['id']}" data-ref="{m['ref']}" aria-labelledby="h-{m['id']}">
<header class="m-h"><p class="m-no"><a href="#mantra-{m['n']}" aria-label="Link to {m['ref']}">{m['ref']}</a><span class="chip">{theme}</span></p>
<h2 id="h-{m['id']}">{inl(a['t'])}</h2>
<p class="m-meta">Seer {h['rishi']} · Deity Agni Rakṣohan · Metre {m['metre']}</p></header>
<div class="v-text">{cls_tag('primary')}<p class="v-sa" lang="sa">{lines_html(m)}</p><p class="v-iast" lang="sa-Latn">{'<br>'.join(esc(nb(x)) for x in m['iast'])}</p></div>
<div class="m-tools" hidden><button type="button" data-copy="{esc(cop)}">Copy mantra</button><button type="button" data-copy="{esc(a['lit'] + ' (' + m['ref'] + ', PaddySpeaks)')}">Copy translation</button><button type="button" data-share="{esc(url)}" data-title="{esc(m['ref'] + ': ' + a['t'])}">Share</button><button type="button" data-mark aria-pressed="false">Bookmark</button><button type="button" data-done aria-pressed="false">Mark as studied</button></div>
<div class="tr lay-read"><p class="lab">In plain English</p><p class="tr-r">{inl(a['read'])}</p></div>
<div class="tr lay-study"><p class="lab">Literal translation</p><p class="tr-l">{inl(a['lit'])}</p></div>
{det('words', 'Word by word', 'grammar and meaning of every word', f'<p class="pwl" aria-label="Words of this mantra; choose one for its meaning">{padas}</p><div class="pop" role="status" hidden></div>' + words, 'lay-study', m['n'] == 1)}
{det('pada', 'Pada-pāṭha and padaccheda', 'the words, traditional and simplified', padap, 'lay-study')}
{det('sandhi', 'Sandhi and compounds', 'how the words join', sand + f'<h4>Compounds and derived words</h4><dl class="cps">{comp}</dl>', 'lay-study')}
{det('anvaya', 'Anvaya', 'the words in prose order', f'<p class="v-anv" lang="sa">{anvaya(a["va"])}</p><p>{inl(a["an"])}</p><p class="note">Words in [ ] are supplied to complete the sense.</p>', 'lay-study')}
{det('trad', 'Traditional commentary', 'what the commentators say', f'<section class="box box-traditional" aria-label="{CLASSN["traditional"]}">{cls_tag("traditional")}{quote_rows(m)}</section>{sc}', 'lay-study')}
{det('deep', 'Three readings', 'world, powers, self', f'<section class="box box-contemplation" aria-label="{CLASSN["contemplation"]}">{cls_tag("contemplation")}<dl class="three"><div><dt>Adhibhautika<span>the world of beings</span></dt><dd>{inl(a["bh"])}</dd></div><div><dt>Adhidaivika<span>the powers and the rite</span></dt><dd>{inl(a["da"])}</dd></div><div><dt>Adhyātmika<span>the inner world</span></dt><dd>{inl(a["ad"])}</dd></div></dl><h4>Images in this verse</h4><dl class="imgs">{im}</dl></section>', 'lay-deep')}
{det('now', 'For our time', 'relevance and a question', f'<section class="box box-contemplation" aria-label="{CLASSN["contemplation"]}">{cls_tag("contemplation")}<p>{inl(a["mo"])}</p><p class="ask"><span>A question to carry</span>{inl(a["q"])}</p></section>', 'lay-deep')}
{det('links', 'Connections', 'parallels and related passages', xs, 'lay-links')}
{det('status', 'Verification', 'what is certain and what is not', f'<ul class="sts">{st}</ul>', 'lay-study')}
<nav class="m-nav" aria-label="From {m['ref']}">{prev}{nxt}</nav>
</article>"""


def hymn_page(h):
    x = HY[h]
    ms = [m for m in MS if m["hymn"] == h]
    arts = []
    for i, m in enumerate(ms):
        p = f'<a rel="prev" href="#mantra-{m["n"] - 1}">‹ {ms[i - 1]["ref"]}</a>' if i else ("<span></span>" if h == "4-4" else mlink("4-4", 15, "‹ RV 4.4.15"))
        n = f'<a rel="next" href="#mantra-{m["n"] + 1}">{ms[i + 1]["ref"]} ›</a>' if i < len(ms) - 1 else (mlink("10-87", 1, "RV 10.87.1 ›") if h == "4-4" else f'<a href="{R}esoteric-meaning.html">The deeper meaning ›</a>')
        arts.append(mantra_html(m, p, n))
    opts = "".join(f'<option value="mantra-{m["n"]}">{m["ref"][3:]}</option>' for m in ms)
    seg = lambda name, items, lab: f'<div class="rp-row"><span class="rp-k" id="k-{name}">{lab}</span><span class="rp-v" role="radiogroup" aria-labelledby="k-{name}">' + "".join(f'<button type="button" role="radio" aria-checked="false" data-{name}="{v}">{t}</button>' for v, t in items) + "</span></div>"
    bar = f"""<div class="reader-bar" role="region" aria-label="Reading controls" hidden>
<div class="rb-modes" role="radiogroup" aria-label="Reading mode"><button type="button" role="radio" aria-checked="false" data-mode="chant">Chanting</button><button type="button" role="radio" aria-checked="true" data-mode="study">Study</button><button type="button" role="radio" aria-checked="false" data-mode="contemplate">Contemplative</button></div>
<span class="rb-tools"><button type="button" data-go="prev" aria-label="Previous mantra">‹</button><label class="sr" for="rb-jump">Go to mantra</label><select id="rb-jump">{opts}</select><button type="button" data-go="next" aria-label="Next mantra">›</button><button type="button" class="rb-aa" aria-expanded="false" aria-controls="rb-panel">Settings</button></span>
<span class="rb-track" aria-hidden="true"><span class="rb-fill"></span></span>
<div class="rb-panel" id="rb-panel" hidden>
{seg('size', [('0', 'A−'), ('1', 'A'), ('2', 'A+'), ('3', 'A++')], 'Sanskrit size')}
{seg('script', [('both', 'Both'), ('dev', 'Devanagari'), ('iast', 'IAST')], 'Script')}
{seg('svara', [('on', 'Shown'), ('off', 'Hidden')], 'Svara marks')}
<div class="rp-row"><span class="rp-k">Sections</span><span class="rp-v"><button type="button" data-all="open">Open all</button><button type="button" data-all="close">Close all</button></span></div>
<div class="rp-row"><span class="rp-k">Print</span><span class="rp-v"><button type="button" data-print="chant">Chanting view</button><button type="button" data-print="study">Study view</button></span></div>
<div class="rp-row"><span class="rp-k">Your study</span><span class="rp-v"><span data-progress>0 studied</span><span data-marks></span></span></div>
</div><p class="sr rb-live" role="status"></p></div>
"""
    toc = '<nav class="toc" aria-label="Mantras of this hymn"><ol>' + "".join(f'<li><a href="#mantra-{m["n"]}"><b>{m["n"]}</b>{inl(m["a"]["t"])}</a></li>' for m in ms) + "</ol></nav>"
    lk = LISTEN + ("04-sukta-004/" if h == "4-4" else "10-sukta-087/")
    head = f"""<header class="hero hy"><p class="kicker"><span lang="sa">{x['ord']}</span></p><h1><span class="h-sa" lang="sa">{x['dev']}</span><span class="h-en">{x['name']}: the {'first' if h == '4-4' else 'second'} Rakṣoghna hymn</span></h1><p class="tagline">{x['sum']}</p>
<p class="m-meta">{len(ms)} mantras · Seer {x['rishi']} · Deity Agni Rakṣohan · {x['ch']}</p>
<p class="cta"><a class="btn ghost" href="{lk}" rel="noopener">Listen at the Vedic Heritage Portal</a><a class="btn ghost" href="{R}introduction.html#hymns">About this hymn</a></p></header>"""
    title = f"Rakṣoghna Sūktam: {x['name']} ({x['first']}), all {len(ms)} mantras"
    desc = (f"Rig Veda {x['ref'][3:]} ({'Krinushva Pajah' if h == '4-4' else 'Rakshohanam Vajinam'}): all {len(ms)} mantras of the Rakshoghna Suktam with svara, pada-patha, word-by-word meaning, grammar, translation, Sayana's commentary and spiritual meaning.")
    ld = {"@context": "https://schema.org", "@type": "Chapter", "name": title, "url": f"{URL}{R}{x['page']}", "inLanguage": ["sa", "en"], "isPartOf": {"@type": "Book", "name": "Rakṣoghna Sūktam: A Study Edition", "url": URL + R}, "about": ["Agni", "Rigveda", "Rakshoghna Suktam"], "author": {"@type": "Person", "name": "Paddy Iyer", "url": URL + "/about.html"}}
    return shell(x["page"][:-5], title, desc, f'<div class="wide">{head}{toc}{chr(10).join(arts)}</div>', "book", ld, "rk-hymn", bar, x["name"])


# ---------- glossary ----------
def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not "\u0300" <= c <= "\u036f")


def lemma_id(l):
    return re.sub(r"[^a-z0-9]+", "-", l.replace("√", "root-").lower().translate(str.maketrans({"ā": "aa", "ī": "ii", "ū": "uu", "ṛ": "r1", "ṝ": "r2", "ḷ": "l1", "ṣ": "s2", "ś": "s1", "ṭ": "t1", "ḍ": "d1", "ṇ": "n1", "ṅ": "n2", "ñ": "n3", "ṃ": "m1", "ḥ": "h1"}))).strip("-")


OCC = {}
for m in MS:
    for w in m["words"]:
        OCC.setdefault(w["lemma"], []).append((m, w))


def occ_links(lemmas):
    out, seen = [], set()
    for m in MS:
        if m["id"] not in seen and any(w["lemma"] in lemmas for w in m["words"]):
            seen.add(m["id"])
            out.append(mlink(m["hymn"], m["n"], m["ref"][3:]))
    return ", ".join(out)


def glossary_page():
    order = sorted(GL, key=lambda g: fold(g["iast"]))
    out = ""
    for g in order:
        com = "".join(f'<div class="tq"><p class="q-sa" lang="sa">{esc(c[0].partition(" ")[2])}</p><p>{inl(c[1])}</p><p class="tq-w">Sāyaṇa on {reflinks("RV " + c[0].partition(" ")[0])}</p></div>' for c in g["com"])
        rel = ", ".join(f'<a href="#g-{r}" lang="sa-Latn">{esc(GID[r]["iast"])}</a>' for r in (g.get("rel") or "").split(", ") if r)
        rows = [("Word formation", inl(g["ety"])), ("Dictionary meaning", inl(g["dic"])), ("In these hymns", reflinks_num(inl(g["ctx"])))]
        out += (f'<article class="ge" id="g-{g["id"]}" data-k="{esc(fold(g["iast"] + " " + g["dev"] + " " + g["dic"] + " " + g["id"]))}"><h3><span lang="sa">{esc(g["dev"])}</span> <i lang="sa-Latn">{esc(g["iast"])}</i></h3><dl>'
                + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in rows)
                + (f"<div><dt>Commentary</dt><dd>{com}</dd></div>" if com else "") + f'<div><dt>Contemplation</dt><dd class="ctp">{inl(g["spi"])}</dd></div><div><dt>Occurs in</dt><dd>{occ_links(g["lemmas"])}</dd></div><div><dt>Related</dt><dd>{rel}</dd></div></dl></article>')
    idx = ""
    for l in sorted(OCC, key=lambda s: fold(s.replace("√", ""))):
        items = OCC[l]
        means = "; ".join(dict.fromkeys(w["mean"] for _, w in items))
        g = GLEM.get(l)
        idx += (f'<tr id="w-{lemma_id(l)}" data-k="{esc(fold(l + " " + " ".join(w["iast"] + " " + w["form"] for _, w in items) + " " + means))}"><th scope="row" lang="sa-Latn">{f"<a href=\"#g-{g}\">{esc(l)}</a>" if g else esc(l)}</th>'
                f'<td data-l="Forms"><span lang="sa">{esc(", ".join(dict.fromkeys(w["form"] for _, w in items)))}</span></td><td data-l="Meaning here">{inl(means[:240])}</td><td data-l="Occurs in">{occ_links([l])}</td></tr>')
    body = f"""<div class="wide"><header class="hero"><p class="kicker"><span lang="sa">शब्दकोशः</span></p><h1><span class="h-en">Glossary</span></h1><p class="tagline">{len(GL)} key terms explained, and an index of every one of the {len(OCC)} words and roots in the two hymns.</p></header>
<search class="gs"><label for="gq">Search the glossary</label><input id="gq" type="search" placeholder="agni, rakshas, fire, हृदय…" autocomplete="off"><p class="note" id="gn" role="status"></p></search>
<section id="terms"><h2>Key terms</h2>{out}</section>
<section id="network"><h2>How the terms connect</h2>{f_glossary()}</section>
<section id="words"><h2>Index of all words</h2><p class="note">Base forms and roots as in the word tables, with every form and verse in which they occur.</p><div class="tblw"><table class="tb stack idx"><thead><tr><th scope="col">Base or root</th><th scope="col">Forms</th><th scope="col">Meaning here</th><th scope="col">Occurs in</th></tr></thead><tbody>{idx}</tbody></table></div></section></div>"""
    ld = {"@context": "https://schema.org", "@type": "DefinedTermSet", "name": "Glossary of the Rakṣoghna Sūktam", "url": f"{URL}{R}glossary.html", "hasDefinedTerm": [{"@type": "DefinedTerm", "name": g["iast"], "alternateName": g["dev"], "description": g["dic"], "url": f"{URL}{R}glossary.html#g-{g['id']}"} for g in order]}
    return shell("glossary", "Glossary of the Rakṣoghna Sūktam", "Glossary of the Rakshoghna Suktam: agni, rakshas, yatudhana, satya, rta, manyu and more, with etymology, dictionary sense, Sayana's gloss, and an index of every word in Rig Veda 4.4 and 10.87.", body, "article", ld, "rk-gloss", crumbs="Glossary")


def reflinks_num(s):
    """Bare 4.4.1 / 10.87.15 numbers in the glossary become links."""
    return re.sub(r'(?<![\d.>])(4\.4|10\.87)\.(\d+)(?![\d.])', lambda m: mlink(m[1].replace(".", "-"), int(m[2]), m[0]), s)


# ---------- landing ----------
def landing():
    n4, n10 = (sum(m["hymn"] == h for m in MS) for h in ("4-4", "10-87"))
    facts = [("2", "Ṛgvedic hymns"), (str(len(MS)), "mantras"), (str(NW), "words explained"), ("RV 4.4 · 10.87", "Śākala recension")]
    ways = [("why-we-chant.html", "Why we chant", "What the sources prescribe, and what they do not."), ("#hymns", "Read the mantras", "Two hymns, with svara and IAST."), ("rigveda-4-4.html#mantra-1", "Study word by word", "Grammar and sense of every word."),
            ("esoteric-meaning.html", "The deeper meaning", "One fire, three dimensions."), ("vedic-parallels.html", "Compare Vedic sources", "Yajus and Atharvan forms, side by side."), ("#listen", "Listen", "Recitation at the Vedic Heritage Portal.")]
    cards = "".join(f'<li><a class="hc" href="{R}{x["page"]}"><span class="hc-sa" lang="sa">{x["dev"]}</span><b>{x["name"]}</b><span>{n} mantras · {x["rishi"]}</span><p>{x["sum"]}</p></a></li>' for (h, x), n in zip(HY.items(), (n4, n10)))
    st = "".join(f'<li><a href="{R}{s}.html"><b>{esc(p["title"])}</b><span>{esc(p["sub"])}</span></a></li>' for s in STUDIES for p in [read_page(s)[0]])
    body = f"""<div class="wide home">
<header class="hero"><h1><span class="h-sa" lang="sa">रक्षोघ्न सूक्तम्</span><span class="h-en">Rakṣoghna Sūktam</span></h1><p class="tagline">The Sacred Fire of Protection, Purification and Inner Transformation</p>
<p class="intro">Two hymns of the Ṛgveda ask Agni, the sacred fire, to stand guard: to spread his light like a net, to send out watchers who never sleep, and to burn away what lives by harm and untruth. Vedic tradition has recited them to protect the rite, the home and the beginnings of life.</p>
<p class="intro ctpl"><span class="cls cls-contemplation">Contemporary contemplation</span> Read inwardly, the same fire is the clear seeing that does not let anger, greed or self-deception work unnoticed.</p>
<ul class="facts">{"".join(f"<li><b>{a}</b>{b}</li>" for a, b in facts)}</ul>
<p class="facts2">Deity: Agni Rakṣohan · Traditional and contemplative commentary, kept apart · Every quotation traced to its source</p></header>
<section aria-labelledby="w-h"><h2 id="w-h" class="sr">Ways in</h2><ul class="ways">{"".join(f'<li><a href="{(R + u) if u[0] != "#" else u}"><b>{a}</b><span>{b}</span></a></li>' for u, a, b in ways)}</ul></section>
<search class="gs"><label for="sq">Search the mantras, terms and articles</label><input id="sq" type="search" placeholder="kinship, watchers, krinushva, रक्षः, 4.4.5…" autocomplete="off"><p class="note" id="sn" role="status"></p><ul id="sr"></ul></search>
<section id="hymns"><h2>The two hymns</h2><ul class="hcs">{cards}</ul></section>
<section id="study"><h2>Seven essays</h2><ol class="ess">{st}</ol></section>
<section id="map"><h2>The forty mantras by theme</h2>{f_themes()}</section>
<section id="modes"><h2>Three ways to read</h2><dl class="three"><div><dt>Chanting</dt><dd>Only the Sanskrit and its transliteration, large and uncluttered.</dd></div><div><dt>Study</dt><dd>Word tables, sandhi, prose order, commentary and sources.</dd></div><div><dt>Contemplative</dt><dd>The verse, its plain sense, the three readings and one question.</dd></div></dl>{f_sandhi()}</section>
<section id="listen"><h2>Listen</h2><p>Vedic chant is learned by ear from a teacher. For the sound of these hymns, the Vedic Heritage Portal of the Indira Gandhi National Centre for the Arts, Government of India, has recitation pages for the Śākala Ṛgveda:</p><ul><li><a href="{LISTEN}04-sukta-004/" rel="noopener">Ṛgveda 4.4, maṇḍala 4, sūkta 4</a></li><li><a href="{LISTEN}10-sukta-087/" rel="noopener">Ṛgveda 10.87, maṇḍala 10, sūkta 87</a></li></ul><p class="note">The links lead to another site. No recording is copied here, and no synthetic voice is used.</p></section>
<section id="related"><h2>Related texts in this library</h2><ul class="rel"><li><a href="/rudramchamakam/">Śrī Rudram</a>: to the fierce god, asked to be gentle</li><li><a href="/durga-suktam/">Durgā Sūktam</a>: Agni carries us across, “as a boat over a river”</li><li><a href="/upanishads/mahanarayana/anuvaka-10-27.html">Mahānārāyaṇa Upaniṣad 10.27</a>: the five Rakṣoghna verses in contemplation</li><li><a href="/navagraha/edition/">Navagraha Sūktam</a> and <a href="/sandhyavandanam/edition/">Sandhyāvandanam</a>: Vedic mantras in worship</li><li><a href="/bhagavad-gita/">Bhagavad Gītā</a>: desire and anger as “the enemy here”</li></ul></section>
<section id="honest"><h2>How far to trust this</h2><p>The Sanskrit was compared with independent witnesses, and the word analysis is tested by program. The translations and reflections are our own. No Vedic scholar has reviewed them yet. <a href="{R}references.html">See what was checked, and what is still open</a>.</p></section></div>"""
    ld = {"@context": "https://schema.org", "@type": "Book", "name": "Rakṣoghna Sūktam: A Study Edition", "alternateName": ["Rakshoghna Suktam", "Rakshogna Suktam", "Rakshogana Mantram", "Krinushva Pajah", "रक्षोघ्न सूक्तम्"], "url": URL + R, "inLanguage": ["sa", "en"], "author": {"@type": "Person", "name": "Paddy Iyer", "url": URL + "/about.html"}, "about": ["Agni", "Rigveda 4.4", "Rigveda 10.87", "Vedic protection mantras"], "description": "All forty mantras of Ṛgveda 4.4 and 10.87 with accents, pada-pāṭha, grammar, translation, traditional commentary and contemplative readings.",
          "hasPart": [{"@type": "Chapter", "name": x["name"], "url": f"{URL}{R}{x['page']}"} for x in HY.values()]}
    return shell("index", "Rakṣoghna Sūktam: meaning of all 40 mantras, Rig Veda 4.4 and 10.87", "Rakshoghna Suktam meaning: all 40 mantras of Rig Veda 4.4 (Krinushva Pajah) and 10.87 to Agni, with svara, word-by-word grammar, translation, Sayana's commentary, why it is chanted, and its deeper spiritual meaning.", body, "book", ld, "rk-home")


def prose_page(name):
    p, txt = read_page(name)
    study = p.get("study")
    tail = ""
    if study:
        i = STUDIES.index(name)
        pr = STUDIES[i - 1] if i else None
        nx = STUDIES[i + 1] if i + 1 < len(STUDIES) else None
        tail = '<nav class="pager" aria-label="Essays">' + (f'<a rel="prev" href="{R}{pr}.html">‹ {esc(read_page(pr)[0]["title"])}</a>' if pr else "<span></span>") + (f'<a rel="next" href="{R}{nx}.html">{esc(read_page(nx)[0]["title"])} ›</a>' if nx else f'<a href="{R}">All essays ›</a>') + "</nav>"
    heads = re.findall(r"^## (.*?) \{#([\w-]+)\}$", txt, re.M)
    toc = '<nav class="toc mini" aria-label="On this page"><ul>' + "".join(f'<li><a href="#{i}">{inl(t)}</a></li>' for t, i in heads if i != "next") + "</ul></nav>" if len(heads) > 4 else ""
    k = f"Essay {study} of {len(STUDIES)} · " if study else ""
    body = f'<div class="prose{" wideprose" if name in ("why-we-chant", "vedic-parallels", "references") else ""}"><header class="hero"><p class="kicker">{k}<span lang="sa">{p["sa"]}</span></p><h1><span class="h-en">{esc(p["title"])}</span></h1><p class="tagline">{esc(p["sub"])}</p></header>{toc}{prose(txt)}{tail}</div>'
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": p["title"], "description": p["desc"], "url": f"{URL}{R}{name}.html", "inLanguage": "en", "author": {"@type": "Person", "name": "Paddy Iyer", "url": URL + "/about.html"}, "isPartOf": {"@type": "Book", "name": "Rakṣoghna Sūktam: A Study Edition", "url": URL + R}}
    t = p["title"] if "Rakṣoghna" in p["title"] else f'{p["title"]} | Rakṣoghna Sūktam'
    return shell(name, t, p["desc"], body, "article", ld, "rk-prose", crumbs=p["title"])


# ---------- data files ----------
def mantras_json():
    recs = []
    for i, m in enumerate(MS):
        a = m["a"]
        recs.append({"id": m["id"], "collection": "rakshoghna-suktam", "veda": "Ṛgveda", "shakha": "Śākala", "sukta": m["ref"].rsplit(".", 1)[0], "number": m["n"], "ref": m["ref"], "url": f"{URL}{R}{HY[m['hymn']]['page']}#mantra-{m['n']}",
                     "title": a["t"], "theme": a["th"], "rishi": HY[m["hymn"]]["rishi"], "devata": "Agni Rakṣohan", "chandas": m["metre"],
                     "samhita": m["lines"], "samhita_plain": m["plain"], "iast": m["iast"], "padapatha": m["pada"], "padaccheda": [w["form"] for w in m["words"]],
                     "words": [{k: w[k] for k in ("pada", "form", "iast", "split", "lemma", "gram", "gram_sa", "mean")} | ({"glossary": GLEM[w["lemma"]]} if w["lemma"] in GLEM else {}) for w in m["words"]],
                     "sandhi": m["junctions"], "compounds": [dict(zip(("word", "vigraha", "type", "note"), c)) for c in a["c"]], "anvaya": a["va"], "syntax": a["an"],
                     "translation": {"literal": a["lit"], "readable": a["read"]},
                     "commentary": [{"author": n, "class": "traditional", "sanskrit": q[0], "english": q[1]} for k, n in (("sy", "Sāyaṇa"), ("sb", "Bhaṭṭa Bhāskara")) for q in a[k]], "scholarly_notes": [s[0] for s in a["sc"]],
                     "readings": {"class": "contemplation", "adhibhautika": a["bh"], "adhidaivika": a["da"], "adhyatmika": a["ad"]}, "imagery": [dict(zip(("image", "sense"), x)) for x in a["im"]],
                     "modern": a["mo"], "question": a["q"], "references": [dict(zip(("ref", "kind", "note"), x)) for x in a["x"]],
                     "variants": ({"TS 1.2.14": m["ts"]} if m["ts"] else {}) | {k: clean_par(v) for k, v in m["par"].items()}, "witness_differences": [d for d in CORR["witness_differences"] if d["id"] == m["id"]],
                     "ritual_uses": f"{URL}{R}why-we-chant.html#uses", "audio": {"embedded": None, "link": LISTEN + ("04-sukta-004/" if m["hymn"] == "4-4" else "10-sukta-087/")},
                     "status": [dict(zip(("status", "note"), s)) for s in a["st"]], "independent_review": False})
    return json.dumps({"$comment": "Generated by scripts/rakshoghna/build.py; do not edit.", "title": "Rakṣoghna Sūktam: A Study Edition", "url": URL + R,
                       "licence": {"mantras": "Ancient text, public domain; transcribed from the vishvAsa corpus", "grammar": "Derived, with changes, from the Zurich annotated corpus of the Ṛgveda (VedaWeb), CC BY 4.0", "translations_and_commentary": "PaddySpeaks; quote with credit"},
                       "mantras": recs}, ensure_ascii=False, indent=1) + "\n"


def search_json():
    rows = []
    for m in MS:
        a = m["a"]
        rows.append([m["ref"] + ": " + a["t"], f'{HY[m["hymn"]]["page"]}#mantra-{m["n"]}', "Mantra", fold(" ".join([m["ref"], a["t"], a["lit"], a["read"], a["q"], *m["iast"], *m["plain"]])), a["read"][:120]])
    for g in GL:
        rows.append([f'{g["iast"]} {g["dev"]}', f'glossary.html#g-{g["id"]}', "Term", fold(" ".join([g["iast"], g["dev"], g["id"], g["dic"], g["ctx"]])), g["dic"][:120]])
    for n in ["introduction", "why-we-chant", "vedic-parallels", "esoteric-meaning", *STUDIES, "references"]:
        p, t = read_page(n)
        rows.append([p["title"], f"{n}.html", "Page", fold(p["title"] + " " + p["sub"] + " " + p["desc"] + " " + re.sub(r"\{\{.*?\}\}|[*#|:]", " ", t)), p["sub"]])
    return json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n"


def outputs():
    o = {"index.html": landing(), "glossary.html": glossary_page(), "edition/mantras.json": mantras_json(), "edition/search.json": search_json()}
    for h in HY:
        o[HY[h]["page"]] = hymn_page(h)
    for p in sorted((ED / "pages").glob("*.txt")):
        o[p.stem + ".html"] = prose_page(p.stem)
    return o


def linkcheck(o):
    ids = {k: set(re.findall(r'\bid="([^"]+)"', v)) for k, v in o.items() if k.endswith(".html")}
    bad = []
    for k, v in ids.items():
        dup = [x for x in v if len(re.findall(rf'\bid="{re.escape(x)}"', o[k])) > 1] if len(v) < 400 else []
        bad += [f"{k}: duplicate id {x}" for x in dup]
    for k, v in o.items():
        if not k.endswith(".html"):
            continue
        for u in set(re.findall(r'href="([^"]+)"', v)):
            u = html.unescape(u)
            if u.startswith(URL + "/"):
                u = u[len(URL):]
            if u.startswith("http") or u.startswith("mailto"):
                continue
            path, _, frag = u.partition("#")
            path = path.split("?")[0]
            if not path or path.startswith(R):
                f = (path[len(R):] or "index.html") if path else k
                if f in ids:
                    if frag and frag not in ids[f]:
                        bad.append(f"{k}: {u} has no such anchor")
                elif f not in o and not (BASE / f).exists():
                    bad.append(f"{k}: {u} does not exist")
            else:
                p = M.ROOT / path.lstrip("/")
                if not (p.is_file() or (p / "index.html").is_file()):
                    bad.append(f"{k}: {u} does not exist")
    return bad


def main():
    o = outputs()
    bad = linkcheck(o)
    if bad:
        print("\n".join(bad[:40]))
        print(f"✗ {len(bad)} broken links")
        return 1
    if "--check" in sys.argv:
        stale = [k for k, v in o.items() if not (BASE / k).exists() or (BASE / k).read_text(encoding="utf-8") != v]
        stale += [f"{p.name} (orphan)" for p in BASE.glob("*.html") if p.name not in o]
        if stale:
            print("✗ stale; run python3 scripts/rakshoghna/build.py:", ", ".join(stale))
            return 1
        print(f"✓ {len(o)} files current, all internal links resolve")
        return 0
    for k, v in o.items():
        (BASE / k).write_text(v, encoding="utf-8")
    print(f"wrote {len(o)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
