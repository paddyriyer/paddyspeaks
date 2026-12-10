// node scripts/resume/visual.mjs  — render scripts/resume/visual.html to images/paddy-visual-resume.png
// (2206 × 2852, twice the 1103 × 1426 design so text stays sharp), then encode the WebP with Pillow.
// Needs Playwright (NODE_PATH=$(npm root -g)) and network access to Google Fonts.
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import path from 'node:path';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const png = path.join(root, 'images/paddy-visual-resume.png');
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1103, height: 1426 }, deviceScaleFactor: 2 });
await p.goto(pathToFileURL(path.join(here, 'visual.html')).href, { waitUntil: 'networkidle' });
await p.evaluate(() => document.fonts.ready);
const loaded = await p.evaluate(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family));
for (const fam of ['Playfair Display', 'Source Serif 4', 'IBM Plex Mono', 'Caveat'])
  if (!loaded.includes(fam)) { console.error(`font not loaded: ${fam} (network?)`); process.exit(1); }
await p.screenshot({ path: png, clip: { x: 0, y: 0, width: 1103, height: 1426 } });
await b.close();
execFileSync('python3', ['-c', `
from PIL import Image
im = Image.open(${JSON.stringify(png)}).convert('RGB')
im.save(${JSON.stringify(png)}, optimize=True)
im.save(${JSON.stringify(png.replace('.png', '.webp'))}, quality=86, method=6)
print('wrote', im.size)
`], { stdio: 'inherit' });
