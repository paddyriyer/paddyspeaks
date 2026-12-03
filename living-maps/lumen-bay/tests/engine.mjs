// Living Maps engine tests (no network, no DOM). Run: node living-maps/lumen-bay/tests/engine.mjs
import fs from 'node:fs'; import vm from 'node:vm'; import path from 'node:path'; import { fileURLToPath } from 'node:url';
const dir = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const ctx = vm.createContext({ console }); ctx.globalThis = ctx;
for (const f of ['data.js', 'engine.js']) vm.runInContext(fs.readFileSync(path.join(dir, f), 'utf8'), ctx, { filename: f });
const { LM, LM_DATA: D } = ctx;
let fails = 0; const ok = (c, msg) => { if (!c) { fails++; console.error('FAIL', msg); } };
const base = (o) => Object.assign({ now: D.trip.now, deadline: D.trip.show.at - D.trip.show.buffer, tags: {}, avoid: [], easy: false, stepFree: false, free: false,
  serendipity: 0.3, hideSponsored: false, history: D.history, reviews: D.reviews, signals: D.signals, learned: {}, taste: false, surprise: false }, o);
function run(text, o) {
  const q = LM.parse(text);
  const c = base({ tags: q.tags, avoid: q.avoid, easy: !!q.easy, stepFree: !!q.stepFree, free: !!q.free, taste: q.taste, surprise: q.surprise, ...(o || {}) });
  if (q.deadline) c.deadline = q.deadline - 15;
  if (q.minutes) c.deadline = Math.min(c.deadline, c.now + q.minutes);
  return { q, plans: LM.plan(c), c };
}
// parsing
let r = LM.parse('Two hours before my show at 7:30. Music, not much walking');
ok(r.minutes === 120 && r.deadline === 19 * 60 + 30 && r.tags.music && r.easy, 'parse music request ' + JSON.stringify(r));
r = LM.parse('something like the mousse I had, no shopping, step-free');
ok(r.taste && r.avoid.includes('shopping') && r.stepFree, 'parse taste request');
// plans exist, are feasible and diverse
for (const t of ['Music, not much walking', 'Something sweet then somewhere quiet', 'Surprise me', 'More like what I had', 'art and history', 'kids with us, step-free please']) {
  const { plans, c } = run(t);
  ok(plans.length >= 2, `${t}: at least two plans (got ${plans.length})`);
  for (const p of plans) {
    ok(p.end <= c.deadline, `${t}/${p.id}: back before the show`);
    if (c.stepFree) ok(p.legs.every(l => !l.steps) && p.stops.every(s => s.p.stepFree && !s.live.liftOut), `${t}/${p.id}: step-free`);
    if (c.easy) ok(p.m <= 2200, `${t}/${p.id}: easy pace walk cap`);
  }
  console.log(t.padEnd(36), plans.map(p => `${p.id}: ${p.seq.join('>')} ${Math.round(p.m)}m back ${LM.clock(p.end)}`).join(' | '));
}
// live signals change plans: the terrace lift is out, so a step-free sunset request avoids it
let x = run('sunset view, step-free', { now: 17 * 60 + 50 });
ok(x.plans.every(p => !p.seq.includes('terrace')), 'lift-out terrace excluded for step-free');
// sponsored places can be hidden and never get a ranking boost from paying
x = run('something sweet', { hideSponsored: true });
ok(x.plans.every(p => !p.seq.includes('gelato')), 'hidden sponsored');
// sold-out dish is not recommended in taste memory
const like = LM.moreLike(D.history, D.trip.now, D.reviews, D.signals);
ok(!like.some(l => l.dish.id === 'darkchoc'), 'sold-out dish not suggested');
ok(!like.some(l => l.dish.id === 'mousse'), 'already-had dish not re-suggested by default');
console.log('more like:', like.slice(0, 4).map(l => `${l.dish.name} @ ${l.place.name} (because ${l.because.name}; ${l.shared.join('/')})`).join('; '));
// reports expire as the clock moves
ok(LM.activeSignals(D.signals, D.trip.now).length > LM.activeSignals(D.signals, D.trip.now + 60).length, 'reports expire');
// dish-level reviews: recent bad report pulls the live score down
const mo = LM.dishReviews('mousse', D.trip.now, D.reviews);
ok(mo.score > 3 && mo.nowScore < mo.score, 'mousse live score below its weighted score ' + JSON.stringify([mo.score, mo.nowScore]));
// a thin record cannot outrank a deep one on a single glowing review
const vb = LM.bestDishes('velluto', D.trip.now, D.reviews, D.signals);
ok(vb[0].dish.id === 'mousse' && vb.find(x => x.dish.id === 'affogato').n === 1, 'one review does not outrank three: ' + vb.map(x => x.dish.id));
// deterministic
ok(JSON.stringify(run('music').plans.map(p => p.seq)) === JSON.stringify(run('music').plans.map(p => p.seq)), 'deterministic');
// speak first: one nudge, only for a matching moment that is reachable in time
const n = LM.nudge(base({ tags: { music: 1 } }), []);
ok(n && n.p.id === 'rehearsal' && n.lead >= n.walk, 'music nudge for the open rehearsal ' + (n && n.p.id));
ok(!LM.nudge(base({ tags: { music: 1 } }), ['rehearsal']) || LM.nudge(base({ tags: { music: 1 } }), ['rehearsal']).p.id !== 'rehearsal', 'dismissed nudge stays dismissed');
ok(!LM.nudge(base({ tags: {} }), []), 'no wishes, no nudge');
if (fails) { console.error(fails + ' failure(s)'); process.exit(1); }
console.log('✓ living-maps engine');
