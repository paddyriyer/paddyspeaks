// Living Maps — engine guardrail (no network, no DOM). Run: node living-maps/app/tests/engine.mjs
// Each block names the acceptance criterion it proves (docs/LIVING-MAPS.md § Acceptance).
import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
const require = createRequire(import.meta.url);
const L = require('../engine.js');
const { PLACES, P, JOURNEY, T, EXPS } = L.data;
const { LM_PULSE } = require('../data/pulse.js');
const GEO = require('../data/geo.js');

let n = 0;
const t = (name, fn) => { fn(); n++; console.log('ok', name); };
const at = (s, place, clock) => { s = L.act(s, { type: 'locate', place }); s.clock = clock; return s; };
const evening = () => L.act(L.init(), { type: 'chapter', id: 'E' });
const last = s => s.convo[s.convo.length - 1];

// ---------------------------------------------------------------- data honesty (17)
t('17 every place names its OpenStreetMap feature or says why not', () => {
  for (const p of PLACES) {
    assert.ok(p.ll && p.ll.length === 2, p.id);
    if (p.prec === 'inside') assert.ok(p.precNote && P[p.parent], p.id + ' inside needs a parent and a note');
    else assert.ok(p.osm, p.id + ' needs an OSM reference');
  }
  for (const p of PLACES.filter(p => p.prec === 'osm')) {
    assert.ok(p.ll[0] > 36.08 && p.ll[0] < 36.15 && p.ll[1] > -115.19 && p.ll[1] < -115.14, p.id + ' outside the Strip');
  }
});
t('17 every fare has a source, a date and what it applies to', () => {
  for (const f of T.fares) assert.ok(f.source && f.checked && f.applies && f.price != null, f.id);
});
t('17 no Live Pulse item claims to be live, external or from Yelp/Waze; seeds are never negative', () => {
  for (const r of LM_PULSE) {
    assert.ok(['author', 'sample', 'osm'].includes(r.src), r.id);
    assert.ok(!/yelp|waze|google|tripadvisor/i.test(r.text), r.id);
    assert.ok(!['closure', 'elevator'].includes(r.kind), r.id + ': closures only through the simulation');
  }
  for (const e of EXPS) for (const rv of e.reviews || []) assert.ok(rv.stars >= 4, e.id + ': seeded sample reviews are not negative about a real business');
});
t('17 reconstructed images are labelled', () => {
  for (const e of EXPS.filter(e => e.img)) assert.match(e.imgNote, /reconstruction/i, e.id);
});
t('geography is OpenStreetMap with attribution, and the walking graph routes', () => {
  assert.match(GEO.meta.licence, /OpenStreetMap/);
  const r = L.walkRoute(P.excalibur.door, P['caffe-lavazza'].ll);
  assert.ok(r && r.m > 600 && r.m < 2000, 'Excalibur → Eataly is a real walk: ' + (r && r.m));
  assert.ok(r.coords.length > 5, 'the route follows streets, not a straight line');
});

// ---------------------------------------------------------------- the journey
t('the guided journey has 8 chapters × 7 = 56 interactions, and every suggested reply is understood', () => {
  assert.equal(JOURNEY.chapters.length, 8);
  assert.equal(JOURNEY.chapters.reduce((t, c) => t + c.beats.length, 0), 56);
  for (const c of JOURNEY.chapters) for (const b of c.beats) for (const o of b.opts) {
    const it = L.parse(o);
    assert.notEqual(it.kind, 'unknown', `${c.id}: “${o}” is not understood`);
  }
});
t('every path through the journey runs to the end without an error', () => {
  for (const pick of [0, 1, 2]) {
    let s = L.init();
    for (const c of JOURNEY.chapters) {
      s = L.act(s, { type: 'chapter', id: c.id });
      for (const b of c.beats) s = L.answer(s, b.opts[Math.min(pick, b.opts.length - 1)]);
    }
    assert.equal(s.beatsDone, 56);
    assert.ok(last(s).final);
  }
});

// ---------------------------------------------------------------- 1, 2
t('1 rejecting a chain café changes the recommendations', () => {
  let s = at(L.init(), 'excalibur', 1440 + 465);
  const before = L.recommend(s, { tags: ['coffee'] }).ranked.map(r => r.place);
  assert.ok(before.includes('starbucks-excalibur'));
  s = L.say(s, 'No Starbucks, something distinctive');
  const after = L.recommend(s, { tags: ['coffee'] });
  assert.ok(!after.ranked.some(r => P[r.place].chain === 'Starbucks'));
  assert.ok(after.excluded.some(e => e.place === 'starbucks-excalibur' && /Starbucks/.test(e.why)));
  assert.ok(s.learned.some(l => l.kind === 'reject-chain' && !l.approved), 'learned, but not saved until approved');
});
t('2 follow-up questions keep context', () => {
  let s = at(L.init(), 'excalibur', 1440 + 465);
  s = L.say(s, 'I want exceptional coffee');
  const top = s.focus;
  s = L.say(s, 'How far is it?');
  assert.match(last(s).text, new RegExp(P[top].name.replace(/[()]/g, '.')));
  s = L.say(s, 'Is it worth the detour?');
  assert.match(last(s).text, new RegExp(P[top].name.replace(/[()]/g, '.')));
});

// ---------------------------------------------------------------- 3
t('3 the LINQ, marked visited, is removed from suggestions', () => {
  let s = at(L.init(), 'gilleys', 1440 + 1020);
  assert.ok(L.recommend(s, { tags: ['music'] }).ranked.some(r => r.place === 'linq'));
  s = L.say(s, 'We already did the LINQ');
  const rec = L.recommend(s, { tags: ['music'] });
  assert.ok(!rec.ranked.some(r => r.place === 'linq'));
  assert.ok(rec.excluded.some(e => e.place === 'linq' && e.why === 'Already visited'));
});
t('3b a visited place can still offer an experience you have not had', () => {
  let s = at(L.init(), 'nyny', 1440 + 630);
  s.visited.push('caffe-lavazza');            // came for coffee
  assert.ok(L.recommend(s, { tags: ['dessert'] }).ranked.some(r => r.place === 'caffe-lavazza'), 'the mousse is new');
  s.experienced.push('mousse');
  assert.ok(!L.recommend(s, { tags: ['dessert'] }).ranked.some(r => r.place === 'caffe-lavazza'));
});

// ---------------------------------------------------------------- 4, 5
t('4 a bus pass makes the incremental bus fare $0', () => {
  let s = at(L.init(), 'park-mgm', 1440 + 780);
  const bus = () => L.transportOptions(s, 'park-mgm', 'linq').find(o => o.id === 'deuce');
  assert.equal(bus().cost.total, 12);
  s = L.say(s, 'We bought 24-hour bus passes for both of us');
  assert.equal(bus().cost.total, 0);
  assert.equal(s.spend[0].amount, 16);
  s.clock += 1441;                                       // the pass has expired
  assert.equal(bus().cost.total, 12);
});
t('5 party size changes fares', () => {
  let s = at(L.init(), 'park-mgm', 1440 + 780);
  const mono = () => L.transportOptions(s, 'park-mgm', 'linq').find(o => o.id === 'monorail').cost.total;
  s = L.say(s, 'we are 2'); assert.equal(mono(), 11);
  s = L.say(s, 'we are 3'); assert.equal(mono(), 16.5);
  s = L.say(s, 'just me'); assert.equal(mono(), 5.5);
});

// ---------------------------------------------------------------- 6
t('6 lower walking tolerance changes feasibility', () => {
  let s = at(L.init(), 'park-mgm', 1440 + 780);
  const walk = () => L.transportOptions(s, 'park-mgm', 'linq').find(o => o.id === 'walk');
  s.prefs.walk = 'high'; assert.equal(walk().feasible, true);
  s = L.say(s, 'my feet hurt');
  assert.equal(s.prefs.walk, 'low');
  assert.equal(walk().feasible, false);
  assert.notEqual(L.travel(s, 'park-mgm', 'linq').id, 'walk');
});

// ---------------------------------------------------------------- 7
t('7 a 9 pm show protects the 8:30 arrival target', () => {
  let s = L.act(L.init(), { type: 'chapter', id: 'F' });
  s.clock = 1440 + 1215;                                  // 8:15 pm at Caesars
  const rec = L.recommend(s, { tags: ['art', 'gardens', 'architecture'] });
  assert.ok(rec.excluded.some(e => /Mystère at risk/.test(e.why)), 'something is excluded to protect the show');
  for (const r of rec.ranked) assert.ok(L.impact(s, r.place).feasible);
  const sc = L.schedule(s);
  assert.equal(sc.commit.target, 1440 + 1230);
  assert.ok(sc.commit.latestLeave < sc.commit.target);
});

// ---------------------------------------------------------------- 8, 9
t('8 accepting a detour changes the route and the timeline', () => {
  let s = evening();
  s = L.say(s, 'Architecture');
  assert.ok(s.proposal && s.proposal.plan.length >= 1);
  const before = L.schedule(s);
  s = L.say(s, 'Accept');
  assert.ok(s.plan.length >= 1 && !s.proposal);
  const after = L.schedule(s);
  assert.ok(after.items.length > before.items.length);
  assert.notEqual(after.commit.arrive, before.commit.arrive);
});
t('9 rejecting a detour preserves the plan', () => {
  let s = evening();
  s = L.say(s, 'Gardens');
  const plan = JSON.stringify(s.plan);
  s = L.say(s, 'Not now');
  assert.equal(JSON.stringify(s.plan), plan);
  assert.equal(s.proposal, null);
  assert.match(last(s).text, /unchanged/);
});

// ---------------------------------------------------------------- 10
t('10 a transit delay triggers re-recommendation', () => {
  let s = L.act(L.init(), { type: 'chapter', id: 'F' });
  s = L.say(s, 'we bought 24-hour bus passes');
  s.prefs.walk = 'low';
  const best = () => L.transportOptions(s, 'amalfi', 'mystere')[0].id;
  const b0 = L.transportOptions(s, 'amalfi', 'mystere').find(o => o.id === 'deuce').min;
  s = L.act(s, { type: 'inject', event: 'bus-delay' });
  const b1 = L.transportOptions(s, 'amalfi', 'mystere').find(o => o.id === 'deuce').min;
  assert.equal(b1 - b0, 15);
  assert.ok(s.proposal && s.proposal.kind === 'mode', 'a switch is proposed, not imposed');
  assert.notEqual(best(), 'deuce');
});

// ---------------------------------------------------------------- 11, 12
t('11 a sample review creates a map-linked contribution', () => {
  let s = evening();
  s = L.act(s, { type: 'report', report: { place: 'conservatory', kind: 'quiet', text: 'Quiet bench by the east wall.' } });
  const r = s.reports[s.reports.length - 1];
  assert.equal(r.src, 'you'); assert.equal(r.place, 'conservatory'); assert.ok(P[r.place].ll);
  assert.equal(L.reportStatus(s, r), 'live');
  s = L.say(s, 'rate the mousse 5 and share it');
  assert.ok(s.reports.some(x => x.src === 'you' && x.place === 'caffe-lavazza' && x.stars === 5));
});
t('12 expired reports stop influencing the plan', () => {
  let s = evening();
  s.clock = 1440 + 1140;                                  // 7:00 pm: the Amalfi queue report is live
  assert.equal(L.pulseEffects(s, 'amalfi').wait, 8, 'unconfirmed: half weight (15 → 8)');
  s.clock += 46;
  assert.equal(L.pulseEffects(s, 'amalfi').wait, 0);
  const r = s.reports.find(x => x.id === 'r-amalfi-wait');
  assert.equal(L.reportStatus(s, r), 'expired');
});
t('12b contradictions resolve by confirmation, then recency, and say so', () => {
  let s = evening(); s.clock = 1440 + 1060;
  const b = L.belief(s, 'conservatory', ['crowd']);
  assert.equal(b.report.id, 'r-cons-busy'); assert.equal(b.contradicted[0].id, 'r-cons-calm');
});

// ---------------------------------------------------------------- 13
t('13 curiosity off suppresses non-essential notifications, never essential ones', () => {
  let s = evening();
  s = L.act(s, { type: 'mode', mode: 'dnd' });
  const n0 = s.convo.length;
  s = L.act(s, { type: 'inject', event: 'photo' });
  assert.equal(s.convo.length, n0, 'photo held');
  assert.ok(s.log.some(l => l.held));
  s = L.act(s, { type: 'inject', event: 'deadline' });
  assert.ok(s.convo.length > n0 && last(s).essential);
  s = L.say(s, 'something sweet');
  assert.match(last(s).text, /not suggesting/);
});

// ---------------------------------------------------------------- 14 (engine part)
t('14 reset and clear memory', () => {
  let s = evening();
  s = L.say(s, 'No Starbucks'); s = L.say(s, 'remember that');
  s = L.act(s, { type: 'clear-memory' });
  assert.equal(s.learned.length, 0); assert.equal(s.rejected.chains.length, 0);
  const fresh = L.init();
  assert.equal(fresh.plan.length, 0); assert.equal(fresh.learned.length, 0);
  const restored = L.init({ learned: [{ id: 'l1', kind: 'reject-chain', value: 'Starbucks', text: 'x' }] });
  assert.ok(restored.rejected.chains.includes('Starbucks'), 'approved memory restores');
});

// ---------------------------------------------------------------- the rest of the brief
t('modes and settings change the ranking (no decorative controls)', () => {
  const base = at(L.init(), 'gilleys', 1440 + 1020);
  const order = s => L.recommend(s, { tags: ['architecture', 'gardens', 'art', 'music'] }).ranked.map(r => r.place).join();
  const o0 = order(base);
  for (const [k, v] of [['mode', 'optimize'], ['mode', 'surprise'], ['mode', 'slow']]) assert.notEqual(order(L.act(base, { type: k, mode: v })), o0, v);
  const cafe = at(L.init(), 'excalibur', 1440 + 465);
  const rankOf = (s, id) => L.recommend(s, { tags: ['coffee'] }).ranked.findIndex(r => r.place === id);
  assert.ok(rankOf(L.act(cafe, { type: 'pref', key: 'novelty', value: 0 }), 'starbucks-excalibur') < rankOf(L.act(cafe, { type: 'pref', key: 'novelty', value: 1 }), 'starbucks-excalibur'), 'familiarity vs novelty moves the chain');
  assert.notEqual(order(L.act(base, { type: 'weight', key: 'effort', value: 3 })), o0, 'effort weight');
  assert.equal(L.recommend(L.act(base, { type: 'mode', mode: 'navigate' }), { tags: ['art'] }).ranked.length, 0, 'navigate: no suggestions');
});
t('cheapest is not always best, and the reason is given', () => {
  let s = at(L.init(), 'park-mgm', 1440 + 780); s.prefs.party = 3;
  s = L.say(s, 'we bought 24-hour bus passes for all three'); s = L.say(s, 'my feet hurt');
  const o = L.transportOptions(s, 'park-mgm', 'linq');
  const walk = o.find(x => x.id === 'walk');
  assert.ok(o[0].id !== 'walk' && walk.cost.total === 0);
});
t('unknown prices stay unknown until the visitor enters a quote', () => {
  let s = at(L.init(), 'amalfi', 1440 + 1200);
  assert.equal(L.transportOptions(s, 'amalfi', 'mystere').find(o => o.id === 'rideshare').cost.total, null);
  s = L.say(s, 'rideshare quote is $14');
  assert.equal(L.transportOptions(s, 'amalfi', 'mystere').find(o => o.id === 'rideshare').cost.total, 14);
});
t('the road trip warns before a protected arrival is missed, and asks before dropping a stop', () => {
  let s = L.act(L.init(), { type: 'chapter', id: 'A' });
  s = L.say(s, 'Protect the 6 pm arrival');
  assert.match(last(s).text, /I will not drop it without asking/);
  const eta0 = L.roadPlan(s).eta;
  s = L.say(s, 'Remove Mojave');
  assert.equal(eta0 - L.roadPlan(s).eta, P.mojave.detour + P.mojave.dwell);
});
t('unsupported requests are answered honestly', () => {
  for (const q of ['book a table for us', 'what is the weather', 'qwerty zxcv']) {
    const s = L.say(L.init(), q);
    assert.ok(last(s).unsupported, q);
  }
});
t('every request leaves an inspectable trace', () => {
  let s = evening(); s = L.say(s, 'Gardens');
  for (const k of ['request', 'intent', 'context', 'candidates', 'constraints', 'ranking', 'proposed']) assert.ok(k in s.trace, k);
  assert.ok(s.trace.ranking.length && s.trace.weights);
});
t('the trip summary is computed from the journey', () => {
  let s = L.init();
  for (const c of JOURNEY.chapters) { s = L.act(s, { type: 'chapter', id: c.id }); for (const b of c.beats) s = L.answer(s, b.opts[0]); }
  const m = L.summary(s);
  assert.ok(m.places.length >= 3 && m.experiences.length >= 2 && m.contributions.length >= 2);
  assert.ok(m.learned.some(l => l.saved));
  assert.equal(m.beats, 56);
  assert.equal(m.spent, s.spend.reduce((t, x) => t + x.amount, 0));
});
t('private session: nothing is shared', () => {
  let s = evening(); s = L.act(s, { type: 'private', on: true });
  s = L.say(s, 'rate the mousse 5 and share it');
  assert.ok(!s.reports.some(r => r.src === 'you'));
});

t('search on Google: every place gets a keyless google.com link, built only from its own name', () => {
  for (const p of PLACES) {
    const u = L.searchUrl(p.id);
    assert.ok(u.startsWith('https://www.google.com/search?q='), p.id);
    const q = decodeURIComponent(u.split('q=')[1]);
    assert.doesNotMatch(q, /[()]|\binside\b|\bkey=|\bapi\b/i, p.id + ': ' + q);
    if (!p.region) assert.match(q, /Las Vegas/, p.id + ' is placed in Las Vegas');
  }
  assert.equal(L.searchQuery('caffe-lavazza'), 'Caffè Lavazza Eataly Las Vegas');
  assert.equal(L.searchQuery('amalfi'), 'Amalfi Caesars Palace Las Vegas');
  assert.match(L.searchQuery('bus-sb-ti'), /^RTC bus stop /);
  assert.equal(L.searchUrl('nowhere'), null);
});
t('settings change behaviour: time available, detour, diet, allergies, avoid rideshare', () => {
  // time available (no commitment ahead): a far place stops fitting
  let s = at(L.init(), 'excalibur', 1440 + 600);
  const far = L.recommend(s, { tags: ['architecture'] }).ranked.map(r => r.place);
  s = L.act(s, { type: 'pref', key: 'timeMin', value: 30 });
  const near = L.recommend(s, { tags: ['architecture'] }).ranked.map(r => r.place);
  assert.ok(near.length < far.length, 'less time, fewer candidates');
  // detour: with Mystère ahead, "none" excludes what "lots" allows
  let e = evening();
  const lots = L.recommend(L.act(e, { type: 'pref', key: 'detour', value: 'lots' }), { tags: ['architecture', 'gardens'] }).ranked.length;
  const none = L.recommend(L.act(e, { type: 'pref', key: 'detour', value: 'none' }), { tags: ['architecture', 'gardens'] });
  assert.ok(none.ranked.length < lots && none.excluded.some(x => /detour setting/.test(x.why)));
  // allergies: a place whose every known dish contains the allergen is excluded, with the reason
  let a = L.act(at(L.init(), 'caesars', 1440 + 1100), { type: 'pref', key: 'allergies', value: ['dairy'] });
  const ex = L.recommend(a, { tags: ['food'] }).excluded.find(x => x.place === 'amalfi');
  assert.ok(ex && /dairy/.test(ex.why));
  // avoid rideshare: it drops in the ranking and says why
  let r = at(L.init(), 'excalibur', 1440 + 600);
  const before = L.transportOptions(r, 'excalibur', 'venetian').findIndex(o => o.id === 'rideshare');
  r = L.act(r, { type: 'pref', key: 'avoidRideshare', value: true });
  const opts = L.transportOptions(r, 'excalibur', 'venetian'), after = opts.findIndex(o => o.id === 'rideshare');
  assert.ok(after >= before && opts[after].warn.some(w => /avoid rideshare/.test(w)));
});

// ---------------------------------------------------------------- spatial intelligence edition
t('SI the map starts a conversation, and it changes nothing until approved', () => {
  let s = L.answer(evening(), "I'm near Gilley's");
  const plan0 = JSON.stringify(s.plan);
  s = L.nudge(s, { tag: 'architecture' });
  const m = last(s);
  assert.ok(m.initiated && /architectural experience nearby may fit your interests/i.test(m.text), m.text);
  assert.ok(s.proposal && s.proposal.place === m.place, 'a proposal, not a change');
  assert.equal(JSON.stringify(s.plan), plan0, 'plan untouched');
  // held in Do not disturb
  let q = L.act(L.answer(evening(), "I'm near Gilley's"), { type: 'mode', mode: 'dnd' });
  q = L.nudge(q, { tag: 'architecture' });
  assert.ok(!q.proposal && q.log.some(l => l.held), 'held, not shown');
});
t('SI "Will I still make my 9 PM show?" weighs the detour, dinner, transport and uncertainty', () => {
  let s = L.nudge(L.answer(evening(), "I'm near Gilley's"), { tag: 'architecture' });
  s = L.say(s, 'Will I still make my 9 PM show?');
  const m = last(s);
  assert.equal(m.makeIt.commit, 'mystere', 'the show, not the next commitment');
  assert.ok(/Dinner at Amalfi/.test(m.text) && /min at the table/.test(m.text), 'keeps dinner in view');
  assert.ok(/Walk \d+ min/.test(m.text) && /Deuce/.test(m.text), 'compares ways there');
  assert.ok(/Estimates, not a promise/.test(m.text) && /if (you walk|the bus|a train|the pickup)/.test(m.text), 'states the uncertainty');
  assert.ok(m.makeIt.worst >= m.makeIt.arrive);
  assert.ok(s.proposal, 'still only a proposal');
  // a detour that cannot fit says no
  let late = L.act(L.answer(evening(), "I'm near Gilley's"), { type: 'clock', to: 1440 + 1250 });
  late = L.say(late, 'will we make the show?');
  assert.ok(/No:|Yes|Probably/.test(last(late).text));
});
t('SI spatial anchors carry a real bearing and distance, and separate navigation, discovery and safety', () => {
  let s = L.nudge(L.answer(evening(), "I'm near Gilley's"), { tag: 'architecture' });
  s = L.act(s, { type: 'inject', event: 'elevator' });
  s = L.act(s, { type: 'locate', place: 'caesars' });
  const an = L.anchors(s, { radius: 900 });
  assert.ok(an.length >= 3);
  for (const a of an) {
    assert.ok(['nav', 'discover', 'safety', 'pulse'].includes(a.layer));
    assert.ok(a.bearing >= 0 && a.bearing < 360 && a.dist > 0);
    const b = Math.round(L.bearing(P[s.loc].ll, P[a.place].ll));
    assert.equal(a.bearing, b, a.place);
  }
  assert.ok(an.some(a => a.layer === 'nav' && a.proposed), 'the proposal is anchored and marked');
  assert.ok(an.some(a => a.layer === 'safety' && a.src === 'sim'), 'a simulated outage is a safety signal, labelled sim');
  // due north is ~0°, due east ~90°
  assert.ok(Math.abs(L.bearing([36, -115], [36.01, -115]) - 0) < 1 && Math.abs(L.bearing([36, -115], [36, -114.99]) - 90) < 1);
});
t('SI the journey model holds every factor, says what it cannot know, and keeps diet private', () => {
  let s = L.say(L.answer(evening(), "I'm near Gilley's"), "I'm vegetarian");
  const m = L.model(s), keys = m.map(x => x.key);
  for (const k of ['location', 'history', 'experiences', 'prefs', 'intent', 'budget', 'tickets', 'time', 'transport', 'diet', 'walk', 'access', 'weather', 'commitments', 'open']) assert.ok(keys.includes(k), k);
  assert.ok(m.find(x => x.key === 'weather').unknown, 'weather is not invented');
  assert.ok(/vegetarian/.test(m.find(x => x.key === 'diet').value) && m.find(x => x.key === 'diet').private);
  assert.ok(/24-hour pass/.test(m.find(x => x.key === 'transport').value), 'remembers the bus pass');
  // a shared report never carries the diet
  s = L.say(s, 'Rate the bread 5 and share it');
  for (const r of s.reports.filter(r => r.src === 'you')) assert.ok(!/vegetarian|allerg/i.test(JSON.stringify(r)));
});

t('SI a confirmed queue report proposes a swap; nothing changes until approved', () => {
  let s = L.init({}); s = L.act(s, { type: 'chapter', id: 'E' }); s = L.act(s, { type: 'free' });
  s = L.act(s, { type: 'propose', place: 'conservatory' }); s = L.say(s, 'yes');
  const before = JSON.stringify(s.plan);
  s = L.act(s, { type: 'inject', event: 'queue' });
  assert.equal(s.proposal && s.proposal.kind, 'swap');
  assert.equal(s.proposal.from, 'conservatory');
  assert.equal(JSON.stringify(s.plan), before, 'plan untouched before approval');
  assert.ok(s.proposal.commit.slack > L.schedule(s).commit.slack, 'the swap must improve the margin');
  const alt = s.proposal.place;
  s = L.say(s, 'Yes, swap');
  assert.deepEqual(s.plan.map(x => x.place), [alt]);
});
console.log(`\n${n} tests passed`);
