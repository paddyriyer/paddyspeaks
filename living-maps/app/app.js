// Living Maps — the app. Draws the engine's state; decides nothing.
// One state object (S). Every change goes through LMX.say / LMX.answer / LMX.act / LMX.nudge, then render().
// Four views share one world: World (the 3D map), Spatial (anchors in a street view or the camera),
// Experience (a place, opened as a sheet) and Companion (voice-first, for walking).
// Storage: the session in sessionStorage (ps-lm-session); approved memory and opted-in settings
// in localStorage (ps-lm-memory); the theme (ps-lm-theme). A private session writes neither.
(function () {
  'use strict';
  const X = window.LMX, D = X.data, P = D.P, IMG = (window.LM_IMAGERY || { places: {} }).places;
  const $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const KEY_S = 'ps-lm-session', KEY_M = 'ps-lm-memory', KEY_T = 'ps-lm-theme';
  const mq = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  const SRC = { author: ['src-author', 'Author’s trip · historical'], sample: ['src-sample', 'Simulated sample'], osm: ['src-osm', 'OpenStreetMap'], you: ['src-you', 'You'], sim: ['src-sim', 'Simulated event'], place: ['src-osm', 'About the place'] };
  const TRANSIT = new Set(['bus', 'tram', 'monorail', 'station']);
  const wide = () => window.innerWidth >= 1100;

  let S, view = 'world', map, spatial, motion, lifeOn = !mq.matches, sheet = { kind: null, arg: null, size: 'half' }, playing = null, speed = 1, lastFitKey = '',
    move = { from: null, to: null, sel: 0 }, pulseFilter = 'all', lastSaid = 0, comp = { speak: false, driving: false }, listening = null;

  // ---------------------------------------------------------------- storage (never required)
  const ss = {
    get(k) { try { return JSON.parse(sessionStorage.getItem(k)); } catch (e) { return null; } },
    set(k, v) { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
    del(k) { try { sessionStorage.removeItem(k); } catch (e) {} },
  };
  const ls = {
    get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
    del(k) { try { localStorage.removeItem(k); } catch (e) {} },
  };
  let demo = false;   // the keynote runs on its own state and never saves it
  function save() {
    if (demo) return;
    if (S.private) { ss.del(KEY_S); return; }
    ss.set(KEY_S, Object.assign({}, S, { convo: S.convo.slice(-240), traces: S.traces.slice(0, 8) }));
    if (S.prefs.memory === 'device') ls.set(KEY_M, { prefs: S.prefs, weights: S.weights, learned: S.learned.filter(l => l.approved) });
    else { const m = S.learned.filter(l => l.approved); if (m.length) ls.set(KEY_M, { learned: m }); else ls.del(KEY_M); }
  }
  function fresh() {
    const mem = demo ? {} : ls.get(KEY_M) || {};
    let s = X.init({ prefs: mem.prefs, learned: mem.learned });
    if (mem.weights) s.weights = Object.assign(s.weights, mem.weights);
    return s;
  }

  // ---------------------------------------------------------------- state changes
  function commit(next, o = {}) { S = next; save(); render(o); }
  function send(text) {
    text = String(text || '').trim(); if (!text) return;
    const beat = S.chapter && X.currentBeat(S);
    commit(beat ? X.answer(S, text) : X.say(S, text));
    const lm = S.convo[S.convo.length - 1];
    if (lm && lm.summary) openSheet('trip');
    if (lm && lm.why) openSheet('why');
    if (lm && lm.recs && lm.recs.length && view === 'world') flash('Suggestions anchored on the map');
  }
  function act(a, o) { commit(X.act(S, a), o); }
  function nudge(tag) { const n = S.convo.length; commit(X.nudge(S, tag ? { tag } : {})); if (S.convo.length === n) toast('Nothing worth interrupting you for right now'); }

  // ---------------------------------------------------------------- render
  function render(o = {}) {
    renderTop(); renderRibbon(); renderProposal(); renderWorld(o); renderSpatial(); renderCompanion(); renderTruth();
    if (sheet.kind && !o.keepSheet) renderSheet();
    speakNew();
  }
  const regionOf = id => { const p = P[id]; return !p ? 'strip' : p.region === 'road' ? 'road' : p.region === 'bay' ? 'bay' : 'strip'; };
  function nextInfo() {
    if (S.region === 'road') { const r = X.roadPlan(S), c = S.commitments.find(x => x.id === 'checkin' && x.status !== 'cancelled'); return { text: `Arrive ≈ ${X.fmtTime(r.eta)}`, sub: c ? `target ${X.fmtTime(c.at)}` : 'road trip', st: c && c.fixed && r.eta > c.at ? 'risk' : 'ok' }; }
    const k = X.schedule(S).commit;
    if (!k) return { text: 'No commitment ahead', sub: S.plan.length ? `${S.plan.length} stop${S.plan.length > 1 ? 's' : ''} planned` : 'nothing fixed', st: 'none' };
    return { text: `${k.c.title.replace(/ \(.*\)$/, '')} ${X.fmtTime(k.c.at)}`, sub: `leave by ${X.fmtTime(k.latestLeave)} · ${k.slack >= 0 ? k.slack + ' min spare' : -k.slack + ' min late'}`, st: k.status };
  }
  function renderTop() {
    $('#clock').textContent = X.fmtDay(S.clock);
    $('#where').textContent = P[S.loc] ? P[S.loc].name.replace(/ \(.*\)$/, '') : '';
    const n = nextInfo(), nb = $('#nextBtn');
    nb.className = 'next glass st-' + n.st;
    nb.innerHTML = `<span class="nt">${esc(n.text)}</span><span class="ns">${esc(n.sub)}${n.st !== 'none' ? ' (est.)' : ''}</span>`;
    nb.setAttribute('aria-label', `Next: ${n.text}, ${n.sub}. Times are estimates.`);
    $('#modeLbl').textContent = D.MODES[S.mode].label;
    for (const b of $$('#views [role="tab"]')) b.setAttribute('aria-selected', b.dataset.to === view ? 'true' : 'false');
    document.body.dataset.view = view;
    document.body.classList.toggle('driving', view === 'companion' && comp.driving);
  }
  function lastMap() { for (let i = S.convo.length - 1; i >= 0; i--) { const m = S.convo[i]; if (m.who === 'map' || m.who === 'chapter-end') return m; } return null; }
  function chips() {
    const beat = S.chapter && X.currentBeat(S), m = lastMap();
    if (beat) return { list: beat.beat.opts, sug: false };
    if (m && m.opts && S.convo[S.convo.length - 1] === m) return { list: m.opts, sug: false };
    if (S.proposal) return { list: ['Will I still make my 9 PM show?', 'Why?'], sug: true };
    if (S.region === 'road' || regionOf(S.loc) !== 'strip') return { list: ['Show my trip summary', 'What did you learn about me?'], sug: true };
    return { list: ['Exceptional coffee, not a chain', 'Something sweet', 'Surprise me', 'How do I get to the Bellagio?', 'What now?'], sug: true };
  }
  function renderRibbon() {
    const m = lastMap(), you = S.convo[S.convo.length - 1];
    const txt = m ? (m.who === 'chapter-end' ? m.text : m.text.split('\n')[0]) : `You are at ${P[S.loc].name}. Ask for an experience, a way somewhere, or tell me about your party. I propose; you approve.`;
    $('#saidWho').textContent = m && m.initiated ? 'The map noticed' : m && m.notice ? (m.essential ? 'Essential' : 'Notice') : you && you.who === 'you' && !m ? 'You' : 'Living Maps';
    $('#saidTxt').textContent = txt + (m && m.recs && m.recs.length ? ` ${m.recs.length > 1 ? m.recs.length + ' places' : 'One place'} anchored.` : '');
    $('#said').className = 'said' + (m && m.initiated ? ' initiated' : '') + (m && m.essential ? ' essential' : '');
    const c = chips(), end = m && m.who === 'chapter-end' && m.next ? `<button type="button" class="chip go" data-ch="${m.next}">Continue: chapter ${m.next}</button>` : '';
    $('#chips').innerHTML = end + c.list.map(x => `<button type="button" class="chip${c.sug ? ' sug' : ''}" data-say="${esc(x)}">${esc(x)}</button>`).join('');
    $('#input').placeholder = S.chapter && X.currentBeat(S) ? 'Answer in your own words…' : 'Ask the world…';
  }
  function renderProposal() {
    const el = $('#proposal'), pr = S.proposal;
    if (!pr) { el.hidden = true; el.innerHTML = ''; return; }
    el.hidden = false;
    let body;
    if (pr.kind === 'drop') body = `<p class="pt">Drop <b>${esc(P[pr.place].name)}</b> to protect your commitment?</p><div class="acts"><button type="button" class="btn pri" data-say="remove ${esc(P[pr.place].name)}">Drop it</button><button type="button" class="btn" data-say="no">Keep it</button></div>`;
    else if (pr.kind === 'mode') body = `<p class="pt">Switch to <b>${esc(pr.mode)}</b>${pr.place ? ' to ' + esc(P[pr.place].name) : ''}</p><div class="deltas"><span><b>${pr.delta.min}</b> min</span><span><b>${pr.delta.walkM}</b> m on foot</span><span><b>${X.money(pr.delta.cost)}</b> extra</span></div><div class="acts"><button type="button" class="btn pri" data-say="yes">Approve</button><button type="button" class="btn" data-say="no">Keep my plan</button></div>`;
    else {
      const d = pr.delta, c = pr.commit;
      body = `<p class="pt">${pr.kind === 'swap' ? `Swap <b>${esc(P[pr.from].name.replace(/ \(.*\)$/, ''))}</b> for` : 'Add'} <b>${esc(P[pr.place].name.replace(/ \(.*\)$/, ''))}</b>${pr.second ? ' then ' + esc(P[pr.second].name) : ''}<button type="button" class="linkish" data-place="${pr.place}">See it</button></p>
        <div class="deltas"><span><b>${d.min < 0 ? '−' + X.fmtDur(-d.min) : '+' + X.fmtDur(d.min)}</b></span><span><b>${d.walkM < 0 ? '−' + -d.walkM : '+' + d.walkM} m</b> on foot</span><span><b>${d.unknownCost ? '?' : '+' + X.money(d.cost)}</b> fares</span>${c ? `<span class="${c.slack < 0 ? 'risk' : c.slack < 10 ? 'tight' : ''}">${esc(c.c.title.replace(/ \(.*\)$/, ''))}: ${c.slack >= 0 ? c.slack + ' min spare' : -c.slack + ' min late'}</span>` : ''}</div>
        <div class="acts"><button type="button" class="btn pri" data-say="yes">Approve</button><button type="button" class="btn" data-say="no">Not this</button><button type="button" class="btn" data-say="Will I still make my 9 PM show?">Will I make my show?</button><button type="button" class="btn" data-say="why">Why?</button></div>`;
    }
    el.innerHTML = `<p class="ph"><span class="dot" aria-hidden="true"></span>Proposed · needs your approval <span class="pk">amber dashes on the map</span></p>${body}`;
  }
  function renderTruth() {
    const tier = map ? map.tier : 0;
    const t = tier === 1 ? (map.has3d ? '3D buildings from OpenStreetMap heights · not photorealistic' : 'OpenStreetMap vector map') : tier === 2 ? 'Offline: bundled OpenStreetMap, flat' : tier === 3 ? 'Simple map: no WebGL' : '';
    $('#truth').innerHTML = `<span>Prototype · real places, reconstructed journey, simulated reports</span>${t ? `<span>${esc(t)}</span>` : ''}${lifeOn && motion && motion.life.on ? '<span>City motion: illustrative, not traffic data</span>' : ''}${motion && motion.pb ? '<span class="kn">Playback: simulated</span>' : ''}${demo ? '<span class="kn">Keynote demo</span>' : ''}`;
  }

  // ---------------------------------------------------------------- the world
  function visibleIds() {
    if (S.region === 'road') return ['sunnyvale', 'tehachapi', 'mojave', 'seven-magic', 'excalibur'];
    if (regionOf(S.loc) === 'bay' || (S.dest && regionOf(S.dest) === 'bay' && S.chapter === 'H' && S.beat >= 3)) return D.PLACES.filter(p => p.region === 'bay').map(p => p.id);
    return D.PLACES.filter(p => p.prec !== 'regional').map(p => p.id);
  }
  const inRegion = id => visibleIds().includes(id);
  // Recommendations belong to the latest exchange: once the conversation moves on, their pins go.
  function lastRecs() {
    for (let i = S.convo.length - 1; i >= Math.max(0, S.convo.length - 4); i--) { const m = S.convo[i]; if (m.recs) return m.recs; if (m.who === 'chapter') break; }
    return [];
  }
  // The experience that answers the last request comes first: asked for coffee, see the espresso.
  function asked() { const t = S.trace && S.trace.intent; return t && t.includes(' · ') ? t.split(' · ')[1].split(', ') : []; }
  function expsFor(id) { const a = asked(), xs = X.experiencesAt(id); return xs.slice().sort((p, q) => ((q.tags || []).some(t => a.includes(t)) - (p.tags || []).some(t => a.includes(t)))); }
  function placesForMap() {
    const ids = visibleIds(), plan = S.plan.map(x => x.place), recs = lastRecs().map(r => r.place);
    const commits = new Set(X.activeCommitments(S).filter(c => c.at > S.clock).map(c => c.place));
    const prop = S.proposal && S.proposal.kind !== 'mode' ? S.proposal.place : null;
    const live = new Map(); for (const r of S.reports) if (X.reportStatus(S, r) === 'live') live.set(r.place, r);
    return ids.map(id => {
      const p = P[id];
      let st = 'normal', layer = 'place';
      if (id === S.loc) { st = 'here'; layer = 'nav'; }
      else if (S.sim.closed.includes(id)) { st = 'closed'; layer = 'safety'; }
      else if (plan.includes(id)) { st = 'plan'; layer = 'nav'; }
      else if (id === prop) { st = 'prop'; layer = 'nav'; }
      else if (recs.includes(id)) { st = 'rec'; layer = 'discover'; }
      else if (commits.has(id)) { st = 'commit'; layer = 'nav'; }
      else if (live.has(id) && ['elevator', 'closure', 'crowd', 'access'].includes(live.get(id).kind)) { st = 'alert'; layer = 'safety'; }
      else if (TRANSIT.has(p.kind) || p.parent || S.visited.includes(id)) st = 'muted';
      if (id === S.focus && st !== 'here') st += ' s-focus';
      const rank = st.startsWith('plan') ? plan.indexOf(id) + 1 : st.startsWith('rec') ? recs.indexOf(id) + 1 : '';
      const badge = S.visited.includes(id) && !TRANSIT.has(p.kind) ? 'visited' : id === S.loc ? 'you are here' : '';
      const e = st.startsWith('rec') ? expsFor(id).find(x => x.kind === 'dish' && x.img) : null;
      const sub = st.startsWith('rec') ? (e ? e.name : '') : st.startsWith('commit') ? X.fmtTime((X.activeCommitments(S).find(c => c.place === id) || {}).at) : st.startsWith('alert') ? (D.KINDS[live.get(id).kind] || {}).label + (live.get(id).src === 'sim' ? ' · simulated' : '') : '';
      const what = { here: 'your set location', plan: 'in your approved plan', prop: 'proposed, waiting for your approval', rec: 'suggested', commit: 'a commitment', closed: 'closed (simulated event)', alert: 'a live report', muted: S.visited.includes(id) ? 'visited' : '', normal: '' }[st.split(' ')[0]];
      return { id, ll: p.ll, label: p.name.replace(/ \((.*)\)$/, ''), sub, kind: p.kind, layer, state: st, rank, badge, aria: `${p.name}${what ? ', ' + what : ''}${p.prec === 'inside' ? ', inside ' + P[p.parent].name + ' (exact spot not mapped)' : ''}` };
    });
  }
  function routesForMap() {
    const legs = tr => (tr && tr.legs ? tr.legs : []).map(l => ({ coords: l.coords, mode: l.mode }));
    const R = { plan: [], proposal: [], options: [] };
    if (S.region === 'road') {
      const r = X.roadPlan(S), pts = ['sunnyvale'].concat(['tehachapi', 'mojave', 'seven-magic'].filter(x => r.stops.includes(x)), ['excalibur']);
      R.plan.push({ coords: pts.map(id => [P[id].ll[1], P[id].ll[0]]), mode: 'car' });
      return R;
    }
    const sc = X.schedule(S);
    for (const it of sc.items) R.plan.push(...legs(it.via));
    if (sc.commit) R.plan.push(...legs(sc.commit.via));
    if (S.proposal && S.proposal.plan) {
      const ps = X.schedule(S, S.proposal.plan);
      for (const it of ps.items) R.proposal.push(...legs(it.via));
      if (ps.commit) R.proposal.push(...legs(ps.commit.via));
    } else if (S.proposal && S.proposal.kind === 'mode' && S.proposal.place) {
      const op = X.transportOptions(S, S.loc, S.proposal.place).find(x => x.id === S.proposal.mode);
      if (op) R.proposal.push(...legs(op));
    }
    if (sheet.kind === 'move' && move.to && move.from !== move.to && regionOf(move.from) === 'strip' && regionOf(move.to) === 'strip') {
      X.transportOptions(S, move.from, move.to).forEach((op, i) => (i === move.sel ? R.proposal : R.options).push(...legs(op)));
    } else if (!S.proposal) for (const r of lastRecs().slice(0, 3)) R.options.push(...legs(r.via));
    return R;
  }
  function renderWorld(o = {}) {
    if (!map) return;
    map.setPlaces(placesForMap());
    const R0 = routesForMap(); map.setRoutes(R0);
    if (motion) motion.setProposal(R0.proposal.length > 0);
    renderPlayBtn();
    if (motion && motion.pb && motion.pb.follow) return;   // the playback camera is following the traveller
    if (view !== 'world' && !o.refit) return;
    const ids = visibleIds(), plan = S.plan.map(x => x.place), recs = lastRecs().map(r => r.place), prop = S.proposal && S.proposal.place;
    const keyIds = [S.loc, S.dest].concat(plan, prop ? [prop] : [], recs.slice(0, 3), sheet.kind === 'move' && move.to ? [move.from, move.to] : [], S.focus && S.focus !== S.loc ? [S.focus] : []).filter(id => P[id] && ids.includes(id));
    const k = S.region !== 'road' && X.schedule(S).commit; if (k && ids.includes(k.c.place)) keyIds.push(k.c.place);
    const fk = S.region + '|' + Array.from(new Set(keyIds)).join(',');
    if (fk !== lastFitKey || o.refit) {
      const regionChange = lastFitKey.split('|')[0] !== S.region;
      lastFitKey = fk;
      const lls = S.region === 'road' ? ids.map(id => P[id].ll) : keyIds.map(id => P[id].ll);
      map.fit(lls, fitPad(), { fly: regionChange || o.fly });
    }
  }
  // Keep fitted places clear of the chrome: the top bar, the ribbon, the proposal, the sheet.
  function fitPad() {
    const H = window.innerHeight, W = window.innerWidth;
    const rib = $('#ribbon').getBoundingClientRect(), prop = $('#proposal').getBoundingClientRect(), sh = $('#sheet');
    const lowest = Math.min(rib.top || H, prop.height ? prop.top : H, !sh.hidden && !wide() ? sh.getBoundingClientRect().top : H);
    const kn = $('#keynote'), knB = kn && !kn.hidden ? kn.getBoundingClientRect().bottom + 16 : 0;
    return { top: Math.max(120, knB), left: wide() ? 70 : 34, right: (!sh.hidden && wide() ? sh.getBoundingClientRect().width + 40 : wide() ? 70 : 34), bottom: Math.max(60, H - lowest + 24) };
  }
  function flyTo(ids, o = {}) { if (map) map.fit(ids.filter(id => P[id]).map(id => P[id].ll), fitPad(), Object.assign({ fly: true }, o)); }

  // ---------------------------------------------------------------- views
  function setView(v, o = {}) {
    if (v === view && !o.force) return;
    const was = view; view = v;
    if (was === 'spatial' && v !== 'spatial' && spatial) spatial.exit();
    $('#anchors').hidden = v !== 'spatial';
    $('#companion').hidden = v !== 'companion';
    if (map) map.hideMarkers(v === 'spatial');
    if (v === 'spatial') enterSpatial(o.facing);
    if (v === 'world') { lastFitKey = ''; }
    if (v === 'companion' && !comp.intro) { comp.intro = true; }
    render({ refit: v === 'world', fly: v === 'world' && was !== 'world' });
  }
  function facingFor() {
    const target = (S.proposal && S.proposal.place) || (S.plan[0] && S.plan[0].place) || (lastRecs()[0] && lastRecs()[0].place) || (X.schedule(S).commit && X.schedule(S).commit.c.place);
    if (target && P[target] && target !== S.loc) return X.bearing(P[S.loc].ll, P[target].ll);
    const a = X.anchors(S, { radius: 900 }).find(x => x.layer !== 'nav' || x.place !== S.loc);
    return a ? a.bearing : 0;
  }
  function enterSpatial(facing) {
    if (!spatial) return;
    spatial.enter(P[S.loc].ll, facing != null ? facing : facingFor());
    renderSpatial();
  }
  function anchorsNow() { return X.anchors(S, { radius: 900 }).map(a => Object.assign(a, { ll: P[a.place].ll })); }
  function renderSpatial() { if (view === 'spatial' && spatial) spatial.setItems(anchorsNow(), motion && motion.pb && motion.pb.pos ? [motion.pb.pos[1], motion.pb.pos[0]] : P[S.loc].ll); }

  // ---------------------------------------------------------------- playback (simulated; changes nothing)
  // What "Play" plays: the route being compared, else the approved plan to the next commitment,
  // else the proposed plan (said to be proposed), else the road trip.
  function legSegs(tr) {
    const out = [];
    for (const l of (tr && tr.legs) || []) {
      if (l.wait) out.push({ kind: 'wait', mode: l.mode, label: `Waiting for the ${l.mode === 'bus' ? 'Deuce' : l.mode === 'car' ? 'ride' : l.mode}`, min: l.wait, assumed: true });
      out.push({ kind: 'move', mode: l.mode, coords: l.coords && l.coords.length > 1 ? l.coords : null, min: l.min == null ? null : l.min - (l.wait || 0), label: l.label });
    }
    return out;
  }
  function planSegs(plan, sc) {
    const segs = [];
    for (const it of sc.items) { segs.push(...legSegs(it.via)); segs.push({ kind: 'dwell', label: P[it.place].name.replace(/ \(.*\)$/, ''), min: it.dwell }); }
    if (sc.commit) segs.push(...legSegs(sc.commit.via));
    return segs;
  }
  function playable() {
    if (!map || map.tier === 3) return null;
    const nm = id => P[id].name.replace(/ \(.*\)$/, '');
    if (sheet.kind === 'move' && move.to && move.from !== move.to && regionOf(move.from) === 'strip' && regionOf(move.to) === 'strip') {
      const op = X.transportOptions(S, move.from, move.to)[move.sel];
      if (op) return { segs: legSegs(op), title: 'Getting around', what: `${op.label.toLowerCase()} from ${nm(move.from)} to ${nm(move.to)}` };
    }
    if (S.region === 'road') {
      const r = X.roadPlan(S), pts = ['sunnyvale'].concat(['tehachapi', 'mojave', 'seven-magic'].filter(x => r.stops.includes(x)), ['excalibur']), t = D.T.services.drive, segs = [];
      for (let i = 1; i < pts.length; i++) {
        const a = P[pts[i - 1]].ll, b = P[pts[i]].ll;
        segs.push({ kind: 'move', mode: 'car', coords: [[a[1], a[0]], [b[1], b[0]]], min: X.metres(a, b) / 1000 * t.roadFactor / t.speedKmh * 60, label: 'Drive to ' + nm(pts[i]) + ' (schematic line)' });
        if (i < pts.length - 1) segs.push({ kind: 'dwell', label: nm(pts[i]), min: (P[pts[i]].detour || 0) + (P[pts[i]].dwell || 0) });
      }
      return { segs, title: 'The road trip', what: 'the drive to Las Vegas' };
    }
    const sc = X.schedule(S);
    if (sc.items.length || sc.commit) return { segs: planSegs(S.plan, sc), title: 'Your plan', what: `your approved plan${sc.commit ? ' to ' + sc.commit.c.title.replace(/ \(.*\)$/, '') : ''}` };
    if (S.proposal && S.proposal.plan) { const ps = X.schedule(S, S.proposal.plan); return { segs: planSegs(S.proposal.plan, ps), title: 'Proposed plan', what: 'the proposed plan (not approved)' }; }
    return null;
  }
  function playRoute(o = {}) {
    const pl = playable();
    if (!pl || !motion || !pl.segs.some(x => x.kind === 'move' && x.coords)) { toast('Nothing to play yet: approve a plan, or compare ways to move.'); return false; }
    const ok = motion.play(pl.segs, Object.assign({ start: S.clock, title: pl.title, what: pl.what, fmt: X.fmtTime }, o));
    if (ok && !wide() && sheet.kind) closeSheet();
    renderPlayBtn(); renderTruth();
    return ok;
  }
  function renderPlayBtn() {
    const b = $('#playRoute'); if (!b) return;
    const pl = !(motion && motion.pb) && view !== 'companion' && playable();
    b.hidden = !pl;
    if (pl) { b.innerHTML = `<span aria-hidden="true">▶</span> Play ${pl.title === 'Getting around' ? 'this route' : pl.title === 'The road trip' ? 'the drive' : pl.title === 'Proposed plan' ? 'the proposal' : 'your plan'}`; b.setAttribute('aria-label', `Play a simulated preview of ${pl.what}`); }
  }

  // Companion: voice-first, one sentence at a time, large targets; nothing to read while driving.
  function renderCompanion() {
    const el = $('#companion'); if (view !== 'companion') return;
    const m = lastMap(), c = chips(), n = nextInfo();
    const line = m ? m.text.split('\n')[0] : `You are at ${P[S.loc].name}. What would make the next hour good?`;
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    el.innerHTML = comp.driving
      ? `<div class="cp-in drive"><p class="cp-k">Driving · audio only</p><p class="cp-next">${esc(n.text)}<small>${esc(n.sub)}</small></p>
          <button type="button" class="orb${listening ? ' on' : ''}" data-mic="1" aria-label="${listening ? 'Listening' : 'Speak'}"><span></span></button>
          <p class="cp-safe">No cards and no typing while you drive. Ask out loud; answers are spoken.</p>
          <button type="button" class="btn" data-drive="0">I've stopped driving</button></div>`
      : `<div class="cp-in"><p class="cp-k">${m && m.initiated ? 'The map noticed' : 'Companion'}</p><p class="cp-line">${esc(line)}</p>
          <button type="button" class="orb${listening ? ' on' : ''}" data-mic="1" aria-label="${listening ? 'Listening… press to stop' : 'Speak'}" aria-pressed="${!!listening}"><span></span></button>
          <p class="cp-hint">${SR ? (listening ? 'Listening…' : 'Press and speak, or tap a reply') : 'Voice input is not available in this browser: tap a reply or type below'}</p>
          <div class="cp-opts">${c.list.slice(0, 3).map(x => `<button type="button" class="cp-opt" data-say="${esc(x)}">${esc(x)}</button>`).join('')}</div>
          <div class="cp-set"><label><input type="checkbox" id="cpSpeak" ${comp.speak ? 'checked' : ''}> Speak replies aloud</label><label><input type="checkbox" id="cpDrive"> I'm driving</label></div>
          <p class="cp-safe">Walking: look up to cross. Notices stay short and wait in Do not disturb unless a commitment is at risk.${SR ? ' Your browser may send speech to its maker\'s service to transcribe it.' : ''}</p></div>`;
  }
  function speakNew() {
    const m = lastMap(); if (!m) return;
    const i = S.convo.lastIndexOf(m);
    if (i <= lastSaid) return; lastSaid = i;
    if (!(comp.speak || comp.driving) || !window.speechSynthesis) return;
    try { speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(m.text.replace(/\n/g, '. ').slice(0, 400)); u.lang = 'en-US'; speechSynthesis.speak(u); } catch (e) {}
  }

  // ---------------------------------------------------------------- sheets
  const TITLES = { transcript: 'Conversation', experience: '', pulse: 'Live Pulse', move: 'Getting around', journey: 'Your journey', why: 'Behind the Intelligence', trip: 'Trip & business', settings: 'Settings & memory', chapters: 'Guided journey', simulate: 'Simulate' };
  function openSheet(kind, arg) {
    const was = sheet.kind;
    sheet = { kind, arg: arg || null, size: kind === 'experience' || kind === 'transcript' ? 'half' : sheet.size === 'full' ? 'full' : 'half' };
    if (kind === 'move' && !move.to) { move.from = S.loc; move.to = S.focus && S.focus !== S.loc ? S.focus : (X.schedule(S).commit ? X.schedule(S).commit.c.place : 'bellagio'); move.sel = 0; }
    const el = $('#sheet'); el.hidden = false; el.dataset.kind = kind; el.dataset.size = sheet.size;
    document.body.classList.add('sheet-open');
    renderSheet();
    if (was !== kind) { $('#sheetBody').scrollTop = 0; }
    if (kind === 'transcript') requestAnimationFrame(() => { const b = $('#sheetBody'); b.scrollTop = b.scrollHeight; });
    lastFitKey = ''; render({ keepSheet: true });
    setTimeout(() => map && map.resize(), 280);
    if (!was) setTimeout(() => { const c = $('#sheetClose'); if (c && !matchMedia('(hover: none)').matches) c.focus({ preventScroll: true }); }, 30);
  }
  function closeSheet() {
    sheet = { kind: null, arg: null, size: 'half' };
    const el = $('#sheet'); el.hidden = true; delete el.dataset.kind; document.body.classList.remove('sheet-open');
    lastFitKey = ''; render(); setTimeout(() => map && map.resize(), 280);
  }
  function renderSheet() {
    const k = sheet.kind; if (!k) return;
    const body = $('#sheetBody');
    const html = ({ transcript: transcriptView, experience: experienceView, pulse: pulseView, move: moveView, journey: journeyView, why: whyView, trip: tripView, settings: settingsView, chapters: chaptersView, simulate: simulateView })[k]();
    $('#sheetTitle').textContent = k === 'experience' ? (P[sheet.arg] ? P[sheet.arg].name.replace(/ \(.*\)$/, '') : 'Place') : TITLES[k];
    const keep = body.scrollTop; body.innerHTML = html; body.scrollTop = keep;
    $('#sheet').dataset.size = sheet.size;
  }
  function srcTag(src) { const t = SRC[src] || ['', src]; return `<span class="tag ${t[0]}">${esc(t[1])}</span>`; }
  function stars(n) { return '★★★★★'.slice(0, Math.round(n)) + '☆☆☆☆☆'.slice(0, 5 - Math.round(n)); }
  function gLink(id, small) {
    const u = X.searchUrl(id); if (!u) return '';
    return `<a class="btn${small ? ' sm' : ''} ext" href="${esc(u)}" target="_blank" rel="noopener noreferrer" aria-label="Search Google for ${esc(P[id].name)} (opens google.com in a new tab)">${small ? 'Google' : 'Search on Google'} <span aria-hidden="true">↗</span></a>`;
  }

  // Experience: a place as what you would go there for.
  function experienceView() {
    const id = sheet.arg, p = P[id];
    if (!p) return '<p class="empty">Choose a place on the map.</p>';
    const xs = expsFor(id), reps = S.reports.filter(r => r.place === id && X.reportStatus(S, r) !== 'future');
    const fx = X.pulseEffects(S, id), q = X.quality(id, S);
    const hero = (xs.find(e => e.img) && { src: xs.find(e => e.img).img, alt: xs.find(e => e.img).name, note: xs.find(e => e.img).imgNote }) || IMG[id] || (p.parent && IMG[p.parent]);
    const strip = regionOf(id) === 'strip';
    const tr = id !== S.loc && inRegion(id) ? X.travel(S, S.loc, id) : null;
    const im = strip && id !== S.loc && !S.plan.some(x => x.place === id) && P[id].kind !== 'bus' ? X.impact(S, id) : null;
    const rec = X.recommend(S, { tags: (p.tags || []).filter(t => t !== 'hotel') }), mine = rec.ranked.find(r => r.place === id), out = rec.excluded.find(r => r.place === id);
    const prec = p.prec === 'osm' ? `Location: OpenStreetMap <a href="https://www.openstreetmap.org/${esc(p.osm)}" target="_blank" rel="noopener">${esc(p.osm)}</a>` : p.prec === 'inside' ? `Inside ${esc(P[p.parent].name)}: ${esc(p.precNote)}` : 'Regional point (OpenStreetMap)';
    const dwell = p.dwell ? `${p.dwell} min visit (assumed)` : '';
    const live = reps.filter(r => X.reportStatus(S, r) === 'live').slice(0, 2), other = reps.filter(r => !live.includes(r));
    return `${hero ? `<figure class="xp-hero"><img src="${esc(hero.src)}" alt="${esc(hero.alt)}" loading="lazy"><figcaption>${esc(hero.note || 'Illustrative image')}</figcaption></figure>` : `<div class="xp-hero none"><span>${esc(p.name.replace(/ \(.*\)$/, ''))}</span><small>No image held for this place. It is shown on the map, not invented.</small></div>`}
      <div class="xp-facts">${tr ? `<span><b>${tr.min} min</b> ${esc(tr.label.toLowerCase())}</span><span><b>${tr.walkM} m</b> on foot</span><span><b>${tr.cost.total == null ? '?' : X.money(tr.cost.total)}</b> for ${S.prefs.party === 1 ? 'you' : 'the ' + S.prefs.party + ' of you'}</span>` : id === S.loc ? '<span><b>You are here</b> (set location)</span>' : ''}${dwell ? `<span>${esc(dwell)}</span>` : ''}${q.n ? `<span><b>${q.avg}★</b> dish reviews (weighted)</span>` : ''}</div>
      ${im ? `<p class="xp-fit ${im.feasible ? 'ok' : 'risk'}">${im.after.commit ? `${im.feasible ? 'Fits' : 'Does not fit'} before ${esc(im.after.commit.c.title.replace(/ \(.*\)$/, ''))}: ${im.after.commit.slack >= 0 ? im.after.commit.slack + ' min to spare' : -im.after.commit.slack + ' min late'} with it (estimate).` : `Adds ${X.fmtDur(Math.max(0, im.delta.min))} to your day (estimate).`}</p>` : ''}
      ${mine ? `<p class="xp-why"><b>Why it may fit you:</b> ${esc(mine.reasons.slice(0, 2).join('; '))}</p>` : out ? `<p class="xp-why">Not suggested right now: ${esc(out.why)}.</p>` : ''}
      <div class="xp-acts">${im ? `<button type="button" class="btn gold" data-propose="${id}">Propose adding</button>` : ''}${strip && id !== S.loc ? `<button type="button" class="btn" data-move-to="${id}">Ways to get there</button>` : ''}
        <button type="button" class="btn" data-look="${id}">See it in Spatial</button><button type="button" class="btn" data-locate="${id}" title="Sets your simulated location. This prototype never reads your real location.">I’m here</button>${gLink(id)}</div>
      ${xs.length ? `<h3 class="xh">What you would go for</h3>` : ''}
      ${xs.map(e => `<article class="offer${e.img ? ' has-img' : ''}">${e.img && e.img !== (hero && hero.src) ? `<figure><img src="${esc(e.img)}" alt="${esc(e.name)}" loading="lazy"><figcaption>${esc(e.imgNote || 'Illustrative image')}</figcaption></figure>` : ''}
        <div class="ob"><h4>${esc(e.name)}</h4><p class="otags">${srcTag(e.src === 'author' ? 'author' : 'place')}${e.diet ? `<span class="tag">${e.diet.veg ? 'Vegetarian' : 'Not vegetarian'}</span>${(e.diet.contains || []).map(c => `<span class="tag">contains ${esc(c)}</span>`).join('')}` : ''}<span class="tag">${e.price != null ? 'Price ' + X.money(e.price) + ' (verified)' : 'Price not held'}</span></p>
        <p>${esc(e.story || '')}</p>${e.diet && e.diet.unknown ? `<p class="note">${esc(e.diet.unknown)}</p>` : ''}
        ${(e.reviews || []).slice(0, 3).map(rv => `<div class="rv"><span class="stars" aria-label="${rv.stars} of 5">${stars(rv.stars)}</span> ${esc(rv.text)} <span class="tag src-sample">Simulated sample${rv.verified ? ' · marked verified visit' : ''}</span></div>`).join('')}</div></article>`).join('')}
      ${fx.notes.length ? `<h3 class="xh">What the community changes in your plan</h3><ul class="note">${fx.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
      <h3 class="xh">Live Pulse here</h3>${live.length ? live.map(repHTML).join('') : '<p class="empty">No live reports here right now.</p>'}
      ${other.length ? `<details><summary class="note">Older, mapped and historical (${other.length})</summary>${other.map(repHTML).join('')}</details>` : ''}
      <div class="row"><button type="button" class="btn" data-report-at="${id}">Add a report</button></div>
      <p class="note">${prec}${p.door ? ' · pedestrian entrance mapped' : ''}. Opening hours and prices are not held: Search on Google opens google.com in a new tab, where they are Google's, not this prototype's; nothing comes back into the app.</p>`;
  }
  function repHTML(r) {
    const st = X.reportStatus(S, r), k = D.KINDS[r.kind] || { label: r.kind };
    const b = X.belief(S, r.place, [r.kind]);
    const ago = Math.round(S.clock - r.at), left = r.ttl ? Math.round(r.at + r.ttl - S.clock) : null;
    const fresh = st === 'live' ? `expires in ${X.fmtDur(left)}` : st === 'expired' ? `expired ${X.fmtDur(-left)} ago — no longer used` : st === 'historical' ? 'historical' : st === 'mapped' ? 'mapped fact' : 'standing';
    const conf = (r.confirms || 0) >= 2 && (r.confirms || 0) >= 2 * (r.denies || 0);
    const contra = b && b.report.id !== r.id && st === 'live' ? `<div class="contra">Contradicted by a ${b.confirmed ? 'confirmed' : 'newer'} report; the planner uses that one.</div>` : b && b.report.id === r.id && b.contradicted.length ? `<div class="contra">${b.contradicted.length} other report${b.contradicted.length > 1 ? 's' : ''} disagree; this one wins on ${conf ? 'confirmation' : 'recency'}.</div>` : '';
    const voted = S.votes[r.id];
    return `<div class="rep ${st}"><p class="rt"><b>${esc(k.label)}</b> · <button type="button" class="linkish" data-place="${r.place}">${esc(P[r.place].name)}</button></p><p class="rt">${esc(r.text)}${r.wait ? ` (${r.wait} min)` : ''}${r.stars ? ` <span class="stars" aria-label="${r.stars} of 5">${stars(r.stars)}</span>` : ''}</p>
      <div class="rm">${srcTag(r.src)}<span class="tag st-${st}">${esc(st)}</span><span>${ago >= 0 ? X.fmtDur(ago) + ' ago' : ''} · ${esc(fresh)}</span><span>${conf ? 'Confirmed' : 'Unconfirmed'} · ${r.confirms || 0} confirm${(r.confirms || 0) === 1 ? '' : 's'}, ${r.denies || 0} den${(r.denies || 0) === 1 ? 'y' : 'ies'}</span>
      ${st === 'live' && r.src !== 'you' ? `<button type="button" class="btn sm" data-vote="${r.id}" data-up="1" ${voted ? 'disabled' : ''} aria-label="Confirm: still true">Still true</button><button type="button" class="btn sm" data-vote="${r.id}" data-up="0" ${voted ? 'disabled' : ''} aria-label="Correct it: not true any more">Not now</button>` : ''}</div>${contra}</div>`;
  }
  function chaptersDone() {
    const done = new Set();
    for (const m of S.convo) if (m.who === 'chapter-end') { const k = /^End of ([A-H])/.exec(m.text); if (k) done.add(k[1]); if (m.final) done.add('H'); }
    return done;
  }
  function chaptersView() {
    const done = chaptersDone();
    return `<p class="vsub">The author's Las Vegas trip, reconstructed: real places; times, party, bookings and conversations reconstructed for the demonstration. Eight chapters, seven interactions each.</p>
      <ol class="chapters">${D.JOURNEY.chapters.map(c => `<li class="${done.has(c.id) ? 'done' : ''}"><button type="button" data-ch="${c.id}" ${S.chapter === c.id ? 'aria-current="step"' : ''}><span class="l">${done.has(c.id) ? '✓' : c.id}</span><span class="t">${esc(c.title)}</span><span class="w">${esc(c.when)}</span></button></li>`).join('')}</ol>
      <div class="row"><button type="button" class="btn" id="freeBtn">Free exploration</button><button type="button" class="btn pri" data-keynote="1">Watch the keynote demo</button></div>`;
  }
  function transcriptView() {
    const done = chaptersDone(), html = [];
    if (!S.convo.length) html.push(`<p class="empty">Nothing said yet. You are at ${esc(P[S.loc].name)}.</p>`);
    S.convo.forEach((m, i) => {
      if (m.who === 'chapter') { html.push(`<p class="chap">${esc(m.text)}</p>`); return; }
      if (m.who === 'chapter-end') { html.push(`<div class="chap-end"><span>${esc(m.text)}</span>${m.next && !done.has(m.next) && S.chapter !== m.next ? `<button type="button" class="btn pri sm" data-ch="${m.next}">Continue</button>` : ''}</div>`); if (m.final) html.push(summaryCard() + visionHTML()); return; }
      const cls = ['m', m.who === 'you' ? 'you' : 'bot', m.notice ? 'notice' : '', m.essential ? 'essential' : '', m.initiated ? 'initiated' : ''].join(' ');
      const bn = m.beat ? `<span class="bn">Interaction ${m.beat} of 56 · ${esc(X.fmtTime(m.at))}</span>` : m.initiated ? `<span class="bn">The map started this · ${esc(X.fmtTime(m.at))}</span>` : m.notice ? `<span class="bn">${m.essential ? 'Essential' : 'Notice'} · ${esc(X.fmtTime(m.at))}</span>` : '';
      html.push(`<div class="${cls}">${bn}${esc(m.text)}${m.effects ? `<div class="fx">${m.effects.map(f => `<span>${esc(f)}</span>`).join('')}</div>` : ''}</div>`);
      if (m.recs && m.recs.length) html.push(`<div class="recs">${m.recs.map(recCard).join('')}</div>`);
      if (m.excluded && m.excluded.length && i > S.convo.length - 4) html.push(`<details class="excl"><summary>Why not others (${m.excluded.length})</summary><ul>${m.excluded.map(e => `<li>${esc(P[e.place].name)}: ${esc(e.why)}</li>`).join('')}</ul></details>`);
      if (m.summary) html.push(summaryCard());
    });
    return `<p class="ctx">${esc(X.contextLine(S))}</p>${html.join('')}<form class="ask inline" id="ask2" autocomplete="off"><label class="sr" for="input2">Talk to the map</label><input id="input2" type="text" placeholder="Ask the world…" enterkeyhint="send"><button type="submit" class="send" aria-label="Send"><span aria-hidden="true">↑</span></button></form>`;
  }
  function recCard(r, i) {
    const p = P[r.place], e = expsFor(r.place).find(x => x.img), im = IMG[r.place];
    const img = e ? { src: e.img, alt: e.name } : im ? { src: im.src, alt: im.alt } : null;
    const q = r.quality && r.quality.n ? `${r.quality.avg}★ dish reviews` : 'no reviews held';
    return `<div class="card rec${img ? ' has-img' : ''}" role="group" aria-label="${esc(p.name)}">
      ${img ? `<img class="thumb" src="${esc(img.src)}" alt="${esc(img.alt)} (illustrative)" loading="lazy">` : ''}
      <div><span class="rk">${i + 1}</span><h4>${esc(p.name)}</h4><p class="why">${esc(r.reasons[0] || '')}</p>
      <div class="meta"><span>${esc(q)}</span><span>${esc(r.via.label)} ${r.via.min} min</span></div>
      <div class="acts"><button type="button" class="btn sm gold" data-propose="${r.place}">Propose</button><button type="button" class="btn sm" data-place="${r.place}">Open</button>${gLink(r.place, true)}</div></div></div>`;
  }
  function summaryCard() {
    const m = X.summary(S);
    return `<div class="card sumcard"><h4>Your journey</h4>
      <dl><dt>Interactions</dt><dd>${m.interactions} (${m.beats} guided)</dd><dt>Places</dt><dd>${esc(m.places.join(', ') || '—')}</dd>
      <dt>Experiences</dt><dd>${esc(m.experiences.join(', ') || '—')}</dd><dt>Your reports</dt><dd>${m.contributions.length ? esc(m.contributions.map(c => `${c.place}${c.shared ? '' : ' (private)'}`).join(', ')) : '—'}</dd>
      <dt>Learned</dt><dd>${m.learned.length ? esc(m.learned.map(l => l.text + (l.saved ? ' ✓' : '')).join('; ')) : '—'}</dd>
      <dt>Decisions</dt><dd>${m.decisions.length}</dd><dt>Simulated spend</dt><dd>${X.money(m.spent)}${m.saving ? ` · saved ≈ ${X.money(m.saving)} with passes (sample fares)` : ''}</dd>
      <dt>Commitments</dt><dd>${esc(m.commitments.map(c => c.title).join(', ') || '—')}</dd><dt>Declined / deferred</dt><dd>${m.declined} / ${m.deferred.length}</dd></dl>
      <p class="note">Computed from this session only.</p></div>`;
  }
  function journeyView() {
    const rows = X.model(S);
    let tl;
    if (S.region === 'road') {
      const r = X.roadPlan(S);
      tl = `<div class="tli"><span class="tt">${X.fmtTime(S.clock)}</span><b>Sunnyvale</b><span class="via">Start · drive</span></div>` + r.legs.map(l => `<div class="tli"><span class="tt">${X.fmtTime(l.arrive)}</span><b>${esc(P[l.to].name)}</b><span class="via">+${l.detour} min detour, ${l.dwell} min there (assumed)</span></div>`).join('') + `<div class="tli commit"><span class="tt">≈ ${X.fmtTime(r.eta)}</span><b>Excalibur</b><span class="via">Estimate: corridor × 1.25 at 95 km/h</span></div>`;
    } else {
      const sc = X.schedule(S), items = [`<div class="tli now"><span class="tt">Now · ${X.fmtTime(S.clock)}</span><b>${esc(P[S.loc] ? P[S.loc].name : S.loc)}</b><span class="via">Your set location</span></div>`];
      for (const it of sc.items) items.push(`<div class="tli"><button type="button" class="x" data-remove="${it.place}" aria-label="Remove ${esc(P[it.place].name)} from the plan">×</button><span class="tt">${X.fmtTime(it.arrive)}–${X.fmtTime(it.leave)}</span><b>${esc(P[it.place].name)}</b><span class="via">${esc(it.via.label)} · ${it.via.min} min${it.wait ? ` · +${it.wait} min queue (report)` : ''}</span></div>`);
      if (sc.commit) { const k = sc.commit, band = X.travelBand(k.via); items.push(`<div class="tli commit ${k.status}"><span class="tt">Arrive ≈ ${X.fmtTime(k.arrive)} (up to ${X.fmtTime(k.arrive + band.plus)}) · target ${X.fmtTime(k.target)}</span><b>${esc(k.c.title)} · ${X.fmtTime(k.c.at)}</b><span class="via">${esc(k.via.label)} ${k.via.min} min · leave by ${X.fmtTime(k.latestLeave)} · planned backward from the deadline</span></div>`); }
      for (const c of X.activeCommitments(S).filter(c => c.at > S.clock && (!sc.commit || c !== sc.commit.c)).slice(0, 4)) items.push(`<div class="tli"><span class="tt">${X.fmtDay(c.at)}</span><b>${esc(c.title)}</b><span class="via">${c.fixed ? 'Fixed' : 'Flexible'} · ${esc(P[c.place] ? P[c.place].name : '')}</span></div>`);
      tl = items.join('');
    }
    return `<div class="timeline">${tl}</div>
      <h3 class="xh">What every recommendation weighs</h3>
      <dl class="model">${rows.map(r => `<div class="${r.unknown ? 'unk' : ''}${r.private ? ' priv' : ''}"><dt>${esc(r.label)}</dt><dd>${esc(r.value)}<small>${esc(r.src)}</small></dd></div>`).join('')}</dl>
      <div class="row"><button type="button" class="btn pri" data-play="1">▶ Play my plan</button><button type="button" class="btn" data-sheet="move">Compare ways to move</button><button type="button" class="btn" data-sheet="trip">Trip summary</button><button type="button" class="btn" data-say="When should we leave?">When should we leave?</button></div>`;
  }
  function pulseView() {
    const kinds = Object.entries(D.KINDS);
    const reps = S.reports.filter(r => inRegion(r.place) && X.reportStatus(S, r) !== 'future' && (pulseFilter === 'all' || (pulseFilter === 'live' ? X.reportStatus(S, r) === 'live' : r.kind === pulseFilter)));
    const order = { live: 0, standing: 1, historical: 2, mapped: 3, expired: 4 };
    reps.sort((a, b) => (order[X.reportStatus(S, a)] - order[X.reportStatus(S, b)]) || (b.at - a.at));
    const places = D.PLACES.filter(p => inRegion(p.id) && !TRANSIT.has(p.kind)).sort((a, b) => a.name.localeCompare(b.name));
    const at = S.ctx.reportAt || S.focus || S.loc;
    return `<p class="vsub">Reports from people on the ground, each with a source, a time and an expiry — anchored to their place on the map, not a feed. <b>Not live:</b> seeded reports are simulated samples, OpenStreetMap facts or the author's own historical visit, labelled; none comes from Yelp, Waze, Tripadvisor or any other service. Expired reports stop changing plans; contradictions resolve by confirmation, then recency.</p>
      <div class="row"><label for="pf">Show</label><select id="pf"><option value="all">All</option><option value="live" ${pulseFilter === 'live' ? 'selected' : ''}>Live only</option>${kinds.map(([k, v]) => `<option value="${k}" ${pulseFilter === k ? 'selected' : ''}>${esc(v.label)}</option>`).join('')}</select></div>
      ${reps.length ? reps.map(repHTML).join('') : '<p class="empty">Nothing in this filter.</p>'}
      <h3 class="xh" id="addReport">Add a report</h3>
      <form id="repForm" class="card">
        <div class="row"><label for="rp">Place</label><select id="rp">${places.map(p => `<option value="${p.id}" ${p.id === at ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select></div>
        <div class="row"><label for="rk">Kind</label><select id="rk">${['dish', 'photo', 'queue', 'crowd', 'entrance', 'access', 'elevator', 'quiet', 'amenity', 'parking', 'event', 'detour'].map(k => `<option value="${k}">${esc(D.KINDS[k].label)}</option>`).join('')}</select>
          <label for="rw">Minutes</label><input id="rw" type="number" min="0" max="120" value="10" style="width:70px"><label for="rs">Stars</label><select id="rs"><option value="">—</option>${[5, 4, 3, 2, 1].map(n => `<option>${n}</option>`).join('')}</select></div>
        <div class="row"><label for="rt" class="sr">What did you see?</label><input id="rt" type="text" maxlength="160" placeholder="What did you see? e.g. “Short line at the counter”" required></div>
        <div class="row"><label><input id="rsh" type="checkbox" ${S.private ? 'disabled' : 'checked'}> Share on the map${S.private ? ' (off: private session)' : ''}</label><button class="btn pri" type="submit">Add report</button></div>
        <p class="note">Your dietary needs and allergies are never attached to a shared report. Reports stay in this browser tab; in a product they would go to a moderated service with abuse controls. Queue and crowd reports expire after ${D.KINDS.queue.ttl} minutes.</p>
      </form>`;
  }
  function moveView() {
    const strip = D.PLACES.filter(p => regionOf(p.id) === 'strip' && !TRANSIT.has(p.kind) && p.kind !== 'airport').sort((a, b) => a.name.localeCompare(b.name));
    const opt = id => strip.map(p => `<option value="${p.id}" ${p.id === id ? 'selected' : ''}>${esc(p.name)}</option>`).join('');
    const ok = move.from && move.to && move.from !== move.to && regionOf(move.from) === 'strip' && regionOf(move.to) === 'strip';
    const opts = ok ? X.transportOptions(S, move.from, move.to) : [];
    const passes = S.passes.filter(p => p.from <= S.clock && S.clock < p.from + D.FARE[p.fare].validMin);
    return `<p class="vsub">Ranked on time, walking, waiting, transfers and the <b>extra</b> fare for your party, given what you already hold — not on price alone. Times are estimates.</p>
      <div class="row"><label for="mf">From</label><select id="mf">${opt(move.from)}</select></div>
      <div class="row"><label for="mt">To</label><select id="mt">${opt(move.to)}</select></div>
      <div class="row"><label for="mp">Party</label><input id="mp" type="number" min="1" max="6" value="${S.prefs.party}" style="width:64px">
        <label for="mw">Walking</label><select id="mw">${['low', 'normal', 'high'].map(w => `<option ${S.prefs.walk === w ? 'selected' : ''}>${w}</option>`).join('')}</select>
        <label><input id="msf" type="checkbox" ${S.prefs.stepFree ? 'checked' : ''}> Step-free</label></div>
      <div class="row"><span class="note">Already paid for: ${passes.length ? passes.map(p => `${p.count} × ${esc(D.FARE[p.fare].product)}`).join(', ') : 'nothing'}</span>
        <button type="button" class="btn sm" data-say="${S.prefs.party === 1 ? 'I have a 24-hour pass' : `we have ${S.prefs.party === 3 ? 'three' : S.prefs.party === 2 ? 'two' : S.prefs.party} 24-hour passes`}">I hold 24-hour bus passes</button></div>
      <div class="row"><label for="mq">Rideshare quote $</label><input id="mq" type="number" min="0" step="1" value="${S.quotes.rideshare != null ? S.quotes.rideshare : ''}" style="width:80px" placeholder="from your app"><button type="button" class="btn sm" id="mqb">Use quote</button></div>
      ${ok ? opts.map((o, i) => `<div class="opt${i === move.sel ? ' sel' : ''}" data-opt="${i}">
        <div class="oh"><button type="button" class="opt-pick" data-pick="${i}" aria-pressed="${i === move.sel}">${i + 1}. ${esc(o.label)}</button><button type="button" class="btn sm play" data-playopt="${i}" aria-label="Play a simulated preview of ${esc(o.label)}">▶ Play</button><span class="om">${o.min == null ? 'time unknown' : o.min + ' min'} · ${o.walkM == null ? '—' : o.walkM + ' m walk'} · <b>${o.cost.total == null ? 'cost unknown' : o.cost.total === 0 ? '$0 extra' : '+' + X.money(o.cost.total)}</b></span></div>
        <ul>${[esc(o.cost.how)].concat(o.reasons.map(esc), o.warn.map(w => `<span class="w">⚠ ${esc(w)}</span>`), o.legs.map(l => `${esc(l.label)}${l.min != null ? ' · ' + Math.round(l.min) + ' min' : ''}${l.wait ? ' (incl. ' + Math.round(l.wait) + ' min wait, assumed)' : ''}`)).map(x => `<li>${x}</li>`).join('')}</ul></div>`).join('') : '<p class="empty">Choose two different places on the Strip.</p>'}
      <h3 class="xh">Fares (published, with sources)</h3>
      ${window.LM_TRANSPORT.fares.map(f => `<div class="fare"><span>${esc(D.T.services[f.service].name)} — ${esc(f.product)}</span><b>${X.money(f.price)}</b><small>${esc(f.applies)}${f.notFor ? '. ' + esc(f.notFor) : ''} · ${/^https?:/.test(f.source) ? `<a href="${esc(f.source)}" target="_blank" rel="noopener">source</a>` : esc(f.source)}, checked ${esc(f.checked)}</small></div>`).join('')}
      <h3 class="xh">Assumptions (not timetables)</h3><ul class="note">${window.LM_TRANSPORT.assumptions.map(a => `<li>${esc(a)}</li>`).join('')}<li>${esc(D.T.services.aria.hoursWhy)}</li></ul>`;
  }
  function whyView() {
    const t = S.trace;
    const LAYERS = [
      ['Geospatial graph', `OpenStreetMap streets, footpaths and bridges as a walking graph (${window.LM_GEO.graph.nodes.length} nodes, ${window.LM_GEO.graph.edges.length} edges), retrieved ${window.LM_GEO.meta.retrieved}. Implemented.`],
      ['3D world', 'Building heights from OpenStreetMap through OpenFreeMap vector tiles, extruded by MapLibre GL. Photorealistic 3D tiles need a licensed provider: not connected.'],
      ['Spatial anchors', 'Each anchor has a real bearing and distance from your set location; the street view projects it from its coordinates. Camera mode uses the compass, not spatial tracking.'],
      ['Experience knowledge graph', `${D.EXPS.length} experiences attached to ${new Set(D.EXPS.map(e => e.place)).size} places: the dish, not the restaurant. Static data.`],
      ['Temporal graph', 'Commitments, buffers, backward planning and an uncertainty band on every arrival. Implemented.'],
      ['Journey model', `${X.model(S).length} factors gathered in one place, each with its source; what cannot be known (weather) is said, not guessed.`],
      ['Curiosity graph', 'Interests, learned preferences, novelty, rejected chains. In the browser session, saved only with approval.'],
      ['Community event stream', `Live Pulse: ${S.reports.length} reports with kind, source, time, expiry and votes. Simulated, in-page.`],
      ['Trust and verification', 'Confirmation (two confirms, twice the denials), recency, expiry and source labels. Rules.'],
      ['Recommendation engine', 'Hard constraints first, then a weighted score over seven factors. Weights in Settings.'],
      ['Route and fare optimizer', `${window.LM_TRANSPORT.fares.length} published fares with sources; incremental cost given passes held. Estimates for times.`],
      ['Agentic orchestration', 'Proposes, including unprompted; never changes the plan without approval. Booking and payment: not implemented.'],
      ['Consent and privacy', 'No real location; camera only when you press for it, never recorded; memory only when approved; diet never shared; nothing sent to a model.'],
    ];
    const bars = parts => `<div class="bars">${Object.entries(parts).map(([k, v]) => `<span>${esc(k)}</span><i style="width:${Math.max(2, v)}%"></i><span>${v}</span>`).join('')}</div>`;
    return `<p class="vsub">What contributed to the last answer: data, constraints and decisions. A decision summary, not hidden reasoning. The engine is deterministic rules in <code>engine.js</code>; there is no language model in this prototype.</p>
      ${t ? `<ol class="pipe">
        <li><b>Request</b>“${esc(t.request)}”</li>
        <li><b>Intent</b>${esc(t.intent)}${t.rule ? ` <span class="note">rule ${esc(t.rule)}</span>` : ''}</li>
        <li><b>Context</b>${esc(t.context)}</li>
        <li><b>Candidates</b>${esc(t.candidates)}</li>
        <li><b>Constraints</b>${t.constraints.length ? `<ul class="note">${t.constraints.map(c => `<li>${esc(c)}</li>`).join('')}</ul>` : 'No exclusions'}</li>
        <li><b>Ranking</b>${t.ranking.length ? t.ranking.slice(0, 3).map(r => `<div class="rk-row"><b>${esc(r.place)} · ${r.score}</b>${bars(r.parts)}</div>`).join('') : '—'}${t.weights ? `<span class="note">Weights: ${esc(Object.entries(t.weights).map(([k, v]) => k + ' ' + v).join(', '))}</span>` : ''}</li>
        <li><b>Proposed</b>${esc(t.proposed)}</li><li><b>Approval</b>${esc(t.approval)}</li><li><b>Journey</b>${esc(t.updated)}</li></ol>` : '<p class="empty">Ask the map something; its pipeline appears here.</p>'}
      ${S.traces.length > 1 ? `<details><summary class="note">Earlier requests (${S.traces.length - 1})</summary><ul class="note">${S.traces.slice(1).map(x => `<li>“${esc(x.request)}” → ${esc(x.intent)} → ${esc(x.updated)}</li>`).join('')}</ul></details>` : ''}
      <h3 class="xh">The layers</h3><div class="layers">${LAYERS.map(([h, d]) => `<div><b>${esc(h)}</b>${esc(d)}</div>`).join('')}</div>
      <h3 class="xh">Prototype versus production</h3>
      <table class="tbl"><thead><tr><th>Part</th><th>Here</th><th>Production (proposed)</th></tr></thead><tbody>
        <tr><td>Intent</td><td>Ordered rules; honest “I did not understand”</td><td>A model behind a provider-agnostic, server-side adapter; structured output validated against the same intents</td></tr>
        <tr><td>World</td><td>OSM 3D buildings (OpenFreeMap), MapLibre</td><td>Any vector-tile or 3D-tiles provider behind the same map adapter; photorealistic tiles where licensed</td></tr>
        <tr><td>Spatial</td><td>Bearing anchors; camera optional; no tracking</td><td>WebXR or native AR with visual positioning where the device supports it, with consent</td></tr>
        <tr><td>Live Pulse</td><td>Seeded samples + your reports in this tab</td><td>Event stream with moderation, reputation, rate limits and expiry</td></tr>
        <tr><td>Transit</td><td>Assumed speeds and waits</td><td>GTFS and GTFS-Realtime feeds from operators</td></tr>
        <tr><td>Memory</td><td>This browser, only what you approve</td><td>Account-scoped, consented, exportable and deletable</td></tr>
      </tbody></table>
      <p class="note">Optional Gen AI (not built): a server-side adapter would hold any provider key; the page would send only the request text and the minimum context, and receive a structured intent that the same rules validate. No key exists in this page.</p>`;
  }
  function visionHTML() {
    return `<div class="vision"><p class="close">The world is the canvas.<br>Conversation is the interface.<br>Curiosity is the engine.<br>Experience is the destination.</p>
      <p>One map. One conversation. A million possibilities.</p>
      <p><b>Living Maps — Spatial Intelligence.</b> GPS — Global Possibility System. A PaddySpeaks product vision.</p></div>`;
  }
  function tripView() {
    const m = X.summary(S), all = m.accepted + m.declined + m.deferred.length;
    const live = S.reports.filter(r => r.ttl && X.reportStatus(S, r) !== 'future');
    const fresh = live.filter(r => X.reportStatus(S, r) === 'live').length;
    const commits = X.activeCommitments(S).filter(c => c.at <= S.clock);
    const held = S.log.filter(l => l.held).length;
    return `<p class="vsub">Every number here is computed from this session's journey. None is an adoption, revenue or real-world performance figure.</p>
      ${summaryCard()}
      <h3 class="xh">Illustrative product measures (this session)</h3>
      <div class="metric">
        <div><b>${m.experiences.length}</b><span>Experiences had</span></div>
        <div><b>${all ? Math.round(m.accepted / all * 100) + '%' : '—'}</b><span>Proposals approved (${m.accepted} of ${all})</span></div>
        <div><b>${X.money(m.saving)}</b><span>Estimated savings from passes (sample fares)</span></div>
        <div><b>${commits.length}</b><span>Commitments reached in the scenario</span></div>
        <div><b>${live.length ? Math.round(fresh / live.length * 100) + '%' : '—'}</b><span>Report freshness (${fresh} live of ${live.length} expiring)</span></div>
        <div><b>${S.stats.declined}</b><span>Detours declined</span></div>
        <div><b>${held}</b><span>Notices held back by your mode</span></div>
        <div><b>${m.contributions.length}</b><span>Your contributions</span></div>
      </div>
      <p class="note">Accessibility success and user trust need real users to measure; this prototype does not pretend to.</p>
      ${visionHTML()}`;
  }
  function settingsView() {
    const pr = S.prefs, W = S.weights;
    const rng = (id, label, v, min, max, step, hint) => `<label class="set" for="${id}"><span>${label}<small>${hint}</small></span><span><input type="range" id="${id}" min="${min}" max="${max}" step="${step}" value="${v}"> <output for="${id}">${v}</output></span></label>`;
    const chk = (id, label, v, hint) => `<label class="set" for="${id}"><span>${label}<small>${hint}</small></span><input type="checkbox" id="${id}" ${v ? 'checked' : ''}></label>`;
    const sel = (id, label, v, opts, hint) => `<label class="set" for="${id}"><span>${label}<small>${hint}</small></span><select id="${id}">${opts.map(([k, t]) => `<option value="${k}" ${String(v) === String(k) ? 'selected' : ''}>${t}</option>`).join('')}</select></label>`;
    return `<p class="vsub">Every control changes the ranking or the plan. Ask something after a change to see the difference in Behind the Intelligence.</p>
      <h3 class="xh">Curiosity mode</h3><div class="modes" role="radiogroup" aria-label="Curiosity mode">${Object.entries(D.MODES).map(([k, m]) => `<label><input type="radio" name="mode" value="${k}" ${S.mode === k ? 'checked' : ''}><b>${esc(m.label)}</b><small>${esc(m.desc)}</small></label>`).join('')}</div>
      <h3 class="xh">Your trip</h3>
      ${rng('p-budget', 'Budget', pr.budget, 0, 200, 5, 'Dollars left for getting around; a hard limit')}
      ${rng('p-timeMin', 'Time available', pr.timeMin, 30, 480, 15, 'Minutes, when no commitment is ahead')}
      ${rng('p-party', 'Party size', pr.party, 1, 6, 1, 'Changes every fare comparison')}
      ${sel('p-walk', 'Walking tolerance', pr.walk, [['low', 'Low (700 m)'], ['normal', 'Normal (1.6 km)'], ['high', 'High (3.2 km)']], 'Longer walks become infeasible')}
      ${chk('p-stepFree', 'Step-free only', pr.stepFree, 'Avoids steps on the walking graph and reported lift outages')}
      ${chk('p-veg', 'Vegetarian', pr.veg, 'Private: used for ranking, never attached to a shared report')}
      <div class="set"><span>Allergies<small>Excludes places where every known dish contains it; unknown is never “safe”</small></span><span>${['nut', 'gluten', 'dairy', 'egg', 'shellfish'].map(a => `<label class="alg"><input type="checkbox" data-allergy="${a}" ${pr.allergies.includes(a) ? 'checked' : ''}> ${a}</label>`).join('')}</span></div>
      ${sel('p-detour', 'Willingness to detour', pr.detour, [['none', 'Barely (≤ 10 min)'], ['some', 'Some (≤ 45 min)'], ['lots', 'Happily']], 'With a commitment ahead, longer detours are excluded')}
      ${rng('p-novelty', 'Familiar ↔ new', pr.novelty, 0, 1, 0.1, 'Higher favours places unlike what you have seen')}
      ${chk('p-avoidRideshare', 'Avoid rideshare', pr.avoidRideshare, 'Ranks it lower and says so; never hides it')}
      ${sel('p-notify', 'Notifications', pr.notify, [['normal', 'Normal'], ['off', 'Essential only']], 'Essential notices (a commitment at risk) always show')}
      <h3 class="xh">Interests</h3>${Object.entries(pr.interests).map(([k, v]) => rng('i-' + k, k[0].toUpperCase() + k.slice(1), v, 0, 1, 0.1, '')).join('')}
      <h3 class="xh">Priorities (ranking weights)</h3>${Object.entries(W).map(([k, v]) => rng('w-' + k, k[0].toUpperCase() + k.slice(1), v, 0, 2, 0.1, '')).join('')}
      <h3 class="xh">Memory</h3>
      ${sel('p-memory', 'Remember settings', pr.memory, [['session', 'This session only'], ['device', 'On this device']], 'Approved learnings are kept on this device either way, until you clear them')}
      ${S.learned.length ? `<ul class="note">${S.learned.map(l => `<li>${esc(l.text)} — ${l.approved ? 'remembered' : l.session ? 'this session' : 'not approved'} <button type="button" class="btn sm" data-forget="${l.id}">Forget</button></li>`).join('')}</ul>` : '<p class="note">Nothing learned yet. Learnings need your approval.</p>'}
      ${chk('p-private', 'Private session', S.private, 'Nothing saved, nothing shared from now on')}
      <h3 class="xh">Motion</h3>
      ${chk('p-life', 'City motion', lifeOn && !mq.matches, mq.matches ? 'Off: your system asks for reduced motion' : 'Illustrative headlights, people and the monorail. Not traffic or crowd data')}
      <div class="row"><button type="button" class="btn" id="clearMem">Clear memory</button><button type="button" class="btn" id="resetJ">Reset journey</button><button type="button" class="btn" id="themeBtn">Light / dark</button></div>
      <p class="note">This prototype never reads your real location, contacts or accounts. The camera is used only in Spatial, only after you press “Use camera”, and nothing is recorded. What you type is processed by rules in this page and is not sent to a language model.</p>`;
  }
  function simulateView() {
    return `<p class="vsub">Simulated events change the map, the ranking or the conversation. They are labelled “simulated” wherever they appear, and never shown as live information.</p>
      <div class="simlist">${Object.entries(D.EVENTS).map(([k, v]) => `<button type="button" class="btn" data-inject="${k}">${esc(v.label)}<small>${v.essential ? 'Essential: always shown' : 'Held in Navigate / Do not disturb'}</small></button>`).join('')}
      <button type="button" class="btn" data-nudge="1">The map notices something<small>A suggestion the map starts itself</small></button></div>
      <h3 class="xh">Scenario clock</h3><div class="row"><button type="button" class="btn" data-tick="15">+15 minutes</button><button type="button" class="btn" data-tick="60">+1 hour</button><button type="button" class="btn" id="playBtn" aria-pressed="${!!playing}">${playing ? 'Pause the clock' : 'Run the clock'}</button>
      ${[1, 5, 15].map(n => `<button type="button" class="btn sm" data-speed="${n}" aria-pressed="${speed === n}">${n} min/s</button>`).join('')}</div>
      <div class="row"><button type="button" class="btn" id="restartBtn">Restart the journey</button></div>`;
  }

  // ---------------------------------------------------------------- menus
  function renderMenus() {
    $('#modeMenu').innerHTML = Object.entries(D.MODES).map(([k, m]) => `<button type="button" role="menuitemradio" aria-checked="${S.mode === k}" data-mode="${k}"><b>${esc(m.label)}</b><small>${esc(m.desc)}</small></button>`).join('');
    $('#moreMenu').innerHTML = [
      ['keynote', 'Watch the keynote demo'], ['chapters', 'Guided journey'], ['journey', 'Your journey'], ['pulse', 'Live Pulse'], ['move', 'Getting around'],
      ['why', 'Behind the Intelligence'], ['trip', 'Trip & business'], ['transcript', 'Conversation'], ['settings', 'Settings & memory'], ['simulate', 'Simulate events'],
    ].map(([k, t]) => `<button type="button" role="menuitem" data-${k === 'keynote' ? 'keynote' : 'sheet'}="${k === 'keynote' ? 1 : k}">${esc(t)}</button>`).join('') + '<a role="menuitem" href="/living-maps/">About Living Maps</a>';
  }
  function closeMenus() { for (const [b, m] of [['#modeBtn', '#modeMenu'], ['#moreBtn', '#moreMenu']]) { $(m).hidden = true; $(b).setAttribute('aria-expanded', 'false'); } }
  function toggleMenu(b, m) { const open = $(m).hidden; closeMenus(); if (open) { renderMenus(); $(m).hidden = false; $(b).setAttribute('aria-expanded', 'true'); const f = $(m).querySelector('button'); if (f) f.focus(); } }

  // ---------------------------------------------------------------- events
  function openPlace(id) {
    if (!P[id]) return;
    S = X.act(S, { type: 'focus', place: id }); save();
    openSheet('experience', id);
    if (view === 'world' && map) flyTo([id], { pitch: map.tier === 1 ? 60 : 30 });
  }
  function bind() {
    document.addEventListener('click', e => {
      const t = e.target.closest('button, [data-opt]'); if (!t) { if (!e.target.closest('.pop, #modeBtn, #moreBtn')) closeMenus(); return; }
      const d = t.dataset;
      if (t.id !== 'modeBtn' && t.id !== 'moreBtn') closeMenus();
      if (d.say) { send(d.say); return; }
      if (d.to) { setView(d.to); return; }
      if (t.id === 'playRoute' || d.play) { playRoute(); return; }
      if (d.playopt) { move.sel = +d.playopt; renderWorld(); playRoute(); return; }
      if (t.id === 'pbToggle') { motion.toggle(); return; }
      if (d.pbspeed) { motion.setSpeed(+d.pbspeed); return; }
      if (t.id === 'pbFollow') { motion.setFollow(!motion.pb.follow); return; }
      if (t.id === 'pbStop') { motion.stop(); return; }
      if (d.ch) { stop(); act({ type: 'chapter', id: d.ch }, { refit: true }); if (sheet.kind === 'chapters') closeSheet(); return; }
      if (d.propose) { commit(X.act(S, { type: 'propose', place: d.propose, why: 'you asked' })); if (!wide()) closeSheet(); return; }
      if (d.place) { openPlace(d.place); return; }
      if (d.look) { S = X.act(S, { type: 'focus', place: d.look }); closeSheet(); setView('spatial', { facing: X.bearing(P[S.loc].ll, P[d.look].ll) }); return; }
      if (d.locate) { const free = !S.chapter; act({ type: 'locate', place: d.locate }, { refit: true }); toast('Location set (simulated — no GPS used)'); if (free && D.MODES[S.mode].curious && !S.proposal && X.nextFixed(S)) setTimeout(() => nudge(), 1500); return; }
      if (d.moveTo) { move = { from: S.loc, to: d.moveTo, sel: 0 }; openSheet('move'); return; }
      if (d.reportAt) { S.ctx.reportAt = d.reportAt; openSheet('pulse'); setTimeout(() => { const a = $('#addReport'); if (a) a.scrollIntoView(); const i = $('#rt'); if (i) i.focus({ preventScroll: true }); }, 60); return; }
      if (d.vote) { act({ type: 'vote', id: d.vote, up: d.up === '1' }); return; }
      if (d.remove) { act({ type: 'remove-stop', place: d.remove }); toast('Removed — timeline recalculated'); return; }
      if (d.forget) { act({ type: 'forget', id: d.forget }); return; }
      if (d.sheet) { openSheet(d.sheet); return; }
      if (d.keynote) { closeSheet(); if (window.LMKeynote) window.LMKeynote.start(); return; }
      if (d.mode) { act({ type: 'mode', mode: d.mode }); toast('Curiosity mode: ' + D.MODES[d.mode].label); return; }
      if (d.inject) { act({ type: 'inject', event: d.inject }); toast('Simulated event: ' + D.EVENTS[d.inject].label); return; }
      if (d.nudge) { closeSheet(); nudge(); return; }
      if (d.tick) { act({ type: 'tick', min: +d.tick }); return; }
      if (d.speed) { speed = +d.speed; if (playing) { stop(); play(); } renderSheet(); toast(`Clock: ${speed} min per second`); return; }
      if (d.turn && spatial) { spatial.turn(+d.turn); return; }
      if (d.cam && spatial) { if (d.cam === 'on') spatial.useCamera(); else spatial.stopCamera(); return; }
      if (d.mic) { listen(); return; }
      if (d.drive === '0') { comp.driving = false; act({ type: 'mode', mode: 'explore' }); return; }
      if (d.pick != null) { move.sel = +d.pick; render(); return; }
      if (d.opt != null && t.classList.contains('opt')) { move.sel = +d.opt; render(); return; }
      if (t.id === 'freeBtn') { stop(); act({ type: 'free' }, { refit: true }); closeSheet(); return; }
      if (t.id === 'playBtn') { playing ? stop() : play(); renderSheet(); return; }
      if (t.id === 'restartBtn' || t.id === 'resetJ') { reset(); return; }
      if (t.id === 'clearMem') { act({ type: 'clear-memory' }); ls.del(KEY_M); toast('Memory cleared'); return; }
      if (t.id === 'themeBtn') { theme(); return; }
      if (t.id === 'mqb') { const v = +$('#mq').value; if (v > 0) send(`rideshare quote is $${v}`); return; }
    });
    document.addEventListener('keydown', e => {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('opt')) { e.preventDefault(); move.sel = +e.target.dataset.opt; render(); }
      if (e.key === 'Escape') { if (!$('#modeMenu').hidden || !$('#moreMenu').hidden) closeMenus(); else if (sheet.kind) closeSheet(); }
    });
    $('#ask').addEventListener('submit', e => { e.preventDefault(); const i = $('#input'); const v = i.value; i.value = ''; send(v); });
    $('#mic').addEventListener('click', listen);
    $('#said').addEventListener('click', () => openSheet('transcript'));
    $('#statusBtn').addEventListener('click', () => openSheet('journey'));
    $('#nextBtn').addEventListener('click', () => openSheet('journey'));
    $('#modeBtn').addEventListener('click', e => { e.stopPropagation(); toggleMenu('#modeBtn', '#modeMenu'); });
    $('#moreBtn').addEventListener('click', e => { e.stopPropagation(); toggleMenu('#moreBtn', '#moreMenu'); });
    $('#moreMenu').addEventListener('click', e => { const a = e.target.closest('a'); if (a) closeMenus(); });
    $('#sheetClose').addEventListener('click', closeSheet);
    $('#grab').addEventListener('click', () => { sheet.size = sheet.size === 'full' ? 'half' : 'full'; $('#sheet').dataset.size = sheet.size; setTimeout(() => map && map.resize(), 260); });
    document.addEventListener('change', e => {
      const t = e.target, id = t.id;
      if (id === 'pf') { pulseFilter = t.value; renderSheet(); return; }
      if (id === 'mf' || id === 'mt') { move[id === 'mf' ? 'from' : 'to'] = t.value; move.sel = 0; render({ refit: true }); return; }
      if (id === 'mp') { act({ type: 'pref', key: 'party', value: Math.max(1, Math.min(6, +t.value || 1)) }); return; }
      if (id === 'mw') { act({ type: 'pref', key: 'walk', value: t.value }); return; }
      if (id === 'msf') { act({ type: 'pref', key: 'stepFree', value: t.checked }); return; }
      if (id === 'cpSpeak') { comp.speak = t.checked; if (!t.checked && window.speechSynthesis) speechSynthesis.cancel(); return; }
      if (id === 'cpDrive') { comp.driving = t.checked; if (t.checked) { comp.speak = true; act({ type: 'mode', mode: 'navigate' }); toast('Driving: audio only, Navigate mode'); } render(); return; }
      if (t.name === 'mode') { act({ type: 'mode', mode: t.value }); return; }
      if (t.dataset.allergy) { const a = new Set(S.prefs.allergies); t.checked ? a.add(t.dataset.allergy) : a.delete(t.dataset.allergy); act({ type: 'pref', key: 'allergies', value: Array.from(a) }); return; }
      if (id === 'p-life') { lifeOn = t.checked; if (motion) motion.setLife(lifeOn && map && map.tier !== 3); renderTruth(); toast(lifeOn ? 'City motion on: illustrative, not traffic data' : 'City motion off'); return; }
      if (id === 'p-private') { act({ type: 'private', on: t.checked }); if (t.checked) { ss.del(KEY_S); toast('Private session: nothing saved or shared'); } return; }
      if (id && id.startsWith('p-')) { const k = id.slice(2), v = t.type === 'checkbox' ? t.checked : t.type === 'range' ? +t.value : t.value; act({ type: 'pref', key: k, value: v }); if (k === 'memory' && v === 'session') { const m = ls.get(KEY_M); if (m) ls.set(KEY_M, { learned: m.learned || [] }); } return; }
      if (id && id.startsWith('i-')) { act({ type: 'interest', key: id.slice(2), value: +t.value }); return; }
      if (id && id.startsWith('w-')) { act({ type: 'weight', key: id.slice(2), value: +t.value }); return; }
    });
    document.addEventListener('input', e => { const t = e.target; if (t.type === 'range') { const o = t.parentNode.querySelector('output'); if (o) o.textContent = t.value; } });
    document.addEventListener('submit', e => {
      if (e.target.id === 'ask2') { e.preventDefault(); const i = $('#input2'), v = i.value; send(v); requestAnimationFrame(() => { const b = $('#sheetBody'); b.scrollTop = b.scrollHeight; const j = $('#input2'); if (j) j.focus({ preventScroll: true }); }); return; }
      if (e.target.id !== 'repForm') return; e.preventDefault();
      const kind = $('#rk').value, text = $('#rt').value.trim(); if (!text) return;
      const r = { place: $('#rp').value, kind, text, shared: $('#rsh').checked && !S.private };
      if (kind === 'queue') r.wait = +$('#rw').value || 0;
      if ($('#rs').value) r.stars = +$('#rs').value;
      act({ type: 'report', report: r });
      S.focus = r.place; render({ refit: true });
      toast(r.shared ? 'Report anchored on your map' : 'Report kept private');
    });
    window.addEventListener('resize', () => { if (map) map.resize(); if (spatial) spatial.draw(); });
    window.addEventListener('hashchange', route);
  }
  // Voice: only when the browser offers it, only while pressed.
  function listen() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { toast('Voice input is not available in this browser: type instead'); $('#input').focus(); return; }
    if (listening) { listening.stop(); return; }
    const rec = new SR(); rec.lang = 'en-US'; rec.interimResults = false; listening = rec;
    $('#mic').setAttribute('aria-pressed', 'true'); document.body.classList.add('listening'); renderCompanion();
    let heard = '';
    rec.onresult = ev => { heard = ev.results[0][0].transcript; };
    rec.onend = () => { listening = null; $('#mic').setAttribute('aria-pressed', 'false'); document.body.classList.remove('listening'); if (heard) send(heard); else renderCompanion(); };
    rec.onerror = () => { toast('Voice input unavailable here'); };
    try { rec.start(); } catch (e) { listening = null; }
  }
  function theme() {
    const cur = document.documentElement.dataset.theme || 'dark';
    const next = cur === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next; try { localStorage.setItem(KEY_T, next); } catch (e2) {}
    startMap(next);
  }
  function play() { playing = setInterval(() => { S = X.act(S, { type: 'tick', min: speed }); save(); render(); }, 1000); }
  function stop() { if (playing) clearInterval(playing); playing = null; }
  function reset() { stop(); ss.del(KEY_S); S = fresh(); lastFitKey = ''; move = { from: null, to: null, sel: 0 }; save(); closeSheet(); setView('world', { force: true }); toast('Journey reset'); }
  let tt; function toast(t) { const el = $('#toast'); el.textContent = t; el.classList.add('on'); clearTimeout(tt); tt = setTimeout(() => el.classList.remove('on'), 2600); }
  function flash(t) { if (!wide()) return; toast(t); }

  function route() {
    const h = location.hash.slice(1);
    if (h === 'guided') { if (!S.chapter && !chaptersDone().size) commit(X.act(S, { type: 'chapter', id: 'A' }), { refit: true }); }
    else if (h === 'free') { if (S.chapter) commit(X.act(S, { type: 'free' }), { refit: true }); }
    else if (h === 'intelligence') { if (!S.traces.length) { S = X.act(S, { type: 'chapter', id: 'E' }); S = X.answer(S, 'Surprise me'); save(); } openSheet('why'); }
    else if (/^chapter-[A-H]$/.test(h)) commit(X.act(S, { type: 'chapter', id: h.slice(-1) }), { refit: true });
    else if (h === 'spatial' || h === 'companion' || h === 'world') setView(h);
    else if (h === 'keynote' && window.LMKeynote) window.LMKeynote.start();
  }
  function startMap(th) {
    if (motion) motion.stop(true);
    if (map && map.map) { try { map.map.remove(); } catch (e) {} }
    const el = $('#map'); el.innerHTML = ''; el.className = 'map';
    const offline = /[?&]offline=1/.test(location.search), svg = /[?&]svg=1/.test(location.search);
    const t = th || document.documentElement.dataset.theme || 'dark';
    map = new window.LMMap(el, {
      theme: t, reducedMotion: mq.matches, forceOffline: offline, forceSvg: svg,
      onTier: tier => { document.body.dataset.tier = tier; renderTruth(); },
      onReady: () => { lastFitKey = ''; if (motion) { motion.attach(); motion.setLife(lifeOn && map.tier !== 3); } render({ refit: true }); if (view === 'spatial') enterSpatial(); },
    });
    map.onSelect = id => openPlace(id);
    map.onMove(() => { if (view === 'spatial' && spatial) { spatial.draw(); spatial._hudFacing(); } });
    map.start();
    lastFitKey = '';
  }

  // ---------------------------------------------------------------- boot
  const saved = ss.get(KEY_S);
  S = saved && saved.v === 2 && saved.convo ? saved : fresh();
  lastSaid = S.convo.length - 1;
  spatial = new window.LMSpatial({ el: $('#anchors'), hud: $('#spatialHud'), video: $('#cam'), map: () => map, toast, selected: () => S.focus });
  motion = new window.LMMotion({ map: () => map, reduced: mq.matches, hud: $('#playback'), fmt: X.fmtTime,
    street: () => view === 'spatial' && spatial && spatial.source === 'street',
    pad: () => { const f = fitPad(); return { top: f.top, bottom: f.bottom, left: f.left, right: f.right }; },
    onFrame: p => { if (view === 'spatial' && spatial) spatial.follow([p[1], p[0]]); },
    onStop: () => { if (spatial) spatial.follow(null); lastFitKey = ''; render({ refit: view === 'world' }); } });
  bind(); renderMenus();
  startMap();
  if (location.hash) route(); else { save(); render(); }
  // The API the keynote and the browser tests drive. Not a public interface.
  window.__lm = {
    get state() { return S; }, send, act: a => act(a), nudge, setView, openSheet, closeSheet, openPlace, flyTo, render, toast,
    get view() { return view; }, get sheet() { return sheet.kind; }, get map() { return map; }, get spatial() { return spatial; },
    street: (id, toward) => { if (map) map.street(P[id].ll, toward ? X.bearing(P[id].ll, P[toward].ll) : 0, { fly: true }); },
    demo(on, state) { if (motion) motion.stop(true); if (on) { demo = { saved: S }; S = state || fresh(); } else if (demo) { S = demo.saved; demo = false; } lastFitKey = ''; lastSaid = S.convo.length - 1; render({ refit: true }); },
    set(state) { if (motion) motion.stop(true); S = state; save(); render(); },
    playRoute, get motion() { return motion; },
    get companion() { return comp; },
    move(from, to) { move = { from, to, sel: 0 }; openSheet('move'); render({ refit: true }); },
  };
})();
