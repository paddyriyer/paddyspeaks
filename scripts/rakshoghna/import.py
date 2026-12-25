#!/usr/bin/env python3
"""Cut the forty mantras of the Rakṣoghna Sūktam edition, their pada-pāṭha,
morphology, variants and commentaries out of the source corpora.

    python3 scripts/rakshoghna/import.py --src DIR

DIR holds shallow clones (nothing here is fetched by the site or by CI):
  Rk/     github.com/vishvAsa/vedAH_Rk      (RV Śākala text, pada, commentaries, parallels)
  yajuH/  github.com/vishvAsa/vedAH_yajuH   (Taittirīya Saṃhitā 1.2.14)
  tei/    github.com/cceh/c-salt_vedaweb_tei (Zurich morphology, CC BY 4.0)
  w2/     a4.txt a10.txt  text of the Vedic Heritage Portal pages (accented)
          b4.txt b10.txt  text of sa.wikisource RV 4.4 / 10.87 (no svara)
          p4.txt p10.txt  indike.org pada-pāṭha of the same hymns (IAST, one mantra a line)

It writes edition/text.json and edition/witnesses/*.json and nothing else.
The Saṃhitā and the pada-pāṭha are copied as the base witness prints them;
the svara is transcribed, never reconstructed. check.py proves the result.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "rudram"))
from translit import dev2iast, strip_accents  # noqa: E402

ED = ROOT / "rakshoghna-suktam" / "edition"
HYMNS = [("4-4", 4, 4, 15), ("10-87", 10, 87, 25)]
KEEP = {"सायण-भाष्यम्": "sayana_rv", "भट्टभास्कर-टीका": "bhaskara_ts", "सायण-टीका": "sayana_ts",
        "उवट-टीका": "uvata_vs", "महीधर-टीका": "mahidhara_vs"}
PAR = {"मूलम् - शौनकम्": "AVŚ 8.3", "मूलम् - पैप्पलादम्": "AVP", "मूलम् - माध्यन्दिनम्": "VSM",
       "मूलम् - काण्वम्": "VSK", "मूलम् - मैत्रायणीयम्": "MS", "मूलम् - काठकम्": "KS", "मूलम् - तैत्तिरीयम्": "TS 1.5.6"}


def sections(path):
    t = path.read_text(encoding="utf-8")
    parts = re.split(r"\n## (\d\d) ([^\n]*)\n", t)
    out = {}
    for i in range(1, len(parts), 3):
        secs = {}
        for m in re.finditer(r"<details(?: open)?><summary>(?!<h)([^\n]*?)</summary>\n(.*?)</details>", parts[i + 2], re.S):
            secs.setdefault(m[1].strip(), m[2].strip())
        out[int(parts[i])] = secs
    return out


def tidy(s):
    return re.sub(r"\s+", " ", re.sub(r"\+\+\+\(.*?\)\+\+\+|\*\*", "", s)).strip()


def letters(s):
    """Letters only: what two witnesses must share."""
    s = strip_accents(s).replace(":", "ः")
    s = re.sub(r"[०-९0-9।॥|:\s\-–+()]|ऽ", "", s)
    s = re.sub(r"ङ्(?=[कखगघ])|ञ्(?=[चछजझ])|ण्(?=[टठडढ])|न्(?=[तथदध])|म्(?=[पफबभ])", "ं", s)
    return s.replace("म्", "ं") if s.endswith("म्") else s


def accented(s):
    """Letters and svara, with the spelling habits of the witnesses unified."""
    s = re.sub(r"[।॥|\s‌‍]", "", s).replace(":", "ः")
    s = re.sub(r"ः([॒॑])", r"\1ः", s)
    s = re.sub(r"ं([॒॑]?)(?=[कखगघ])", r"\1ङ्", s)
    return s


def plain(s):
    """IAST letters only (the second pada witness is in IAST)."""
    return re.sub(r"[^a-zāīūṛṝḷḹṅñṭḍṇśṣṃḥḻ]", "", s.replace("ṁ", "ṃ").replace("m̐", "ṃ").replace("ḷ", "ḻ")).replace("m", "ṃ")


def iso(s):
    """Zurich lemma (ISO 15919, accented) → plain IAST."""
    import unicodedata
    s = unicodedata.normalize("NFD", s.replace("ś", "\ue000"))
    s = s.replace("r\u0325", "ṛ").replace("l\u0325", "ḷ").replace("\u0301", "").replace("\u0300", "")
    s = unicodedata.normalize("NFC", s).replace("ṁ", "ṃ").replace("\ue000", "ś")
    return re.sub(r"\s*\d+$", "", s).strip().rstrip("-")


def zurich(src, book, hy):
    t = (src / "tei" / f"rv_book_{book:02d}.tei").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r'<lg xml:id="b%02d_h%03d_(\d\d)_zur".*?</lg>' % (book, hy), t, re.S):
        toks = []
        for p, f in re.findall(r'<fs type="zurich_info" xml:id="b\d+_h\d+_\d+_zur_(\w)_\d+">(.*?)(?=<fs type="zurich_info"|</l>)', m[0], re.S):
            lemma = re.search(r'"gra_lemma">\s*<string[^>]*>(.*?)<', f)
            kind = re.search(r'"gra_gramm">\s*<symbol value="(.*?)"', f)
            feats = []
            for _, b in re.findall(r'<f name="([a-z ]+)">((?:(?!<f name).)*)</f>', f[f.find("leipzig"):], re.S):
                feats += re.findall(r'value="(.*?)"', b)
            toks.append({"pada": p, "lemma": iso(lemma[1]) if lemma else "", "kind": kind[1] if kind else "", "feats": feats})
        out[int(m[1])] = toks
    return out


def pada_words(p):
    out = []
    for i, ln in enumerate(p.split("\n")):
        for t in re.split(r"[।॥]", ln):
            t = t.strip()
            if t:
                out.append(t)
    return out


def dump(name, obj):
    (ED / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    src = Path(ap.parse_args().src)
    base = src / "Rk/shAkalam/saMhitA/sarva-prastutiH"
    text, morph, comm, par, colla = [], {}, {}, {}, []
    # Taittirīya Saṃhitā 1.2.14, split at its verse marks
    ts = (src / "yajuH/taittirIyam/sArasvata-vibhAgaH/saMhitA/mUlam/panchAti-kramaH/1/2.md").read_text(encoding="utf-8")
    ts = ts[ts.index("कृ॒णु॒ष्व पाज"):]
    ts = re.sub(r"\s*\[\d+\]\s*", " ", re.sub(r"॥\s*\[\d+\]", "", ts))
    tsv = [tidy(x) for x in ts.split("॥") if tidy(x)]
    for hid, bk, hy, count in HYMNS:
        d, z = sections(base / f"{bk:02d}/{hy:03d}.md"), zurich(src, bk, hy)
        assert len(d) == count == len(z), (hid, len(d), len(z))
        wa, wb = ([v for v in re.split(r"॥\s*[०-९]+\s*॥", (src / f"w2/{w}{bk}.txt").read_text(encoding="utf-8")) if v.strip()] for w in "ab")
        assert len(wa) == len(wb) == count, (hid, len(wa), len(wb))
        wp = (src / f"w2/p{bk}.txt").read_text(encoding="utf-8").strip().split("\n")
        ms = []
        for n in range(1, count + 1):
            s, mid = d[n], f"rv-{hid}-{n}"
            lines = [x.strip() for x in s["मूलम् - शाकलम्"].split("\n")]
            words = pada_words(s["पद-पाठः"])
            ms.append({"id": mid, "n": n, "lines": lines, "pada": words})
            morph[mid] = z[n]
            for k, v in s.items():
                if k in KEEP:
                    comm.setdefault(mid, {})[KEEP[k]] = tidy(v)
                for p, lab in PAR.items():
                    if k.startswith(p):
                        par.setdefault(mid, {})[lab] = tidy(v)
            sam = " ".join(lines)
            a, b = wa[n - 1], wb[n - 1]
            colla.append({"id": mid,
                          "W2_letters": letters(a) == letters(sam), "W2_svara": accented(a) == accented(sam), "W2": tidy(a),
                          "W3_letters": letters(b) == letters(sam), "W3": tidy(b),
                          "P2_letters": plain(" ".join(dev2iast(re.sub("[ऽ१३]", "", w)) for w in words)) in (plain(wp[n - 1]), plain(wp[n - 1].rsplit(" ", 1)[0])), "P2": tidy(wp[n - 1])})
        text.append({"id": hid, "ref": f"RV {bk}.{hy}", "count": count, "mantras": ms})
    assert len(tsv) == 18, len(tsv)
    dump("text.json", {"$comment": "Base witness W1. Written by scripts/rakshoghna/import.py; never typed.", "hymns": text})
    dump("witnesses/morphology.json", {"$comment": "Zurich annotation (Lubotsky/Zurich, VedaWeb), CC BY 4.0, one token per pada word; corrected in edition/morph-overrides.json.", "mantras": morph})
    dump("witnesses/commentary.json", comm)
    dump("witnesses/parallels.json", par)
    dump("witnesses/ts-1-2-14.json", {"source": "vedAH_yajuH, saMhitA/mUlam/panchAti-kramaH/1/2.md", "verses": tsv})
    dump("witnesses/collation.json", colla)
    for c in colla:
        bad = [k for k in ("W2_letters", "W2_svara", "W3_letters", "P2_letters") if not c[k]]
        if bad:
            print(c["id"], bad)


if __name__ == "__main__":
    main()
