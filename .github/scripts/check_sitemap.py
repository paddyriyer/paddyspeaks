#!/usr/bin/env python3
"""Check sitemap.xml against what Google Search Console will find on the site.

Hard failures (exit 1): problems Search Console reports as errors or exclusions
for URLs we explicitly submitted.
  - a sitemap URL with no file behind it (404)
  - a sitemap URL whose page says noindex ("Submitted URL marked 'noindex'")
  - a sitemap URL whose page is a meta-refresh redirect ("Page with redirect")
  - a sitemap URL whose canonical points elsewhere ("Alternate page with proper
    canonical tag" / "Duplicate, Google chose different canonical")
  - a sitemap URL blocked by robots.txt ("Submitted URL blocked by robots.txt")
  - the same URL listed twice, or malformed XML

Warnings (never fail): indexable pages that are not in the sitemap, and
<lastmod> dates older than the page's last commit (fix those with
refresh_sitemap_lastmod.py --write, which needs full git history).

The sitemap is hand-maintained (CLAUDE.md); this script never edits it.

Usage: python3 .github/scripts/check_sitemap.py [--quiet]
"""
from __future__ import annotations

import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://paddyspeaks.com/"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

# Directories that are tooling, sources or archives, never pages to submit.
SKIP_PARTS = {"node_modules", ".git", ".github", "scripts", "analytics", "jobsignal",
              "interviewintel", "content", "docs", "tests", "test", "partials", "templates"}


def url_to_path(loc: str) -> Path | None:
    if not loc.startswith(BASE):
        return None
    rel = loc[len(BASE):].split("#")[0].split("?")[0]
    if rel == "":
        return ROOT / "index.html"
    if rel.endswith("/"):
        return ROOT / rel / "index.html"
    return ROOT / rel


def path_to_url(p: Path) -> str:
    rel = p.relative_to(ROOT).as_posix()
    if rel == "index.html":
        return BASE
    if rel.endswith("/index.html"):
        return BASE + rel[: -len("index.html")]
    return BASE + rel


def robots_rules() -> list[str]:
    txt = (ROOT / "robots.txt").read_text(encoding="utf-8")
    return [l.split(":", 1)[1].strip() for l in txt.splitlines()
            if l.lower().startswith("disallow:") and l.split(":", 1)[1].strip()]


def blocked_by(url: str, rules: list[str]) -> str | None:
    path = "/" + url[len(BASE):]
    for rule in rules:
        anchored = rule.endswith("$")
        body = rule[:-1] if anchored else rule
        pat = "^" + re.escape(body).replace(r"\*", ".*") + ("$" if anchored else "")
        if re.match(pat, path):
            return rule
    return None


META_ROBOTS = re.compile(r"<meta\b[^>]*\bname=[\"']robots[\"'][^>]*>", re.I)
CONTENT = re.compile(r"\bcontent=[\"']([^\"']*)", re.I)
CANON = re.compile(r"<link\b[^>]*\brel=[\"']canonical[\"'][^>]*>", re.I)
HREF = re.compile(r"\bhref=[\"']([^\"']+)", re.I)
REFRESH = re.compile(r"<meta\b[^>]*http-equiv=[\"']refresh[\"']", re.I)


def head_of(p: Path) -> str:
    t = p.read_text(encoding="utf-8", errors="replace")
    i = t.lower().find("</head>")
    return t[: i if i != -1 else 20000]


def page_facts(p: Path) -> dict:
    h = head_of(p)
    noindex = any("noindex" in (CONTENT.search(m.group(0)) or [None, ""])[1].lower()
                  for m in META_ROBOTS.finditer(h))
    c = CANON.search(h)
    canon = HREF.search(c.group(0)).group(1) if c and HREF.search(c.group(0)) else None
    return {"noindex": noindex, "canonical": canon, "refresh": bool(REFRESH.search(h)),
            "is_document": "<html" in h[:5000].lower()}


def same_url(a: str, b: str) -> bool:
    norm = lambda u: u.replace("/index.html", "/").rstrip("/")
    return norm(a) == norm(b)


def main() -> int:
    quiet = "--quiet" in sys.argv
    errors: list[str] = []
    warnings: list[str] = []

    try:
        tree = ET.parse(ROOT / "sitemap.xml")
    except ET.ParseError as e:
        print(f"FAIL sitemap.xml is not well-formed XML: {e}")
        return 1
    locs = [u.findtext(f"{NS}loc", "").strip() for u in tree.getroot().findall(f"{NS}url")]
    rules = robots_rules()

    seen: set[str] = set()
    for loc in locs:
        if loc in seen:
            errors.append(f"listed twice: {loc}")
        seen.add(loc)
        p = url_to_path(loc)
        if p is None:
            errors.append(f"not on {BASE}: {loc}")
            continue
        if not p.exists():
            errors.append(f"no file behind it (404): {loc}")
            continue
        rule = blocked_by(loc, rules)
        if rule:
            errors.append(f"blocked by robots.txt ({rule}): {loc}")
        if p.suffix != ".html":
            continue
        f = page_facts(p)
        if f["noindex"]:
            errors.append(f"page says noindex: {loc}")
        if f["refresh"]:
            errors.append(f"page is a meta-refresh redirect: {loc}")
        if f["canonical"] and not same_url(f["canonical"], loc):
            errors.append(f"canonical points elsewhere ({f['canonical']}): {loc}")

    # Warnings: indexable pages that Search Console will only find by crawling.
    listed = subprocess.run(["git", "ls-files", "-z", "*.html"], cwd=ROOT,
                            capture_output=True, text=True).stdout.split("\0")
    orphans = []
    for rel in filter(None, listed):
        p = ROOT / rel
        if SKIP_PARTS & set(p.relative_to(ROOT).parts) or p.name == "404.html":
            continue
        url = path_to_url(p)
        if url in seen or blocked_by(url, rules):
            continue
        f = page_facts(p)
        if not f["is_document"] or f["noindex"] or f["refresh"]:
            continue
        if f["canonical"] and not same_url(f["canonical"], url):
            continue
        orphans.append(url)
    if orphans:
        warnings.append(f"{len(orphans)} indexable page(s) not in the sitemap "
                        "(add them, or mark them noindex / give them a canonical):")
        warnings.extend(f"  {u}" for u in sorted(orphans))

    shallow = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=ROOT,
                             capture_output=True, text=True).stdout.strip() == "true"
    if not shallow:
        stale = subprocess.run([sys.executable, str(ROOT / ".github/scripts/refresh_sitemap_lastmod.py")],
                               cwd=ROOT, capture_output=True, text=True)
        if stale.returncode == 1:
            first = stale.stdout.strip().splitlines()[0] if stale.stdout.strip() else "stale lastmod"
            warnings.append(f"{first} (run refresh_sitemap_lastmod.py --write)")

    print(f"sitemap: {len(locs)} URLs")
    for e in errors:
        print(f"FAIL {e}")
    if not quiet:
        for w in warnings:
            print(f"warn {w}")
    if errors:
        print(f"\n{len(errors)} sitemap error(s): Search Console will report these URLs as excluded or failing.")
        return 1
    print("sitemap ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
