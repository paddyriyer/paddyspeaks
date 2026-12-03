// Render the ten visuals in slides.html into
//   images/interview/design-beyond-the-obvious/visual-NN.jpg        (1920x1080, 16:9, full size)
//   images/interview/design-beyond-the-obvious/visual-NN-{1600,800}.webp  (the page)
//   images/interview/design-beyond-the-obvious/share-card.jpg       (1200x630)
// Needs Playwright (preinstalled in the cloud container), Pillow, and network
// access to Google Fonts (local fallbacks keep it legible without).
// Usage: node scripts/design_beyond_the_obvious/render.mjs [N ...]
// Look at every rendered visual before committing.
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import os from 'node:os';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..', '..');
const src = 'file://' + path.join(here, 'slides.html');
const out = path.join(root, 'images/interview/design-beyond-the-obvious');
const only = process.argv.slice(2).map(Number).filter(Boolean);
const which = only.length ? only : [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
fs.mkdirSync(out, { recursive: true });
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dbo-'));

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
await page.goto(src, { waitUntil: 'networkidle' }).catch(() => page.goto(src, { waitUntil: 'load' }));
await page.evaluate(() => document.fonts.ready);
for (const i of which) {
  await page.locator(`#s${i}`).screenshot({ path: path.join(tmp, `visual-${String(i).padStart(2, '0')}.png`) });
}
await browser.close();

execFileSync('python3', ['-I', '-c', `
import sys, os
from PIL import Image
t, d = sys.argv[1], sys.argv[2]
for f in sorted(os.listdir(t)):
    n = f[:-4]
    im = Image.open(os.path.join(t, f)).convert("RGB")
    im.save(os.path.join(d, n + ".jpg"), "JPEG", quality=90, subsampling=0, optimize=True)
    for w in (1600, 800):
        im.resize((w, round(w * im.height / im.width)), Image.LANCZOS).save(os.path.join(d, f"{n}-{w}.webp"), "WEBP", quality=86, method=6)
    if n == "visual-01":
        im.resize((1200, 675), Image.LANCZOS).crop((0, 22, 1200, 652)).save(os.path.join(d, "share-card.jpg"), "JPEG", quality=88, optimize=True)
`, tmp, out]);
fs.rmSync(tmp, { recursive: true, force: true });
console.log(`rendered ${which.length} visual(s) into ${path.relative(root, out)}`);
