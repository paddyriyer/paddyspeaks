// Screenshots of the Living Maps prototype for its share card and for the design interview
// page (interview.app/design/design-beyond-the-obvious.html). Re-run after changing the app:
//   node scripts/living_maps/shots.mjs
// Writes images/living-maps/{share-card.jpg, NN-name-{1600,800}.webp}. Needs Playwright + Pillow.
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const app = 'file://' + path.join(root, 'living-maps', 'lumen-bay', 'index.html');
const out = path.join(root, 'images', 'living-maps');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'lm-'));
fs.mkdirSync(out, { recursive: true });

const q = s => '?q=' + encodeURIComponent(s);
const SHOTS = [
  // name, width, height, query/hash, optional action
  ['01-plan', 1600, 1000, q('Two hours. Music, then something sweet. Not much walking.')],
  ['02-dish-reviews', 1600, 1000, '?place=velluto'],
  ['03-live-reports', 1600, 1000, '#live'],
  ['04-taste-memory', 1600, 1000, '#taste'],
  ['05-moments', 1600, 1000, '?t=1005', async p => { await p.click('[data-layer=places]'); }],
  ['06-phone', 430, 932, q('More like the mousse I had yesterday')],
  ['share-card', 1200, 630, q('Two hours. Music, then something sweet. Not much walking.')],
];

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch();
for (const [name, w, h, query, act] of SHOTS) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: name === '06-phone' ? 2 : 1 });
  await page.goto(app + query, { waitUntil: 'networkidle' }).catch(() => {});
  await page.evaluate(() => document.fonts.ready);
  if (act) await act(page);
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(tmp, name + '.png') });
  await page.close();
}
await browser.close();

execFileSync('python3', ['-I', '-c', `
import sys, os
from PIL import Image
t, d = sys.argv[1], sys.argv[2]
for f in sorted(os.listdir(t)):
    n = f[:-4]; im = Image.open(os.path.join(t, f)).convert("RGB")
    if n == "share-card":
        im.save(os.path.join(d, "share-card.jpg"), "JPEG", quality=88, optimize=True); continue
    for w in ((1600, 800) if im.width >= 1600 else (860, 430)):
        im.resize((w, round(w * im.height / im.width)), Image.LANCZOS).save(os.path.join(d, f"{n}-{w}.webp"), "WEBP", quality=84, method=6)
`, tmp, out]);
fs.rmSync(tmp, { recursive: true, force: true });
console.log('wrote', fs.readdirSync(out).length, 'files to', path.relative(root, out));
