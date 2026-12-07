// Living Maps — the 18 acceptance criteria and the Spatial Intelligence criteria (SI-1…5), driven through the real page in Chromium.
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
  await p.addInitScript(() => {                         // count camera requests: there must be none unless asked
    window.__camCalls = 0;
    if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = async () => { window.__camCalls++; throw new Error('test: no camera'); };
  });
  await p.route('file:///**', r => {                    // serve /lib/… and other root-relative files from the repo
    let f = decodeURIComponent(new URL(r.request().url()).pathname);
    if (!f.startsWith(ROOT)) f = path.join(ROOT, f);
    if (f.endsWith('/')) f += 'index.html';
    return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' });
  });
  if (offline) await p.route(/^https?:/, r => r.abort());
  await p.goto(APP + query + hash);
  await p.waitForFunction(() => window.__lm && document.querySelector('#saidTxt').textContent);
  await p.waitForTimeout(400);
  return p;
}
const menu = async (p, kind) => { await p.click('#moreBtn'); await p.click(`#moreMenu [data-sheet="${kind}"]`); await p.waitForTimeout(120); };
const free = async p => { await menu(p, 'chapters'); await p.click('#freeBtn'); await p.waitForTimeout(100); };
const say = async (p, text) => { await p.fill('#input', text); await p.press('#input', 'Enter'); await p.waitForTimeout(150); };
const sheetText = p => p.innerText('#sheetBody');
const transcript = async p => { if ((await p.getAttribute('#sheet', 'data-kind')) !== 'transcript') { await p.click('#said'); await p.waitForTimeout(120); } };
const lastBot = async p => { await transcript(p); return p.evaluate(() => { const m = document.querySelectorAll('#sheetBody .m.bot'); return m.length ? m[m.length - 1].innerText : ''; }); };
const recNames = async p => { await transcript(p); return p.evaluate(() => { const r = document.querySelectorAll('#sheetBody .recs'); return r.length ? [...r[r.length - 1].querySelectorAll('.rec h4')].map(h => h.textContent) : []; }); };
const timeline = async p => { await p.click('#nextBtn'); await p.waitForTimeout(120); return p.innerText('#sheetBody .timeline'); };
const sim = async (p, sel) => { await menu(p, 'simulate'); await p.click(`#sheetBody ${sel}`); await p.waitForTimeout(200); };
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
  await say(p, 'I want exceptional coffee, not another chain');
  await say(p, 'I want coffee');
  const after = await recNames(p);
  assert.ok(after.length, 'recommendations shown');
  assert.ok(!after.some(n => /Starbucks/.test(n)), 'no Starbucks after: ' + after);
  assert.notDeepEqual(after, before, 'the list changed');
  await menu(p, 'settings');
  assert.match(await sheetText(p), /Starbucks|chain/i, 'the learning is visible in Settings & memory');
  assert.ok(await p.$('#map .mk.s-rec'), 'the suggestions are anchored on the map');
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
  await menu(p, 'why');
  assert.match(await sheetText(p), /LINQ[\s\S]{0,80}Already visited/, 'the trace says why it is excluded');
});

// ---------------------------------------------------------------------------------------- 4, 5
const optRow = (p, re) => p.evaluate(src => [...document.querySelectorAll('#sheetBody .opt')].map(o => o.innerText).find(x => new RegExp(src, 'i').test(x)) || '', re);
async function moveTo(p, from, to) {
  await menu(p, 'move');
  await p.selectOption('#mf', from); await p.waitForTimeout(80);
  await p.selectOption('#mt', to); await p.waitForTimeout(120);
}
await t('4 selecting an existing bus pass updates incremental transport costs', async () => {
  const p = await page({ hash: '#chapter-D' }); await free(p);
  await moveTo(p, 'park-mgm', 'linq');
  assert.match(await optRow(p, 'Deuce|bus'), /\$18\b[\s\S]*3 × \$6/, 'three two-hour passes before');
  await p.click('#sheetBody button[data-say*="24-hour"]');
  await moveTo(p, 'park-mgm', 'linq');
  assert.match(await optRow(p, 'Deuce|bus'), /\$0 extra/, 'pass held: $0 more');
  assert.match(await sheetText(p), /Already paid for: 3 ×/);
  assert.ok(await p.$('#map .mk'), 'the comparison is drawn on the map');
  await shot(p, 'criterion-04-move');
});
await t('5 changing party size updates fare comparisons', async () => {
  const p = await page({ hash: '#chapter-D' }); await free(p);
  await moveTo(p, 'park-mgm', 'linq');
  await p.fill('#mp', '2'); await p.dispatchEvent('#mp', 'change'); await p.waitForTimeout(120);
  assert.match(await optRow(p, 'Monorail'), /\$11/);
  await p.fill('#mp', '3'); await p.dispatchEvent('#mp', 'change'); await p.waitForTimeout(120);
  assert.match(await optRow(p, 'Monorail'), /\$16\.50/);
});

// ---------------------------------------------------------------------------------------- 6
await t('6 reducing walking tolerance changes feasible recommendations', async () => {
  const p = await page({ hash: '#chapter-D' }); await free(p);
  await moveTo(p, 'park-mgm', 'linq');
  await p.selectOption('#mw', 'high'); await p.waitForTimeout(120);
  const hi = await p.innerText('#sheetBody .opt.sel');
  await p.selectOption('#mw', 'low'); await p.waitForTimeout(120);
  const lo = await p.innerText('#sheetBody .opt.sel');
  assert.match(hi, /Walk/i, 'walking is best when walking is easy');
  assert.doesNotMatch(lo.split('\n')[0], /Walk\b/i, 'not when it is hard: ' + lo.split('\n')[0]);
  assert.match(await optRow(p, '^\\d+\\. Walk'), /too far|tolerance|beyond/i, 'the walk says why it no longer fits');
});

// ---------------------------------------------------------------------------------------- 7
await t('7 adding a 9 pm show protects the arrival target', async () => {
  const p = await page({ hash: '#chapter-F' });
  const nx = await p.innerText('#nextBtn');
  assert.match(nx, /Mystère/); assert.match(nx, /9:00/); assert.match(nx, /leave by/);
  assert.match(await timeline(p), /target 8:30/, 'arrive by 8:30 for a 9 pm show');
  await free(p);
  await say(p, 'Something sweet');
  await menu(p, 'why');
  assert.match(await sheetText(p), /Mystère/, 'the commitment is a hard constraint in the trace');
});

// ---------------------------------------------------------------------------------------- 8, 9
await t('8 accepting a detour visibly changes the route and timeline', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  const tl0 = await timeline(p);
  await say(p, 'Architecture');
  assert.ok(await p.isVisible('#proposal'), 'a proposal card');
  assert.match(await p.innerText('#proposal'), /needs your approval/i);
  assert.ok(await p.$('#map .mk.s-prop'), 'the proposed stop is marked on the map');
  await shot(p, 'criterion-08-proposal');
  await p.click('#proposal button:has-text("Approve")');
  await p.waitForTimeout(200);
  const tl1 = await timeline(p);
  assert.notEqual(tl1, tl0);
  assert.ok(await p.$('#map .mk.s-plan'), 'the stop is on the map as planned');
  assert.equal(await p.isVisible('#proposal'), false, 'no proposal left waiting');
  await shot(p, 'criterion-08-accepted');
});
await t('9 rejecting a detour preserves the existing plan', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  const tl0 = await timeline(p);
  await say(p, 'Gardens');
  assert.ok(await p.isVisible('#proposal'));
  await p.click('#proposal button:has-text("Not this")');
  await p.waitForTimeout(150);
  assert.equal(await timeline(p), tl0);
  assert.match(await lastBot(p), /unchanged/);
});

// ---------------------------------------------------------------------------------------- 10
await t('10 injecting a transit delay triggers a revised recommendation', async () => {
  const p = await page({ hash: '#chapter-F' }); await free(p);
  await say(p, 'we bought 24-hour bus passes');
  await menu(p, 'settings'); await p.selectOption('#p-walk', 'low'); await p.waitForTimeout(100);
  await sim(p, '[data-inject="bus-delay"]');
  await transcript(p);
  assert.match(await sheetText(p), /running 15 min late \(simulated\)/i, 'the delay is labelled simulated');
  assert.ok(await p.isVisible('#proposal'), 'a switch is proposed, not imposed');
  await shot(p, 'criterion-10-delay');
});

// ---------------------------------------------------------------------------------------- 11
await t('11 submitting a sample review creates a map-linked contribution', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await menu(p, 'pulse');
  await p.selectOption('#rp', 'conservatory');
  await p.selectOption('#rk', 'quiet');
  await p.fill('#rt', 'Quiet bench by the east wall.');
  await p.click('#repForm button[type="submit"]'); await p.waitForTimeout(250);
  const pulse = await sheetText(p);
  assert.match(pulse, /Quiet bench by the east wall/);
  assert.match(pulse, /You/);
  assert.equal(await p.evaluate(() => window.__lm.state.focus), 'conservatory', 'the map focuses the place the report is about');
  assert.ok(await p.$('#map .mk.s-focus'), 'and marks it');
});

// ---------------------------------------------------------------------------------------- 12
await t('12 expired community reports stop influencing recommendations', async () => {
  const p = await page({ hash: '#chapter-F' }); await free(p);
  await menu(p, 'pulse');
  assert.match(await sheetText(p), /Amalfi[\s\S]{0,400}(live|min ago)/i);
  await sim(p, '[data-tick="60"]');
  await menu(p, 'pulse');
  assert.match(await sheetText(p), /expired/i, 'the report shows as expired, and the engine ignores it (engine.mjs 12)');
});

// ---------------------------------------------------------------------------------------- 13
await t('13 turning off Curiosity Mode suppresses nonessential notifications', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await p.click('#modeBtn'); await p.click('#modeMenu [data-mode="dnd"]'); await p.waitForTimeout(100);
  const n0 = await p.evaluate(() => window.__lm.state.convo.length);
  await sim(p, '[data-inject="photo"]');
  assert.equal(await p.evaluate(() => window.__lm.state.convo.length), n0, 'the photo moment is held');
  await sim(p, '[data-inject="deadline"]');
  assert.ok(await p.evaluate(() => window.__lm.state.convo.length) > n0, 'an essential notice still shows');
  assert.match(await p.innerText('#saidWho'), /Essential/i);
});

// ---------------------------------------------------------------------------------------- 14
await t('14 resetting the journey clears its state', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await say(p, 'Architecture');
  await p.click('#proposal button:has-text("Approve")'); await p.waitForTimeout(150);
  assert.ok((await p.evaluate(() => window.__lm.state.plan.length)) > 0);
  assert.ok(await p.evaluate(() => !!sessionStorage.getItem('ps-lm-session')));
  await menu(p, 'settings'); await p.click('#resetJ'); await p.waitForTimeout(200);
  const s = await p.evaluate(() => window.__lm.state);
  assert.equal(s.plan.length, 0); assert.equal(s.proposal, null); assert.equal(s.chapter, null);
  await p.reload(); await p.waitForFunction(() => window.__lm);
  assert.equal(await p.evaluate(() => window.__lm.state.plan.length), 0, 'a reload does not bring the old journey back');
});

// ---------------------------------------------------------------------------------------- 15
await t('15 desktop and phone layouts are readable and usable', async () => {
  for (const [w, h, name] of [[1366, 900, 'desktop'], [1024, 768, 'tablet'], [390, 844, 'phone']]) {
    const p = await page({ w, h, hash: '#chapter-E' });
    const over = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert.ok(over <= 0, `${name}: no horizontal page scroll (${over}px)`);
    for (const sel of ['#map', '#nextBtn', '#input', '#chips', '#views', '#modeBtn', '#mic']) {
      const b = await p.$eval(sel, el => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height, x: r.x, right: r.right }; });
      assert.ok(b.w > 0 && b.h > 0 && b.x >= -1 && b.right <= w + 1, `${name}: ${sel} visible and inside the viewport`);
    }
    const small = await p.$$eval('#ribbon *, #nextBtn *, header.top *, #views *', els => els.filter(e => e.childNodes.length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && e.getClientRects().length && parseFloat(getComputedStyle(e).fontSize) < 11).map(e => e.textContent.trim().slice(0, 30)));
    assert.deepEqual(small, [], `${name}: no text under 11px`);
    if (name === 'phone') {
      await say(p, 'Something sweet');
      assert.ok((await recNames(p)).length, 'phone: the conversation works');
      await p.click('#sheetClose');
      await p.click('#moreBtn'); assert.equal(await p.getAttribute('#moreBtn', 'aria-expanded'), 'true');
      await p.keyboard.press('Escape');
      assert.equal(await p.getAttribute('#moreBtn', 'aria-expanded'), 'false');
    }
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
  assert.match(await a.innerText('#truth'), /Offline|bundled|Simple map/, 'the fallback says so');
  assert.ok((await a.$$('.mk')).length > 5, 'places still on the map');
  await say(a, 'Architecture'); assert.ok(await a.isVisible('#proposal'), 'the product still works');
  await shot(a, 'criterion-16-offline');
  const b = await page({ query: '?svg=1', hash: '#chapter-E' });
  await b.waitForFunction(() => document.body.dataset.tier === '3');
  assert.ok((await b.$$('#map .mk')).length > 5, 'SVG tier draws the places');
  await b.click('[role="tab"][data-to="spatial"]'); await b.waitForTimeout(300);
  assert.match(await b.innerText('#spatialHud'), /Simulated compass view/, 'Spatial without a 3D map falls back to bearings, and says so');
  await shot(b, 'criterion-16-svg');
  assert.deepEqual([...a.errors, ...b.errors], []);
});

// ---------------------------------------------------------------------------------------- 17
await t('17 no unverified live claims are presented as facts', async () => {
  const p = await page({ hash: '#chapter-E' });
  await menu(p, 'pulse');
  const pulse = await sheetText(p);
  assert.match(pulse, /simulated/i);
  assert.match(pulse, /none comes from Yelp, Waze, Tripadvisor or any other service/);
  const srcs = await p.$$eval('#sheetBody .rep', r => r.map(x => x.innerText));
  assert.ok(srcs.length > 3, 'reports listed');
  for (const r of srcs) assert.doesNotMatch(r, /Yelp|Waze|Google|Tripadvisor/, 'no report attributed to an outside service');
  for (const id of ['amalfi', 'caffe-lavazza', 'caesars']) {
    await p.evaluate(id => window.__lm.openPlace(id), id); await p.waitForTimeout(150);
    const caps = await p.$$eval('#sheetBody img', is => is.map(i => (i.closest('figure') || i.parentNode).innerText));
    assert.ok(caps.length, id + ': an image');
    for (const c of caps) assert.match(c, /AI|Illustrative/, id + ': every image is labelled');
  }
  const body = await p.innerText('body');
  assert.doesNotMatch(body, /\b(real-time|live traffic|guaranteed)\b/i);
  assert.match(await p.innerText('#truth'), /prototype/i);
  assert.match(await p.innerText('#truth'), /not photorealistic|flat|Simple map/i, 'the 3D world never claims to be photographic');
});

// ---------------------------------------------------------------------------------------- Google links
await t('search on Google: a plain new-tab link on places and cards; the app itself never calls Google', async () => {
  const p = await page({ hash: '#chapter-E' });
  const google = [];
  p.on('request', r => { if (/google\.com/.test(r.url())) google.push(r.url()); });
  await free(p);
  await say(p, 'Something sweet');
  await transcript(p);
  const card = await p.$$eval('#sheetBody .rec a.ext', a => a.map(x => ({ href: x.href, target: x.target, rel: x.rel, label: x.getAttribute('aria-label') })));
  assert.ok(card.length >= 1, 'recommendation cards carry the link');
  for (const c of card) {
    assert.match(c.href, /^https:\/\/www\.google\.com\/search\?q=/);
    assert.equal(c.target, '_blank'); assert.match(c.rel, /noopener/); assert.match(c.rel, /noreferrer/);
    assert.match(c.label, /opens google\.com in a new tab/);
  }
  await p.click('#sheetBody .rec button[data-place]'); await p.waitForTimeout(150);
  const pv = await sheetText(p);
  assert.match(pv, /Search on Google/);
  assert.match(pv, /Google's, not this prototype's/);
  assert.deepEqual(google, [], 'no request to Google from the page');
  await shot(p, 'google-link-place');
});

// ---------------------------------------------------------------------------------------- 18
await t('18 existing PaddySpeaks applications continue working', async () => {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  open.push(ctx); ctx.setDefaultTimeout(8000);
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto('file://' + path.join(ROOT, 'living-maps/lumen-bay/index.html'));
  await p.waitForTimeout(800);
  assert.ok((await p.innerText('body')).length > 500, 'Lumen Bay renders');
  assert.deepEqual(errs, [], 'Lumen Bay: no page errors');
  const l = await ctx.newPage();
  await l.route('file:///**', r => { let f = decodeURIComponent(new URL(r.request().url()).pathname); if (!f.startsWith(ROOT)) f = path.join(ROOT, f); if (f.endsWith('/')) f += 'index.html'; return fs.existsSync(f) ? r.fulfill({ path: f }) : r.fulfill({ status: 404, body: '' }); });
  await l.goto('file://' + path.join(ROOT, 'living-maps/index.html') + '#taste').catch(() => {});
  await l.waitForTimeout(500);
  assert.match(l.url(), /lumen-bay/, 'old #taste link forwarded');
  const land = fs.readFileSync(path.join(ROOT, 'living-maps/index.html'), 'utf8');
  for (const h of ['app/#guided', 'app/#free', 'app/#intelligence', 'app/#keynote']) assert.ok(land.includes(`href="${h}"`), h);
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

// ================================================================ Spatial Intelligence edition
await t('SI-1 World, Spatial and Companion share one journey; Spatial anchors are labelled simulated', async () => {
  const p = await page({ hash: '#chapter-B' }); await free(p);
  await say(p, 'I want exceptional coffee, not another chain');
  await p.click('#sheetClose').catch(() => {});
  await p.click('[role="tab"][data-to="spatial"]'); await p.waitForTimeout(3500);
  assert.equal(await p.getAttribute('[role="tab"][data-to="spatial"]', 'aria-selected'), 'true');
  const hud = await p.innerText('#spatialHud');
  assert.match(hud, /Simulated (street|compass) view/, 'the simulated view says so');
  assert.match(hud, /Look up from the screen to cross streets/);
  for (let k = 0; k < 12 && !(await p.$('#anchors .anc')); k++) { await p.click('#spatialHud [data-turn="30"]'); await p.waitForTimeout(500); }
  const anc = await p.$$eval('#anchors .anc', a => a.map(x => x.getAttribute('aria-label')));
  assert.ok(anc.length, 'anchors in view');
  for (const a of anc) assert.match(a, /\d+ metres/, 'every anchor carries a real distance');
  assert.equal(await p.evaluate(() => window.__camCalls), 0, 'the camera is never requested without a press');
  await shot(p, 'si-1-spatial');
  await p.click('[role="tab"][data-to="companion"]'); await p.waitForTimeout(200);
  assert.ok(await p.isVisible('#companion .orb'), 'Companion: one large voice control');
  assert.match(await p.innerText('#companion'), /look up to cross/i);
  await p.click('#cpDrive'); await p.waitForTimeout(150);
  assert.match(await p.innerText('#companion'), /Driving · audio only/i);
  assert.equal(await p.isVisible('#chips'), false, 'nothing to read or tap while driving');
  assert.equal(await p.evaluate(() => window.__lm.state.mode), 'navigate', 'driving holds nonessential notices');
  await shot(p, 'si-1-companion-driving');
  assert.deepEqual(p.errors, []);
});
await t('SI-2 the map starts a conversation; "Will I still make my 9 PM show?" weighs it; nothing changes until approved', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  const plan0 = await p.evaluate(() => JSON.stringify(window.__lm.state.plan));
  await sim(p, '[data-nudge]');
  assert.match(await p.innerText('#saidWho'), /The map noticed/i);
  assert.match(await p.innerText('#saidTxt'), /may fit your interests[\s\S]*Would you like to explore it\?/);
  assert.ok(await p.isVisible('#proposal'), 'shown as a proposal');
  await p.click('#chips [data-say="Will I still make my 9 PM show?"]'); await p.waitForTimeout(150);
  const v = await lastBot(p);
  assert.match(v, /Mystère/); assert.match(v, /(Yes|No|Probably)/); assert.match(v, /Estimates, not a promise/);
  assert.equal(await p.evaluate(() => JSON.stringify(window.__lm.state.plan)), plan0, 'the plan is unchanged before approval');
  await say(p, 'Accept');
  assert.notEqual(await p.evaluate(() => JSON.stringify(window.__lm.state.plan)), plan0, 'approved: the itinerary changed');
  await shot(p, 'si-2-make-it');
});
await t('SI-3 a confirmed queue report proposes a swap that the map shows in amber', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  await say(p, 'Gardens'); await p.click('#proposal button:has-text("Approve")'); await p.waitForTimeout(150);
  await sim(p, '[data-inject="queue"]');
  const pr = await p.innerText('#proposal');
  assert.match(pr, /Swap/); assert.match(pr, /needs your approval/i);
  assert.ok(await p.$('#map .mk.s-prop'), 'the alternative is marked as proposed');
  await p.click('#proposal button:has-text("Approve")'); await p.waitForTimeout(150);
  assert.match(await lastBot(p), /Swapped/);
});
await t('SI-4 the Experience view, the journey model and memory', async () => {
  const p = await page({ hash: '#chapter-F' });
  await p.evaluate(() => window.__lm.openPlace('amalfi')); await p.waitForTimeout(150);
  const x = await sheetText(p);
  assert.match(x, /rosemary bread with whipped ricotta/i);
  assert.match(x, /Vegetarian/); assert.match(x, /Price not held|verified/);
  assert.match(x, /Simulated sample/, 'sample reviews are labelled');
  await p.click('#nextBtn'); await p.waitForTimeout(150);
  const j = await sheetText(p);
  for (const label of ['Where you are', 'Budget', 'Tickets', 'Dietary needs', 'Weather', 'Fixed commitments', 'Transport you hold']) assert.match(j, new RegExp(label), 'journey model: ' + label);
  assert.match(j, /Not connected/, 'weather is unknown, and says so');
  await shot(p, 'si-4-journey');
});
await t('SI-5 the keynote runs on the engine, labels itself, and restores the visitor\'s journey', async () => {
  const p = await page({ hash: '#chapter-D' }); await free(p);
  await say(p, 'we bought 24-hour bus passes');
  const mine = await p.evaluate(() => JSON.stringify(window.__lm.state.passes));
  await p.click('#moreBtn'); await p.click('#moreMenu [data-keynote]'); await p.waitForTimeout(300);
  assert.equal(await p.isVisible('#keynote'), true);
  await p.click('#knPlay'); // pause
  const n = await p.evaluate(() => window.LMKeynote.scenes);
  for (let k = 0; k < n; k++) {
    await p.evaluate(k => window.LMKeynote.go(k), k); await p.waitForTimeout(250);
    assert.match(await p.innerText('#knCap'), new RegExp(`${k + 1} / ${n}`));
    if (k === 4) assert.match(await p.innerText('#proposal'), /Swap/, 'scene 5: the report proposes a swap');
    if (k === 6) assert.match(await lastBot(p), /Mystère/, 'scene 7: the engine answers the show question');
  }
  assert.ok(await p.isVisible('#knFinale'));
  assert.match(await p.innerText('#knFinale'), /GPS — Global Possibility System/);
  assert.match(await p.innerText('#truth'), /Keynote demo/);
  await p.click('#knExit'); await p.waitForTimeout(200);
  assert.equal(await p.isVisible('#keynote'), false);
  assert.equal(await p.evaluate(() => JSON.stringify(window.__lm.state.passes)), mine, 'the visitor\'s journey is back');
  assert.deepEqual(p.errors, []);
});

await t('SI-6 playback and city motion are simulated, labelled, and change nothing', async () => {
  const p = await page({ hash: '#chapter-E' }); await free(p);
  const tier = await p.evaluate(() => window.__lm.map.tier);
  if (tier === 3) { console.log('    (skipped: no WebGL in this browser, so no playback)'); return; }
  await p.waitForFunction(() => window.__lm.map.map && window.__lm.map.map.getSource('lm-life'));
  assert.match(await p.innerText('#truth'), /City motion: illustrative, not traffic data/);
  await say(p, 'yes'); // nothing proposed yet: harmless
  await p.evaluate(() => window.__lm.act({ type: 'propose', place: 'conservatory', why: 'test' }));
  await p.click('#proposal [data-say="yes"]'); await p.waitForTimeout(300);
  assert.equal(await p.isVisible('#playRoute'), true, 'a plan can be played');
  assert.match(await p.innerText('#playRoute'), /Play your plan/);
  const before = await p.evaluate(() => JSON.stringify({ c: window.__lm.state.clock, l: window.__lm.state.loc, p: window.__lm.state.plan }));
  await p.click('#playRoute'); await p.waitForTimeout(1500);
  assert.equal(await p.isVisible('#playback'), true);
  assert.equal(await p.isVisible('#playRoute'), false, 'one playback at a time');
  const hud = await p.innerText('#playback');
  assert.match(hud, /simulated/i); assert.match(hud, /Not your location, not live/); assert.match(hud, /≈ \d/);
  assert.match(await p.innerText('#truth'), /Playback: simulated/);
  assert.ok(await p.isVisible('.trav'), 'the traveller is on the map');
  await p.click('[data-pbspeed="4"]'); await p.waitForTimeout(2500);
  const st = await p.evaluate(() => window.__lm.motion.state());
  assert.ok(st.seg > 0 || st.done, 'it moves along the route');
  await p.click('[data-to="spatial"]'); await p.waitForTimeout(1500);
  assert.ok(await p.evaluate(() => window.__lm.motion.state().follow), 'Spatial follows at eye height');
  await p.click('#pbStop'); await p.waitForTimeout(300);
  assert.equal(await p.isVisible('#playback'), false);
  assert.equal(await p.evaluate(() => JSON.stringify({ c: window.__lm.state.clock, l: window.__lm.state.loc, p: window.__lm.state.plan })), before, 'playback changed nothing');
  // City motion turns off, and says so.
  await menu(p, 'settings'); await p.click('#p-life'); await p.waitForTimeout(200);
  assert.doesNotMatch(await p.innerText('#truth'), /City motion/);
  // Comparing a route: each option can be played.
  await p.evaluate(() => window.__lm.move('excalibur', 'bellagio')); await p.waitForTimeout(300);
  await p.click('#sheetBody [data-playopt="0"]'); await p.waitForTimeout(800);
  assert.match(await p.innerText('#playback'), /Getting around/i);
  assert.deepEqual(p.errors, []);
  // Reduced motion: no city motion, and playback steps leg by leg instead of animating.
  const q = await browser.newContext({ reducedMotion: 'reduce', viewport: { width: 390, height: 844 } }); open.push(q);
  const r = await q.newPage(); r.errors = []; r.on('pageerror', e => r.errors.push(e.message));
  await r.route('file:///**', rt => { let f = decodeURIComponent(new URL(rt.request().url()).pathname); if (!f.startsWith(ROOT)) f = path.join(ROOT, f); if (f.endsWith('/')) f += 'index.html'; return fs.existsSync(f) ? rt.fulfill({ path: f }) : rt.fulfill({ status: 404, body: '' }); });
  await r.goto(APP); await r.waitForFunction(() => window.__lm && window.__lm.map && window.__lm.map.tier > 0); await r.waitForTimeout(800);
  assert.equal(await r.evaluate(() => window.__lm.motion.life.on), false, 'no city motion under reduced motion');
  await r.evaluate(() => window.__lm.move('excalibur', 'bellagio')); await r.waitForTimeout(300);
  await r.click('#sheetBody [data-playopt="0"]'); await r.waitForTimeout(400);
  assert.match(await r.innerText('#pbToggle'), /Next leg/);
  const s0 = await r.evaluate(() => window.__lm.motion.state().seg);
  await r.click('#pbToggle'); await r.waitForTimeout(200);
  assert.equal(await r.evaluate(() => window.__lm.motion.state().seg), s0 + 1);
  assert.deepEqual(r.errors, []);
});

await browser.close();
console.log(`\n${passed} passed, ${failed.length} failed`);
if (failed.length) process.exit(1);
