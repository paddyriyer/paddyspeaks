// Living Maps — the 18 acceptance criteria, driven through the real page in Chromium.
//
//   node living-maps/app/tests/browser.mjs            all criteria, desktop and phone
//   node living-maps/app/tests/browser.mjs --shots D  also save screenshots into directory D
//
// Needs Playwright (preinstalled in the cloud sessions; not run in CI, which has no browser).
// It opens the app from file:// — root-relative /lib/ scripts are served from the repository, and
// map tiles may load or not: criterion 16 forces the offline tiers on purpose.
// Every action goes through the interface a visitor uses (the conversation box, buttons, menus,
// settings and forms); assertions read what the page shows. The engine's own guardrail is
// tests/engine.mjs; this file proves the page wires it up.
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import assert from 'node:assert/strict';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const APP = 'file://' + path.join(ROOT, 'living-maps/app/index.html');
const SHOTS = (() => { const i = process.argv.indexOf('--shots'); return i > 0 ? process.argv[i + 1] : null; })();
if (SHOTS) fs.mkdirSync(SHOTS, { recursive: true });

const browser = await chromium.launch();
let passed = 0; const failed = []; let open = [];

async function page({ w = 1366, h = 900, query = '', hash = '', offline = false } = {}) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h } });
  open.push(ctx);
  ctx.setDefaultTimeout(8000);
  const p = await ctx.newPage();
  p.errors = [];
  p.on('pageerror', e => p.errors.push(e.message));
  await p.route('file:///**', r => {                    // serve /lib/… and other root-relative files from the repo
    let f = decodeURIComponent(new URL(r.request().url()).pathname);
    if (!f.startsWith(ROOT)) f = path.join(ROOT, f);
    if (f.endsWith('/')) f += 'index.html';
    return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' });
  });
  if (offline) await p.route(/^https?:/, r => r.abort());
  await p.goto(APP + query + hash);
  await p.waitForFunction(() => window.__lm && document.querySelector('#v-talk'));
  await p.waitForTimeout(400);
  return p;
}
const go = async (p, hash) => { await p.evaluate(h => { location.hash = h; }, hash); await p.waitForTimeout(200); };
const free = async p => { await p.click('#freeBtn'); await p.waitForTimeout(100); };
const say = async (p, text) => { await p.fill('#input', text); await p.press('#input', 'Enter'); await p.waitForTimeout(150); };
const tab = async (p, v) => { await p.click(`[role="tab"][data-view="${v}"]`); await p.waitForTimeout(100); };
const lastBot = p => p.evaluate(() => { const m = document.querySelectorAll('#v-talk .m.bot'); return m.length ? m[m.length - 1].innerText : ''; });
const recNames = p => p.evaluate(() => { const r = document.querySelectorAll('#v-talk .recs'); return r.length ? [...r[r.length - 1].querySelectorAll('.rec h4')].map(h => h.textContent) : []; });
const timeline = p => p.evaluate(() => document.querySelector('#tlSum').textContent + ' | ' + document.querySelector('#tlBody').innerText);
const shot = async (p, name) => { if (SHOTS) await p.screenshot({ path: path.join(SHOTS, name + '.png') }); };

async function t(name, fn) {
  try { await fn(); passed++; console.log('ok', name); }
  catch (e) { failed.push(name); console.log('FAIL', name, '\n   ', (e.message || String(e)).split('\n').slice(0, 4).join('\n    ')); }
  for (const c of open) await c.close().catch(() => {});
  open = [];
}

// ---------------------------------------------------------------------------------------- 1
await t('1 rejecting a chain café changes subsequent recommendations', async () => {
  const p = await page({ hash: '#chapter-B' }); await free(p);
  await say(p, 'I want coffee');
  const before = await recNames(p);
  await say(p, 'No Starbucks, something distinctive');
  await say(p, 'I want coffee');
  const after = await recNames(p);
  assert.ok(after.length, 'recommendations shown');
  assert.ok(!after.some(n => /Starbucks/.test(n)), 'no Starbucks after: ' + after);
  assert.notDeepEqual(after, before, 'the list changed');
  await tab(p, 'settings');
  assert.match(await p.innerText('#v-settings'), /Starbucks/i, 'the learning is visible in Settings & memory');
});

// ---------------------------------------------------------------------------------------- 2
await t('2 a follow-up question keeps the conversation context', async () => {
  const p = await page({ hash: '#chapter-B' }); await free(p);
  await say(p, 'I want exceptional coffee');
  const top = (await recNames(p))[0];
  assert.ok(top, 'a recommendation');
  await say(p, 'How far is it?');
  assert.ok((await lastBot(p)).includes(top), `"it" resolves to ${top}`);
  await say(p, 'Is it worth the detour?');
  assert.ok((await lastBot(p)).includes(top));
});

// ---------------------------------------------------------------------------------------- 3
await t('3 marking the LINQ visited removes it from discovery suggestions', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await say(p, 'live music');
  await say(p, 'We already did the LINQ');
  await say(p, 'live music');
  assert.ok(!(await recNames(p)).some(n => /LINQ/.test(n)));
  await tab(p, 'why');
  assert.match(await p.innerText('#v-why'), /LINQ[\s\S]{0,80}Already visited/, 'the trace says why it is excluded');
});

// ---------------------------------------------------------------------------------------- 4, 5
const busRow = async p => p.evaluate(() => [...document.querySelectorAll('#v-move .opt')].map(o => o.innerText).find(x => /Deuce|bus/i.test(x)) || '');
const monoRow = async p => p.evaluate(() => [...document.querySelectorAll('#v-move .opt')].map(o => o.innerText).find(x => /Monorail/i.test(x)) || '');
async function moveTo(p, from, to) {
  await tab(p, 'move');
  await p.selectOption('#mf', from); await p.waitForTimeout(80);
  await p.selectOption('#mt', to); await p.waitForTimeout(120);
}
await t('4 selecting an existing bus pass updates incremental transport costs', async () => {
  const p = await page({ hash: '#chapter-D' }); await free(p);
  await moveTo(p, 'park-mgm', 'linq');
  assert.match(await busRow(p), /\$18\b[\s\S]*3 × \$6/, 'three two-hour passes before');
  await p.click('#v-move button[data-say*="24-hour"]');
  await tab(p, 'move');
  assert.match(await busRow(p), /\$0\b/, 'pass held: $0 more');
  assert.match(await p.innerText('#v-move'), /Passes held: 3 ×/);
  await shot(p, 'criterion-04-move');
});
await t('5 changing party size updates fare comparisons', async () => {
  const p = await page({ hash: '#chapter-D' }); await free(p);
  await moveTo(p, 'park-mgm', 'linq');
  await p.fill('#mp', '2'); await p.dispatchEvent('#mp', 'change'); await p.waitForTimeout(120);
  assert.match(await monoRow(p), /\$11/);
  await p.fill('#mp', '3'); await p.dispatchEvent('#mp', 'change'); await p.waitForTimeout(120);
  assert.match(await monoRow(p), /\$16\.50/);
});

// ---------------------------------------------------------------------------------------- 6
await t('6 reducing walking tolerance changes feasible recommendations', async () => {
  const p = await page({ hash: '#chapter-D' }); await free(p);
  await moveTo(p, 'park-mgm', 'linq');
  await p.selectOption('#mw', 'high'); await p.waitForTimeout(120);
  const hi = await p.innerText('#v-move .opt.sel');
  await p.selectOption('#mw', 'low'); await p.waitForTimeout(120);
  const lo = await p.innerText('#v-move .opt.sel');
  assert.match(hi, /Walk/i, 'walking is best when walking is easy');
  assert.doesNotMatch(lo.split('\n')[0], /Walk\b/i, 'not when it is hard: ' + lo.split('\n')[0]);
  const walkRow = await p.evaluate(() => [...document.querySelectorAll('#v-move .opt')].map(o => o.innerText).find(x => /^\d+\. Walk/.test(x)) || '');
  assert.match(walkRow, /too far|tolerance|beyond/i, 'the walk says why it no longer fits');
});

// ---------------------------------------------------------------------------------------- 7
await t('7 adding a 9 pm show protects the arrival target', async () => {
  const p = await page({ hash: '#chapter-F' });
  const nx = await p.innerText('#next');
  assert.match(nx, /Mystère/); assert.match(nx, /9:00/); assert.match(nx, /leave by/);
  assert.match(await timeline(p), /target 8:30/, 'arrive by 8:30 for a 9 pm show');
  await free(p);
  await say(p, 'Something sweet');
  await tab(p, 'why');
  assert.match(await p.innerText('#v-why'), /Mystère/, 'the commitment is a hard constraint in the trace');
});

// ---------------------------------------------------------------------------------------- 8, 9
await t('8 accepting a detour visibly changes the route and timeline', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  const tl0 = await timeline(p);
  await say(p, 'Architecture');
  assert.ok(await p.$('#v-talk .prop'), 'a proposal card');
  assert.ok(await p.$('#map .mk.s-prop'), 'the proposed stop is marked on the map');
  await shot(p, 'criterion-08-proposal');
  await p.click('#v-talk .prop button:has-text("Approve")');
  await p.waitForTimeout(200);
  const tl1 = await timeline(p);
  assert.notEqual(tl1, tl0);
  assert.match(tl1, /^1 stop|^2 stops/);
  assert.ok(await p.$('#map .mk.s-plan'), 'the stop is on the map as planned');
  await shot(p, 'criterion-08-accepted');
});
await t('9 rejecting a detour preserves the existing plan', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  const tl0 = await timeline(p);
  await say(p, 'Gardens');
  assert.ok(await p.$('#v-talk .prop'));
  await p.click('#v-talk .prop button:has-text("Not this")');
  await p.waitForTimeout(150);
  assert.equal(await timeline(p), tl0);
  assert.match(await lastBot(p), /unchanged/);
});

// ---------------------------------------------------------------------------------------- 10
await t('10 injecting a transit delay triggers a revised recommendation', async () => {
  const p = await page({ hash: '#chapter-F' }); await free(p);
  await say(p, 'we bought 24-hour bus passes');
  await tab(p, 'settings'); await p.selectOption('#p-walk', 'low'); await p.waitForTimeout(100);
  await p.click('#simBtn'); await p.click('#simMenu [data-inject="bus-delay"]'); await p.waitForTimeout(200);
  const txt = await p.innerText('#v-talk');
  assert.match(txt, /simulated/i, 'labelled simulated');
  assert.ok(await p.$('#v-talk .prop'), 'a switch is proposed, not imposed');
  await shot(p, 'criterion-10-delay');
});

// ---------------------------------------------------------------------------------------- 11
await t('11 submitting a sample review creates a map-linked contribution', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await tab(p, 'pulse');
  await p.selectOption('#rp', 'conservatory');
  await p.selectOption('#rk', 'quiet');
  await p.fill('#rt', 'Quiet bench by the east wall.');
  await p.click('#repForm button[type="submit"]'); await p.waitForTimeout(250);
  const pulse = await p.innerText('#v-pulse');
  assert.match(pulse, /Quiet bench by the east wall/);
  assert.match(pulse, /You/);
  const focus = await p.evaluate(() => window.__lm.state.focus);
  assert.equal(focus, 'conservatory', 'the map focuses the place the report is about');
  assert.ok(await p.$('#map .mk.s-focus'), 'and marks it');
});

// ---------------------------------------------------------------------------------------- 12
await t('12 expired community reports stop influencing recommendations', async () => {
  const p = await page({ hash: '#chapter-F' }); await free(p);
  await tab(p, 'pulse');
  const live = await p.innerText('#v-pulse');
  assert.match(live, /Amalfi[\s\S]{0,400}(live|min ago)/i);
  await p.click('#simBtn'); await p.click('#simMenu [data-tick="60"]'); await p.waitForTimeout(150);
  await tab(p, 'pulse');
  assert.match(await p.innerText('#v-pulse'), /expired/i, 'the report shows as expired, and the engine ignores it (engine.mjs 12)');
});

// ---------------------------------------------------------------------------------------- 13
await t('13 turning off Curiosity Mode suppresses nonessential notifications', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await p.selectOption('#modeSel', 'dnd'); await p.waitForTimeout(100);
  const n0 = await p.$$eval('#v-talk .m.bot', m => m.length);
  await p.click('#simBtn'); await p.click('#simMenu [data-inject="photo"]'); await p.waitForTimeout(150);
  assert.equal(await p.$$eval('#v-talk .m.bot', m => m.length), n0, 'the photo moment is held');
  await p.click('#simBtn'); await p.click('#simMenu [data-inject="deadline"]'); await p.waitForTimeout(150);
  assert.ok(await p.$$eval('#v-talk .m.bot', m => m.length) > n0, 'an essential notice still shows');
});

// ---------------------------------------------------------------------------------------- 14
await t('14 resetting the journey clears its state', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await say(p, 'Architecture');
  await p.click('#v-talk .prop button:has-text("Approve")'); await p.waitForTimeout(150);
  assert.ok((await p.evaluate(() => window.__lm.state.plan.length)) > 0);
  assert.ok(await p.evaluate(() => !!sessionStorage.getItem('ps-lm-session')));
  await tab(p, 'settings'); await p.click('#resetJ'); await p.waitForTimeout(200);
  const s = await p.evaluate(() => window.__lm.state);
  assert.equal(s.plan.length, 0); assert.equal(s.proposal, null); assert.equal(s.chapter, null);
  assert.match(await timeline(p), /^0 stops/);
  // and a reload does not bring the old journey back
  await p.reload(); await p.waitForFunction(() => window.__lm);
  assert.equal(await p.evaluate(() => window.__lm.state.plan.length), 0);
});

// ---------------------------------------------------------------------------------------- 15
await t('15 desktop and phone layouts are readable and usable', async () => {
  for (const [w, h, name] of [[1366, 900, 'desktop'], [1024, 768, 'tablet'], [390, 844, 'phone']]) {
    const p = await page({ w, h, hash: '#chapter-E' });
    const over = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert.ok(over <= 0, `${name}: no horizontal page scroll (${over}px)`);
    for (const sel of ['#map', '#next', '#input', '#chips']) {
      const b = await p.$eval(sel, el => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height, x: r.x, right: r.right }; });
      assert.ok(b.w > 0 && b.h > 0 && b.x >= -1 && b.right <= w + 1, `${name}: ${sel} visible and inside the viewport`);
    }
    const small = await p.$$eval('#v-talk *, #next *, header.bar *', els => els.filter(e => e.childNodes.length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && e.getClientRects().length && parseFloat(getComputedStyle(e).fontSize) < 11).map(e => e.textContent.trim().slice(0, 30)));
    assert.deepEqual(small, [], `${name}: no text under 11px`);
    if (name === 'phone') {
      await say(p, 'Something sweet');
      assert.ok((await recNames(p)).length, 'phone: the conversation works');
      await p.click('#menuBtn'); assert.equal(await p.getAttribute('#menuBtn', 'aria-expanded'), 'true');
      await p.keyboard.press('Escape');
    }
    // keyboard: the conversation box and the tabs are reachable and labelled
    const unlabelled = await p.$$eval('button, input, select', els => els.filter(e => e.getClientRects().length && !(e.getAttribute('aria-label') || e.textContent.trim() || e.labels && e.labels.length || e.title || e.placeholder)).map(e => e.outerHTML.slice(0, 80)));
    assert.deepEqual(unlabelled, [], `${name}: every visible control has a name`);
    await shot(p, `layout-${name}`);
    assert.deepEqual(p.errors, [], `${name}: no page errors`);
  }
});

// ---------------------------------------------------------------------------------------- 16
await t('16 offline or failed map requests degrade gracefully', async () => {
  const a = await page({ hash: '#chapter-E', offline: true });
  await a.waitForFunction(() => document.body.dataset.tier && document.body.dataset.tier !== '1', null, { timeout: 15000 });
  assert.equal(await a.isVisible('#tier'), true, 'the fallback says so');
  assert.ok((await a.$$('.mk')).length > 5, 'places still on the map');
  await say(a, 'Architecture'); assert.ok(await a.$('#v-talk .prop'), 'the product still works');
  await shot(a, 'criterion-16-offline');
  const b = await page({ query: '?svg=1', hash: '#chapter-E' });
  await b.waitForFunction(() => document.body.dataset.tier === '3');
  assert.ok((await b.$$('#map svg .mk, #map .mk')).length > 5, 'SVG tier draws the places');
  await shot(b, 'criterion-16-svg');
  assert.deepEqual([...a.errors, ...b.errors], []);
});

// ---------------------------------------------------------------------------------------- 17
await t('17 no unverified live claims are presented as facts', async () => {
  const p = await page({ hash: '#chapter-E' });
  await tab(p, 'pulse');
  const pulse = await p.innerText('#v-pulse');
  assert.match(pulse, /simulated/i);
  assert.match(pulse, /none comes from Yelp, Waze or any other service/);
  const srcs = await p.$$eval('#v-pulse .rep', r => r.map(x => x.innerText));
  assert.ok(srcs.length > 3, 'reports listed');
  for (const r of srcs) assert.doesNotMatch(r, /Yelp|Waze|Google|Tripadvisor/, 'no report attributed to an outside service');
  const imgs = await p.$$eval('img', is => is.filter(i => /img\//.test(i.getAttribute('src') || '')).map(i => (i.closest('figure') || i.parentNode).innerText));
  for (const c of imgs) assert.match(c, /AI reconstruction/, 'every dish image is labelled');
  const body = await p.innerText('body');
  assert.doesNotMatch(body, /\b(real-time|live traffic|guaranteed)\b/i);
  assert.match(await p.innerText('header.bar'), /prototype/i);
});

// ---------------------------------------------------------------------------------------- Google links
await t('search on Google: a plain new-tab link on places and cards; the app itself never calls Google', async () => {
  const p = await page({ hash: '#chapter-E' });
  const google = [];
  p.on('request', r => { if (/google\.com/.test(r.url())) google.push(r.url()); });
  await free(p);
  await say(p, 'Something sweet');
  const card = await p.$$eval('#v-talk .rec a.ext', a => a.map(x => ({ href: x.href, target: x.target, rel: x.rel, label: x.getAttribute('aria-label') })));
  assert.ok(card.length >= 1, 'recommendation cards carry the link');
  for (const c of card) {
    assert.match(c.href, /^https:\/\/www\.google\.com\/search\?q=/);
    assert.equal(c.target, '_blank'); assert.match(c.rel, /noopener/); assert.match(c.rel, /noreferrer/);
    assert.match(c.label, /opens google\.com in a new tab/);
  }
  await p.click('#v-talk .rec button[data-place]');
  const pv = await p.innerText('#v-place');
  assert.match(pv, /Search on Google/);
  assert.match(pv, /Google's, not this prototype's/);
  assert.deepEqual(google, [], 'no request to Google from the page');
  await shot(p, 'google-link-place');
});

// ---------------------------------------------------------------------------------------- 18
await t('18 existing PaddySpeaks applications continue working', async () => {
  // the earlier prototype, moved to /living-maps/lumen-bay/, still boots and answers
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  open.push(ctx); ctx.setDefaultTimeout(8000);
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto('file://' + path.join(ROOT, 'living-maps/lumen-bay/index.html'));
  await p.waitForTimeout(800);
  assert.ok((await p.innerText('body')).length > 500, 'Lumen Bay renders');
  assert.deepEqual(errs, [], 'Lumen Bay: no page errors');
  // the landing page forwards the old deep links there
  const l = await ctx.newPage();
  await l.route('file:///**', r => { let f = decodeURIComponent(new URL(r.request().url()).pathname); if (!f.startsWith(ROOT)) f = path.join(ROOT, f); if (f.endsWith('/')) f += 'index.html'; return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' }); });
  await l.goto('file://' + path.join(ROOT, 'living-maps/index.html') + '#taste').catch(() => {});
  await l.waitForTimeout(500);
  assert.match(l.url(), /lumen-bay/, 'old #taste link forwarded');
  // the landing page and the Explore page link to the product
  const land = fs.readFileSync(path.join(ROOT, 'living-maps/index.html'), 'utf8');
  for (const h of ['app/#guided', 'app/#free', 'app/#intelligence']) assert.ok(land.includes(`href="${h}"`), h);
  const ex = fs.readFileSync(path.join(ROOT, 'explore/index.html'), 'utf8');
  assert.ok(ex.includes('href="/living-maps/"') && ex.includes('Experience Living Maps'));
  for (const f of ['interview.app/design/design-beyond-the-obvious.html', 'articles/you-mapped-the-world.html']) {
    const html = fs.readFileSync(path.join(ROOT, f), 'utf8');
    for (const m of html.matchAll(/href="\/living-maps\/([^"#?]*)/g)) {
      const target = path.join(ROOT, 'living-maps', m[1] || '', m[1] && !m[1].endsWith('/') ? '' : 'index.html');
      assert.ok(fs.existsSync(target), `${f} → /living-maps/${m[1]} exists`);
    }
  }
});

await browser.close();
console.log(`\n${passed} passed, ${failed.length} failed`);
if (failed.length) process.exit(1);
