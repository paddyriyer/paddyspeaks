# Rakṣoghna Sūktam — study edition

`/rakshoghna-suktam/`: the two Ṛgvedic hymns to Agni Rakṣohan, RV 4.4 (15 mantras) and RV 10.87 (25), complete.
Built 2026-12-25 from the owner's brief. The public account of sources, licences, verification and open questions
is the [references page](../rakshoghna-suktam/references.html); this file is for whoever edits it.

## Files

| Path | What | Edited by |
| --- | --- | --- |
| `edition/text.json`, `edition/witnesses/*.json` | Saṃhitā, pada-pāṭha, Zurich morphology, commentaries, parallels, TS 1.2.14, collation | `import.py --src DIR` only |
| `edition/analysis/rv-4-4.txt`, `rv-10-87.txt` | One record per mantra; the format is at the top of `scripts/rakshoghna/model.py` | hand |
| `edition/pages/*.txt` | Introduction, why we chant, deeper meaning, parallels, references and the seven essays | hand |
| `edition/glossary.txt`, `rituals.txt` | Key terms; the ritual table | hand |
| `edition/refs.txt` → `refs.json` | Compared passages: we write id, link and translation; `import_refs.py` cuts the Sanskrit | hand → script |
| `edition/evidence.txt` → `evidence.json` | Ritual and lexical quotations; `find_evidence.py` stops if one is in no source | hand → script |
| `edition/morph-overrides.json`, `corrections.json` | Logged corrections to the grammar; every witness difference, classified | hand |
| `*.html`, `edition/mantras.json`, `edition/search.json` | GENERATED | `build.py` |
| `edition/edition.css`, `edition/reader.js` | Style and reader; rebuild after a change (`?v=` hash) | hand |

`DIR` holds clones of `vishvAsa/vedAH_Rk` (as `Rk`), `vishvAsa/vedAH_yajuH` (as `yajuH`), `cceh/c-salt_vedaweb_tei`
(as `tei`) and saved Wikisource pages (`w2/`). CI needs none of them.

## Commands

```
python3 scripts/rakshoghna/check.py          # prove the edition
python3 scripts/rakshoghna/build.py          # write the pages (--check in CI)
python3 scripts/platform_build/build.py all  # then refresh search, counts and API
node scripts/rakshoghna/browser_test.mjs     # reader behaviour, desktop and phone (Playwright)
```

## Page markup (`edition/pages/*.txt`)

`## Title {#id}`; `:::primary|traditional|scholarly|contemplation … :::` for a labelled box; `{{ev:id}}`,
`{{ref:RV 1.1.1}}`, `{{fig:name}}`; `RV 4.4.5` links itself. A page opens with `key: value` lines, then `---`.

## Rules

- IAST, grammar labels, sandhi and every count are derived. Nothing Sanskrit from a source is typed.
- `check.py` scans for claims we do not make (cures, frequencies, guaranteed benefits, scholarly review).
- Anchors `#mantra-N`, `#g-…` and page names never change.
- The model is not tied to these hymns: another sūkta needs a `text.json` entry, an analysis file and a `HY` entry
  in `build.py`.

## Not done

- Review by a Vedic scholar. The list for the reviewer is generated on the references page (`#review`, `#open`).
- `analytics/worker/worker.js` and `analytics/lib/classify.js` do not classify the new path; the Worker deploys on
  merge, so that belongs in its own PR (`docs/CHANGE-SAFETY.md`).
- Tamil script, and embedded audio: no validated conversion, and no confirmed permission.
