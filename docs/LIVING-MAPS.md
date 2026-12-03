# Living Maps (`/living-maps/`) and the Living Map Interview

A working prototype of a reimagined map (2026-12-03), and the design interview built on it
(`interview.app/design/design-beyond-the-obvious.html`, URL kept from the earlier
“Design Beyond the Obvious” page, which it replaced at the owner's request: “stay focussed on
the map app … the food I had, live reviews like Yelp inside the map, crowdsourcing like Waze
but much more”).

## What it is

One static page, three classic scripts (no modules, no build, no storage, no network):

| File | Role |
|---|---|
| `living-maps/data.js` | `LM_DATA`: the fictional district of Lumen Bay — street graph, 20 places, 11 dishes, 20 reviews, 7 crowd reports, report types and lifetimes, the visitor's taste history, the trip (show “Tide” at 7:30 pm, now 3:45 pm). |
| `living-maps/engine.js` | `LM`: ALL judgement. Parser, planner, routing, review scoring, crowd-report state, taste memory, nudges. Pure functions; loadable in node. |
| `living-maps/app.js` | DOM only: map drawing, tabs (Ask / Live / Taste / Why), place sheet, Go mode, report form. It formats what the engine decides. |
| `living-maps/app.css`, `index.html` | Layout; desktop panel + map, phone map-over-panel. |
| `living-maps/tests/engine.mjs` | The guardrail (in Validate Content). |
| `scripts/living_maps/shots.mjs` | Screenshots for the share card and the interview page → `images/living-maps/`. Re-run after any visible change and look at every image. |

## The rules

- **Fictional data only.** Lumen Bay, every venue, dish, review, report and moment are invented.
  Never put a real venue in the data: real places must not carry invented reviews or reports.
  The idea's origin (a mousse in a jar and bread with whipped ricotta on a resort boulevard) is
  described, never named, inside the app.
- **Judgement lives in `engine.js`.** The app never scores, ranks or decides.
- **Reviews are about dishes.** Weight = (verified visit ? 1 : 0.3) × 0.5^(age / 3 days); a
  separate last-three-hours score. Ranking uses a Bayesian average (prior 3.5, weight 1) so a
  single glowing review cannot outrank a deep record; the displayed score is the plain average.
- **Crowd reports expire** on their type's clock (queue 30 min … lift/closed 4 h) and need two
  confirmations (and confirms ≥ 2 × denies) before plans rely on them; unconfirmed reports only
  nudge the score and are drawn dashed. A confirmed “closed” removes the place; a lift report
  removes step-free.
- **Sponsored places are labelled and hideable**; paying never changes a rating or a plan's rank.
- **Taste memory**: every item can be forgotten; sold-out and already-had dishes are not
  suggested; a rating is shared as a review only when the visitor ticks Share.
- **Speak first** is opt-in, one nudge per moment, only for a matching, reachable moment.
- No AI model, no location, no browser storage. The page text says “Nothing you type is sent
  anywhere” (do not write “no tracking/analytics”: the pixel is on the page; `checks.py` bans it).

## Caching

`living-maps/index.html` links its files with `?v=<content hash>`, and the interview page its
`/images/living-maps/` figures, written by `python3 scripts/platform_build/build.py assets`
(`LOCAL` in `assets.py`); `build.py check` fails when one is stale. After editing any app file
or re-rendering a screenshot, run `build.py all`. Never request a new URL before its Pages
deploy finishes: the edge caches the 404 for hours (`docs/INCIDENTS.md`, 2026-12-03).

## Deep links

`?q=<request>` asks; `?t=<minutes since midnight>` sets the clock; `?place=<id>` opens a place;
`#live`, `#taste`, `#why` open a tab.

## The interview page

Hand-written on `whiteboard.css`. Sections: prompt and clarifying questions; the product (five
screenshots, each with “the question it raises”); traffic vs experience reports and the
prototype's report lifetimes; questions by role (PM, UX, analyst, DS/ML, DE, architect, trust
and safety, executive) with what a strong answer covers; five deep dives (weak vs strong); the
tap-to-plan flow and an illustrative schema; questions to ask the interviewer; a sample round;
a rubric; a 45-minute drill; sources (FTC 16 CFR Part 465; Directive (EU) 2019/2161 — re-check
on edit). Questions are written for practice, never attributed to a company. When the engine's
behaviour changes, re-check every claim on the page against it (the lifetimes table, the
review weights, Fig. 2's ranking).

## Run

```
node living-maps/tests/engine.mjs
node scripts/living_maps/shots.mjs
```
