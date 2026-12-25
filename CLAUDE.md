# PaddySpeaks — Claude Code Instructions

## Session continuity — read first

Running state and "where we left off" between sessions lives in
**`docs/SESSION-HANDOFF.md`** — read it at the start of a session to resume.
Current headline: the **homepage is now a map** (`docs/HOMEPAGE-MAP-REDESIGN.md`)
and the catalogues moved to `/articles/`, `/sacred/`, `/explore/`. Before that:
the **anonymous Community Leaderboard is LIVE** (Cloudflare
Worker + separate D1 `paddyspeaks-leaderboard`); the public board reveals at 5
real scores and shows a sample preview until then; the LinkedIn launch blurb is
parked until real scores flow. Update that file when meaningful state changes.

## Incidents — the controlling document

**`docs/INCIDENTS.md`** is the runbook and log for production incidents. Read it
before touching anything that deploys, and immediately if the live site or
analytics looks wrong. Its standing rules bind every session: merging is
deploying; production-behaviour changes go in their own small PR; a green test
that asserts a platform rule must match the platform, not our assumption; verify
in production after merge; revert first, diagnose second; every incident gets a
log entry and a merged guardrail before it is closed; record plainly who made
the change, including Claude sessions. Check its open follow-ups at the start of
a session and close any that are yours.

## Change safety — read before any major rework

**Merging to `main` deploys**: the site through GitHub Pages, and the analytics
Worker (`ps.paddyspeaks.com`) through Cloudflare Workers Builds. There is no
staging. Before any change to `analytics/worker/`, `lib/ps.js`, headers or
hosting, or any multi-system rework, follow **`docs/CHANGE-SAFETY.md`**: split
the PR; run `node analytics/tests/run.mjs` (it includes the browser CORS
contract); if the Worker changed, run `scripts/analytics_smoke.py` against the
PR's branch preview URL; and confirm the **Analytics Health** workflow is green
after merge. Never remove `Access-Control-Allow-Credentials` for the site's
origins: `sendBeacon` is always credentialed, and without that header every page
view is dropped silently (the 2026-09-24 outage).

## Contact & Testimonials

Both features are documented in **`docs/CONTACT-AND-TESTIMONIALS.md`** — read it
before touching `/contact/`, `/testimonials/`, or the `FORMS` D1 database.

- Validation lives ONCE, in `analytics/lib/forms.js` (pure, unit-tested). The
  Worker imports it; `lib/ps-forms.js` mirrors it in the browser. Change both
  together or they drift.
- **Never publish a testimonial automatically.** Everything enters `pending`;
  only `approved` rows are public. Moderate at `/testimonials/admin.html`.
- **Never seed or invent testimonials.** Empty state shows an honest invitation.
- Recipient addresses and API keys are environment variables only — never in the
  repo, never in frontend code.

## JobSignal (`/jobs/`)

The job aggregator is documented in **`docs/JOBSIGNAL.md`** (architecture, D1
schema, verification algorithm, repost detection, cost) and
**`jobsignal/README.md`** (how to run it). Read both before touching `/jobs/`
or `jobsignal/`.

- **`first_seen_at` is written once per job id and never updated.** Every other
  rule here exists to protect that one. A rebuild that re-dates a role we
  already knew about defeats the product.
- **A reposted role is never labelled JUST POSTED.** It is labelled `REPOSTED`,
  and the detail page shows every previous run with dates.
- **No sample, seed or placeholder jobs, ever** — same rule as testimonials. A
  run that ingests nothing exits 1 and leaves the previous board alone. The
  board shipped empty on purpose and fills from the first CI run.
- **All judgement lives in Python** (`jobsignal/pipeline/`), computed once and
  shipped as data. `jobs/js/` only formats and filters. This deliberately
  avoids the `forms.js` / `ps-forms.js` drift trap described below. That
  includes `role_family`: `jobsignal/pipeline/taxonomy.py` classifies at
  ingest, and `jobs/js/search.js` classifies nothing.
- **Search gates on role family; it does not down-rank.** A job outside the
  query's family is not a candidate. Adjacency costs a score penalty AND must
  evidence both the named skills and the query's own role words — skills alone
  once let every backend engineer through on an `sre` query. Below threshold a
  result is excluded, never shown at the bottom.
- **Only `TARGET_FAMILIES` are published.** Out-of-scope roles stay in the
  history ledger — so their age survives if they come into scope — but never
  reach the board.
- **A posting can name several places.** The first is the card's; the rest ship
  as `locations_extra` and are searchable. Never show one place as though it
  were the only one, and never pair the first city with the last region — that
  is how "San Francisco, NY" reached 9% of the board.
- **Tier 1 sources only** — public, documented, keyless ATS JSON. No scraping,
  no auth, no CAPTCHA. LinkedIn/Indeed/Glassdoor/ZipRecruiter are never a
  source of truth and the Apply button never points at one.
- **Never phrase a signal as an accusation.** "Ghost job" and friends are
  banned by a test; signals state what was observed, with a date.
- Guardrails, both no-network and both wired into Validate Content and re-run
  before each ingest: `python3 -m jobsignal.tests.test_pipeline` (pipeline) and
  `node jobs/tests/relevance.mjs` (search relevance, run against the committed
  index using the shipped ranker).
- Ingestion: `.github/workflows/jobsignal-ingest.yml`, every 4 hours.

## Career Prep (`/interview.app/careers/`) and the Studio jobs board (`/interview.app/jobs/`)

Read **`docs/CAREER-PREP.md`** before touching `interview/careers/`,
`interview.app/careers/`, `interview.app/jobs/` or `interview/scripts/build_jobs.py`.

- **One taxonomy:** `interview/careers/roles.json` (families, seniority, roles with stable
  ids and ordered title patterns). Add a role there, not in UI code. Role ids never change.
- **Sources are `interview/careers/*.json`; `interview.app/careers/data/` is GENERATED** by
  `python3 interview/careers/build.py` (CI `--check`), which also fails on employer
  attribution, prediction language, typed scenario numbers and PM/TPM curricula converging.
- **Technical Product Manager and Technical Program Manager are different tracks.** Never
  merge them or share their questions.
- All posting judgement is Python (`classify.py`, `build_jobs.py`); the jobs page only
  filters. No invented listings; sample mode is labelled; a failed fetch never expires jobs.
- Scores are self-assessment, never a hiring prediction; PM roles never get SQL substituted.

## Interview Intelligence (`/interview.app/reported/`)

The interview question discovery engine is documented in
**`docs/INTERVIEW-INTEL.md`** — read it before touching `interviewintel/`,
`interview.app/reported/` or `admin/interview-discovery/`.

- **Existing infrastructure only, no new spend** (the owner's rule). Sources are
  free, keyless public APIs and feeds (Hacker News, Stack Exchange, DEV, Medium
  RSS) plus the existing community form's sheet; the model is the existing
  `ANTHROPIC_API_KEY` on Claude Haiku, capped per run; the run is weekly. The
  paid search adapters stay dormant — never wire one in without asking.
- **No crawling, no LinkedIn access, no login, no cookies.** `http.py` talks only
  to those API and feed endpoints; a source's web page is never fetched; a
  test enforces it.
- **Never invent a question or an attribution.** Every question, company, role
  and stage needs its own verbatim evidence span that `extract.py` finds in the
  source; a company also needs an interview cue. Otherwise it is UNKNOWN.
- **Transform, never copy; no personal data.** Practice questions are rewrites
  (long shared word runs are flagged); evidence is never published; emails,
  phones, handles and author names are scrubbed before the model sees text.
- **Auto-approval at 70+ (the owner's decision, 2026-10-07); everything else is
  reviewed.** Reports enter `pending`; unflagged, non-duplicate reports scoring
  ≥ 70 are approved automatically and listed on the review page, where they can
  be unpublished. Decisions are committed files in `interviewintel/decisions/`,
  written by the review page (with bulk select); only approved material reaches
  `interview.app/reported/data/`. Never lower the threshold below 50.
- **AI material is always labelled** and never claims to come from the
  interview. **No seeded questions, ever** — the board shipped empty.
- All judgement is Python (`interviewintel/pipeline/`), shipped as data; the
  JS formats and filters. Guardrail: `python3 -m interviewintel.tests.test_pipeline`
  (in Validate Content). Runs: `.github/workflows/interview-intel.yml`, weekly
  and on every pushed decision file.

## The Five-Round Loop (`/interview.app/loop/`)

Read **`docs/FIVE-ROUND-LOOP.md`** before touching `interview.app/loop/` or
`interview/loop/`. Twenty-five original senior data engineering problems in five
rounds, in Practice, Mock interview and Assessment modes.

- **Sources are `interview/loop/*.md` + `runners.py`; the page data is GENERATED**
  by `python3 interview/loop/build.py` (CI runs `--check`). Never edit
  `interview.app/loop/data/*.json`.
- **Original practice problems.** Never call one real or attribute it to a company,
  and never name a company as its "style" (the build fails on it).
- **Never type an expected output.** Examples and checker results come from running
  the reference solutions (`verify/compute_expected.py`, PostgreSQL for SQL).
- Evaluator text never enters `questions.json`. Scores are the candidate's own; the
  page never pretends to grade free text.

## Senior Data Engineering Academy (`/interview.app/academy/`)

Read **`docs/ACADEMY.md`** before touching `interview.app/academy/` or `interview/academy/`.
Modules for senior to principal candidates: question, follow-ups one at a time, then a
reference built on code that ran. Also eight-phase integrated cases and
adaptive mock interviews. The doc holds the true status of the full curriculum.

- **Sources are `interview/academy/`; `interview.app/academy/data/` and `decks/` are GENERATED**
  by `python3 interview/academy/build.py --decks` (CI `--check`). Never edit them.
- **Never type a measured number**: write a `{{SP-01:variant:metric}}` token, filled from
  `evidence/`, which only the Spark labs write. Run Spark labs one at a time.
- Label evidence Executed · Published · Reconstructed · Hypothetical. DuckDB results prove
  correctness, never Spark performance; local Spark timings are not cluster timings.
- Original practice problems, no company attribution. Answers never enter `modules.json`,
  `cases.json` or `mocks.json`. The page never claims to grade free text.

## Company Interview Loops (`/interview.app/company-loops/`)

Read **`docs/COMPANY-INTERVIEW-LOOPS.md`** before touching `interview.app/company-loops/`
or `interview/company-loops/`. Five-loop interviews set in each company's public
product domain; 33 companies listed. Available: OpenAI and Stripe (first release),
then Anthropic, Google, Meta and Amazon (batch 2), then Netflix, Uber, Databricks and
Snowflake (batch 3), then Microsoft, Apple, Airbnb and Confluent (batch 4), then NVIDIA,
MongoDB, LinkedIn and Salesforce (batch 5), then Hugging Face, Cloudflare, Spotify and
Adobe (batch 6), then Palantir, Pinterest, Walmart and Block (batch 7), then DoorDash,
TikTok, PayPal and CoreWeave (batch 8), then Google DeepMind, xAI and Together AI
(batch 9): all 33 are available. Companies get distinct
problems — plan every topic against every existing title before authoring a batch.

- **Real company names, labelled simulated** (Paddy's decision, 2026-10-13). Every
  question says it is a simulated practice scenario set in the company's public
  product domain, not a question from its interviews; never claim provenance or
  knowledge of internal systems (the build fails on it). Publicly reported topics
  come only from Interview Intelligence, with sources.
- **Sources are `interview/company-loops/` (templates, `companies.json`, `config.json`)
  and the generators in `interview.app/company-loops/gen/`; `data/` is GENERATED** by
  `build.py` (CI `--check`). At least five templates per loop per available company.
- **Never type an expected output.** Generators compute it from seeded data;
  `validate.mjs` proves every generator against its independently written reference
  (SQL in PGlite, Python via `pyrun.py`).
- Follow-ups are deterministic rules plus the visitor's own key; no server-side model.

## FlightDeck (`/ic-flightdeck/`)

Read **`docs/FLIGHTDECK.md`** before touching `ic-flightdeck/`. A self-contained
static demo (its own CSS; it does not use `style.css` and is not rendered by
`pages.py`). Five cockpits share one shell: IC, Team, Workforce, Agent Control
Tower, Executive.

- **Four personas, four different cockpits — never four copies of one
  dashboard.** Each deck is built around the decision its persona makes.
- **Seniority never widens what anyone can see.** Authority moves a viewer
  outward (aggregation), never inward (personal detail). No path exists from
  any deck into an employee's private cockpit. Every deck says what it does
  not contain.
- **No ranking, ever** — no leaderboards, no layoff prediction, no
  termination/salary/promotion recommendations, no productivity inferred from
  keystrokes, commits or hours online. Exposure is task change, never human
  worth.
- `index.html` is the shell + the IC deck; `p-team.js`, `p-workforce.js`,
  `p-tower.js`, `p-exec.js` are **classic** scripts injected on demand (ES
  modules are CORS-blocked under `file://`). Routing is `#persona/view`; a bare
  `#view` still means IC.
- **Text wears text tokens, never a chart's series colour** (`textInk()`), and
  dimming is never a state signal — both failed contrast audits before.
- All demo data is fictional. No real person's information belongs in it.

## Privacy Command Center (`/privacy-command-center/`) and the privacy essay

Read **`docs/PRIVACY-COMMAND-CENTER.md`** before touching `privacy-command-center/`
or `articles/every-arrow/edition-3.html`. Both come from Paddy's field guide
(`docs/Privacy_Engineering_Visual_Field_Guide.pdf`).

- **`/privacy-command-center/` is v1**: one privacy graph (`graph.js`), five
  selectors and one workspace (graph · findings · decision). Its reference is
  `privacy-command-center/README.md`. The earlier full explorer lives at
  **`v10/`** as "Northstar Privacy Explorer (v10)" (`noindex`); old `#/…` links
  are forwarded there. The product text carries no hiring or evaluation language
  (a test enforces this).
- **Northstar is fictional, and the data is synthetic.** Never add a real company as a
  Northstar vendor or system.
- **Connected Life** (v10: `#/life/*`, `data-life.js`, `views-life.js`) is the household
  as a data system: the household graph, who the home observes, the physical-action
  register, automation review, network context, the inference registry and
  offboarding. Household devices from real ecosystems are described by kind and are
  never Northstar vendors or systems.
- **Never type a number.** Every metric is computed from the data (`graph.js`; `v10/data.js`) and shows
  the rule that produced it. **UNKNOWN is a finding**, never a blank.
- The analyst is deterministic. Every statement is labelled FACT, INFERENCE,
  RECOMMENDATION or UNKNOWN and cites entities. Do not add text it cannot
  derive from the graph.
- **One privacy model, two experiences.** The essay explains the arrows; the
  Command Center lets you follow them. What both agree on (entities, the evidence
  labels Documented · Setting · Limit · Test · Unknown, the shared phrases, the 28
  review questions, the TLS table, deep links both ways, 20 sync questions) is
  written once in **`articles/every-arrow/shared.js`**; the views are in
  `privacy-command-center/modes.js` (Products, Everyday arrows, Every layer, Future,
  AI / agents, Reviews). Change a phrase, question or link there, never in one
  property only: `tests/sync.test.mjs` and `edition4.mjs` fail when they drift.
  Vendor content (from `compare.js`) and synthetic content never share a band, and
  a Test is never shown as run.
- **The data subject may not be the user.** `sensors.js` (the *Sensors & wearables*
  view, the ambient morning, *Whose data?*) is synthetic architecture reasoning:
  never claim a real device records continuously or performs an inference, and
  never label everything a sensor saw “collected” — use the explicit states
  (ephemeral on device, transmitted, stored, derived only, persisted, unknown).
  Awareness is tracked separately from consent, with no legal conclusions.
- **The Events layer** (`events.js`, now the *Everyday arrows* view) traces what a
  person did as EVENT → IDENTIFIER → SYSTEM → DERIVED DATA → INFERENCE. Its
  Apple-like / Google-like / Microsoft-like views only relabel one identical
  pattern with familiar product categories (always suffixed “-like”); never make
  the structure differ between ecosystems, never present it as how a real
  product works, and keep the wording plain (a test scans for jargon). The
  one thing that may change the shape is the person's device mix (*Your
  devices*: iPhone-like, Windows-like, Android-like, Mac-like, Linux…), and only
  in the *Devices across platforms* case.

## Every Arrow Is a Decision (`articles/every-arrow-is-a-decision.html`)

Edition 4 (2026-09-30): ten everyday products, as Apple, Google and one other company
each document them, through four lenses — security, privacy, QA and data governance.
The ninth, *Ambient & wearable* (2026-10-05), compares one company (Meta) and says why
in its `single` field; never add empty columns to make it look like three. The tenth,
*Item trackers* (2026-10-06), compares Apple, Google and Samsung: the person located
may not be the owner, and the alert on their own phone is the only notice.
Edition 3 (the 31-scene field guide, with scene 31 “One account. One life.”) is archived at
`articles/every-arrow/edition-3.html` (noindex). Read **`docs/EVERY-ARROW.md`** (§E4
for the live essay) before touching either or `articles/every-arrow/`.

- **Every claim is written once, in `articles/every-arrow/compare.js`**, and cites the
  company's OWN documentation (the only other sources are the labelled standards /
  regulator / press group). Tables, the overview, sources, counts, reading times, the
  `four-lenses.md` download and `?v=` are GENERATED by
  `node scripts/every_arrow/build.mjs` (which builds both editions); the PDFs by
  `… build.mjs --pdf` (playwright via `EA_DEPS`). CI (`build.mjs --check`) fails when
  any is stale. Never type a claim or a count into the HTML.
- Labels: Documented · Setting (default stated when documented) · Limit (the company's
  own stated limitation) · Test (ours, never cited). **No scores, ranks or winners**;
  the build fails on them. Claims that could not be confirmed stay out and are listed
  under “What could not be confirmed”.
- **Never imply that competing assistants share recordings** unless a documented
  integration does; both structure tests fail on it.
- Old links keep working: a hash, `?f=` or `?path=` that edition 4 does not have is
  forwarded to edition 3. So **never give an edition-4 element an id edition 3
  already uses** (the test enforces it). The Command Center v10 links to the archive.
- Both editions end on the five closing lines (“…Every arrow is still a decision.”);
  the structure tests check the order.
- The archive keeps edition 3's rules: Northstar numbers only via the GENERATED
  `northstar.js`, `data-src` citations from `sources.js`, the figure contract, and the
  legacy anchors (`#s01`…, `#cc-*`). No scroll-reveal or anything that hides content
  until an observer fires, in either edition.

## Lalitā Sahasranāma (`/lalitha-sahasranama/`)

Read **`docs/LALITHA-SAHASRANAMA-EDITION.md`** before touching
`lalitha-sahasranama/` or `scripts/lalitha/`.

- **One source:** `lalitha-sahasranama/edition/text.json` (the Sanskrit) and
  `edition/analysis/NN.json` (per-name sandhi, samāsa, word table, meaning).
  `data.js`, `words.js`, `edition/index.html`, `edition/CORRECTIONS.md`, the PDF
  and the DOCX are GENERATED by `node scripts/lalitha/build.mjs` — never edit them.
- `python3 scripts/lalitha/check.py` (in Validate Content) proves the text: names
  1–1000 in order, each inside its own half-line, 16 syllables per half-line,
  IAST = transliteration of the Devanagari. Every change to the Sanskrit is
  logged in `edition/corrections.json`.
- Bhāskararāya's division is the numbering (tat/tvam/ayī, sādhu/ī, brahma/jananī,
  dharā/dharasutā stay split; 454 is one name). A name card shows the name whole.
- Never attribute a reading to Bhāskararāya or a text unless it is secure; mark
  doubt `uncertain`. Never restore the removed root generators.
- The book layout (canonical line spaced only where no letter changes; a separate,
  numbered learning line with ° for sandhi-restored forms) is in `book.mjs` and
  `reading.mjs`. Never show a sandhi-restored form as the canonical text.

## Devī Māhātmyam (`/devi-mahatmyam/`)

Read **`docs/DEVI-MAHATMYAM-EDITION.md`** (and, to write analysis,
**`docs/DEVI-MAHATMYAM-BRIEF.md`**) before touching `devi-mahatmyam/` or
`scripts/devi_mahatmyam/`.

- **One source:** `devi-mahatmyam/edition/text.json` (the Gita Press
  Saptaśatī, 700 mantras) and `edition/analysis/CC.json` (per-mantra padaccheda,
  word table, vyākaraṇa, translations, labelled commentary). The pages are
  GENERATED by `node scripts/devi_mahatmyam/build.mjs` — never edit them.
- `python3 scripts/devi_mahatmyam/check.py` (in Validate Content) proves the text
  (numbering, each chapter's colophon counts) and every padaccheda (rejoined by
  sandhi into the recited verse). IAST is generated, never typed.
- Every change to the Sanskrit is logged in `edition/corrections.json`; variants
  are recorded, never silently chosen. The recitation's bījas, viniyoga and dhyāna
  stay apart from the numbered mantras.
- Never invent a commentator, quotation or citation; label commentary by its
  authority; keep the Devī Māhātmyam, Lalitā Sahasranāma and Soundarya Lahari
  distinct.

## The Upaniṣads (`/upanishads/`)

Read **`docs/UPANISHADS-EDITION.md`** (and, to write analysis,
**`docs/UPANISHADS-BRIEF.md`**) before touching `upanishads/` or
`scripts/upanishads/`. A collection of study editions inside the Sacred Library,
beginning with the Īśāvāsya (Kāṇva, 18 mantras, 2026-11-01), then the
Taittirīya (3 vallīs, 31 anuvākas, 2026-11-02; complete — all three vallīs analysed
(published vallī by vallī, `edition.json` `analysed`), nine studies, concept map; the six-commentary
edition's sigla आ.भा./तै. भा./प्र. are routed to their authors by the importer), then the
Kaṭha (2 adhyāyas × 3 vallīs, 119 mantras, 2026-11-02; records are single mantras
keyed adhyāya.vallī.mantra, `record: "mantra"`; complete — all six vallīs analysed, nineteen studies, concept map).
Then the **Mahānārāyaṇa** (Taittirīya Āraṇyaka 10, 2026-11-03): base the
80-anuvāka recitation text, records are anuvākas `10.A` with units `10.A.U` (U the
running TA number); commentaries `anon` (an anonymous bhāṣya — never call it
Sāyaṇa), `sayana` and `bhaskara` (64-anuvāka recensions, via concordance maps);
Raṅgarāmānuja's commentary on it is not in the sources. The Sandhyāvandanam
mantras are anuvākas 30–36. All eighty anuvākas are analysed (2026-11-04). `analysed` may list single anuvākas, and
`build.mjs` publishes only what it lists — a record still being written never reaches a page.
The edition sets `schools_optional`: its commentaries are ritual, not Vedānta, so a record
gives a school position only where a commentary states one, and says why otherwise.

- **One source per thing:** `upanishads/<id>/edition/text.json` (base witness G +
  logged corrections), `corrections.json` (every witness difference, classified),
  `analysis/NN.json` (14 sections per mantra), `studies/*.json`; collection data
  in `upanishads/data/`. Every page under `upanishads/` is GENERATED by
  `node scripts/upanishads/build.mjs` — never edit one (CI `--check`, which also
  fails on a broken internal link).
- `python3 scripts/upanishads/check.py` (Validate Content) proves the text against
  its witnesses, every padaccheda by sandhi, every « » quotation against the named
  commentary on that mantra, every parallel against its passage, and every
  `P. a.b.c (sūtra)` against the Aṣṭādhyāyī. Never cite a commentator, passage or
  sūtra the checker cannot see; add sources through `import_witnesses.py`.
- Commentaries are Śaṅkara, Vedānta Deśika (Rāmānuja wrote none on the Īśā),
  Madhva and Mahīdhara. School positions declare their basis; modern reflections
  are labelled; svara is shown only as the Kāṇva witness keys it.
- Reading paths (Curious · Student · Scholar) only open or close sections; all
  content is always in the HTML. Mantra URLs and `#mN-sK` anchors never change.
- Taittirīya records are anuvākas (`analysis/V-AA.json`, word fields per ॥N॥
  unit); pages `anuvaka-V-AA.html` with `#uV-A-U` unit and `#aV-A-sK` section
  anchors, which never change. Madhva's text is collated vallī by vallī.

## Sandhyāvandanam (`/sandhyavandanam/edition/`)

Read **`docs/SANDHYAVANDANAM-EDITION.md`** before touching `sandhyavandanam/edition/`
or `scripts/prayoga/`. The rite (Kṛṣṇa Yajurveda, Āpastamba, Smārta) step by step for
the morning, midday and evening services; `/sandhyavandanam/` (the hand-made Q&A page)
only links to it.

- **Vedic mantras are cut from their Taittirīya source** (Saṃhitā, Brāhmaṇa, Āraṇyaka;
  `sources.json` → `import.py`), never typed; the Mahānārāyaṇa ones are not re-edited —
  `rite.json` points at the units of `/upanishads/mahanarayana/`.
- **The other texts of the rite come from two prayogas**, M (Mylapore Veda Adhyayana
  Sabhā, via vishvAsa) and S (stotrasamhita); every change and every difference is
  logged in `corrections.json`. Never attribute a traditional verse to a work unless a
  witness or a checked source names it.
- `text.json` is hand-maintained; the pages are GENERATED by
  `node scripts/prayoga/build.mjs sandhyavandanam` (CI `--check`), proven by
  `python3 scripts/prayoga/check.py sandhyavandanam` (Validate Content).

## Navagraha Sūktam (`/navagraha/edition/`)

Read **`docs/NAVAGRAHA-EDITION.md`** before touching `navagraha/edition/`. The same
engine as the Sandhyāvandanam (`scripts/prayoga/`, `edition.json` per edition): 27 Vedic
mantras for the nine grahas in the order of witness S, each cut from the TS / TB (one
from the Ṛgveda), proven, analysed. `/navagraha/` (the hand-made ślokas page) only links
to it. Never say which extra mantra is the adhidevatā or the pratyadhidevatā (the witness
names them together), never invent why a verse was chosen for a graha, no astrology.

## Rakṣoghna Sūktam (`/rakshoghna-suktam/`)

Read **`docs/RAKSHOGHNA-EDITION.md`** before touching `rakshoghna-suktam/` or
`scripts/rakshoghna/`. All forty mantras of RV 4.4 (15) and 10.87 (25), with grammar,
commentary, three contemplative readings, seven essays, a concordance and a glossary.

- **Sources are `rakshoghna-suktam/edition/`**: `text.json` and `witnesses/` (cut by
  `import.py`, never typed), `analysis/*.txt`, `pages/*.txt`, `glossary.txt`,
  `rituals.txt`, `evidence.txt`, `refs.txt`. Every page, `mantras.json` and `search.json`
  are GENERATED by `python3 scripts/rakshoghna/build.py` — never edit them.
- `python3 scripts/rakshoghna/check.py` (Validate Content) proves the counts, that every
  word is explained and rejoins by sandhi, and that every quotation is in its source.
- **Four classes, always labelled**: Primary scripture · Traditional commentary ·
  Scholarly interpretation · Contemporary contemplation. Never present a contemplative
  reading as a commentator's, or the pada-pāṭha as ours or the padaccheda as traditional.
- Never state a repetition count, a promised benefit, a health or scientific claim, or a
  ritual rule without a source; "no source found" is an answer. Never say the edition has
  been reviewed by a scholar until one has. No audio is embedded and no synthetic voice.

## Śrī Rudram (`/rudramchamakam/`)

Read **`docs/SRI-RUDRAM-EDITION.md`** (and, to write analysis,
**`docs/SRI-RUDRAM-BRIEF.md`**) before touching `rudramchamakam/` or
`scripts/rudram/`.

- **One source:** `rudramchamakam/edition/text.json` (TS 4.5.1–11 and 4.7.1–11,
  the base witness with svara) and `edition/analysis/NNN.json` (per-unit
  padaccheda, word table, sandhi, samāsa, vyākaraṇa, translations, Sāyaṇa note).
  The pages, `derived.json` (all IAST) and `audit.json` are GENERATED by
  `scripts/rudram/derive.py`, `audit.py` and `build.mjs` — never edit them.
- `python3 scripts/rudram/check.py --complete` (in Validate Content) proves the
  text equals the base witness plus the logged corrections, the second witness's
  differences are all classified, the units match Sāyaṇa's counts, every
  padaccheda rejoins by sandhi into the Saṃhitā, and every Sanskrit phrase in a
  traditional note occurs in Sāyaṇa. Every change to the Sanskrit is logged in
  `edition/corrections.json`.
- **Every particle is a word** — the Chamakam's च मे is never dropped. Svara is
  transcribed from the witness, never reconstructed; disagreements are flagged.
- Supplementary prayers (ॐ नमो भगवते रुद्राय, Tryambaka, इडा देवहूः, śānti) are
  never set inside an anuvāka; the previous page did, and invented Sanskrit lines
  besides (the audit on `/rudramchamakam/sources.html`).

## From Tap to Trace (`articles/from-tap-to-trace.html`)

Read **`docs/FROM-TAP-TO-TRACE.md`** before editing. Hand-written article on item
trackers, NFC, cloud identity and post-quantum migration.

- Important claims carry evidence labels (Documented · Vendor claim · Research ·
  Historical · Open · Inference · Speculative). Never present a historical finding
  as a current vulnerability, or a quantum risk as a demonstrated attack.
- No operational stalking detail, ever; safety notes say that disabling a tracker
  can alert an abuser.
- Figures 01–16 render as text until images land; follow the doc to add them.
  References are auto-numbered from `#r-*` ids (snippet in the doc).

## The Invisible Engine (`/invisible-engine/`)

Read **`docs/INVISIBLE-ENGINE.md`** before touching `invisible-engine/` or
`scripts/invisible_engine/`. An illustrated lesson in five reader levels (child →
CISO): 12 modules, 89 scenes, demos A–L, all live (built in five phases). Quantum demos run on
`invisible-engine/demos/qsim.js`, tested in `demos.mjs`; never type a quantum number. Safety scenes (Modules 6–7)
follow From Tap to Trace: disabling a tracker can alert whoever placed it; no evasion detail.

- **Scene diagrams AND pages are GENERATED** by `scripts/invisible_engine/build.py`
  (CI `--check`): SVGs from `scenes/moduleNN.py`, `invisible-engine/*.html` from
  `pages.py` + `content/mNN.py`; PNGs by `render.mjs`. Never hand-edit an SVG or a lesson
  page. Look at every changed PNG before committing. Demo facts for D and E live once,
  in `invisible-engine/demos/*.json`.
- **Every scene has a phone-vertical twin** (`scenes/vmoduleNN.py` → `invisible-engine/scenes/v/`,
  shown on phones). `check.py` fails unless the twin has exactly the landscape scene's words,
  frames, title and desc — change a scene's wording in both files. `render.mjs --lint` (and
  `--v --lint`) lists overlapping, clipped or too-small text.
- Every scene: five levels (A–E), frame captions matching the SVG, a text alternative,
  an accuracy check and sources (`invisible-engine/tests/check.py`). Arrow colours keep
  their meanings (energy, signal, plaintext, crypto, admin, hazard, boundary).
- Never fuse energy, signal, data and a security promise into one arrow; label
  unverified numbers illustrative; no fraud, relay or stalking instructions; nothing
  quantum is described as already broken.

## Health Intelligence Lab (`/health-lab/`) and its design interview

Read **`docs/HEALTH-INTELLIGENCE-LAB.md`** before touching `health-lab/`, `healthlab/`,
`interview.app/design/the-health-intelligence-problem.html` (Nº 43) or
`the-private-health-lab-problem.html` (Nº 44).

- **Synthetic data only**: five seeded personas in native source formats; no upload.
- **My Private Health Lab (`/health-lab/private/`) never transmits a file**: Web Worker, in memory,
  strict CSP, no pixel/fonts/`ps-platform.js`; `health-lab/tests/browser.mjs` proves zero requests.
  The public site refuses files without the `PADDYSPEAKS-SYNTHETIC-DATA` marker (real files only on
  localhost `?allow-real=1`) until the Nº 44 readiness gate (`#gate`) is met. `engine.js` mirrors the
  Python via `meta.json` `import_spec` (parity test `engine.mjs`); change rules in Python.
- Never invent an Apple service or imply a browser reads HealthKit; never promise anonymity; the
  cohort suppression size (100) is a product setting, not a legal threshold.
- **Never type a number.** `python3 -m healthlab.build` computes everything into `health-lab/data/`
  (CI `--check`); the JS formats and filters. Only the goal projection and the economics simulator
  compute in the browser, on the visitor's own assumptions (`health-lab/econ.js`, tested).
- The design pages are GENERATED by `python3 -m healthlab.design` from `healthlab/design/page.html`,
  `healthlab/sql/*.sql` and `exercises.out` (captured by `healthlab/sql/verify.sh --write` on PostgreSQL),
  and from `healthlab/design/private-lab.html` with code excerpts of `engine.js`/`ingest.py`.
  Never edit a page directly.
- No health score; "insufficient evidence" is an answer; thresholds carry their basis; conditions
  are never inferred; cohorts are labelled illustrative; no diagnosis, prediction, medication advice
  or safety certification (refused and tested); every explained number grounded in a fact; Provider
  Connect is simulated and "not monitored"; economics never assumes savings; never "HIPAA-compliant".

## Living Maps (`/living-maps/`) and the Living Map Interview

Read **`docs/LIVING-MAPS.md`** before touching `living-maps/`, `scripts/living_maps/` or
`interview.app/design/design-beyond-the-obvious.html` (now the Living Map Interview).
`/living-maps/` is the landing page, `/living-maps/app/` the Global Possibility System (a map
that becomes intelligent through conversation, on the real Las Vegas Strip), and
`/living-maps/lumen-bay/` the earlier fictional-district prototype the interview is built on.
Since the Spatial Intelligence edition (2026-12-03) the app is four views on one journey —
World (3D OSM), Spatial (`spatial.js`), Experience (a sheet) and Companion (voice) — plus the
keynote (`keynote.js`, `#keynote`), which runs on the engine and its own state.

- **Real places, no invented claims about them.** Places are OpenStreetMap features (or marked
  `inside` a venue OSM does not subdivide); the journey is the author's trip, labelled
  reconstructed; reviews and Live Pulse reports are labelled simulated samples, never negative
  about a real business and never presented as Yelp, Waze or any other service's. Closures and
  outages enter only as labelled simulated events. No venue hours or prices; no invented indoor
  routes or boarding points; no adoption, revenue or performance claims.
- **Fares are published facts with a source and a date; times are estimates.** Keep them apart.
- **All judgement is in `living-maps/app/engine.js`**; `app.js` and `map.js` only draw. Nothing
  changes the plan without the visitor's approval. Guardrails (Validate Content):
  `node living-maps/app/tests/engine.mjs`, `node living-maps/lumen-bay/tests/engine.mjs`,
  `node scripts/living_maps/hero.mjs --check`. The browser suite
  `node living-maps/app/tests/browser.mjs` proves the 18 acceptance criteria and SI-1…6 in
  Chromium — run it after any app change.
- **Motion is simulated** (`motion.js`): route playback is a sped-up replay of the plan's estimates
  that never changes the clock, plan or location; city motion is illustrative (never traffic or
  crowd data). Never call either real-time or live; SI-6 proves it.
- **Simulated stays labelled.** The 3D world is never called photorealistic; the street view is
  “simulated”; camera anchors are “approximate” (bearing only, no tracking); the camera opens
  only on the visitor's press and nothing is recorded; every image is captioned illustrative
  (AI-generated) and a place without one says “No image held”. Never let a page imply a live
  feed; the map may start a conversation, but it only ever proposes.
- No real location or personal data without an explicit action; storage keys
  (`ps-lm-session`, `ps-lm-memory`, `ps-lm-theme`) are registered in `state-keys.json`. A
  Gen AI adapter, if ever added, is provider-agnostic and server-side: never a key in the page.
- `living-maps/hero.svg` is GENERATED (`scripts/living_maps/hero.mjs`); the landing page gets
  the shared header and footer from `build.py chrome`. Lumen Bay keeps its own rules (fictional
  data only; dish reviews; crowd reports that expire and need a second person) and its
  screenshots come from `node scripts/living_maps/shots.mjs` — re-check the interview's claims.
- The pages link their own files with `?v=<hash>` (`LOCAL` in `assets.py`): run `build.py all`
  after changing any of them. Never probe a new URL before its Pages deploy is green; the edge
  caches 404s for hours.

## Apple Watch health guide (`articles/your-apple-watch-knows-more-about-your-health.html`)

Read **`docs/APPLE-WATCH-HEALTH-GUIDE.md`** before touching the guide or
`articles/apple-watch-health/`. A three-depth field guide (everyone · data-minded ·
clinically curious) with a companion reference, a clinician template and tested scripts.

- The synthetic audit, charts, the 1,000-person example, the sample script output and the
  embedded AI prompt are GENERATED by `python3 scripts/apple_watch_health/build.py`
  (CI `--check`); `scripts/apple_watch_health/test_scripts.py` tests the scripts, prompt
  and template. The prompt's single source is `health-analyst-prompt.txt`.
- The watch measures neither blood pressure nor glucose; no diagnosis, no medication
  advice; absent data is "not assessed", never "normal"; synthetic data always labelled.
- Mock-up images are captioned "not a real Apple screen; every value is invented".
  Feature status is dated: re-check it on every edit. American English.

## DE Interview Handbook (`articles/data-engineering-interview-prep.html`)

The Senior/L5 handbook is edited **directly** — the article is the source of truth.
Audit, change log and rationale: **`docs/DE-L5-HANDBOOK-AUDIT.md`** and
**`docs/DE-L5-HANDBOOK-CHANGES.md`**.

- **Never run `scripts/combine_interview.py`** (retired; it rebuilds from the stale
  `interview/html/` sources and would delete Parts 10–20).
- After editing, run `python scripts/handbook_build.py` (regenerates contents, section
  numbering, per-part time estimates and prev/next — idempotent) then
  `python scripts/check_handbook.py` (also in Validate Content).
- Component CSS lives in `scripts/handbook/handbook.css` and is inlined by the build.
- Never rename or delete an existing `id` — they are deep-link targets. Merge with a
  `<span id="old-id"></span>` anchor instead. Visible numbers may change; ids may not.
- Every technical part ends with an L5 Interview Card (eleven sections, fixed order);
  every code block carries an Engine / Dialect / Executable label.
- Never call a scenario "real", "verbatim", or attribute questions to named companies.
  Vendor defaults and prices are labelled as such, with "check current docs".

## CRITICAL: Do NOT regenerate index.html

The homepage (`index.html`) is **hand-crafted**. Since 2026-09-27 it is
**radically sparse** (`docs/HOMEPAGE-MAP-REDESIGN.md` §12): hero (one painting,
no wordmark — the header has it — the h1 "Ideas for a more thoughtful and
compassionate world.", "Explore ↓") → **five ways in** as typeset rows (Read · Learn ·
Prepare · Find · Explore — the centrepiece) → **one** featured story → three
registry-stamped numbers that prove the depth → a search field with About /
Mentoring / Contact under it → footer. That is the whole page. Nothing else
goes on it: no article grids, no product modules, no gateways for Technology,
Philosophy, Sacred, Prepare or Experiments — those are reached through the
five rows, the header and the footer. Before adding anything ask: "if I
remove this, does a visitor understand PaddySpeaks less?" If not, leave it out.

**One image on the whole page**: Paddy's sunrise painting in the hero. The
featured story carries its own artwork; nothing else has a picture. No cards,
no buttons (the hero's "Explore ↓" and the search field are links and a
field), no illustrations, no icons in the five rows.

Its styles live in `lib/ps-home.css` (homepage only, scoped to `body.ps-home`)
and its behaviour in `lib/ps-home.js`. Do not restyle it through `style.css`,
which ~190 other pages share. **The homepage does not link `style.css`** (135 KB,
render-blocking, 5% used): it links `lib/ps-home-base.css`, which
`build.py homecss` GENERATES from style.css through a selector allowlist in
`scripts/platform_build/homecss.py` — never edit the slice; if the homepage
needs another style.css rule, add its selector to the allowlist. The hero
painting is encoded by `python3 scripts/hero_images.py` (Pillow; AVIF + WebP,
desktop sizes plus a pre-cropped phone band) — re-run it when
`images/hero image.png` changes. The `<head>` carries a small script that
forwards old links (`/#archive`, `/#sacred-texts`, `/#data-lab`,
`index.html#technology` …, ~140 pages use them) to their new pages — keep it.

**NEVER run `generate_index.py`** (now deleted) or any script that overwrites `index.html`.

## The library pages: /articles/, /sacred/, /explore/

Rendered by `pages.py` from `content/pages/articles.html`, `sacred.html` and
`explore.html` (styles `lib/ps-library.css`, scoped to `body.ps-library`;
behaviour `lib/ps-articles.js` and `lib/ps-sacred.js`). Edit the sources,
never the output.

- **The archive of every essay is `content/pages/articles.html`.** Its deck
  cards keep the shape `<a href="/articles/…" class="deck-card" data-category="…">`
  (registry.py reads it; CI fails if the deck and `article_metadata.json`
  disagree). Filter counts there are `{{stat:deck.*}}` tokens — never typed.
- The sacred-text views (mandala / timeline / cards) and their data are in
  `lib/ps-sacred.js`; the text list itself is `data/platform/catalog.json`.

## Résumé (`/resume.html` and the downloads)

Read **`docs/RESUME.md`** before touching `resume.html` or any `Paddy_Iyer_Resume*`
file. The downloadable PDF/DOCX/HTML are GENERATED from `scripts/resume/content.py`
by `python3 scripts/resume/build.py` (CI `--check`); `resume.html` is hand-crafted and
must say the same things. Claims come only from Paddy's own résumés; no employer's
internal program names; no dollar estimates of other people's time; counts never typed.

## About page and the shared header

`about.html` is GENERATED from **`content/pages/about.html`** by
`python3 scripts/platform_build/build.py pages` — edit the source, never the
output (CI fails if it is stale). Its audit, decisions and the facts still
awaiting Paddy's confirmation are in **`docs/ABOUT-PAGE-AUDIT.md`**. Career
facts come from the Resume, counts from `{{stat:…}}` tokens.

The homepage, About and every `pages.py` page share ONE header — a single
sticky row: wordmark · Read · Prepare · Sacred · Explore · Mentoring · About ·
a search field (the owner's design, 2026-09-26, with Mentoring restored at
the owner's request on 2026-09-27). Markup in `index.html` (by hand) and
`nav_html()` / `footer_html()` in `pages.py` (must agree), styles in
`lib/ps-chrome.css` (scoped to `body.ps-chrome`), sticky state and the phone
layout in `lib/ps-nav.js`. Do not fork the navigation. **Never remove or
demote an item the owner asked for (Mentoring was once dropped by a redesign
and had to be restored) — ask first.** JobSignal and the Atlas are reached
from the Prepare gateway, `/explore/`, search and the footer. The footer (the
owner's spec, 2026-09-27) is one primary row that mirrors the header, then ONE
quiet utility row (JobSignal · Atlas · Resume · Visual Résumé · Testimonials ·
Contact · Privacy · Terms · Disclaimer · Copyright); no link appears twice in it. Hand-crafted pages
that are not rendered by `pages.py` (today `resume.html` and
`visual-resume.html`) get the same header and footer written between
`<!-- ps:header -->` / `<!-- ps:footer -->` markers by `build.py chrome` —
never edit inside the markers; add a page to `FILES` in
`scripts/platform_build/chrome.py` (and `assets.py`) to adopt the header.

Links to `style.css` and `lib/ps-*.css|js` in `index.html` and every
`pages.py` page carry `?v=<content hash>` (`build.py assets`), so new HTML
never meets a cached old stylesheet. After editing any of those files run
`python3 scripts/platform_build/build.py all`; `build.py check` fails on a
stale version. Scripts that look each other up must match with `*=`, not `$=`.

## Adding a New Article

1. Create the HTML file in `articles/` using an existing article as template
2. Add metadata to `article_metadata.json` (newest article first)
3. Add a `deck-card` entry at the top of the `deck-grid` in
   `content/pages/articles.html` (root-relative `href="/articles/…"`,
   `src="/images/…"`)
4. Optionally make it the homepage's one featured story: replace the
   `<article class="ps-feature">` block in `index.html` (title, one line,
   reading time, its own artwork in `images/home/`). One story only — never a
   list or a grid.
5. Add a `<url>` entry to `sitemap.xml`
6. Run `python3 scripts/platform_build/build.py all`. This is NOT an index
   generator: it renders `/articles/`, restamps the filter counts and other
   `data-ps-stat` numbers, and refreshes the search index, feeds and graph.
   CI (`build.py check`) fails if the deck and `article_metadata.json` disagree.
7. Run NO index generation scripts

## Public statistics: never type a number

Every public count comes from `data/site-registry.json`, which is derived
from the content (see **`docs/PLATFORM-DATA.md`**). Put numbers in pages as
`<span data-ps-stat="interview.questions">1527</span>` and let
`build.py stamp` keep them true. The catalog of what exists
(`data/platform/catalog.json`) is hand-authored and holds no counts.

## Sitemap

`sitemap.xml` is hand-maintained — add and remove `<url>` entries by hand, as
above. The one thing that is automated is the `<lastmod>` date, which otherwise
goes stale the moment a page is edited:

```
python .github/scripts/refresh_sitemap_lastmod.py          # report stale dates
python .github/scripts/refresh_sitemap_lastmod.py --write  # set them from git
```

It rewrites `<lastmod>` values only — URLs, order, `<priority>`, `<changefreq>`
and whitespace are untouched — so the diff is dates and nothing else. It needs
full git history: the web container clones shallow, which once made it want to
re-date 700 pages, so it now refuses on a shallow clone (`git fetch --unshallow
origin` first). `python3 .github/scripts/check_sitemap.py` (in Validate Content)
fails when a sitemap URL is missing, noindex, a redirect, robots-blocked, listed
twice or not its own canonical, and warns about orphan pages and stale dates. Worth
running before any push that changes published pages: Google uses `lastmod` as a
recrawl hint and learns to ignore a feed whose dates are reliably wrong.

## Site Structure

- `jobs/` — JobSignal: static pages + the board data the pipeline commits
- `jobsignal/` — JobSignal ingestion pipeline (Python, stdlib only)
- `interviewintel/` — Interview Intelligence discovery pipeline + its ledger and review decisions
- `articles/` — Blog post HTML files (self-contained)
- `article_metadata.json` — Article metadata (title, date, category, slug, hero_image, read_time)
- `index.html` — Hand-crafted homepage (DO NOT auto-generate)
- `style.css` — Global styles with CSS variables
- `images/articles/<slug>/` — Per-article hero images
- Sacred text apps each have their own directory (e.g., `bhagavad-gita/`, `vishnu-sahasranama/`)

## Article HTML Template

Use existing articles as reference. Key elements:
- Full HTML5 with SEO meta tags (Open Graph, Twitter Card, Schema.org)
- Linked to `../style.css`
- Visual essay elements: `.lesson-card`, `.shloka`, `.callout`, `.manifesto-statement`, `.domain-header`, `.versus-grid`, `.feature-grid`, `.phase-timeline`, `.pull-quote-divider`, `.ornament-divider`, `.manifesto-list`

## Categories

- `philosophy` — Spiritual, sacred texts, Vedanta
- `technology` — Data, software, enterprise
- `ai` — Artificial intelligence
- `personality` — Personality development: leadership, boundaries, self-worth

Adding a category means touching these places: `KNOWN_CATEGORIES` in
`.github/scripts/validate_content.py`; `article_categories` in
`data/platform/catalog.json` (the registry and filter counts read it);
`CAT_LABEL` in `scripts/platform_build/search_index.py`; the deck filter button
in `content/pages/articles.html` (with a `{{stat:deck.<id>}}` count);
`FILTERS` in `lib/ps-articles.js`; and the legacy-hash map in the `<head>` of
`index.html`. Then run `python3 scripts/platform_build/build.py all`.

## Platform layer (read before touching nav, search, footers or counts)

`docs/PADDYSPEAKS-PLATFORM-IMPLEMENTATION.md` is the map. In short:
- Navigation is Read · Prepare · Sacred · Explore · Mentoring · About + a search field
  (`NAV` in `pages.py`; `index.html` by hand, same order). Journey ids are
  unchanged (`read`, `prepare`, `learn` = Sacred, `build` = Explore; `find` =
  JobSignal). **No URL moved**: old homepage anchors are forwarded.
- Search is `lib/ps-search.js` over `data/search/*.json` (built by
  `build.py search`). The homepage's old inline search engine was removed.
- `lib/ps-platform.js` (on ~280 pages) adds the legal footer row, a skip link
  where missing, and records "Continue" visits for pages with
  `<meta name="ps:continue">`. Nothing it does leaves the browser.
- Every browser-storage key must be listed in `data/platform/state-keys.json`.
