"""Build the PaddySpeaks universal search index (P1.2) → data/search/*.json.

One document schema for every kind of content:

    {id, type, title, subtitle, text, tags, category, url, updated, source}

    type ∈ article | sacred | verse | name | music | topic | question |
           company | demo | tool | page | journey

Shards, so a search never downloads more than it needs:

    core.json       everything except the three large sets below (~ loaded on open)
    verses.json     Bhagavad Gita verses, the analysed Devī Māhātmyam mantras and Śrī Rudram units
    names.json      Vishnu and Lalitha Sahasranama names and meanings
    questions.json  Interview Studio question titles
    manifest.json   counts, shard sizes, generation inputs

Live JobSignal roles are deliberately NOT indexed here: they change every four
hours, so a committed copy would always be stale. The client reads companies
from /jobs/data/companies.json at query time and hands role searches to
JobSignal's own ranker (/jobs/search/?q=).

Deterministic: same repository → byte-identical shards (sorted, no timestamps).
"""
from __future__ import annotations

import html
import json
import re
import subprocess

from . import registry
from .common import ROOT, dump_json, read_json, strip_tags, write_if_changed

OUT = "data/search"
CAT_LABEL = {"technology": "Technology", "philosophy": "Philosophy", "ai": "AI & Future",
             "personality": "Personality Development"}


def _meta(text: str, name: str) -> str:
    m = re.search(r'<meta\s+(?:name|property)="%s"\s+content="([^"]*)"' % re.escape(name), text)
    return html.unescape(m.group(1)).strip() if m else ""


def _title(text: str) -> str:
    m = re.search(r"<title>(.*?)</title>", text, re.S)
    t = html.unescape(m.group(1)).strip() if m else ""
    return re.sub(r"\s*[|—–·]\s*(PaddySpeaks|PaddySpeaks Interview Studio)\b.*$", "", t).strip()


def _page(path: str) -> str:
    p = ROOT / (path + "index.html" if path.endswith("/") else path)
    return p.read_text(encoding="utf-8") if p.exists() else ""


def _clip(s: str, n: int) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def doc(id_, type_, title, url, subtitle="", text="", tags=(), category="", updated="", source=""):
    d = {"id": id_, "type": type_, "title": title, "url": url}
    if subtitle:
        d["subtitle"] = subtitle
    if text:
        d["text"] = text
    if tags:
        d["tags"] = sorted({t for t in tags if t})
    if category:
        d["category"] = category
    if updated:
        d["updated"] = updated
    if source:
        d["source"] = source
    return d


def articles() -> list[dict]:
    out = []
    for m in read_json("article_metadata.json"):
        path = "articles/" + m["slug"]
        page = _page(path)
        tags = re.findall(r'<meta property="article:tag" content="([^"]+)"', page)
        kw = _meta(page, "keywords")
        heads = " · ".join(strip_tags(h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", page, re.S)[:10])
        out.append(doc(
            "article:" + m["slug"][:-5], "article", html.unescape(m["title"]), "/" + path,
            subtitle=CAT_LABEL.get(m["category"], m["category"]) + f" · {m['read_time']} min",
            text=_clip(" ".join([m.get("subtitle", ""), heads]), 520),
            tags=[html.unescape(t) for t in tags] + [k.strip() for k in kw.split(",")[:12]],
            category=m["category"], updated=m["date"][:10], source="article_metadata.json"))
    return out


def catalog_docs(cat) -> list[dict]:
    out = []
    for j in cat["journeys"]:
        out.append(doc("journey:" + j["id"], "journey", f"{j['label']} — {j['verb']}", j["href"],
                       subtitle="Start here", text=j["blurb"], source="catalog"))
    for t in cat["sacred_texts"]:
        page = _page(t["path"])
        out.append(doc("sacred:" + t["id"], "sacred", t["name"], "/" + t["path"],
                       subtitle=f"Sacred text · {t['language']}",
                       text=_clip(_meta(page, "description"), 320),
                       tags=[t["tradition"], t["language"]], category="learn", source="catalog"))
    for r in cat["devotional_resources"]:
        page = _page(r["path"])
        out.append(doc("music:" + r["id"], "music", r["name"], "/" + r["path"],
                       subtitle=f"Devotional music · {r['language']}",
                       text=_clip(_meta(page, "description"), 320), category="learn", source="catalog"))
    for sub in sorted((ROOT / "devotional-music").glob("*/index.html")):
        page = sub.read_text(encoding="utf-8")
        slug = sub.parent.name
        out.append(doc("music:" + slug, "music", _title(page), f"/devotional-music/{slug}/",
                       subtitle="Keertana · Bhadrachala Ramadasu",
                       text=_clip(_meta(page, "description"), 300), category="learn", source="devotional-music"))
    for tr in cat["interview_tracks"]:
        page = _page(tr["path"])
        out.append(doc("track:" + tr["id"], "topic", tr["name"], "/" + tr["path"],
                       subtitle="Interview Studio · " + tr["group"].title(),
                       text=_clip(_meta(page, "description"), 300), category="prepare", source="catalog"))
    for d in cat["demos"]:
        page = _page(d["path"])
        out.append(doc("demo:" + d["id"], "demo", d["name"], "/" + d["path"],
                       subtitle=f"Demo · {d['data']} data",
                       text=_clip(_meta(page, "description"), 300), category="build", source="catalog"))
    for d in cat["tools"]:
        page = _page(d["path"]) or _page(d["path"] + "README.md")
        out.append(doc("tool:" + d["id"], "tool", d["name"], "/" + d["path"],
                       subtitle="Tool", text=_clip(_meta(page, "description"), 300), category="build", source="catalog"))
    for d in cat["jobs_products"]:
        page = _page(d["path"])
        out.append(doc("jobs:" + d["id"], "page", d["name"], "/" + d["path"],
                       subtitle="JobSignal", text=_clip(_meta(page, "description"), 240), category="find", source="catalog"))
    for d in cat["pages"]:
        page = _page(d["path"])
        out.append(doc("page:" + d["id"], "page", d["name"], "/" + d["path"],
                       subtitle="PaddySpeaks", text=_clip(_meta(page, "description"), 240), source="catalog"))
    return out


def design_docs() -> list[dict]:
    out = []
    for p in sorted((ROOT / "interview.app/design").glob("the-*-problem.html")):
        page = p.read_text(encoding="utf-8")
        out.append(doc("design:" + p.stem, "topic", _title(page), f"/interview.app/design/{p.name}",
                       subtitle="Interview Studio · Design problem",
                       text=_clip(_meta(page, "description"), 300), category="prepare", source="interview.app/design"))
    for p in sorted((ROOT / "interview.app/design").glob("*.html")):
        if p.name.startswith("the-") or p.name in ("index.html", "data-modeling.html", "data-modeling.studio.html"):
            continue
        page = p.read_text(encoding="utf-8")
        out.append(doc("design:" + p.stem, "topic", _title(page), f"/interview.app/design/{p.name}",
                       subtitle="Interview Studio · Design deep-dive",
                       text=_clip(_meta(page, "description"), 300), category="prepare", source="interview.app/design"))
    dm = (ROOT / "interview.app/design/data-modeling.html").read_text(encoding="utf-8")
    for sid, title in re.findall(r'<h2 id="h-(sc-[a-z0-9-]+)">(.*?)</h2>', dm, re.S):
        out.append(doc("model:" + sid, "topic", html.unescape(strip_tags(title)),
                       f"/interview.app/design/data-modeling.html#{sid}",
                       subtitle="Interview Studio · Data model", category="prepare", source="data-modeling.html"))
    return out


def interview_docs() -> tuple[list[dict], list[dict]]:
    topics = read_json("interview/data/topics.json")
    core = []
    for t in topics["types"]:
        core.append(doc("itopic:" + t["name"], "topic", t["name"], "/interview.app/?topic=" + _q(t["name"]),
                        subtitle=f"Interview topic · {t['count']} questions", category="prepare", source="topics.json"))
    for c in read_json("interview/data/companies.json"):
        core.append(doc("company:" + _slug(c["name"]), "company", c["name"], "/interview.app/?company=" + _q(c["name"]),
                        subtitle=f"Company · {c['count']} interview questions",
                        text=f"Data engineering interview questions asked at {c['name']}: SQL, Python and data modeling, with answers you can run in the browser.",
                        category="prepare", source="companies.json"))
    qs = []
    for q in read_json("interview/data/questions.json"):
        sub = " · ".join(x for x in [q.get("company") or "", q.get("type") or "", (q.get("difficulty") or "")] if x)
        qs.append(doc("q:" + q["id"], "question", q["title"], "/interview.app/?q=" + _q(q["title"]),
                      subtitle=sub, tags=q.get("tags") or [], category="prepare", source="questions.json"))
    return core, qs


def sacred_docs() -> tuple[list[dict], list[dict], list[dict]]:
    raw = json.loads(subprocess.run(["node", str(ROOT / "scripts/platform_build/extract_sacred.mjs")],
                                    capture_output=True, check=True, text=True).stdout)
    chapters = [doc(f"gita:ch{c['chapter']}", "sacred", f"Bhagavad Gita, Chapter {c['chapter']}: {c['title']}",
                    f"/bhagavad-gita/#chapter-{c['chapter']}-sloka-1", subtitle=f"Sacred text · {c['sanskrit']}",
                    text=c["meaning"], category="learn", source="bhagavad-gita/data.js")
                for c in raw["gita"]["chapters"]]
    verses = [doc(f"gita:{v['chapter']}.{v['verse']}", "verse", f"Bhagavad Gita {v['chapter']}.{v['verse']}",
                  f"/bhagavad-gita/#chapter-{v['chapter']}-sloka-{v['verse']}",
                  subtitle="Sacred text · Bhagavad Gita", text=v["translation"],
                  tags=[v["translit"], v["words"]], category="learn", source="bhagavad-gita/data.js")
              for v in raw["gita"]["verses"]]
    names = []
    for key, work, url in (("vishnu", "Vishnu Sahasranama", "/vishnu-sahasranama/"),
                           ("lalitha", "Lalitha Sahasranama", "/lalitha-sahasranama/")):
        for n in raw[key]:
            anchor = f"#name-{n['num']}" if key == "lalitha" else ""
            names.append(doc(f"{key}:{n['num']}", "name", f"{n['iast']} · {n['deva']}", url + anchor,
                             subtitle=f"{work} · name {n['num']}", text=n["meaning"],
                             category="learn", source=f"{url.strip('/')}/data.js"))
    return chapters, verses, names


def devi_docs() -> tuple[list[dict], list[dict]]:
    """Devī Māhātmyam study edition: one doc per chapter (core) and one per
    analysed mantra (verses shard), from devi-mahatmyam/edition/."""
    ed = ROOT / "devi-mahatmyam" / "edition"
    if not (ed / "text.json").exists():
        return [], []
    text = json.loads((ed / "text.json").read_text(encoding="utf-8"))
    chapters, verses = [], []
    for c in text["chapters"]:
        n = c["num"]
        url = f"/devi-mahatmyam/edition/chapter-{n:02d}.html"
        ap = ed / "analysis" / f"{n:02d}.json"
        a = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else {}
        chapters.append(doc(f"devi:ch{n}", "sacred", f"Devī Māhātmyam, Chapter {n}: {c['title']['en']}", url,
                            subtitle=f"Sacred text · {c['title']['dev']}",
                            text=_clip((a.get("intro") or {}).get("summary", ""), 400),
                            tags=["Durga Saptashati", "Chandi Path"], category="learn",
                            source="devi-mahatmyam/edition/text.json"))
        by = {f"{n}.{m['n']}" + (f"-{m['to']}" if "to" in m else ""): m for m in c["mantras"]}
        for e in a.get("mantras", []):
            m = by.get(e["id"])
            if not m or m["kind"] == "uvaca" or not e.get("tr"):
                continue
            verses.append(doc(f"devi:{e['id']}", "verse", f"Devī Māhātmyam {e['id'].replace('-', '–')}",
                              f"{url}#m-{n}-{m['n']}", subtitle="Sacred text · Devī Māhātmyam",
                              text=e["tr"], tags=[" ".join(m["lines"])], category="learn",
                              source=f"devi-mahatmyam/edition/analysis/{n:02d}.json"))
    return chapters, verses


def rudram_docs() -> tuple[list[dict], list[dict]]:
    """Śrī Rudram study edition: one doc per anuvāka (core) and one per analysed
    unit (verses shard), from rudramchamakam/edition/."""
    ed = ROOT / "rudramchamakam" / "edition"
    if not (ed / "text.json").exists():
        return [], []
    text = json.loads((ed / "text.json").read_text(encoding="utf-8"))
    anuvakas, units = [], []
    for a in text["anuvakas"]:
        part = "Namakam" if a["part"] == "namakam" else "Chamakam"
        url = f"/rudramchamakam/{a['part']}-{a['n']:02d}.html"
        ap = ed / "analysis" / f"{a['id'][0]}{a['n']:02d}.json"
        an = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else {}
        title = (an.get("title") or {}).get("en", "")
        anuvakas.append(doc(f"rudram:{a['id']}", "sacred", f"Śrī Rudram, {part} {a['n']}" + (f": {title}" if title else ""),
                            url, subtitle=f"Sacred text · Taittirīya Saṃhitā {a['ts']}",
                            text=_clip(an.get("summary", ""), 400), tags=["Sri Rudram", part, "Rudram Chamakam"],
                            category="learn", source="rudramchamakam/edition/text.json"))
        by = {u["n"]: u for u in a["units"]}
        for e in an.get("units", []):
            u = by.get(e["n"])
            if not u or not (e.get("translation") or {}).get("readable"):
                continue
            plain = re.sub(r"[\u0951\u0952]|\s*\[\d+\]", "", u["samhita"])
            units.append(doc(f"rudram:{a['id']}.{e['n']}", "verse", f"Śrī Rudram, {part} {a['n']}.{e['n']}",
                             f"{url}#{a['id'][0].lower()}{a['n']}-{e['n']}", subtitle=f"Sacred text · {part}",
                             text=e["translation"]["readable"], tags=[plain], category="learn",
                             source=f"rudramchamakam/edition/analysis/{a['id'][0]}{a['n']:02d}.json"))
    return anuvakas, units


def rakshoghna_docs() -> tuple[list[dict], list[dict]]:
    """Rakṣoghna Sūktam study edition: its pages and essays (core) and one doc
    per mantra (verses shard), from the edition's generated mantras.json."""
    base = ROOT / "rakshoghna-suktam"
    if not (base / "edition" / "mantras.json").exists():
        return [], []
    names = ["Rakshoghna Suktam", "Rakshogna Suktam", "Rakshogana Mantram"]
    core = [doc("rakshoghna:4-4", "sacred", "Rakṣoghna Sūktam: Ṛgveda 4.4 (Kṛṇuṣva pājaḥ)", "/rakshoghna-suktam/rigveda-4-4.html",
                subtitle="Sacred text · Vedic hymn", text="All fifteen mantras to Agni the protector, with svara, word-by-word grammar, translation, Sāyaṇa and a contemplative reading.",
                tags=names + ["Krinushva Pajah", "Rig Veda 4.4", "Agni Suktam"], category="learn", source="rakshoghna-suktam/edition/mantras.json"),
            doc("rakshoghna:10-87", "sacred", "Rakṣoghna Sūktam: Ṛgveda 10.87 (Rakṣohaṇaṃ vājinam)", "/rakshoghna-suktam/rigveda-10-87.html",
                subtitle="Sacred text · Vedic hymn", text="All twenty-five mantras to Agni, slayer of rakṣas, with svara, word-by-word grammar, translation, Sāyaṇa and a contemplative reading.",
                tags=names + ["Rakshohanam Vajinam", "Rig Veda 10.87"], category="learn", source="rakshoghna-suktam/edition/mantras.json"),
            doc("rakshoghna:glossary", "sacred", "Glossary of the Rakṣoghna Sūktam", "/rakshoghna-suktam/glossary.html",
                subtitle="Sacred text · Glossary", text="Agni, rakṣas, yātudhāna, satya, ṛta, manyu and more, and an index of every word in the two hymns.",
                tags=names + ["Sanskrit glossary"], category="learn", source="rakshoghna-suktam/edition/glossary.txt")]
    for p in sorted((base / "edition" / "pages").glob("*.txt")):
        head = dict(l.split(": ", 1) for l in p.read_text(encoding="utf-8").split("\n---\n", 1)[0].split("\n") if ": " in l)
        core.append(doc(f"rakshoghna:{p.stem}", "sacred", head["title"] if "Rakṣoghna" in head["title"] else f"{head['title']} (Rakṣoghna Sūktam)",
                        f"/rakshoghna-suktam/{p.stem}.html", subtitle="Sacred text · Study", text=head["desc"], tags=names + ["Agni"],
                        category="learn", source=f"rakshoghna-suktam/edition/pages/{p.name}"))
    verses = []
    for m in json.loads((base / "edition" / "mantras.json").read_text(encoding="utf-8"))["mantras"]:
        verses.append(doc(f"rakshoghna:{m['ref'][3:]}", "verse", f"Rakṣoghna Sūktam, {m['ref']}: {m['title']}", m["url"].replace("https://paddyspeaks.com", ""),
                          subtitle="Sacred text · Rakṣoghna Sūktam", text=m["translation"]["readable"], tags=[" ".join(m["samhita_plain"])],
                          category="learn", source="rakshoghna-suktam/edition/mantras.json"))
    return core, verses


def upanishad_docs() -> tuple[list[dict], list[dict]]:
    """The Upaniṣads study editions (upanishads/): the collection pages, each
    edition, its studies (core) and one doc per analysed mantra (verses shard)."""
    base = ROOT / "upanishads"
    cp = base / "data" / "collection.json"
    if not cp.exists():
        return [], []
    core = [doc("upanishads:home", "sacred", "The Upaniṣads — A Study Edition", "/upanishads/",
                subtitle="Sacred text · Vedānta", text="The principal Upaniṣads verse by verse, beginning with the Īśāvāsya and the Taittirīya: verified Sanskrit, grammar, translations and the classical commentaries of Advaita, Viśiṣṭādvaita and Dvaita, in three reading paths.",
                tags=["Upanishads", "Upanishad", "Vedanta"], category="learn", source="upanishads/data/collection.json"),
            doc("upanishads:intro", "sacred", "Introduction to the Upaniṣads", "/upanishads/introduction.html",
                subtitle="Sacred text · Guide", text="What Upaniṣad means; śruti and smṛti; Saṃhitā, Brāhmaṇa, Āraṇyaka and Upaniṣad; Vedānta and the prasthānatraya; the ten principal Upaniṣads; revelation and chronology.",
                tags=["Upanishads", "Vedanta", "Prasthanatraya", "Muktika"], category="learn", source="upanishads/data/guide/introduction.json"),
            doc("upanishads:glossary", "sacred", "Glossary of Upaniṣadic terms", "/upanishads/glossary.html",
                subtitle="Sacred text · Glossary", text="Brahman, ātman, jīva, jagat, Īśvara, avidyā, vidyā, karma, mokṣa and more, with the senses of Advaita, Viśiṣṭādvaita and Dvaita.",
                tags=["Upanishads", "Sanskrit glossary"], category="learn", source="upanishads/data/glossary.json")]
    verses = []
    for e in json.loads(cp.read_text(encoding="utf-8"))["editions"]:
        if e.get("status") != "available":
            continue
        ed = base / e["id"] / "edition"
        text = json.loads((ed / "text.json").read_text(encoding="utf-8"))
        name = text["title"]["en"]
        valli = "vallis" in text
        cfg = json.loads((ed / "edition.json").read_text(encoding="utf-8"))
        verse = cfg.get("record") == "mantra"   # Kaṭha: a vallī edition whose records are mantras
        noun = "mantras" if verse else "anuvākas"
        div = cfg.get("division")        # Mahānārāyaṇa: one prapāṭhaka of the Taittirīya Āraṇyaka
        what = (f"All {text['count']} {noun} of the {name} ({text['location']})" if div
                else f"{len(text['vallis'])} vallīs and {text['count']} {noun} of the {name}" if valli
                else f"All {text['count']} mantras of the {name}")
        nst = len(list((ed / "studies").glob("*.json")))
        alias = {"isha": ["Isopanishad", "Ishopanishad"], "taittiriya": ["Taittiriya", "Taittiriyopanishad", "Shiksha Valli"],
                 "katha": ["Katha", "Kathopanishad", "Kathopanishat", "Nachiketa", "Naciketas"],
                 "mahanarayana": ["Mahanarayana", "Mahanarayanopanishad", "Yajniki Upanishad", "Narayana Upanishad", "Sandhyavandanam"]}.get(e["id"], [])
        core.append(doc(f"upanishads:{e['id']}", "sacred", f"{name} — study edition", e["path"],
                        subtitle=f"Sacred text · {text['veda']}", text=f"{what}, with padaccheda, word-by-word grammar, translations, commentary and {nst} special studies.",
                        tags=["Upanishads", name, text["title"]["sa"], *alias], category="learn",
                        source=f"upanishads/{e['id']}/edition/text.json"))
        for sp in sorted((ed / "studies").glob("*.json")):
            st = json.loads(sp.read_text(encoding="utf-8"))
            core.append(doc(f"upanishads:{e['id']}:study:{st['id']}", "sacred", f"{name}: {st['title']}", f"{e['path']}studies/{st['id']}.html",
                            subtitle="Sacred text · Study", text=_clip(st.get("summary", ""), 400), tags=["Upanishads", name], category="learn",
                            source=f"upanishads/{e['id']}/edition/studies/{sp.name}"))
        # one doc per analysed record: an Īśā mantra, or a Taittirīya anuvāka
        if valli:
            recs = [(a["id"], f"{str(v['n']).replace('.', '-')}-{a['n']:02d}", [l for u in a["units"] for l in u["lines"]])
                    for v in text["vallis"] for a in v["anuvakas"]]
            page = ("mantra-{}.html" if verse else "anuvaka-{}.html")
        else:
            recs = [(str(m["n"]), f"{m['n']:02d}", m["lines"]) for m in text["mantras"]]
            page = "mantra-{}.html"
        # only what edition.json lists as analysed (a vallī or a single record) is
        # published, as in build.mjs: a record still being written is not searchable
        scope = json.loads((ed / "edition.json").read_text(encoding="utf-8")).get("analysed")
        scope = set(map(str, scope)) if scope is not None else None
        for key, stem, lines in recs:
            ap = ed / "analysis" / f"{stem}.json"
            if not ap.exists() or (scope is not None and key not in scope and key.rsplit(".", 1)[0] not in scope):
                continue
            a = json.loads(ap.read_text(encoding="utf-8"))
            readable = " ".join(u["translation"]["readable"] for u in a.get("units", [a]))
            verses.append(doc(f"upanishads:{e['id']}:{key}", "verse", f"{name} {key} — {a['title']}",
                              f"{e['path']}{page.format(stem)}", subtitle=f"Sacred text · {name}",
                              text=_clip(readable, 600) if valli else readable, tags=[" ".join(lines)[:600] if valli else " ".join(lines)], category="learn",
                              source=f"upanishads/{e['id']}/edition/analysis/{stem}.json"))
    return core, verses


def _q(s: str) -> str:
    from urllib.parse import quote
    return quote(s, safe="")


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def concept_docs() -> list[dict]:
    p = ROOT / "data" / "graph" / "concepts.json"
    if not p.exists():
        return []
    return [doc(c["id"], "concept", c["label"], "/atlas/?c=" + c["id"].split(":", 1)[1],
                subtitle="Concept · connects " + str(len(c["edges"])) + " pages",
                text=c["definition"], tags=c.get("aliases", []), source="data/graph/concepts.json")
            for c in json.loads(p.read_text(encoding="utf-8"))["concepts"]]


def build() -> dict[str, list[dict]]:
    cat = read_json(registry.CATALOG)
    chapters, verses, names = sacred_docs()
    dchapters, dverses = devi_docs()
    rchapters, rverses = rudram_docs()
    uchapters, uverses = upanishad_docs()
    kchapters, kverses = rakshoghna_docs()
    chapters, verses = chapters + dchapters + rchapters + uchapters + kchapters, verses + dverses + rverses + uverses + kverses
    icore, questions = interview_docs()
    core = articles() + catalog_docs(cat) + design_docs() + icore + chapters + concept_docs()
    core.sort(key=lambda d: d["id"])
    return {"core": core, "verses": verses, "names": names, "questions": questions}


def _pack(docs: list[dict]) -> dict:
    """Hoist fields every doc in a shard shares into 'defaults' (the client
    merges them back). Cuts the large shards by a fifth with no information lost."""
    shared = {}
    for k in ("type", "category", "source", "subtitle"):
        vals = {d.get(k) for d in docs}
        if len(vals) == 1 and None not in vals:
            shared[k] = vals.pop()
    slim = [{k: v for k, v in d.items() if k not in shared} for d in docs]
    return {"defaults": shared, "docs": slim} if shared else {"docs": slim}


def run(write: bool) -> list[str]:
    shards = build()
    texts = {name: dump_json(_pack(docs), compact=True) for name, docs in shards.items()}
    manifest = {
        "$comment": "GENERATED by scripts/platform_build/build.py search. Schema: docs/PLATFORM-DATA.md#search.",
        "schema": ["id", "type", "title", "subtitle", "text", "tags", "category", "url", "updated", "source"],
        "shards": {n: {"docs": len(shards[n]), "bytes": len(texts[n].encode("utf-8"))} for n in shards},
        "types": sorted({d["type"] for docs in shards.values() for d in docs}),
        "runtime": {"jobs": "/jobs/data/companies.json (companies) and /jobs/search/?q= (roles), never snapshotted"},
    }
    texts["manifest"] = dump_json(manifest)
    problems = []
    for name, text in texts.items():
        path = f"{OUT}/{name}.json"
        if write:
            if write_if_changed(path, text):
                print(f"  wrote {path} ({len(text.encode('utf-8')) // 1024} KB)")
        else:
            p = ROOT / path
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                problems.append(f"{path} is stale — run: python3 scripts/platform_build/build.py search")
    ids = [d["id"] for docs in shards.values() for d in docs]
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})[:5]
        problems.append(f"search index has duplicate ids: {dup}")
    return problems
