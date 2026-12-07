// Living Maps — the keynote. A guided demonstration that runs on the real engine, on its own
// state: it never touches the visitor's saved journey, and every scene can be replayed from the
// start (each scene's state is the previous scenes' requests, replayed through LMX).
// Nothing here is typed as a result: every answer on screen is the engine's own reply.
(function () {
  'use strict';
  const X = window.LMX, $ = s => document.querySelector(s);
  const B = (a, b) => X.bearing(X.data.P[a].ll, X.data.P[b].ll);
  // Each scene: label, caption, how the state moves (pure, through the engine), how it is shown.
  const SCENES = [
    { k: 'Street level', cap: 'Day 2, 7:45 am, outside the Excalibur. The world at eye height: a simulated street view of the 3D map, with every anchor on its real coordinates.', ms: 9000,
      state: s => X.act(X.act(s, { type: 'chapter', id: 'B' }), { type: 'free' }),
      show: a => { a.closeSheet(); a.setView('spatial', { force: true, facing: B('excalibur', 'nyny') }); } },
    { k: 'Ask the world', cap: '“I want exceptional coffee, not another chain.” The map remembers the “no chains” and anchors distinctive coffee in front of you.', ms: 9000,
      state: s => X.say(s, 'I want exceptional coffee, not another chain.'),
      show: (a, later) => { a.setView('spatial', { force: true, facing: B('excalibur', 'caffe-lavazza') }); later(4200, () => a.setView('world')); } },
    { k: 'The experience', cap: 'Not a pin: the espresso. Dish-level reviews (simulated samples), diet, how long a visit takes, and whether it fits the morning. The image is illustrative.', ms: 9500,
      state: s => s,
      show: a => { a.setView('world'); a.openPlace('caffe-lavazza'); } },
    { k: 'What you already paid for', cap: 'Three 24-hour bus passes, remembered. The Deuce now costs $0 extra, so it ranks on time and walking — not on a fare you have already paid. Then a simulated playback rides it: walk to the stop, the wait, the bus.', ms: 13000,
      state: s => X.say(s, 'We bought 24-hour bus passes for all three'),
      show: (a, later) => { a.setView('world'); a.move('excalibur', 'bellagio'); later(3200, () => a.playRoute({ speed: 4 })); } },
    { k: 'A report changes the route', cap: '5:00 pm. A simulated community report — a 25-minute queue at the Conservatory, confirmed twice — and the map proposes the Fountains instead. Amber means proposed: nothing changes yet.', ms: 11000,
      state: s => { s = X.act(X.act(s, { type: 'chapter', id: 'E' }), { type: 'free' }); s = X.act(s, { type: 'propose', place: 'conservatory', why: 'you asked' }); s = X.say(s, 'yes'); return X.act(s, { type: 'inject', event: 'queue' }); },
      show: a => { a.closeSheet(); a.setView('world'); a.flyTo(['gilleys', 'conservatory', 'fountains', 'amalfi']); } },
    { k: 'The map asks', cap: 'Approved. Then the map starts the conversation: something architectural nearby, while dinner and the show stay in view.', ms: 9500,
      state: s => X.nudge(X.say(s, 'Yes, swap'), { tag: 'architecture' }),
      show: a => { a.setView('world'); a.flyTo(['fountains', 'caesar-statue', 'amalfi', 'mystere']); } },
    { k: 'Will I still make my show?', cap: 'It plans backward from 8:30 pm at TI: the detour, dinner, the walk back, and an uncertainty band. An estimate, said as one.', ms: 12000,
      state: s => X.say(s, 'Will I still make my 9 PM show?'),
      show: (a, later) => { a.setView('world'); a.openSheet('transcript'); later(6500, () => a.openSheet('journey')); } },
    { k: 'Dinner at Amalfi', cap: '7:17 pm, Amalfi at Caesars Palace: the author’s rosemary bread with whipped ricotta — an AI reconstruction, labelled as one.', ms: 9500,
      state: s => { s = X.say(s, 'Accept'); return X.act(X.act(s, { type: 'chapter', id: 'F' }), { type: 'free' }); },
      show: a => { a.setView('world'); a.openPlace('amalfi'); } },
    { k: 'Back to TI', cap: 'Ways back for Mystère: the Deuce covered by passes, the walk, or a rideshare with no published fare. Ranked on time, walking and the extra cost — then played back on the street, at eye level.', ms: 14000,
      state: s => X.say(s, 'Compare ways back to TI'),
      show: (a, later) => { a.setView('world'); a.move('amalfi', 'ti'); later(3000, () => { a.closeSheet(); a.setView('spatial', { force: true }); }); later(4200, () => a.playRoute({ speed: 4 })); } },
    { k: 'Going home', cap: 'Day 5. The flight is the deadline: two hours early at LAS, so the latest you can leave is computed, not guessed.', ms: 9000,
      state: s => X.answer(X.act(s, { type: 'chapter', id: 'H' }), 'How do I get to the airport?'),
      show: a => { a.closeSheet(); a.setView('world'); a.flyTo(['excalibur', 'las']); } },
    { k: 'SFO to Sunnyvale', cap: 'Landing at SFO. It says what it does not hold — BART and Caltrain fares, the Millbrae connection — rather than guess.', ms: 9000,
      state: s => X.answer(X.answer(s, 'I have a big suitcase'), 'Compare SFO to Sunnyvale'),
      show: a => { a.setView('world'); a.flyTo(['sfo', 'sfo-bart', 'sunnyvale']); } },
    { k: 'Spatial Intelligence', cap: '', ms: 14000, finale: true, state: s => s, show: a => { a.closeSheet(); a.setView('world'); a.flyTo(['sfo', 'sunnyvale'], { pitch: 60 }); } },
  ];

  let i = -1, playing = false, timer = null, later = [], t0 = 0, raf = 0, on = false;
  const api = () => window.__lm;
  function stateAt(n) { let s = X.init({}); for (let j = 0; j <= n; j++) s = SCENES[j].state(s); return s; }
  function clearLater() { for (const t of later) clearTimeout(t); later = []; }
  function go(n) {
    if (n < 0 || n >= SCENES.length) return;
    clearLater(); clearTimeout(timer); cancelAnimationFrame(raf);
    i = n; const sc = SCENES[n], a = api();
    a.set(stateAt(n));
    sc.show(a, (ms, f) => later.push(setTimeout(f, ms)));
    finale(!!sc.finale);
    $('#knCap').innerHTML = `<small>${n + 1} / ${SCENES.length} · ${esc(sc.k)}</small>${esc(sc.cap)}`;
    bar();
    if (playing) { t0 = performance.now(); timer = setTimeout(() => (i < SCENES.length - 1 ? go(i + 1) : pause()), sc.ms); tick(); }
  }
  function bar() { $('#knBar').innerHTML = SCENES.map((_, j) => `<i class="${j < i ? 'done' : j === i ? 'on' : ''}"></i>`).join(''); }
  function tick() {
    const el = $('#knBar .on'); if (!el || !playing) return;
    el.style.setProperty('--p', Math.min(100, (performance.now() - t0) / SCENES[i].ms * 100) + '%');
    raf = requestAnimationFrame(tick);
  }
  function play() { playing = true; $('#knPlay').textContent = 'Pause'; $('#knPlay').setAttribute('aria-pressed', 'true'); go(i < 0 || i >= SCENES.length - 1 ? 0 : i); }
  function pause() { playing = false; clearTimeout(timer); cancelAnimationFrame(raf); $('#knPlay').textContent = 'Play'; $('#knPlay').setAttribute('aria-pressed', 'false'); const el = $('#knBar .on'); if (el) el.style.removeProperty('--p'); }
  function finale(show) {
    let f = $('#knFinale');
    if (!show) { if (f) f.remove(); return; }
    if (f) return;
    f = document.createElement('div'); f.id = 'knFinale'; f.className = 'kn-finale'; f.setAttribute('role', 'region'); f.setAttribute('aria-label', 'Closing statement');
    f.innerHTML = `<div><h2>Living Maps — Spatial Intelligence.</h2>
      <p>The world is the canvas. Conversation is the interface.<br>Curiosity is the engine. Experience is the destination.</p>
      <p>One map. One conversation. A million possibilities.</p>
      <p class="gps">GPS — Global Possibility System.</p></div>`;
    ($('#lm') || document.body).appendChild(f);
  }
  function start() {
    if (on) return; on = true;
    const a = api(); a.demo(true, X.init({}));
    document.body.classList.add('keynote-on'); $('#keynote').hidden = false;
    const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    playing = !reduce; $('#knPlay').textContent = playing ? 'Pause' : 'Play'; $('#knPlay').setAttribute('aria-pressed', String(playing));
    go(0);
    $('#knPlay').focus({ preventScroll: true });
  }
  function exit() {
    if (!on) return; on = false; pause(); clearLater(); finale(false); i = -1;
    $('#keynote').hidden = true; document.body.classList.remove('keynote-on');
    const a = api(); a.closeSheet(); a.demo(false); a.setView('world', { force: true });
    if (location.hash === '#keynote') history.replaceState(null, '', location.pathname + location.search);
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
  $('#knPlay').addEventListener('click', () => (playing ? pause() : play()));
  $('#knNext').addEventListener('click', () => go(Math.min(SCENES.length - 1, i + 1)));
  $('#knPrev').addEventListener('click', () => go(Math.max(0, i - 1)));
  $('#knExit').addEventListener('click', exit);
  document.addEventListener('keydown', e => {
    if (!on) return;
    if (e.key === 'Escape') { e.stopPropagation(); exit(); }
    else if (e.key === 'ArrowRight' && !/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) go(Math.min(SCENES.length - 1, i + 1));
    else if (e.key === 'ArrowLeft' && !/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) go(Math.max(0, i - 1));
  }, true);
  window.LMKeynote = { start, exit, go: n => go(n), get scene() { return i; }, get playing() { return playing; }, pause, scenes: SCENES.length };
  // The page may have asked for the keynote before this script loaded.
  if (location.hash === '#keynote') setTimeout(start, 0);
})();
