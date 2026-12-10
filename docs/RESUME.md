# Résumé — sources and rules

Paddy's résumé exists in three places. Keep them saying the same things.

| Where | What it is | How it is made |
|---|---|---|
| `/resume.html` | The web résumé: featured stories, recognition, track record | Hand-crafted; header and footer from `build.py chrome`; counts are `data-ps-stat` spans |
| `Paddy_Iyer_Resume.{pdf,docx,html}` | The concise two-page résumé (the "View PDF" and "Download Word" buttons) | GENERATED from `scripts/resume/content.py` by `python3 scripts/resume/build.py` |
| `Paddy_Iyer_Resume_Detailed.{pdf,docx,html}` | The same plus detail-only bullets, certifications and publications | Same build |

The two HTML files are print fallbacks and declare `/resume.html` as canonical.
CI runs `python3 scripts/resume/build.py --check` (the HTML only; the PDF and
DOCX are binary). The PDF needs Node Playwright (`NODE_PATH=$(npm root -g)`), the
DOCX `python-docx`.

## Rules

- **Claims come from Paddy's own résumés.** Nothing is invented, rounded up or
  re-scoped. When a new version from Paddy changes a fact, it wins; record what
  changed in the PR.
- **No internal program, system or launch names from any employer.** Describe
  the work ("an ads privacy launch", "several consent and privacy programs").
- **No dollar estimates of other people's time** (the old "~$500K/yr recovered").
  Money we can state as fact, such as total LLM spend, is fine.
- **Site counts are never typed.** The web résumé uses `data-ps-stat` spans; the
  build fills `{stat:…}` tokens from `data/site-registry.json`.
- `visual-resume.html` is an image of an older one-page design; it is not
  generated and does not yet reflect the 2026-12 positioning.

## Open questions for Paddy (from the 2026-12-10 review)

- LinkedIn (Dec 2017 – Apr 2018) overlaps the Facebook engagement (2015 – 2021):
  say how, e.g. "concurrent engagement", or a hiring manager will ask.
- VMware title: the new résumé says "Data Architecture, Partner Data Platform";
  the earlier one said "Lead Data Architect". Use the title on the offer letter.
