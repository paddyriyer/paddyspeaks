// node scripts/resume/pdf.mjs <in.html> <out.pdf>  — print an HTML file to a Letter PDF.
// Called by build.py. Needs Playwright (NODE_PATH=$(npm root -g) where it is installed globally).
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const [, , input, output] = process.argv;
const b = await chromium.launch();
const p = await b.newPage();
await p.route('**/*', r => (r.request().url().startsWith('file:') ? r.continue() : r.abort()));
await p.goto(pathToFileURL(input).href, { waitUntil: 'load' });
await p.pdf({ path: output, format: 'Letter', printBackground: true,
  margin: { top: '0.55in', bottom: '0.55in', left: '0.6in', right: '0.6in' } });
await b.close();
