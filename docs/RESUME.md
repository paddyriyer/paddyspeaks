# Résumé — sources and rules

Paddy's résumé exists in three places. Keep them saying the same things.

| Where | What it is | How it is made |
|---|---|---|
| `/resume.html` | The web résumé: featured stories, recognition, track record | Hand-crafted; header and footer from `build.py chrome`; counts are `data-ps-stat` spans |
| `Paddy_Iyer_Resume.{pdf,docx,html}` | The concise two-page résumé (the "View PDF" and "Download Word" buttons) | GENERATED from `scripts/resume/content.py` by `python3 scripts/resume/build.py` |
| `Paddy_Iyer_Resume_Detailed.{pdf,docx,html}` | The same plus detail-only bullets, certifications and publications | Same build |
| `images/paddy-visual-resume.{png,webp}` | The one-page visual résumé (`/visual-resume.html`) | Rendered from `scripts/resume/visual.html` by `scripts/resume/visual.mjs` |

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
- **The visual résumé** (`images/paddy-visual-resume.{png,webp}`, shown on
  `visual-resume.html`) is rendered from `scripts/resume/visual.html` by
  `NODE_PATH=$(npm root -g) node scripts/resume/visual.mjs` (needs Google Fonts).
  Its figures must match `resume.html`'s proof bar, which spans the whole career (each tile names its company and years, 2026-12-11, at Paddy's request); when they change, edit
  `visual.html`, re-render, look at the PNG, and update the page's alt text.

## Settled facts (Paddy, 2026-12-10)

- The LinkedIn engagement (Dec 2017 – Apr 2018) was concurrent with the Facebook
  engagement (2015 – 2021); both résumés say so, so the overlap reads as intended.
- The VMware title was **Lead Data Architect** (Partner Data Platform).
