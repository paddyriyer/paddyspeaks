#!/usr/bin/env node
/* Browser test of the Rakṣoghna Sūktam edition: node scripts/rakshoghna/browser_test.mjs
   Every page at desktop and phone width (no overflow, no script error), then the
   reader: modes, toggles, words, copy, bookmarks, studied, jump, search, glossary, print. */
import { createRequire } from 'node:module';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(process.env.A11Y_DEPS ? path.join(process.env.A11Y_DEPS, 'noop.js') : import.meta.url)('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const T = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png' };
const srv = http.createServer((q, r) => {
  let f = path.join(ROOT, decodeURIComponent(q.url.split('?')[0]));
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!f.startsWith(ROOT) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': T[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(r);
});
await new Promise((ok) => srv.listen(0, '127.0.0.1', ok));
const B = `http://127.0.0.1:${srv.address().port}/rakshoghna-suktam/`;
const fails = []; let n = 0;
const ok = (c, m) => { n++; if (!c) fails.push(m); };
const br = await chromium.launch();
const open = async (w, u) => {
  const c = await br.newContext({ viewport: { width: w, height: 850 } });
  const p = await c.newPage();
  p.on('pageerror', (e) => fails.push(`${u}: ${e.message}`));
  await p.route((x) => x.hostname !== '127.0.0.1', (r) => r.abort());
  await p.goto(B + u, { waitUntil: 'load' });
  return p;
};
const jobs = fs.readdirSync(path.join(ROOT, 'rakshoghna-suktam')).filter((x) => x.endsWith('.html')).flatMap((f) => [1280, 768, 360].map((w) => [f, w]));
await Promise.all([0, 1, 2, 3].map(async () => {          // four pages at a time
  for (let j = jobs.pop(); j; j = jobs.pop()) {
    const [f, w] = j, p = await open(w, f);
    const o = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok(o <= 0, `${f} overflows by ${o}px at ${w}`);
    ok(await p.locator('h1').count() === 1, `${f} needs one h1`);
    await p.context().close();
  }
}));
for (const [f, count] of [['rigveda-4-4.html', 15], ['rigveda-10-87.html', 25]]) {
  const p = await open(1200, f);
  ok(await p.locator('.mantra').count() === count, `${f}: ${count} mantras`);
  await p.context().close();
}
const p = await open(1200, 'rigveda-4-4.html');
const vis = (s) => p.locator(s).first().isVisible();
await p.click('[data-mode="chant"]');
ok(!(await vis('#mantra-1 .tr')) && await vis('#mantra-1 .v-sa'), 'chanting mode shows only the text');
await p.click('[data-mode="contemplate"]');
ok(await vis('#mantra-1 .three') && !(await vis('#mantra-1 [data-sec="words"]')), 'contemplative mode');
await p.click('[data-mode="study"]');
ok(await vis('#mantra-1 .words'), 'study mode shows word tables');
await p.click('.rb-aa');
await p.click('[data-svara="off"]');
ok(!/[\u0951\u0952]/.test(await p.locator('#mantra-1 .v-sa').innerText()), 'svara hidden');
await p.click('[data-script="dev"]');
ok(!(await vis('#mantra-1 .v-iast')), 'IAST hidden');
await p.click('[data-script="both"]');
await p.keyboard.press('Escape');
ok(!(await vis('#rb-panel')), 'Escape closes the settings');
await p.click('#mantra-1 .pw >> nth=1');
ok(/radiance/.test(await p.locator('#mantra-1 .pop').innerText()), 'a chosen word shows its meaning');
ok(await p.locator('#mantra-1 .pop a[href*="glossary.html#g-pajas"]').count() === 1, 'and links to the glossary');
await p.click('#mantra-2 [data-mark]'); await p.click('#mantra-2 [data-done]');
await p.reload();
ok(await p.locator('#mantra-2 [data-mark]').getAttribute('aria-pressed') === 'true', 'bookmark remembered');
await p.click('.rb-aa');
ok(/1 of 15/.test(await p.locator('[data-progress]').innerText()), 'progress counted');
ok(await p.locator('html').getAttribute('data-svara') === 'off', 'svara choice remembered');
await p.keyboard.press('Escape');
await p.selectOption('#rb-jump', 'mantra-9');
await p.waitForTimeout(150);
ok(/#mantra-9$/.test(p.url()) && await p.evaluate(() => { const t = document.getElementById('mantra-9').getBoundingClientRect().top; return t > 20 && t < 160; }), 'jump lands below the bar');
await p.click('[data-go="next"]'); await p.waitForTimeout(100);
ok(await p.inputValue('#rb-jump') === 'mantra-10', 'next mantra');
await p.evaluate(() => { window.print = () => { window.__m = [document.documentElement.dataset.mode, document.querySelectorAll('.sec:not([open])').length]; window.dispatchEvent(new Event('afterprint')); }; });
await p.click('.rb-aa'); await p.click('[data-print="chant"]');
ok(JSON.stringify(await p.evaluate(() => window.__m)) === '["chant",0]' && await p.locator('html').getAttribute('data-mode') === 'study', 'printing the chanting view, then back');
await p.focus('.rb-modes [data-mode="study"]'); await p.keyboard.press('ArrowRight');
ok(await p.locator('html').getAttribute('data-mode') === 'contemplate', 'arrow keys move between modes');
await p.context().close();
const h = await open(390, '');
for (const [q, want] of [['krinushva', /4\.4\.1/], ['Rakshas', /rak/], ['रक्षः', /./], ['kinship', /4\.4\.5/], ['4.4.13', /4\.4\.13/]]) {
  await h.fill('#sq', q); await h.waitForSelector('#sr li', { timeout: 4000 }).catch(() => {});
  ok(want.test(await h.locator('#sr').innerText()), `search “${q}”`);
}
await h.fill('#sq', 'zzzz'); ok(/Nothing/.test(await h.locator('#sn').innerText()), 'empty search says so');
const g = await open(1200, 'glossary.html');
await g.fill('#gq', 'yatudhana'); ok(await g.locator('.ge:visible').count() >= 1 && await g.locator('.ge:visible').count() < 12, 'glossary filter');
await br.close(); srv.close();
if (fails.length) { console.log(fails.join('\n')); console.log(`✗ ${fails.length} of ${n} failed`); process.exit(1); }
console.log(`✓ ${n} browser checks passed`);
