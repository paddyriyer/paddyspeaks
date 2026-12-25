#!/usr/bin/env python3
"""Cut the compared passages (edition/refs.txt) out of their sources into edition/refs.json.

    python3 scripts/rakshoghna/import_refs.py --src DIR     (DIR as for import.py)

RV from the same corpus as the text; the Gītā from this site's /bhagavad-gita/;
the Upaniṣads from the witnesses of this site's /upanishads/ (MuU 1.2.4 from
sa.wikisource, saved as w2/mu.html); TS and AV pointers carry the first words.
"""
import argparse
import glob
import html
import importlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
imp = importlib.import_module("import")
ROOT, ED = imp.ROOT, imp.ED


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    src = Path(ap.parse_args().src)
    up = {}
    for f in glob.glob(str(ROOT / "upanishads/*/edition/witnesses/parallels.json")):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        up.update({k: v["text"] for k, v in (d.get("passages") or d).items() if isinstance(v, dict)})
    gita = {}
    for f in (ROOT / "bhagavad-gita").glob("*.js"):
        for c, s, t in re.findall(r'chapter:\s*(\d+),\s*sloka:\s*(\d+),\s*devanagari:\s*"((?:[^"\\]|\\.)*)"', f.read_text(encoding="utf-8")):
            gita[f"BG {c}.{s}"] = re.sub(r"\s*॥\s*[०-९]+\s*॥", " ॥", t.replace("\\n", " "))
    # chapters kept inside data.js number their slokas under a chapter heading
    cache, out = {}, {}
    par = json.loads((ED / "witnesses/parallels.json").read_text(encoding="utf-8"))
    ts = json.loads((ED / "witnesses/ts-1-2-14.json").read_text(encoding="utf-8"))["verses"]
    katha = json.loads((ROOT / "upanishads/katha/edition/text.json").read_text(encoding="utf-8"))
    kau = {u["id"]: " ".join(u["lines"]) for v in katha["vallis"] for a in v["anuvakas"] for u in a["units"]}
    for line in (ED / "refs.txt").read_text(encoding="utf-8").split("\n"):
        if not line.strip() or line.startswith("#"):
            continue
        rid, work, url, en = [x.strip() for x in line.split(" | ")]
        m = re.match(r"RV (\d+)\.(\d+)\.(\d+)$", rid)
        if m:
            f = f"{int(m[1]):02d}/{int(m[2]):03d}.md"
            cache.setdefault(f, imp.sections(src / "Rk/shAkalam/saMhitA/sarva-prastutiH" / f))
            sa, source = re.sub(r"\s+", " ", cache[f][int(m[3])]["मूलम् - शाकलम्"]), "vedAH_Rk, Śākala text"
        elif rid in gita or (rid.startswith("BG") and rid in up):
            sa, source = gita.get(rid) or up[rid], "this site's Bhagavad Gītā" if rid in gita else "the Upaniṣads edition's Gītā witness"
        elif rid.startswith("KaU"):
            sa, source = kau[rid[4:]], "this site's Kaṭha edition"
        elif rid == "BU 1.3.28":
            sa, source = re.search("असतो मा सद्गमय तमसो मा ज्योतिर्गमय मृत्योर्मामृतं गमय", up[rid])[0], "the Upaniṣads edition's witness"
        elif rid in up:
            sa, source = up[rid], "the Upaniṣads edition's witness"
        elif rid == "MuU 1.2.4":
            t = re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", (src / "w2/mu.html").read_text(encoding="utf-8"))))
            sa, source = re.search(r"काली कराली.*?॥", t)[0], "sa.wikisource"
        elif rid == "TS 1.2.14":
            sa, source = ts[0] + " ॥", "witnesses/ts-1-2-14.json"
        elif rid == "TS 1.5.6":
            sa, source = par["rv-10-87-22"]["TS 1.5.6"], "witnesses/parallels.json"
        elif rid.startswith("AVŚ"):
            sa, source = par["rv-10-87-1"]["AVŚ 8.3"].replace("᳓", ""), "witnesses/parallels.json"
        elif rid.startswith("MNU"):
            t = (ROOT / "upanishads/mahanarayana/edition/text.json").read_text(encoding="utf-8")
            sa, source = re.search(r'"([^"]*पाज[^"]*पञ्च[^"]*)"', t)[1], "this site's Mahānārāyaṇa edition"
        else:
            raise SystemExit(f"no source for {rid}")
        out[rid] = {"work": work, "url": url, "sa": re.sub(r"\s+", " ", sa).strip(), "en": en, "source": source}
    (ED / "refs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(out), "passages")


if __name__ == "__main__":
    main()
