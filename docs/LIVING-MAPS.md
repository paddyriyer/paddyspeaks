# Living Maps (`/living-maps/`) — Spatial Intelligence

> You mapped the world. Can you map my curiosity?
> One map. One conversation. A million possibilities.

A working product prototype (2026-12-03): **a map that becomes intelligent through
conversation**, not a chatbot with a map behind it. It runs on the real Las Vegas Strip
(OpenStreetMap), replays the author's trip as a guided journey of 56 interactions, and lets a
visitor explore freely. It is labelled everywhere as an *interactive product prototype with
simulated data*.

**Spatial Intelligence edition (2026-12-03).** The app was redesigned around the world, not
panels: a full-bleed dusk 3D world (OpenStreetMap building heights through OpenFreeMap tiles,
extruded by MapLibre — *not* photorealistic, and it says so), translucent glass chrome, cyan for
what is approved, amber for what is proposed, coral for safety. Four views share one journey:

| View | What it is | Honest limits (shown on screen) |
|---|---|---|
| **World** | The 3D map: aerial framing, street-level flights, routes compared (plan cyan, proposal amber dashed, options slate) | Buildings from OSM heights; flat offline; SVG without WebGL |
| **Spatial** | `spatial.js`: anchors for navigation, discovery, safety and community at their real bearing and distance from the set location (`LMX.anchors`). *Street* = the 3D map at eye height (simulated); *Camera* = `getUserMedia` only after “Use camera”, anchors by bearing + compass; *Compass* = no 3D map | “Simulated street view” / “approximate anchors, no spatial tracking”; nothing recorded |
| **Experience** | A place as a sheet: hero image (labelled illustrative), the dish, diet tags, prices only when verified, sample reviews (labelled), visit length (assumed), fit before the next commitment, Live Pulse here | “No image held” rather than an invented one; hours and prices not held |
| **Companion** | Voice first: one sentence, a large mic (browser speech recognition, noted), three large replies, “Speak replies aloud”, *I'm driving* = audio only + Navigate mode | “Look up to cross”; no cards while driving |

Chrome is minimal: identity, status (clock + place), the next commitment (leave-by, slack, est.),
the Curiosity Mode, the view switcher, a ⋯ menu, and the **conversation ribbon** (the last thing
said, contextual replies, voice and text; tap it for the transcript). Everything else opens in
**one contextual sheet**: a bottom sheet on a phone, a planning panel on a wide screen. The map
also **starts** conversations (`LMX.nudge`: “An architectural experience nearby may fit your
interests…”, held in Navigate / Do not disturb), answers **“Will I still make my 9 PM show?”**
(backward from the arrival target, with an uncertainty band from `travelBand`), and turns a
confirmed queue report into a proposed **swap** (`swapFor`). The **journey model** (`LMX.model`)
gathers fifteen factors with their sources; weather is “Not connected”, and diet is private.

**Motion** (`motion.js`, 2026-12-06), always labelled simulated and never called real-time:

- **Playback.** *▶ Play your plan* (above the ribbon, in *Your journey*, and on every option in
  *Getting around*) sends a traveller along the route: a walking figure with moving legs, the
  Deuce, a car, a train, a schematic drive for the road trip. A bright trail follows it, with a
  playback clock (≈, from the plan's own estimates; “time not modelled” where the plan holds
  none, e.g. the schematic BART/Caltrain legs). Waits and stops are skipped through and say so.
  Controls: pause, 1× / 2× / 4×, follow (a drag stops following), close. In **Spatial** the
  camera walks the route at eye height and the anchor distances count down from the
  traveller's position. **Playback changes nothing**: not the clock, the plan or the set
  location (SI-6 checks it). It plays the route being compared, else the approved plan to the
  next commitment, else the proposed plan (labelled “not approved”), else the road trip.
- **City motion.** Illustrative headlights and tail lights on the roads around the Strip
  (right-hand traffic), people on the footways and the monorail, moving along the bundled OSM
  geometry. The counts and speeds are invented for the picture: it is not traffic or crowd data,
  and the truth line says “City motion: illustrative, not traffic data”. Off in Settings, off
  under reduced motion, off without WebGL.
- **The proposal marches**: its amber dashes move, so a proposed route never reads as approved.
- Under `prefers-reduced-motion` nothing animates: playback becomes **Next leg**, a step at a time.

The **keynote** (`app/#keynote`, `keynote.js`) is twelve scenes on the real engine and its own
state (the visitor's journey is restored on exit): street level at the Excalibur → “exceptional
coffee, not another chain” → the espresso → passes already paid for (then the Deuce ride, played back) → a community report
proposes the Fountains → the map asks about architecture → “Will I still make my 9 PM show?” →
Amalfi's bread → back to TI (played back at eye level) → the airport → SFO to Sunnyvale → the brand statement. Each scene
is the previous scenes' requests replayed through `LMX`, so any scene can be jumped to; nothing
on screen is typed as a result.

Three things live under `/living-maps/`:

| URL | What | Source |
|---|---|---|
| `/living-maps/` | Landing page: hero, the panorama, Launch Experience, Watch the Keynote, four ways in, the four views, what is real and what is not, the brand statement | `living-maps/index.html` (hand-written; shared header/footer by `build.py chrome`), `landing.css`, `hero.svg` (GENERATED) |
| `/living-maps/app/` | The application | `living-maps/app/` |
| `/living-maps/lumen-bay/` | The earlier prototype (fictional district Lumen Bay: dish reviews, expiring crowd reports, taste memory). Kept working; the Living Map Interview is built on it | `living-maps/lumen-bay/` (moved, unchanged apart from paths) |

The Explore page (`content/pages/explore.html`) carries the flagship card (styles
`.ps-flagship` in `lib/ps-library.css`); the essay `articles/you-mapped-the-world.html` links
both prototypes.

## The application

Classic scripts, no build, no framework, no modules (so `file://` works):

| File | Role |
|---|---|
| `app/data/geo.js` | GENERATED by `scripts/living_maps/geo.py` from OpenStreetMap: roads, footpaths, pedestrian bridges, buildings, water for the Strip. The walking graph and the offline map. |
| `app/data/places.js` | Real places, each naming its OSM feature (`osm`), or marked `inside` a larger venue OSM does not subdivide (we show the parent and say so), or `regional`. Optional `door` = a mapped entrance node. No reviews, hours or prices. |
| `app/data/experiences.js` | What happens at a place (a dish, a show). `src: 'author'` = the author's own trip, historical; reviews are SIMULATED SAMPLES; `img` = labelled AI reconstruction. |
| `app/data/transport.js` | Services, published fares (source URL, date read, what each applies to and not), and assumptions (speeds, waits) kept apart from facts. Unknowns are `null` with a reason. |
| `app/data/pulse.js` | Live Pulse report kinds (lifetime, effect) and seeded reports — all simulated samples, never negative about a real business. |
| `app/data/journey.js` | The guided journey: 8 chapters × 7 beats, the commitments (Amalfi 7:15, Mystère 9:00, conference days, flight), scenario events. |
| `app/engine.js` | `LMX`: ALL judgement. Intent rules, the recommender, Dijkstra on the OSM walking graph, transport options and fares, commitments and schedules, Live Pulse belief (expiry, confirmation, contradiction), the simulation clock and events, the trip summary. Pure: state in, state out; loads in node. |
| `app/map.js` | `LMMap`: draws, decides nothing. Three tiers (below); the dusk / day dressing, 3D extrusions, sky and light; `fit` (aerial), `street` (eye height), `project`, `rotate`. Places are HTML buttons in every tier; quiet places are dots until hovered. |
| `app/spatial.js` | `LMSpatial`: lays the engine's anchors over the street view, the camera or a compass horizon; owns the camera (only on press) and the compass listener. |
| `app/app.js` | DOM: one state object `S`; every change goes through `LMX.say` / `answer` / `act` / `nudge`, then `render()`. The four views, the ribbon, the proposal card and one sheet (Conversation, Experience, Live Pulse, Getting around, Your journey, Behind the Intelligence, Trip & business, Settings & memory, Guided journey, Simulate). `window.__lm` is the keynote's and the tests' handle, not a public API. |
| `app/motion.js` | `LMMotion`: playback (the traveller, its trail, its own clock, the follow camera) and city motion; the proposal's marching dashes. Draws only: it reads routes the app hands it and never changes state. |
| `app/keynote.js` | `LMKeynote`: the twelve-scene demonstration (above). |
| `app/data/imagery.js` | `LM_IMAGERY`: place images (src, size, alt, the “Illustrative image (AI-generated)” note, where it came from). |
| `app/vendor/` | MapLibre GL JS 5.24.1 (BSD-3, licence alongside). |
| `app/img/` | AI-reconstructed dish images (`espresso`, `mousse`) and `img/lib/` — the illustrative place library (below). All labelled wherever shown. |

### How a request becomes a plan

`request → intent (rules) → candidates → hard constraints → weighted ranking → proposal →
approval → updated journey`. Every request leaves a trace (`S.trace`), shown step by step in
*Behind the Intelligence*.

- **Hard constraints first**: a protected commitment at risk, step-free, walking tolerance,
  budget, diet and allergies (unknown is never “safe”), closures, visited places, rejected
  chains, detour willingness, time available. Excluded candidates are listed with the reason.
- **Then a weighted score**: relevance, quality, novelty, cost, effort, timeliness and data
  confidence; the weights are sliders in Settings.
- **Nothing changes the plan without approval.** A proposal is drawn amber-dashed above the plan, with its own card;
  Approve / Not this / Later / Why?. A transit delay proposes a switch, never imposes it.
- **Commitments** carry an arrival target (Mystère 9:00 → be at TI by 8:30); the *Next* pill and
  the timeline show leave-by and slack, always as estimates.
- **Live Pulse**: reports expire on their kind's clock, count at half weight until a second
  person confirms, and contradictions resolve by confirmation, then recency, and say so.
  Closures and outages enter only through the Simulate menu, labelled “Simulated event”.
- **Curiosity modes** (Navigate, Explore, Surprise me, Slow down, Optimize, Do not disturb):
  Navigate and Do not disturb hold non-essential notifications; essential ones (a commitment at
  risk) always show.
- **Memory**: learnings are proposed, then kept only when approved; each can be forgotten;
  settings persist only if the visitor picks “On this device”; a private session writes nothing.

### The map: three tiers, never blank

1. MapLibre + OpenFreeMap vector tiles, re-dressed (dusk by default; day from Settings), with 3D buildings from OSM `render_height`.
2. MapLibre + the bundled `LM_GEO` layer — tiles blocked or offline (`?offline=1` forces it).
3. SVG drawing of the same layer — no WebGL (`?svg=1` forces it).

The truth line at the bottom says which is showing. Deep links: `#guided`, `#free`, `#intelligence`,
`#chapter-A` … `#chapter-H`, `#keynote`, `#spatial`, `#companion`. The landing page forwards the old Lumen Bay links (`?q=`,
`?place=`, `?t=`, `#live`, `#taste`, `#ask`, `#about`, `#why`) to `/living-maps/lumen-bay/`.

## What genuinely works

- The conversation: free text and suggested replies through one intent engine; follow-ups keep
  context (“how far is it?”); unsupported requests are answered honestly.
- Recommendations with hard constraints, a transparent score and the full trace.
- Walking routes on the real OSM graph; bus, monorail, tram, rideshare and walking options with
  published fares, party size, passes already held and a visitor-entered rideshare quote.
- Commitments, the timeline, proposals with deltas (time, walking, fares, slack), approve/reject.
- Live Pulse: reports, expiry, confirmation, contradiction, votes, a report form that drops a
  map-linked contribution; the simulated clock, speeds and events.
- Curiosity modes; every setting changes behaviour (tested); memory, forget, clear, reset,
  private session.
- The 56-interaction guided journey to the trip summary (computed from the session) and the
  vision call; free exploration; *Behind the Intelligence*; *Trip & business*.
- Light and dark; desktop (rail · map · panel · collapsible timeline) and phone (full-screen
  map, bottom sheet, persistent *Next*); keyboard; reduced motion; voice input where the
  browser offers it, only when pressed.

- **Search on Google**: every real place (place view, and each recommendation card) carries a
  plain link to `google.com/search?q=…`, opened in a new tab with `noopener noreferrer`. The query
  is built by `LMX.searchQuery` from the place's own name (plus “Las Vegas” on the Strip, “RTC bus
  stop” for stops). Nothing is fetched from Google and no Google data enters the app; the place
  view says so. Live hours, menus, prices and reviews are Google's, not ours.

## What is simulated or reconstructed

- **Reconstructed**: the journey's order, times, party, bookings, sessions and conversations
  (real places, reconstructed events; not a record of the trip). Dish images (AI).
- **Simulated**: every review and Live Pulse report (none from Yelp, Waze, Google, Tripadvisor
  or any user); delays, closures and outages; bus/tram/monorail times (assumed speeds and
  waits, labelled “estimate”); the scenario clock; the visitor's location (set by tapping
  “I'm here” or saying “I'm at …” — the real location is never read).
- **Motion**: the playback (a sped-up replay of estimated legs, not a position) and city motion
  (illustrative lights, people and trains; not traffic or crowd data).
- **Business metrics** in *Trip & business* are computed from the session only; no adoption,
  revenue or performance figure is claimed.

## What would need external services

Live transit feeds (GTFS-realtime), real community reports with moderation, reviews from a
licensed provider, venue hours and availability, booking and payment, accounts and sync, a
language model behind a provider-agnostic server-side adapter (never a key in client code),
indoor maps for resorts, and real positioning with explicit consent.

## Not implemented

The language-model adapter (intent is deterministic rules; the Why view says so); the product
film (no MP4 exists — *Watch Product Film* opens a dialog that says so and offers the guided
journey); full-resolution dish images; indoor routes or boarding locations (never invented:
the app says “indoor paths are not modelled”); automatic label collision handling at low zoom.

## The rules

- **Real places carry no invented claims.** No seeded review or report is negative about a real
  business; no opening hours or prices are held for venues; closures happen only as labelled
  simulated events.
- **Never present a fictional report as a Yelp or Waze contribution.** Every report names its
  source: simulated sample, the author's historical visit, OSM, or “You”.
- **Fares are published facts with a source and a date; times are estimates.** Never mix them;
  re-check fares (`transport.js` `checked`) when editing.
- **No precise indoor routes or boarding locations.** Use a mapped `door` node or say “inside”.
- **Never invent adoption statistics, revenue or real-world improvements.**
- **All judgement in `engine.js`**; `app.js`, `map.js` and `motion.js` only draw.
- **Motion is simulated and says so.** Never call it real-time or live; playback never moves
  the journey's clock, plan or location; city motion never implies traffic or crowd data.
- **No real location or personal data without an explicit action.** Storage keys are registered
  in `data/platform/state-keys.json`: `ps-lm-session` (sessionStorage, the journey),
  `ps-lm-memory` (approved learnings; settings only if chosen), `ps-lm-theme`.
- Do not write “no tracking/analytics” on these pages: the site pixel is present
  (`checks.py` bans the phrase).

## Acceptance (the brief's 18 criteria, then Spatial Intelligence)

| # | Criterion | Engine (`app/tests/engine.mjs`, CI) | Browser (`app/tests/browser.mjs`) |
|---|---|---|---|
| 1 | Rejecting a chain café changes later recommendations | ✓ | ✓ |
| 2 | A follow-up keeps context | ✓ | ✓ |
| 3 | LINQ marked visited leaves discovery | ✓ (+3b: an unhad experience at a visited place) | ✓ |
| 4 | An existing bus pass updates incremental costs | ✓ | ✓ |
| 5 | Party size updates fare comparisons | ✓ | ✓ |
| 6 | Lower walking tolerance changes feasibility | ✓ | ✓ |
| 7 | A 9 pm show protects the arrival target | ✓ | ✓ |
| 8 | Accepting a detour changes route and timeline | ✓ | ✓ |
| 9 | Rejecting a detour preserves the plan | ✓ | ✓ |
| 10 | A transit delay triggers a revised recommendation | ✓ | ✓ |
| 11 | A sample review creates a map-linked contribution | ✓ | ✓ |
| 12 | Expired reports stop influencing recommendations | ✓ (+12b contradictions) | ✓ |
| 13 | Curiosity off suppresses non-essential notifications | ✓ | ✓ |
| 14 | Reset clears the journey | ✓ | ✓ (and a reload does not restore it) |
| 15 | Desktop and phone readable and usable | — | ✓ 1366 · 1024 · 390: no page scroll, controls named and in view, no text under 11 px, no page errors |
| 16 | Offline / failed map requests degrade | — | ✓ tiles blocked → tier 2; `?svg=1` → tier 3; the product still works |
| 17 | No unverified live claims as facts | ✓ (sources, fares, labels) | ✓ |
| — | Search on Google links (new tab, no request from the page) | ✓ (queries) | ✓ |
| 18 | Existing applications keep working | Lumen Bay engine test (CI) | ✓ Lumen Bay boots; old links forward; every `/living-maps/` link resolves |
| SI-1 | World, Spatial and Companion share one journey; simulated AR says so; the camera is never requested without a press; driving is audio only | “SI spatial anchors …” | ✓ HUD text, anchor distances, `getUserMedia` count 0, driving hides replies |
| SI-2 | The map starts a conversation; “Will I still make my 9 PM show?” weighs detour, dinner, transport and uncertainty; nothing changes until approved | “SI the map starts …”, “SI 'Will I still make …'” | ✓ via Simulate → The map notices something |
| SI-3 | A community report changes the route — as a proposal | “SI a confirmed queue report proposes a swap …” | ✓ amber proposal, then Swapped |
| SI-4 | Experience view and journey model; weather unknown; diet private | “SI the journey model …” | ✓ |
| SI-5 | The keynote runs on the engine, labels itself and restores the visitor's journey | — | ✓ all twelve scenes, no page errors |
| SI-6 | Playback and city motion are simulated, labelled and change nothing; reduced motion steps instead | — | ✓ playback HUD and truth line, the traveller moves, Spatial follows, state unchanged after, city motion off in Settings, reduced motion = no city motion + Next leg |

Accessibility: axe-core (WCAG 2 A/AA + best practice) on the Spatial Intelligence app — World,
Spatial, Companion, the keynote and every sheet, dusk and day, 1366 and 390 — reports no
violations (2026-12-03; the map canvas excluded; the playback panel and Getting around with
its Play buttons re-checked 2026-12-06, dusk and day, 1366 and 390). The landing and Explore pages report only
the shared site header's `region` notice, which every page with that header has.

## Images

- `hero.svg` is GENERATED by `node scripts/living_maps/hero.mjs` from `geo.js` and the engine's
  own routes (`--check` in CI). Change the data or the engine, re-run it.
- Dish images in `app/img/` are small AI reconstructions (no full-resolution source);
  their `src` is built in JS, so they are not `?v=`-hashed: give a changed image a new file name.
- **The place library** (`app/img/lib/`, registered in `app/data/imagery.js`) is cut from the
  AI-generated concept boards the owner uploaded (2026-12-03): `amalfi-bread-ricotta`,
  `caesars-forecourt`, `deuce-stop-gilleys`, `sfo-terminal`. They are small (≤ 578 px) and every
  one is captioned “Illustrative image (AI-generated)”. A place with no image shows “No image
  held”, never a stand-in.
- **Not done: the full premium library.** Generating it needs an image service; the Vercel AI
  Gateway call was refused (401: the MCP connection has no AI Gateway access) and Canva would
  only return previews. To finish it, grant that access or supply images, then for each slot
  below write a WebP (≥ 1600 px wide, ≤ 250 KB) into `app/img/lib/`, register it in
  `imagery.js` (or `experiences.js` for a dish) with its note, and look at every one before
  committing. Briefs — photographic, dusk or golden hour, restrained cyan/sapphire/amber,
  no logos, no recognisable people, never a real business's actual interior presented as such:
  macro dishes (rosemary bread with whipped ricotta; Eataly's chocolate mousse in a jar; an
  espresso with crema and a cornetto), the Excalibur at street level, the Strip at dusk from a
  pedestrian bridge, the Deuce double-decker at a Strip stop, the monorail, Caesars' forecourt,
  the Bellagio Conservatory's florals, the fountains at night, a show theatre's entrance, a
  conference hall foyer, LAS and SFO terminals.
- **Photorealistic 3D** (Google or Cesium photorealistic tiles) needs a licensed provider and a
  key behind a server; not connected. The map adapter (`map.js`) is where it would plug in.

## Caching

`living-maps/index.html`, `app/index.html` and `lumen-bay/index.html` link their own files with
`?v=<content hash>` (`LOCAL` in `scripts/platform_build/assets.py`). After editing any of their
files run `python3 scripts/platform_build/build.py all`; `build.py check` fails when stale.
Never request a new URL before its Pages deploy is green: the edge caches 404s for hours
(`docs/INCIDENTS.md`, 2026-12-03).

## The Living Map Interview

`interview.app/design/design-beyond-the-obvious.html` is built on **Lumen Bay**: its deep links
and screenshots (`scripts/living_maps/shots.mjs`, into `images/living-maps/`) point at
`/living-maps/lumen-bay/`. When Lumen Bay's engine changes, re-check every claim on the page
against it (report lifetimes, review weights, Fig. 2's ranking). Questions are for practice and
never attributed to a company.

## Run

```
node living-maps/app/tests/engine.mjs          # engine, 18 criteria + data rules (CI)
node living-maps/lumen-bay/tests/engine.mjs    # the earlier prototype (CI)
node scripts/living_maps/hero.mjs --check      # the panorama is current (CI)
node living-maps/app/tests/browser.mjs         # the page in Chromium, 18 + SI-1…5 (needs Playwright; not in CI)
node living-maps/app/tests/browser.mjs --shots DIR   # and save screenshots
python3 scripts/living_maps/geo.py --cache /tmp/lm-osm   # re-fetch the OSM layer (network)
```
