// Living Maps — the app. Draws the engine's state; decides nothing.
// One state object (S). Every change goes through LMX.say / LMX.answer / LMX.act, then render().
// Storage: the session in sessionStorage (ps-lm-session); approved memory and opted-in settings
// in localStorage (ps-lm-memory); the theme (ps-lm-theme). A private session writes neither.
(function () {
  'use strict';
  const X = window.LMX, D = X.data, P = D.P;
  const $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const KEY_S = 'ps-lm-session', KEY_M = 'ps-lm-memory', KEY_T = 'ps-lm-theme';
  const mq = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  const SRC = { author: ['src-author', 'Author’s trip · historical'], sample: ['src-sample', 'Simulated sample'], osm: ['src-osm', 'OpenStreetMap'], you: ['src-you', 'You'], sim: ['src-sim', 'Simulated event'] };
  const TRANSIT = new Set(['bus', 'tram', 'monorail', 'station']);

  let S, view = 'talk', map, playing = null, speed = 1, lastFitKey = '', move = { from: null, to: null, sel: 0 }, pulseFilter = 'all';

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
  function save() {
    if (S.private) { ss.del(KEY_S); return; }
    const copy = Object.assign({}, S, { convo: S.convo.slice(-240), traces: S.traces.slice(0, 8) });
    ss.set(KEY_S, copy);
    if (S.prefs.memory === 'device') ls.set(KEY_M, { prefs: S.prefs, weights: S.weights, learned: S.learned.filter(l => l.approved) });
    else { const m = S.learned.filter(l => l.approved); if (m.length) ls.set(KEY_M, { learned: m }); else ls.del(KEY_M); }
  }
  function fresh() {
    const mem = ls.get(KEY_M) || {};
    let s = X.init({ prefs: mem.prefs, learned: mem.learned });
    if (mem.weights) s.weights = Object.assign(s.weights, mem.weights);
    return s;
  }

  // ---------------------------------------------------------------- state changes
  function commit(next, o = {}) {
    const hadProposal = !!S.proposal;
    S = next; save(); render(o);
    if (!hadProposal && S.proposal && view !== 'talk' && !o.stay) setView('talk');
  }
  function send(text) {
    text = String(text || '').trim(); if (!text) return;
    const beat = S.chapter && X.currentBeat(S);
    commit(beat ? X.answer(S, text) : X.say(S, text), { scroll: true });
    const lm = S.convo[S.convo.length - 1];
    if (lm && lm.summary) setView('talk');
  }
  function act(a, o) { commit(X.act(S, a), o); }

  // ---------------------------------------------------------------- render
  function render(o = {}) {
    renderBar(); renderChapters(); renderNext(); renderTimeline(); renderMap(o);
    if (view === 'talk') renderTalk(o); else renderView();
    renderChips();
    $('#pulseN').textContent = S.reports.filter(r => X.reportStatus(S, r) === 'live' && inRegion(r.place)).length || '';
  }
  function renderBar() {
    $('#clock').textContent = X.fmtDay(S.clock);
    const sel = $('#modeSel');
    if (!sel.options.length) sel.innerHTML = Object.entries(D.MODES).map(([k, m]) => `<option value="${k}">${esc(m.label)}</option>`).join('');
    sel.value = S.mode;
    $('#playBtn').setAttribute('aria-pressed', playing ? 'true' : 'false');
    $('#playBtn').textContent = playing ? '❚❚' : '▶';
  }
  function chaptersDone() {
    const done = new Set();
    for (const m of S.convo) if (m.who === 'chapter-end') { const k = /^End of ([A-H])/.exec(m.text); if (k) done.add(k[1]); if (m.final) done.add('H'); }
    return done;
  }
  function renderChapters() {
    const done = chaptersDone();
    $('#chapters').innerHTML = D.JOURNEY.chapters.map(c => `<li class="${done.has(c.id) ? 'done' : ''}"><button type="button" data-ch="${c.id}" ${S.chapter === c.id ? 'aria-current="step"' : ''}><span class="l">${done.has(c.id) ? '✓' : c.id}</span><span class="t">${esc(c.title)}</span><span class="w">${esc(c.when)} · 7 interactions</span></button></li>`).join('');
  }
  function renderNext() {
    const el = $('#next');
    if (S.region === 'road') {
      const r = X.roadPlan(S), c = S.commitments.find(x => x.id === 'checkin' && x.status !== 'cancelled');
      el.innerHTML = `<div class="nc ${c && c.fixed && r.eta > c.at ? 'risk' : ''}">Road trip · arrive about <b>${X.fmtTime(r.eta)}</b>${c ? ` · target ${X.fmtTime(c.at)}${c.fixed ? ' (protected)' : ''}` : ''} · estimate</div>`;
      return;
    }
    const sc = X.schedule(S), k = sc.commit;
    if (!k) { el.innerHTML = `<div class="nc">${esc(P[S.loc] ? P[S.loc].name : '')} · no fixed commitment ahead${S.plan.length ? ` · ${S.plan.length} stop${S.plan.length > 1 ? 's' : ''} planned` : ''}</div>`; return; }
    el.innerHTML = `<div class="nc ${k.status === 'ok' ? '' : k.status}" title="Times are estimates, not a guarantee">Next: <b>${esc(k.c.title)}</b> ${X.fmtTime(k.c.at)} · leave by ${X.fmtTime(k.latestLeave)} · ${k.slack >= 0 ? k.slack + ' min to spare' : -k.slack + ' min late'} (est.)</div>`;
  }
  function renderTimeline() {
    const body = $('#tlBody');
    if (S.region === 'road') {
      const r = X.roadPlan(S);
      $('#tlSum').textContent = `Sunnyvale → Excalibur · arrive about ${X.fmtTime(r.eta)}`;
      body.innerHTML = `<div class="tli"><span class="tt">${X.fmtTime(S.clock)}</span><b>Sunnyvale</b><span class="via">Start · drive</span></div>` +
        r.legs.map(l => `<div class="tli"><span class="tt">${X.fmtTime(l.arrive)}</span><b>${esc(P[l.to].name)}</b><span class="via">+${l.detour} min detour, ${l.dwell} min there (assumed)</span></div>`).join('') +
        `<div class="tli commit"><span class="tt">≈ ${X.fmtTime(r.eta)}</span><b>Excalibur</b><span class="via">Estimate: corridor × 1.25 at 95 km/h</span></div>`;
      return;
    }
    const sc = X.schedule(S);
    const items = [`<div class="tli"><span class="tt">Now · ${X.fmtTime(S.clock)}</span><b>${esc(P[S.loc] ? P[S.loc].name : S.loc)}</b><span class="via">Your set location</span></div>`];
    for (const it of sc.items) items.push(`<div class="tli"><button type="button" class="x" data-remove="${it.place}" aria-label="Remove ${esc(P[it.place].name)} from the plan">×</button><span class="tt">${X.fmtTime(it.arrive)}–${X.fmtTime(it.leave)}</span><b>${esc(P[it.place].name)}</b><span class="via">${esc(it.via.label)} · ${it.via.min} min${it.wait ? ` · +${it.wait} min queue (report)` : ''}</span></div>`);
    if (sc.commit) { const k = sc.commit; items.push(`<div class="tli commit ${k.status}"><span class="tt">Arrive ≈ ${X.fmtTime(k.arrive)} · target ${X.fmtTime(k.target)}</span><b>${esc(k.c.title)} · ${X.fmtTime(k.c.at)}</b><span class="via">${esc(k.via.label)} ${k.via.min} min · leave by ${X.fmtTime(k.latestLeave)} · ${k.c.fixed ? 'fixed' : 'flexible'}</span></div>`); }
    for (const c of X.activeCommitments(S).filter(c => c.at > S.clock && (!sc.commit || c !== sc.commit.c)).slice(0, 4)) items.push(`<div class="tli"><span class="tt">${X.fmtDay(c.at)}</span><b>${esc(c.title)}</b><span class="via">${c.fixed ? 'Fixed' : 'Flexible'} · ${esc(P[c.place] ? P[c.place].name : '')}</span></div>`);
    body.innerHTML = items.join('');
    const t = sc.total;
    $('#tlSum').textContent = `${sc.items.length} stop${sc.items.length === 1 ? '' : 's'} · ${t.walkM} m on foot · ${t.unknownCost ? 'cost partly unknown' : X.money(t.cost) + ' fares'}${sc.commit ? ` · ${sc.commit.c.title} ${X.fmtTime(sc.commit.c.at)}` : ''}`;
  }

  // ---------------------------------------------------------------- the map
  const regionOf = id => { const p = P[id]; return !p ? 'strip' : p.region === 'road' ? 'road' : p.region === 'bay' ? 'bay' : 'strip'; };
  function visibleIds() {
    if (S.region === 'road') return ['sunnyvale', 'tehachapi', 'mojave', 'seven-magic', 'excalibur'];
    if (regionOf(S.loc) === 'bay' || (S.dest && regionOf(S.dest) === 'bay' && S.chapter === 'H' && S.beat >= 3)) return D.PLACES.filter(p => p.region === 'bay').map(p => p.id);
    return D.PLACES.filter(p => p.prec !== 'regional').map(p => p.id);
  }
  const inRegion = id => visibleIds().includes(id);
  function lastRecs() {
    for (let i = S.convo.length - 1; i >= 0 && i > S.convo.length - 8; i--) { const m = S.convo[i]; if (m.recs) return m.recs; if (m.who === 'you' && i < S.convo.length - 3) break; }
    return [];
  }
  function renderMap(o = {}) {
    if (!map) return;
    const ids = visibleIds(), plan = S.plan.map(x => x.place), recs = lastRecs().map(r => r.place);
    const commits = new Set(X.activeCommitments(S).filter(c => c.at > S.clock).map(c => c.place));
    const prop = S.proposal && S.proposal.kind !== 'mode' ? S.proposal.place : null;
    const places = ids.map(id => {
      const p = P[id];
      let st = 'normal';
      if (id === S.loc) st = 'here';
      else if (S.sim.closed.includes(id)) st = 'closed';
      else if (plan.includes(id)) st = 'plan';
      else if (id === prop) st = 'prop';
      else if (recs.includes(id)) st = 'rec';
      else if (commits.has(id)) st = 'commit';
      else if (TRANSIT.has(p.kind) || p.parent || S.visited.includes(id)) st = 'muted';
      if (id === S.focus && st !== 'here') st += ' s-focus';
      const rank = st.startsWith('plan') ? plan.indexOf(id) + 1 : st.startsWith('rec') ? recs.indexOf(id) + 1 : '';
      const badge = S.visited.includes(id) && !TRANSIT.has(p.kind) ? 'visited' : id === S.loc ? 'you' : '';
      const label = p.name.replace(/ \((.*)\)$/, '');
      const what = { here: 'your set location', plan: 'in your plan', prop: 'proposed, waiting for your approval', rec: 'suggested', commit: 'a commitment', closed: 'closed (simulated event)', muted: S.visited.includes(id) ? 'visited' : '', normal: '' }[st.split(' ')[0]];
      return { id, ll: p.ll, label, kind: p.kind, state: st, rank, badge, aria: `${p.name}${what ? ', ' + what : ''}${p.prec === 'inside' ? ', inside ' + P[p.parent].name + ' (exact spot not mapped)' : ''}` };
    });
    // A labelled place inside another (Amalfi in Caesars Palace) quiets its parent's label.
    const byId = Object.fromEntries(places.map(x => [x.id, x]));
    for (const x of places) { const par = P[x.id].parent && byId[P[x.id].parent]; if (par && !/^(muted|normal)/.test(x.state) && par.state === 'normal') par.state = 'muted'; }
    map.setPlaces(places);
    // routes
    const legs = tr => (tr && tr.legs ? tr.legs : []).map(l => ({ coords: l.coords, mode: l.mode }));
    const R = { plan: [], proposal: [], options: [] };
    if (S.region === 'road') {
      const r = X.roadPlan(S), pts = ['sunnyvale'].concat(r.stops.length ? ['tehachapi', 'mojave', 'seven-magic'].filter(x => r.stops.includes(x)) : [], ['excalibur']);
      R.plan.push({ coords: pts.map(id => [P[id].ll[1], P[id].ll[0]]), mode: 'car' });
    } else {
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
      if (view === 'move' && move.to && move.from !== move.to) {
        const opts = X.transportOptions(S, move.from, move.to);
        opts.forEach((op, i) => (i === move.sel ? R.proposal : R.options).push(...legs(op)));
      } else if (!S.proposal) for (const r of lastRecs().slice(0, 3)) R.options.push(...legs(r.via));
    }
    map.setRoutes(R);
    const schematic = [].concat(R.plan, R.proposal, R.options).some(x => x.mode !== 'walk');
    $('#routeNote').textContent = S.region === 'road' ? 'Road trip line is schematic, not a road route' : schematic ? 'Walking follows mapped streets; transit lines are schematic. All times are estimates.' : 'Routes follow mapped streets and footpaths (OpenStreetMap); times are estimates';
    // fit when what matters changes
    const keyIds = [S.loc, S.dest].concat(plan, prop ? [prop] : [], recs.slice(0, 3), view === 'move' && move.to ? [move.from, move.to] : [], S.focus && S.focus !== S.loc ? [S.focus] : []).filter(id => P[id] && ids.includes(id));
    const sc2 = S.region !== 'road' && X.schedule(S).commit; if (sc2 && ids.includes(sc2.c.place)) keyIds.push(sc2.c.place);
    const fk = S.region + '|' + keyIds.join(',');
    if (fk !== lastFitKey || o.refit) {
      lastFitKey = fk;
      const lls = S.region === 'road' ? ids.map(id => P[id].ll) : keyIds.map(id => P[id].ll);
      map.fit(lls, fitPad());
    }
  }

  // Keep fitted places clear of the overlays: the commitment chip, the timeline, the bottom sheet.
  function fitPad() {
    const stage = $('#stage').getBoundingClientRect();
    if (window.innerWidth < 960) {
      const sheet = $('#panel').getBoundingClientRect();
      return { top: 90, left: 40, right: 60, bottom: Math.max(40, stage.bottom - sheet.top + 30) };
    }
    const tl = $('#timeline').getBoundingClientRect();
    return { top: 110, left: 60, right: 80, bottom: (tl.height ? stage.bottom - tl.top : 40) + 40 };
  }
  // ---------------------------------------------------------------- conversation
  function stars(n) { return '★★★★★'.slice(0, Math.round(n)) + '☆☆☆☆☆'.slice(0, 5 - Math.round(n)); }
  // Search on Google: a plain link the visitor follows; the app fetches nothing from Google.
  function gLink(id, small) {
    const u = X.searchUrl(id); if (!u) return '';
    return `<a class="btn${small ? ' sm' : ''} ext" href="${esc(u)}" target="_blank" rel="noopener noreferrer" aria-label="Search Google for ${esc(P[id].name)} (opens google.com in a new tab)">${small ? 'Google' : 'Search on Google'} <span aria-hidden="true">↗</span></a>`;
  }
  function recCard(r, i) {
    const p = P[r.place], e = X.experiencesAt(r.place).find(x => x.img);
    const q = r.quality && r.quality.n ? `${r.quality.avg}★ dish reviews` : 'no reviews held';
    return `<div class="card rec${e ? ' has-img' : ''}" role="group" aria-label="${esc(p.name)}">
      <span class="rk">${i + 1}</span><h4>${esc(p.name)}</h4>
      ${e ? `<figure><img class="thumb" src="${esc(e.img)}" alt="${esc(e.name)} (AI reconstruction)" loading="lazy" width="84" height="63"><figcaption class="recon">AI reconstruction</figcaption></figure>` : ''}
      <p class="why">${esc(r.reasons[0] || '')}</p>
      <div class="meta"><span>Score ${Math.round(r.score * 100)}</span><span>${esc(q)}</span><span>${esc(r.via.label)} ${r.via.min} min</span></div>
      <div class="acts"><button type="button" class="btn sm gold" data-propose="${r.place}">Propose adding</button><button type="button" class="btn sm" data-place="${r.place}">Details</button>${gLink(r.place, true)}</div></div>`;
  }
  function summaryCard() {
    const m = X.summary(S);
    const li = a => a.length ? a.map(x => `<li>${esc(x)}</li>`).join('') : '<li class="empty">None yet</li>';
    return `<div class="card sumcard"><h4 class="vh" style="font-size:17px">Your journey</h4>
      <dl><dt>Interactions</dt><dd>${m.interactions} (${m.beats} guided)</dd><dt>Places</dt><dd>${esc(m.places.join(', ') || '—')}</dd>
      <dt>Experiences</dt><dd>${esc(m.experiences.join(', ') || '—')}</dd><dt>Your reports</dt><dd>${m.contributions.length ? esc(m.contributions.map(c => `${c.place}${c.shared ? '' : ' (private)'}`).join(', ')) : '—'}</dd>
      <dt>Learned</dt><dd>${m.learned.length ? esc(m.learned.map(l => l.text + (l.saved ? ' ✓' : '')).join('; ')) : '—'}</dd>
      <dt>Decisions</dt><dd>${m.decisions.length}</dd><dt>Simulated spend</dt><dd>${X.money(m.spent)}${m.saving ? ` · saved ≈ ${X.money(m.saving)} with passes (sample fares)` : ''}</dd>
      <dt>Commitments</dt><dd>${esc(m.commitments.map(c => c.title).join(', ') || '—')}</dd><dt>Declined / deferred</dt><dd>${m.declined} / ${m.deferred.length}</dd></dl>
      <p class="note" style="margin:8px 0 0">Computed from this session only. <button type="button" class="btn sm" data-view-go="trip">Open the full summary</button></p></div>`;
  }
  function proposalCard() {
    const pr = S.proposal; if (!pr) return '';
    if (pr.kind === 'drop') return `<div class="prop" role="group" aria-label="Proposal"><h4>Needs your approval</h4><p>Drop ${esc(P[pr.place].name)} to protect your commitment?</p><div class="acts"><button type="button" class="btn pri" data-say="remove ${esc(P[pr.place].name)}">Drop it</button><button type="button" class="btn" data-say="no">Keep it</button></div></div>`;
    if (pr.kind === 'mode') return `<div class="prop" role="group" aria-label="Proposal"><h4>Needs your approval</h4><p>Switch to ${esc(pr.mode)}${pr.place ? ' to ' + esc(P[pr.place].name) : ''}: ${pr.delta.min} min, ${pr.delta.walkM} m on foot, ${X.money(pr.delta.cost)}.</p><div class="acts"><button type="button" class="btn pri" data-say="yes">Approve</button><button type="button" class="btn" data-say="no">Keep my plan</button></div></div>`;
    const d = pr.delta, c = pr.commit;
    return `<div class="prop" role="group" aria-label="Proposal"><h4>Proposed · needs your approval</h4><p><b>Add ${esc(P[pr.place].name)}</b>${pr.second ? ' then ' + esc(P[pr.second].name) : ''}. Gold dashed on the map.</p>
      <div class="deltas"><div><b>+${X.fmtDur(Math.max(0, d.min))}</b>time</div><div><b>+${Math.max(0, d.walkM)} m</b>on foot</div><div><b>${d.unknownCost ? '?' : '+' + X.money(d.cost)}</b>fares</div></div>
      ${c ? `<p class="note">${esc(c.c.title)}: arrive ≈ ${X.fmtTime(c.arrive)}, target ${X.fmtTime(c.target)} — ${c.slack >= 0 ? c.slack + ' min to spare' : -c.slack + ' min late'}. Estimate, not a guarantee.</p>` : ''}
      <div class="acts"><button type="button" class="btn pri" data-say="yes">Approve</button><button type="button" class="btn" data-say="no">Not this</button><button type="button" class="btn" data-say="later">Later</button><button type="button" class="btn" data-say="why">Why?</button></div></div>`;
  }
  function renderTalk(o = {}) {
    const box = $('#msgs');
    $('#ctx').textContent = X.contextLine(S);
    const done = chaptersDone();
    const html = [];
    if (!S.convo.length) html.push(`<div class="m bot">${S.chapter ? '' : 'Free exploration. You are set at ' + esc(P[S.loc].name) + ' (Day 2, a reconstructed scenario). Ask for an experience, a way somewhere, or tell me about your party. I propose; you approve. Or start the guided journey on the left.'}</div>`);
    S.convo.forEach((m, i) => {
      if (m.who === 'chapter') { html.push(`<div class="chap">${esc(m.text)}</div>`); return; }
      if (m.who === 'chapter-end') {
        html.push(`<div class="chap-end"><span>${esc(m.text)}</span>${m.next && !done.has(m.next) && S.chapter !== m.next ? `<button type="button" class="btn pri sm" data-ch="${m.next}">Continue</button>` : ''}</div>`);
        if (m.final) html.push(summaryCard() + visionHTML());
        return;
      }
      const cls = ['m', m.who === 'you' ? 'you' : 'bot', m.notice ? 'notice' : '', m.essential ? 'essential' : '', m.unsupported ? 'unsupported' : ''].join(' ');
      const bn = m.beat ? `<span class="bn">Interaction ${m.beat} of 56 · ${esc(X.fmtTime(m.at))}</span>` : m.notice ? `<span class="bn">${m.essential ? 'Essential' : 'Notice'} · ${esc(X.fmtTime(m.at))}</span>` : '';
      html.push(`<div class="${cls}">${bn}${esc(m.text)}${m.effects ? `<div class="fx">${m.effects.map(f => `<span>${esc(f)}</span>`).join('')}</div>` : ''}</div>`);
      if (m.recs && m.recs.length) html.push(`<div class="recs">${m.recs.map(recCard).join('')}</div>`);
      if (m.excluded && m.excluded.length && i > S.convo.length - 4) html.push(`<details class="excl"><summary>Why not others (${m.excluded.length})</summary><ul>${m.excluded.map(e => `<li>${esc(P[e.place].name)}: ${esc(e.why)}</li>`).join('')}</ul></details>`);
      if (m.summary) html.push(summaryCard());
    });
    html.push(proposalCard());
    box.innerHTML = html.join('');
    const pv = $('#v-talk');
    if (o.scroll !== false) requestAnimationFrame(() => { pv.scrollTop = pv.scrollHeight; });
  }
  function renderChips() {
    const beat = S.chapter && X.currentBeat(S);
    let chips = [], sug = false;
    if (beat) chips = beat.beat.opts;
    else if (!S.proposal) {
      sug = true;
      const strip = S.region !== 'road' && regionOf(S.loc) === 'strip';
      chips = strip ? ['Exceptional coffee', 'Something sweet', 'Surprise me', 'Somewhere quiet', 'How do I get to the Bellagio?', 'What now?'] : ['Show my trip summary', 'What did you learn about me?'];
    }
    $('#chips').innerHTML = chips.map(c => `<button type="button" class="chip${sug ? ' sug' : ''}" data-say="${esc(c)}">${esc(c)}</button>`).join('');
    $('#input').placeholder = beat ? 'Answer in your own words, or pick a reply…' : 'Ask the map… “exceptional coffee”, “we are 3”';
  }

  // ---------------------------------------------------------------- other views
  function setView(v) {
    view = v;
    for (const b of $$('[data-view][role="tab"]')) b.setAttribute('aria-selected', b.dataset.view === v ? 'true' : 'false');
    for (const pv of $$('.pv')) pv.hidden = pv.dataset.view !== v;
    if (v === 'move' && !move.to) { move.from = S.loc; move.to = S.focus && S.focus !== S.loc ? S.focus : (X.schedule(S).commit ? X.schedule(S).commit.c.place : 'bellagio'); move.sel = 0; }
    closeRail();
    render({ scroll: v === 'talk' });
    const panel = $('#panel'); if (panel.classList.contains('peek')) setSheet('');
  }
  function renderView() {
    const el = $('#v-' + view);
    el.innerHTML = ({ place: placeView, pulse: pulseView, move: moveView, why: whyView, trip: tripView, settings: settingsView })[view]();
  }
  function srcTag(src) { const t = SRC[src] || ['', src]; return `<span class="tag ${t[0]}">${esc(t[1])}</span>`; }
  function repHTML(r) {
    const st = X.reportStatus(S, r), k = D.KINDS[r.kind] || { label: r.kind };
    const b = X.belief(S, r.place, [r.kind]);
    const ago = Math.round(S.clock - r.at), left = r.ttl ? Math.round(r.at + r.ttl - S.clock) : null;
    const fresh = st === 'live' ? `expires in ${X.fmtDur(left)}` : st === 'expired' ? `expired ${X.fmtDur(-left)} ago — no longer used` : st === 'historical' ? 'historical' : st === 'mapped' ? 'mapped fact' : 'standing';
    const conf = (r.confirms || 0) >= 2 && (r.confirms || 0) >= 2 * (r.denies || 0);
    const contra = b && b.report.id !== r.id && st === 'live' ? `<div class="contra">Contradicted by a ${b.confirmed ? 'confirmed' : 'newer'} report; the planner uses that one.</div>` : b && b.report.id === r.id && b.contradicted.length ? `<div class="contra">${b.contradicted.length} other report${b.contradicted.length > 1 ? 's' : ''} disagree; this one wins on ${conf ? 'confirmation' : 'recency'}.</div>` : '';
    const voted = S.votes[r.id];
    return `<div class="rep ${st}"><p class="rt"><b>${esc(k.label)}</b> · <button type="button" class="linkish" data-place="${r.place}" style="background:none;border:0;padding:0;color:inherit;text-decoration:underline">${esc(P[r.place].name)}</button></p><p class="rt">${esc(r.text)}${r.wait ? ` (${r.wait} min)` : ''}${r.stars ? ` <span class="stars" aria-label="${r.stars} of 5">${stars(r.stars)}</span>` : ''}</p>
      <div class="rm">${srcTag(r.src)}<span class="tag st-${st}">${esc(st)}</span><span>${ago >= 0 ? X.fmtDur(ago) + ' ago' : ''} · ${esc(fresh)}</span><span>${conf ? 'Confirmed' : 'Unconfirmed'} · ${r.confirms || 0} confirm${(r.confirms || 0) === 1 ? '' : 's'}, ${r.denies || 0} den${(r.denies || 0) === 1 ? 'y' : 'ies'}</span>
      ${st === 'live' && r.src !== 'you' ? `<button type="button" class="btn sm" data-vote="${r.id}" data-up="1" ${voted ? 'disabled' : ''} aria-label="Confirm: still true">Still true</button><button type="button" class="btn sm" data-vote="${r.id}" data-up="0" ${voted ? 'disabled' : ''} aria-label="Report: not true any more">Not now</button>` : ''}</div>${contra}</div>`;
  }
  function placeView() {
    const id = S.focus || S.loc, p = P[id];
    if (!p) return '<p class="empty">Select a place on the map.</p>';
    const xs = X.experiencesAt(id), reps = S.reports.filter(r => r.place === id && X.reportStatus(S, r) !== 'future');
    const fx = X.pulseEffects(S, id), q = X.quality(id, S);
    const prec = p.prec === 'osm' ? `Location from OpenStreetMap (<a href="https://www.openstreetmap.org/${esc(p.osm)}" target="_blank" rel="noopener">${esc(p.osm)}</a>)` : p.prec === 'inside' ? `Inside ${esc(P[p.parent].name)}: ${esc(p.precNote)}` : 'Regional point (OpenStreetMap), shown at regional scale only';
    const tr = id !== S.loc && inRegion(id) ? X.travel(S, S.loc, id) : null;
    return `<h2 class="vh">${esc(p.name)}</h2><p class="vsub">${prec}${p.door ? ' · pedestrian entrance mapped' : ''}</p>
      ${p.note ? `<p>${esc(p.note)}</p>` : ''}
      <div class="row">${id !== S.loc && !S.plan.some(x => x.place === id) && regionOf(id) === 'strip' ? `<button type="button" class="btn gold" data-propose="${id}">Propose adding</button>` : ''}
      ${id !== S.loc && regionOf(id) === 'strip' ? `<button type="button" class="btn" data-move-to="${id}">Ways to get there</button>` : ''}
      <button type="button" class="btn" data-locate="${id}" title="Sets your simulated location. This prototype never reads your real location.">I’m here</button>
      <button type="button" class="btn" data-report-at="${id}">Add a report</button>${gLink(id)}</div>
      <p class="note">Search on Google opens google.com in a new tab, for live hours, menus, prices and reviews. Those are Google's, not this prototype's; nothing comes back into the app.</p>
      ${tr ? `<p class="note">${esc(tr.label)} from ${esc(P[S.loc].name)}: ${tr.min} min, ${tr.walkM} m on foot, ${tr.cost.total == null ? 'cost unknown' : X.money(tr.cost.total)} for the party. Estimate.</p>` : ''}
      ${fx.notes.length ? `<p class="sec">Live Pulse effect on planning</p><ul class="note">${fx.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul>` : ''}
      ${xs.length ? `<p class="sec">Experiences${q.n ? ` · ${q.avg}★ over ${q.n} weighted reviews` : ''}</p>` : ''}
      ${xs.map(e => `<div class="exp"><div><h4>${esc(e.name)}</h4>${srcTag(e.src === 'author' ? 'author' : 'osm').replace('OpenStreetMap', 'About the place')}${e.diet ? `<span class="tag">${e.diet.veg ? 'Vegetarian' : 'Not vegetarian'}</span>${(e.diet.contains || []).map(c => `<span class="tag">contains ${esc(c)}</span>`).join('')}` : ''}<p>${esc(e.story || '')}</p>${e.diet && e.diet.unknown ? `<p class="note">${esc(e.diet.unknown)}</p>` : ''}
        ${(e.reviews || []).map(rv => `<div class="rv"><span class="stars" aria-label="${rv.stars} of 5">${stars(rv.stars)}</span> ${esc(rv.text)} <span class="tag src-sample">Simulated sample${rv.verified ? ' · marked verified visit' : ''}</span></div>`).join('')}</div>
        ${e.img ? `<figure style="margin:0"><img src="${esc(e.img)}" alt="${esc(e.name)}" width="120" height="90" loading="lazy"><figcaption class="recon">${esc(e.imgNote || 'AI reconstruction')}</figcaption></figure>` : '<span></span>'}</div>`).join('')}
      <p class="sec">Live Pulse here</p>${reps.length ? reps.map(repHTML).join('') : '<p class="empty">No reports for this place.</p>'}`;
  }
  function pulseView() {
    const kinds = Object.entries(D.KINDS);
    const reps = S.reports.filter(r => inRegion(r.place) && X.reportStatus(S, r) !== 'future' && (pulseFilter === 'all' || (pulseFilter === 'live' ? X.reportStatus(S, r) === 'live' : r.kind === pulseFilter)));
    const order = { live: 0, standing: 1, historical: 2, mapped: 3, expired: 4 };
    reps.sort((a, b) => (order[X.reportStatus(S, a)] - order[X.reportStatus(S, b)]) || (b.at - a.at));
    const places = D.PLACES.filter(p => inRegion(p.id) && !TRANSIT.has(p.kind)).sort((a, b) => a.name.localeCompare(b.name));
    const at = S.ctx.reportAt || S.focus || S.loc;
    return `<h2 class="vh">Live Pulse</h2><p class="vsub">Community reports with a source, a time and an expiry. <b>Not live:</b> seeded reports are simulated samples or the author's own historical visit, labelled; none comes from Yelp, Waze or any other service. Expired reports stop influencing plans; contradictions resolve by confirmation, then recency.</p>
      <div class="row"><label for="pf">Show</label><select id="pf"><option value="all">All</option><option value="live">Live only</option>${kinds.map(([k, v]) => `<option value="${k}">${esc(v.label)}</option>`).join('')}</select></div>
      ${reps.length ? reps.map(repHTML).join('') : '<p class="empty">Nothing in this filter.</p>'}
      <p class="sec">Add a report (simulated)</p>
      <form id="repForm" class="card">
        <div class="row"><label for="rp">Place</label><select id="rp">${places.map(p => `<option value="${p.id}" ${p.id === at ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select></div>
        <div class="row"><label for="rk">Kind</label><select id="rk">${['dish', 'photo', 'queue', 'crowd', 'entrance', 'access', 'quiet', 'amenity', 'parking', 'detour'].map(k => `<option value="${k}">${esc(D.KINDS[k].label)}</option>`).join('')}</select>
          <label for="rw">Minutes</label><input id="rw" type="number" min="0" max="120" value="10" style="width:70px"><label for="rs">Stars</label><select id="rs"><option value="">—</option>${[5, 4, 3, 2, 1].map(n => `<option>${n}</option>`).join('')}</select></div>
        <div class="row" style="flex-wrap:nowrap"><label for="rt" class="sr">What did you see?</label><input id="rt" type="text" maxlength="160" placeholder="What did you see? e.g. “Short line at the counter”" style="flex:1" required></div>
        <div class="row"><label><input id="rsh" type="checkbox" ${S.private ? 'disabled' : 'checked'}> Share on the map${S.private ? ' (off: private session)' : ''}</label><button class="btn pri" type="submit">Add report</button></div>
        <p class="note" style="margin:0">Stays in this browser tab. In a product, reports would go to a moderated service with abuse controls. Queue and crowd reports expire after ${D.KINDS.queue.ttl} minutes.</p>
      </form>`;
  }
  function moveView() {
    const strip = D.PLACES.filter(p => regionOf(p.id) === 'strip' && !TRANSIT.has(p.kind) && p.kind !== 'airport').sort((a, b) => a.name.localeCompare(b.name));
    const opt = id => strip.map(p => `<option value="${p.id}" ${p.id === id ? 'selected' : ''}>${esc(p.name)}</option>`).join('');
    const ok = move.from && move.to && move.from !== move.to && regionOf(move.from) === 'strip' && regionOf(move.to) === 'strip';
    const opts = ok ? X.transportOptions(S, move.from, move.to) : [];
    const passes = S.passes.filter(p => p.from <= S.clock && S.clock < p.from + D.FARE[p.fare].validMin);
    return `<h2 class="vh">Getting around</h2><p class="vsub">Options ranked on time, walking, waiting, transfers and the extra fare for your party — not on price alone. Times and walking are estimates.</p>
      <div class="row"><label for="mf">From</label><select id="mf">${opt(move.from)}</select></div>
      <div class="row"><label for="mt">To</label><select id="mt">${opt(move.to)}</select></div>
      <div class="row"><label for="mp">Party</label><input id="mp" type="number" min="1" max="6" value="${S.prefs.party}" style="width:64px">
        <label for="mw">Walking</label><select id="mw">${['low', 'normal', 'high'].map(w => `<option ${S.prefs.walk === w ? 'selected' : ''}>${w}</option>`).join('')}</select>
        <label><input id="msf" type="checkbox" ${S.prefs.stepFree ? 'checked' : ''}> Step-free</label></div>
      <div class="row"><span class="note">Passes held: ${passes.length ? passes.map(p => `${p.count} × ${esc(D.FARE[p.fare].product)}`).join(', ') : 'none'}</span>
        <button type="button" class="btn sm" data-say="${S.prefs.party === 1 ? 'I have a 24-hour pass' : `we have ${S.prefs.party === 3 ? 'three' : S.prefs.party === 2 ? 'two' : S.prefs.party} 24-hour passes`}">I have 24-hour bus passes</button></div>
      <div class="row"><label for="mq">Rideshare quote $</label><input id="mq" type="number" min="0" step="1" value="${S.quotes.rideshare != null ? S.quotes.rideshare : ''}" style="width:80px" placeholder="from your app"><button type="button" class="btn sm" id="mqb">Use quote</button></div>
      ${ok ? opts.map((o, i) => `<div class="opt${i === move.sel ? ' sel' : ''}" data-opt="${i}" tabindex="0" role="button" aria-pressed="${i === move.sel}">
        <div class="oh"><b>${i + 1}. ${esc(o.label)}</b><span class="om">${o.min == null ? 'time unknown' : o.min + ' min'} · ${o.walkM == null ? '—' : o.walkM + ' m walk'} · ${o.cost.total == null ? 'cost unknown' : X.money(o.cost.total)}</span></div>
        <ul>${[esc(o.cost.how)].concat(o.reasons.map(esc), o.warn.map(w => `<span class="w">⚠ ${esc(w)}</span>`), o.legs.map(l => `${esc(l.label)}${l.min != null ? ' · ' + Math.round(l.min) + ' min' : ''}${l.wait ? ' (incl. ' + Math.round(l.wait) + ' min wait, assumed)' : ''}`)).map(x => `<li>${x}</li>`).join('')}</ul></div>`).join('') : '<p class="empty">Choose two different places on the Strip.</p>'}
      <p class="sec">Fares (published, with sources)</p>
      ${window.LM_TRANSPORT.fares.map(f => `<div class="fare"><span>${esc(D.T.services[f.service].name)} — ${esc(f.product)}</span><b>${X.money(f.price)}</b><small>${esc(f.applies)}${f.notFor ? '. ' + esc(f.notFor) : ''} · ${/^https?:/.test(f.source) ? `<a href="${esc(f.source)}" target="_blank" rel="noopener">source</a>` : esc(f.source)}, checked ${esc(f.checked)}</small></div>`).join('')}
      <p class="sec">Assumptions (not timetables)</p><ul class="note">${window.LM_TRANSPORT.assumptions.map(a => `<li>${esc(a)}</li>`).join('')}<li>${esc(D.T.services.aria.hoursWhy)}</li></ul>`;
  }
  function whyView() {
    const t = S.trace;
    const LAYERS = [
      ['Geospatial Graph', `OpenStreetMap streets, footpaths and bridges as a walking graph (${window.LM_GEO.graph.nodes.length} nodes, ${window.LM_GEO.graph.edges.length} edges), retrieved ${window.LM_GEO.meta.retrieved}. Implemented.`],
      ['Experience Knowledge Graph', `${D.EXPS.length} experiences attached to ${new Set(D.EXPS.map(e => e.place)).size} places: the dish, not the restaurant. Implemented (static data).`],
      ['Temporal Graph', 'Commitments, buffers and backward planning: latest leave time from each fixed arrival. Implemented.'],
      ['Curiosity Graph', 'Interests, learned preferences, novelty versus familiarity, rejected chains. Implemented in the browser session.'],
      ['Community Event Stream', `Live Pulse: ${S.reports.length} reports with kind, source, time, expiry and votes. Simulated, in-page.`],
      ['Conversational State', 'One state object: location, plan, proposal, commitments, passes, memory, conversation. Implemented.'],
      ['Trust and Verification Engine', 'Confirmation (two confirms, twice the denials), recency, expiry and source labels. Implemented as rules.'],
      ['Recommendation Engine', 'Hard constraints first, then a weighted score over seven factors. Implemented; weights adjustable in Settings.'],
      ['Route and Fare Optimizer', `${window.LM_TRANSPORT.fares.length} published fares with sources; walking on the OSM graph; bus, tram, monorail and rideshare as estimates. Implemented.`],
      ['Agentic Orchestration', 'Proposes; never acts without approval. Booking and payment: not implemented (no partners).'],
      ['Consent and Privacy Layer', 'No real location; memory only when approved; private session; nothing sent to a model. Implemented.'],
    ];
    const bars = parts => `<div class="bars">${Object.entries(parts).map(([k, v]) => `<span>${esc(k)}</span><i style="width:${Math.max(2, v)}%"></i><span>${v}</span>`).join('')}</div>`;
    return `<h2 class="vh">Behind the Intelligence</h2><p class="vsub">What contributed to the last answer: data, constraints and decisions. A decision summary, not hidden reasoning. The engine is deterministic rules in <code>engine.js</code>; there is no language model in this prototype.</p>
      ${t ? `<ol class="pipe">
        <li><b>Request</b>“${esc(t.request)}”</li>
        <li><b>Intent extraction</b>${esc(t.intent)}${t.rule ? ` <span class="note">rule ${esc(t.rule)}</span>` : ''}</li>
        <li><b>Context retrieval</b>${esc(t.context)}</li>
        <li><b>Candidate experiences</b>${esc(t.candidates)}</li>
        <li><b>Constraint checking</b>${t.constraints.length ? `<ul class="note">${t.constraints.map(c => `<li>${esc(c)}</li>`).join('')}</ul>` : 'No exclusions'}</li>
        <li><b>Ranking</b>${t.ranking.length ? t.ranking.slice(0, 3).map(r => `<div style="margin:4px 0 8px"><b style="text-transform:none;letter-spacing:0;color:var(--ink);font-size:13.5px">${esc(r.place)} · ${r.score}</b>${bars(r.parts)}</div>`).join('') : '—'}${t.weights ? `<span class="note">Weights: ${esc(Object.entries(t.weights).map(([k, v]) => k + ' ' + v).join(', '))}</span>` : ''}</li>
        <li><b>Proposed action</b>${esc(t.proposed)}</li><li><b>User approval</b>${esc(t.approval)}</li><li><b>Updated journey</b>${esc(t.updated)}</li></ol>` : '<p class="empty">Ask the map something; its pipeline appears here.</p>'}
      ${S.traces.length > 1 ? `<details><summary class="note">Earlier requests (${S.traces.length - 1})</summary><ul class="note">${S.traces.slice(1).map(x => `<li>“${esc(x.request)}” → ${esc(x.intent)} → ${esc(x.updated)}</li>`).join('')}</ul></details>` : ''}
      <p class="sec">The layers</p><div class="layers">${LAYERS.map(([h, d]) => `<div><b>${esc(h)}</b>${esc(d)}</div>`).join('')}</div>
      <p class="sec">Example schemas</p>
      <details><summary class="note">Experience · review · fare · commitment · preference · community event</summary><pre style="font-size:11.5px;overflow:auto;background:var(--surface-2);padding:8px;border-radius:8px">${esc(JSON.stringify({
        experience: (({ id, place, name, kind, tags, src, diet }) => ({ id, place, name, kind, tags, src, diet }))(D.EXPS[0]),
        review: Object.assign({ sample: true }, D.EXPS[0].reviews[0]),
        fare: window.LM_TRANSPORT.fares[1],
        commitment: { id: 'mystere', title: 'Mystère', place: 'mystere', at: '<minutes>', buffer: 30, fixed: true },
        preference: { kind: 'reject-chain', value: 'Starbucks', approved: true, scope: 'device' },
        communityEvent: (({ id, place, kind, src, at, ttl, confirms, denies }) => ({ id, place, kind, src, at, ttl, confirms, denies }))(window.LM_PULSE[2]),
      }, null, 1))}</pre></details>
      <p class="sec">Prototype versus production</p>
      <table class="tbl"><thead><tr><th>Part</th><th>Here (implemented)</th><th>Production (proposed)</th></tr></thead><tbody>
        <tr><td>Intent</td><td>Ordered rules; honest “I did not understand”</td><td>A model behind a provider-agnostic, server-side adapter; structured output validated against the same intents</td></tr>
        <tr><td>Places</td><td>66 hand-checked OSM features</td><td>Geospatial index (e.g. H3 or PostGIS) over licensed place data</td></tr>
        <tr><td>Experiences</td><td>Static file</td><td>Knowledge graph + semantic retrieval, with provenance per fact</td></tr>
        <tr><td>Live Pulse</td><td>Seeded samples + your reports in this tab</td><td>Event stream with moderation, reputation, rate limits and expiry</td></tr>
        <tr><td>Transit</td><td>Assumed speeds and waits</td><td>GTFS and GTFS-Realtime feeds from operators</td></tr>
        <tr><td>Memory</td><td>This browser, only what you approve</td><td>Account-scoped, consented, exportable and deletable</td></tr>
      </tbody></table>
      <p class="note">Optional Gen AI (not built): a server-side adapter would hold any provider key; the page would send only the request text and the minimum context, and receive a structured intent that the same rules validate. No key exists in this page.</p>`;
  }
  function visionHTML() {
    return `<div class="vision"><p>Why should intelligence, navigation, transportation, discovery and community knowledge remain in separate applications?</p>
      <p>A call to OpenAI, Anthropic, Apple, Google, Microsoft, Amazon, Meta, Waze, HERE, TomTom, Mapbox, Yelp, Tripadvisor and the broader technology ecosystem.</p>
      <p class="close">The map is the canvas.<br>Conversation is the interface.<br>Curiosity is the engine.<br>Experience is the destination.</p>
      <p style="margin:0"><b>Living Maps — Global Possibility System.</b><br>A PaddySpeaks product vision.</p></div>`;
  }
  function tripView() {
    const m = X.summary(S), all = m.accepted + m.declined + m.deferred.length;
    const live = S.reports.filter(r => r.ttl && X.reportStatus(S, r) !== 'future');
    const fresh = live.filter(r => X.reportStatus(S, r) === 'live').length;
    const commits = X.activeCommitments(S).filter(c => c.at <= S.clock);
    const held = S.log.filter(l => l.held).length, sent = S.log.filter(l => /^(?!\[held\])/.test(l.text) && !l.sim && !l.held && l.essential !== undefined).length;
    return `<h2 class="vh">Trip &amp; business</h2><p class="vsub">Every number here is computed from this session's journey. None is an adoption, revenue or real-world performance figure.</p>
      ${summaryCard()}
      <p class="sec">Illustrative product metrics (this session)</p>
      <div class="metric">
        <div><b>${m.experiences.length}</b><span>Meaningful discoveries (experiences had)</span></div>
        <div><b>${all ? Math.round(m.accepted / all * 100) + '%' : '—'}</b><span>Recommendation acceptance (${m.accepted} of ${all} proposals)</span></div>
        <div><b>${X.money(m.saving)}</b><span>Estimated transport savings from passes (sample fares)</span></div>
        <div><b>${commits.length}</b><span>Commitments reached in the scenario</span></div>
        <div><b>${live.length ? Math.round(fresh / live.length * 100) + '%' : '—'}</b><span>Community report freshness (${fresh} live of ${live.length} expiring reports)</span></div>
        <div><b>${S.stats.declined}</b><span>Detours declined (unnecessary detours avoided)</span></div>
        <div><b>${held}</b><span>Non-essential notifications held back by your mode</span></div>
        <div><b>${m.contributions.length}</b><span>Your contributions</span></div>
      </div>
      <p class="note">Accessibility success and user trust need real users to measure; this prototype does not pretend to.</p>
      <p class="sec">Product strategy</p>
      <div class="layers">
        <div><b>Beyond engagement</b>Time in app rewards distraction. The measures that matter are discoveries people valued, detours avoided and commitments kept.</div>
        <div><b>Network effects</b>Each confirmed report makes the next plan better for everyone nearby — if reports are fresh, sourced and expire.</div>
        <div><b>Freshness</b>A queue report is worth something for 45 minutes. Expiry is the product, not a cleanup job.</div>
        <div><b>Partnerships</b>Transit operators (fares, real-time feeds), venues (menus, wait times), experience providers — through their own systems, with the traveller's approval.</div>
        <div><b>Licensing and trust</b>Map data, reviews and imagery carry licences and provenance. A recommendation states its sources.</div>
        <div><b>Business models</b>Bookings and fares the traveller approves; clearly labelled sponsorship that never changes organic ranking.</div>
        <div><b>Risks</b>Location privacy, fake reports, stalking and safety misuse, stale data presented as live, and over-automation. Each needs a control, not a promise.</div>
      </div>
      ${visionHTML()}`;
  }
  function settingsView() {
    const pr = S.prefs, W = S.weights;
    const rng = (id, label, v, min, max, step, hint) => `<label class="set" for="${id}"><span>${label}<small>${hint}</small></span><span><input type="range" id="${id}" min="${min}" max="${max}" step="${step}" value="${v}"> <output for="${id}">${v}</output></span></label>`;
    const chk = (id, label, v, hint) => `<label class="set" for="${id}"><span>${label}<small>${hint}</small></span><input type="checkbox" id="${id}" ${v ? 'checked' : ''}></label>`;
    const sel = (id, label, v, opts, hint) => `<label class="set" for="${id}"><span>${label}<small>${hint}</small></span><select id="${id}">${opts.map(([k, t]) => `<option value="${k}" ${String(v) === String(k) ? 'selected' : ''}>${t}</option>`).join('')}</select></label>`;
    return `<h2 class="vh">Settings &amp; memory</h2><p class="vsub">Every control changes the ranking or the plan. Ask something after a change to see the difference in Behind the Intelligence.</p>
      <p class="sec">Curiosity mode</p><div class="modes" role="radiogroup" aria-label="Curiosity mode">${Object.entries(D.MODES).map(([k, m]) => `<label><input type="radio" name="mode" value="${k}" ${S.mode === k ? 'checked' : ''}><b>${esc(m.label)}</b><small>${esc(m.desc)}</small></label>`).join('')}</div>
      <p class="sec">Your trip</p>
      ${rng('p-budget', 'Budget', pr.budget, 0, 200, 5, 'Dollars left for getting around; a hard limit')}
      ${rng('p-timeMin', 'Time available', pr.timeMin, 30, 480, 15, 'Minutes, when no commitment is ahead')}
      ${rng('p-party', 'Party size', pr.party, 1, 6, 1, 'Changes every fare comparison')}
      ${sel('p-walk', 'Walking tolerance', pr.walk, [['low', 'Low (700 m)'], ['normal', 'Normal (1.6 km)'], ['high', 'High (3.2 km)']], 'Longer walks become infeasible')}
      ${chk('p-stepFree', 'Step-free only', pr.stepFree, 'Avoids steps on the walking graph and reported lift outages')}
      ${chk('p-veg', 'Vegetarian', pr.veg, 'Excludes food places with no vegetarian dish we hold data for')}
      <div class="set"><span>Allergies<small>Excludes places where every known dish contains it; unknown is never “safe”</small></span><span>${['nut', 'gluten', 'dairy', 'egg', 'shellfish'].map(a => `<label style="font-size:13px;margin-left:6px"><input type="checkbox" data-allergy="${a}" ${pr.allergies.includes(a) ? 'checked' : ''}> ${a}</label>`).join('')}</span></div>
      ${sel('p-detour', 'Willingness to detour', pr.detour, [['none', 'Barely (≤ 10 min)'], ['some', 'Some (≤ 45 min)'], ['lots', 'Happily']], 'With a commitment ahead, longer detours are excluded')}
      ${rng('p-novelty', 'Familiar ↔ new', pr.novelty, 0, 1, 0.1, 'Higher favours places unlike what you have seen')}
      ${chk('p-avoidRideshare', 'Avoid rideshare', pr.avoidRideshare, 'Ranks it lower and says so; never hides it')}
      ${sel('p-notify', 'Notifications', pr.notify, [['normal', 'Normal'], ['off', 'Essential only']], 'Essential notices (a commitment at risk) always show')}
      <p class="sec">Interests</p>${Object.entries(pr.interests).map(([k, v]) => rng('i-' + k, k[0].toUpperCase() + k.slice(1), v, 0, 1, 0.1, '')).join('')}
      <p class="sec">Priorities (ranking weights)</p>${Object.entries(W).map(([k, v]) => rng('w-' + k, k[0].toUpperCase() + k.slice(1), v, 0, 2, 0.1, '')).join('')}
      <p class="sec">Memory</p>
      ${sel('p-memory', 'Remember settings', pr.memory, [['session', 'This session only'], ['device', 'On this device']], 'Approved learnings are kept on this device either way, until you clear them')}
      ${S.learned.length ? `<ul class="note" style="padding-left:18px">${S.learned.map(l => `<li>${esc(l.text)} — ${l.approved ? 'remembered' : l.session ? 'this session' : 'not approved'} <button type="button" class="btn sm" data-forget="${l.id}">Forget</button></li>`).join('')}</ul>` : '<p class="note">Nothing learned yet. Learnings need your approval.</p>'}
      ${chk('p-private', 'Private session', S.private, 'Nothing saved, nothing shared from now on')}
      <div class="row" style="margin-top:10px"><button type="button" class="btn" id="clearMem">Clear memory</button><button type="button" class="btn" id="resetJ">Reset journey</button></div>
      <p class="note">This prototype never reads your real location, contacts or accounts. What you type is processed by rules in this page and is not sent to a language model. Storage used: this tab's session (the journey) and, only for what you approve, this browser's local storage.</p>`;
  }

  // ---------------------------------------------------------------- events
  function openPlace(id) { if (!P[id]) return; commit(X.act(S, { type: 'focus', place: id }), { stay: true }); setView('place'); }
  function bind() {
    document.addEventListener('click', e => {
      const t = e.target.closest('button, [data-opt]'); if (!t) return;
      const d = t.dataset;
      if (d.say) { send(d.say); return; }
      if (d.ch) { stop(); act({ type: 'chapter', id: d.ch }, { refit: true }); setView('talk'); return; }
      if (d.propose) { commit(X.act(S, { type: 'propose', place: d.propose, why: 'you asked' })); setView('talk'); return; }
      if (d.place) { openPlace(d.place); return; }
      if (d.locate) { act({ type: 'locate', place: d.locate }, { refit: true }); toast('Location set (simulated — no GPS used)'); return; }
      if (d.moveTo) { move = { from: S.loc, to: d.moveTo, sel: 0 }; setView('move'); return; }
      if (d.reportAt) { S.ctx.reportAt = d.reportAt; setView('pulse'); setTimeout(() => { const i = $('#rt'); if (i) i.focus(); }, 50); return; }
      if (d.vote) { act({ type: 'vote', id: d.vote, up: d.up === '1' }, { stay: true }); return; }
      if (d.remove) { act({ type: 'remove-stop', place: d.remove }); toast('Removed — timeline recalculated'); return; }
      if (d.forget) { act({ type: 'forget', id: d.forget }); return; }
      if (d.viewGo) { setView(d.viewGo); return; }
      if (d.opt != null && t.classList.contains('opt')) { move.sel = +d.opt; render(); return; }
      if (d.view && t.getAttribute('role') === 'tab') { setView(d.view); return; }
    });
    document.addEventListener('keydown', e => {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('opt')) { e.preventDefault(); move.sel = +e.target.dataset.opt; render(); }
      if (e.key === 'Escape') { closeRail(); $('#simMenu').hidden = true; $('#simBtn').setAttribute('aria-expanded', 'false'); }
    });
    $('#ask').addEventListener('submit', e => { e.preventDefault(); const i = $('#input'); const v = i.value; i.value = ''; send(v); if (view !== 'talk') setView('talk'); });
    $('#modeSel').addEventListener('change', e => act({ type: 'mode', mode: e.target.value }));
    $('#freeBtn').addEventListener('click', () => { stop(); act({ type: 'free' }, { refit: true }); setView('talk'); });
    $('#tickBtn').addEventListener('click', () => { act({ type: 'tick', min: 15 }); });
    $('#playBtn').addEventListener('click', () => (playing ? stop() : play()));
    $('#tlBtn').addEventListener('click', () => { const b = $('#tlBody'), open = b.hidden; b.hidden = !open; $('#tlBtn').setAttribute('aria-expanded', String(open)); });
    $('#themeBtn').addEventListener('click', () => {
      const cur = document.documentElement.dataset.theme || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
      const next = cur === 'dark' ? 'light' : 'dark';
      document.documentElement.dataset.theme = next; try { localStorage.setItem('ps-lm-theme', next); } catch (e2) {}
      startMap(next);
    });
    $('#menuBtn').addEventListener('click', () => { const r = $('#rail'), open = !r.classList.contains('open'); r.classList.toggle('open', open); $('#menuBtn').setAttribute('aria-expanded', String(open)); });
    $('#grab').addEventListener('click', () => { const p = $('#panel'); setSheet(p.classList.contains('peek') ? '' : p.classList.contains('full') ? 'peek' : 'full'); });
    // simulation menu
    const menu = $('#simMenu');
    menu.innerHTML = `<p>Simulated events change the map, the ranking or the conversation. They are labelled “simulated” wherever they appear.</p>` +
      Object.entries(D.EVENTS).map(([k, v]) => `<button type="button" role="menuitem" data-inject="${k}">${esc(v.label)}<small>${v.essential ? 'Essential: always shown' : 'Non-essential: held in Navigate / Do not disturb'}</small></button>`).join('') +
      `<p>Clock</p><button type="button" role="menuitem" data-tick="15">Advance 15 minutes</button><button type="button" role="menuitem" data-tick="60">Advance 1 hour</button>` +
      `<p>Clock speed</p>${[1, 5, 15].map(n => `<button type="button" role="menuitemradio" data-speed="${n}">${n} min per second</button>`).join('')}<button type="button" role="menuitem" id="restartBtn">Restart the journey</button>`;
    $('#simBtn').addEventListener('click', () => { const open = menu.hidden; menu.hidden = !open; $('#simBtn').setAttribute('aria-expanded', String(open)); if (open) menu.querySelector('button').focus(); });
    menu.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return;
      if (b.dataset.inject) { act({ type: 'inject', event: b.dataset.inject }); toast('Simulated event: ' + D.EVENTS[b.dataset.inject].label); setView('talk'); }
      if (b.dataset.tick) act({ type: 'tick', min: +b.dataset.tick });
      if (b.dataset.speed) { speed = +b.dataset.speed; if (playing) { stop(); play(); } toast(`Clock: ${speed} min per second`); }
      if (b.id === 'restartBtn') reset();
      menu.hidden = true; $('#simBtn').setAttribute('aria-expanded', 'false');
    });
    document.addEventListener('click', e => { if (!e.target.closest('.dd')) { menu.hidden = true; $('#simBtn').setAttribute('aria-expanded', 'false'); } }, true);
    // view-specific inputs (delegated)
    document.addEventListener('change', e => {
      const t = e.target, id = t.id;
      if (id === 'pf') { pulseFilter = t.value; render(); return; }
      if (id === 'mf' || id === 'mt') { move[id === 'mf' ? 'from' : 'to'] = t.value; move.sel = 0; render({ refit: true }); return; }
      if (id === 'mp') { act({ type: 'pref', key: 'party', value: Math.max(1, Math.min(6, +t.value || 1)) }); return; }
      if (id === 'mw') { act({ type: 'pref', key: 'walk', value: t.value }); return; }
      if (id === 'msf') { act({ type: 'pref', key: 'stepFree', value: t.checked }); return; }
      if (t.name === 'mode') { act({ type: 'mode', mode: t.value }); return; }
      if (t.dataset.allergy) { const a = new Set(S.prefs.allergies); t.checked ? a.add(t.dataset.allergy) : a.delete(t.dataset.allergy); act({ type: 'pref', key: 'allergies', value: Array.from(a) }); return; }
      if (id === 'p-private') { act({ type: 'private', on: t.checked }); if (t.checked) { ss.del(KEY_S); toast('Private session: nothing saved or shared'); } return; }
      if (id && id.startsWith('p-')) { const k = id.slice(2), v = t.type === 'checkbox' ? t.checked : t.type === 'range' ? +t.value : t.value; act({ type: 'pref', key: k, value: v }); if (k === 'memory' && v === 'session') { const m = ls.get(KEY_M); if (m) ls.set(KEY_M, { learned: m.learned || [] }); } return; }
      if (id && id.startsWith('i-')) { act({ type: 'interest', key: id.slice(2), value: +t.value }); return; }
      if (id && id.startsWith('w-')) { act({ type: 'weight', key: id.slice(2), value: +t.value }); return; }
    });
    document.addEventListener('input', e => { const t = e.target; if (t.type === 'range') { const o = t.parentNode.querySelector('output'); if (o) o.textContent = t.value; } });
    document.addEventListener('submit', e => {
      if (e.target.id !== 'repForm') return; e.preventDefault();
      const kind = $('#rk').value, text = $('#rt').value.trim(); if (!text) return;
      const r = { place: $('#rp').value, kind, text, shared: $('#rsh').checked && !S.private };
      if (kind === 'queue') r.wait = +$('#rw').value || 0;
      if ($('#rs').value) r.stars = +$('#rs').value;
      act({ type: 'report', report: r }, { stay: true });
      S.focus = r.place; render({ refit: true });
      toast(r.shared ? 'Report added to your map' : 'Report kept private');
    });
    document.addEventListener('click', e => {
      if (e.target.id === 'mqb') { const v = +$('#mq').value; if (v > 0) send(`rideshare quote is $${v}`); setView('move'); }
      if (e.target.id === 'clearMem') { act({ type: 'clear-memory' }); ls.del(KEY_M); toast('Memory cleared'); }
      if (e.target.id === 'resetJ') reset();
    });
    window.addEventListener('resize', () => { if (map) map.resize(); });
    window.addEventListener('hashchange', route);
    // voice: only when the browser offers it, only when pressed
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SR) {
      const mic = $('#mic'); mic.hidden = false; let rec = null;
      mic.addEventListener('click', () => {
        if (rec) { rec.stop(); return; }
        rec = new SR(); rec.lang = 'en-US'; rec.interimResults = false;
        mic.setAttribute('aria-pressed', 'true');
        rec.onresult = ev => { const txt = ev.results[0][0].transcript; $('#input').value = txt; };
        rec.onend = () => { mic.setAttribute('aria-pressed', 'false'); rec = null; const v = $('#input').value; if (v) { $('#input').value = ''; send(v); } };
        rec.onerror = () => { toast('Voice input unavailable here'); };
        rec.start();
      });
    }
  }
  function setSheet(cls) { const p = $('#panel'); p.classList.remove('peek', 'full'); if (cls) p.classList.add(cls); setTimeout(() => map && map.resize(), 260); }
  function closeRail() { $('#rail').classList.remove('open'); $('#menuBtn').setAttribute('aria-expanded', 'false'); }
  function play() { playing = setInterval(() => { S = X.act(S, { type: 'tick', min: speed }); save(); render({ scroll: true }); }, 1000); renderBar(); }
  function stop() { if (playing) clearInterval(playing); playing = null; renderBar(); }
  function reset() { stop(); ss.del(KEY_S); S = fresh(); lastFitKey = ''; move = { from: null, to: null, sel: 0 }; save(); setView('talk'); toast('Journey reset'); }
  let tt; function toast(t) { const el = $('#toast'); el.textContent = t; el.classList.add('on'); clearTimeout(tt); tt = setTimeout(() => el.classList.remove('on'), 2200); }

  function route() {
    const h = location.hash.slice(1);
    if (h === 'guided') { if (!S.chapter && !chaptersDone().size) commit(X.act(S, { type: 'chapter', id: 'A' }), { refit: true }); setView('talk'); }
    else if (h === 'free') { if (S.chapter) commit(X.act(S, { type: 'free' }), { refit: true }); setView('talk'); }
    else if (h === 'intelligence') { if (!S.traces.length) { S = X.act(S, { type: 'chapter', id: 'E' }); S = X.answer(S, 'Surprise me'); save(); } setView('why'); }
    else if (/^chapter-[A-H]$/.test(h)) { commit(X.act(S, { type: 'chapter', id: h.slice(-1) }), { refit: true }); setView('talk'); }
  }
  function startMap(theme) {
    if (map && map.map) { try { map.map.remove(); } catch (e) {} }
    const el = $('#map'); el.innerHTML = ''; el.className = 'map';
    const offline = /[?&]offline=1/.test(location.search), svg = /[?&]svg=1/.test(location.search);
    map = new window.LMMap(el, {
      theme: theme || (document.documentElement.dataset.theme || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')),
      reducedMotion: mq.matches, forceOffline: offline, forceSvg: svg,
      onTier: (tier, note) => { const t = $('#tier'); t.hidden = tier === 1; t.textContent = note; document.body.dataset.tier = tier; },
      onReady: () => { lastFitKey = ''; render({ scroll: false }); },
    });
    map.onSelect = id => openPlace(id);
    map.start();
    lastFitKey = '';
  }

  // ---------------------------------------------------------------- boot
  const saved = ss.get(KEY_S);
  S = saved && saved.v === 2 && saved.convo ? saved : fresh();
  bind();
  startMap();
  if (location.hash) route(); else { save(); render(); }
  if (window.innerWidth < 960) setSheet('');
  window.__lm = { get state() { return S; }, send, act: a => act(a), setView, get map() { return map; } };
})();
