/* Living Maps prototype: the page. All judgement is in engine.js; this file draws and listens. */
(function () {
  'use strict';
  const D = window.LM_DATA, LM = window.LM;
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => [...(r || document).querySelectorAll(s)];
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const SVGNS = 'http://www.w3.org/2000/svg';
  const KIND = {
    food: { c: '#a4502e', g: '🍝' }, music: { c: '#2b5d8c', g: '🎵' }, garden: { c: '#56683f', g: '🌿' }, view: { c: '#b07a1e', g: '🌅' },
    art: { c: '#6a4c93', g: '🎨' }, quiet: { c: '#7a6a52', g: '📖' }, science: { c: '#1f3f66', g: '🔭' }, shop: { c: '#6b6457', g: '🛍️' }, home: { c: '#1f1c17', g: '🏨' },
  };
  const byId = LM.byId, dishById = LM.dishById;

  // ---------- state ----------
  const S = {
    now: D.trip.now, showAt: D.trip.show.at,
    tags: {}, avoid: [], easy: false, stepFree: false, free: false, taste: false, surprise: false, minutes: null,
    serendipity: 0.3, hideSponsored: false, speakFirst: false, learned: {},
    history: D.history.map(h => ({ ...h })), reviews: D.reviews.map(r => ({ ...r })), signals: D.signals.map(s => ({ ...s })),
    plans: [], sel: 0, asked: false, layers: { places: true, moments: true, live: true, access: false },
    dismissed: [], voted: new Set(), go: null, taps: 0, place: null, caught: [], rated: [],
  };
  const deadline = () => {
    let d = S.showAt - D.trip.show.buffer;
    if (S.minutes) d = Math.min(d, S.now + S.minutes);
    return d;
  };
  const ctx = (extra) => Object.assign({
    now: S.now, deadline: deadline(), tags: S.tags, avoid: S.avoid, easy: S.easy, stepFree: S.stepFree, free: S.free,
    serendipity: S.serendipity, hideSponsored: S.hideSponsored, history: S.history, reviews: S.reviews, signals: S.signals,
    learned: S.learned, taste: S.taste, surprise: S.surprise,
  }, extra || {});
  const tap = () => { S.taps++; };

  // ---------- map: base layer ----------
  const svg = $('#map');
  const el = (tag, attrs, parent) => { const n = document.createElementNS(SVGNS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (parent) parent.appendChild(n); return n; };
  function drawBase() {
    svg.innerHTML = '';
    const base = el('g', { id: 'base' }, svg);
    el('rect', { x: -500, y: -500, width: 2000, height: 2000, fill: '#efe7d8' }, base);
    // blocks and building footprints (deterministic)
    const xs = [0, 200, 500, 800, 1000], ys = [0, 120, 330, 540, 750, 920, 1000];
    let seed = 7; const rnd = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
    for (let i = 0; i < xs.length - 1; i++) for (let j = 0; j < ys.length - 1; j++) {
      const x0 = xs[i] + 16, x1 = xs[i + 1] - 16, y0 = ys[j] + 14, y1 = ys[j + 1] - 14;
      if (x1 - x0 < 20 || y1 - y0 < 20) continue;
      el('rect', { x: x0, y: y0, width: x1 - x0, height: y1 - y0, rx: 8, fill: '#f8f3ea' }, base);
      const n = 2 + Math.floor(rnd() * 3);
      for (let k = 0; k < n; k++) {
        const w = (x1 - x0) * (0.18 + rnd() * 0.22), h = (y1 - y0) * (0.2 + rnd() * 0.3);
        const bx = x0 + 8 + rnd() * (x1 - x0 - w - 16), by = y0 + 8 + rnd() * (y1 - y0 - h - 16);
        el('rect', { x: bx, y: by, width: w, height: h, rx: 4, fill: '#e9e0cf' }, base);
      }
    }
    // park, conservatory, canal, lagoon
    el('path', { d: 'M520 765 L780 765 L780 905 L520 905 Z', fill: '#cfe0bf', rx: 10 }, base);
    for (let i = 0; i < 14; i++) el('circle', { cx: 540 + (i * 37) % 230, cy: 785 + ((i * 53) % 110), r: 7 + (i % 3) * 2, fill: '#b5cf9f' }, base);
    el('rect', { x: 380, y: 440, width: 90, height: 64, rx: 30, fill: '#d6ead8', stroke: '#a9c9b0', 'stroke-width': 2 }, base);
    el('path', { d: 'M150 30 C 160 200, 150 420, 168 640 L 186 640 C 168 420, 178 200, 168 30 Z', fill: '#bcd8e6' }, base);
    el('ellipse', { cx: 650, cy: 430, rx: 58, ry: 30, fill: '#bcd8e6' }, base);
    // streets: casing then fill
    const W = e => (e.name === 'the Boulevard' ? 30 : 16);
    for (const pass of ['casing', 'fill']) for (const e of D.edges) {
      const a = D.nodes[e.a], b = D.nodes[e.b];
      el('line', { x1: a.x, y1: a.y, x2: b.x, y2: b.y, stroke: pass === 'casing' ? '#d9cdb6' : (e.indoor ? '#f3e7cf' : '#fffdf8'), 'stroke-width': W(e) + (pass === 'casing' ? 4 : 0), 'stroke-linecap': 'round' }, base);
    }
    // the Boulevard's centre line
    el('line', { x1: 500, y1: 120, x2: 500, y2: 920, stroke: '#ecd9a8', 'stroke-width': 2, 'stroke-dasharray': '14 12' }, base);
    // street labels
    const lab = (x, y, t, rot) => { const n = el('text', { x, y, class: 'slbl', 'text-anchor': 'middle', transform: rot ? `rotate(${rot} ${x} ${y})` : '' }, base); n.textContent = t; };
    lab(512, 70, 'the Boulevard'); lab(520, 1000 - 40, ''); lab(212, 1000 - 30, 'West Promenade'); lab(812, 1000 - 30, 'East Lane');
    lab(350, 112, 'North Road'); lab(350, 322, 'Canal Street'); lab(350, 532, 'Plaza Way'); lab(350, 742, 'Garden Row'); lab(350, 912, 'South Arc');
    lab(140, 330, 'Canal Walk', -90); lab(650, 532, 'Mosaic Passage'); lab(650, 760, 'Palm Court');
    el('g', { id: 'access' }, svg); el('g', { id: 'route' }, svg); el('g', { id: 'marks' }, svg); el('g', { id: 'you' }, svg);
  }

  // ---------- map: view box, pan and zoom ----------
  const vb = { x: 0, y: 0, w: 1000, h: 1000 };
  function fit() {
    const r = svg.getBoundingClientRect(); const a = (r.width || 1) / (r.height || 1);
    if (a >= 1) { vb.h = 1000; vb.w = 1000 * a; vb.x = 500 - vb.w / 2; vb.y = 0; }
    else { vb.w = 1000; vb.h = 1000 / a; vb.x = 0; vb.y = 520 - vb.h / 2; }
    // on very wide or very tall boxes, zoom in so the district fills the box
    if (a > 1.6) { const k = 1.6 / a; vb.w *= k; vb.h *= k; vb.x = 500 - vb.w / 2; vb.y = 500 - vb.h / 2; }
    if (a < 0.62) { const k = a / 0.62; vb.w /= k * 1; vb.h /= k; }
    applyVB();
  }
  function applyVB() { svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`); drawMarks(); }
  function zoomAt(f, cx, cy) {
    const nw = Math.min(1800, Math.max(260, vb.w * f)), k = nw / vb.w;
    vb.x = cx - (cx - vb.x) * k; vb.y = cy - (cy - vb.y) * k; vb.w = nw; vb.h *= k; applyVB();
  }
  function toMap(ev) { const r = svg.getBoundingClientRect(); return { x: vb.x + (ev.clientX - r.left) / r.width * vb.w, y: vb.y + (ev.clientY - r.top) / r.height * vb.h }; }
  svg.addEventListener('wheel', ev => { ev.preventDefault(); const p = toMap(ev); zoomAt(ev.deltaY > 0 ? 1.12 : 1 / 1.12, p.x, p.y); }, { passive: false });
  let drag = null; const ptrs = new Map();
  svg.addEventListener('pointerdown', ev => {
    ptrs.set(ev.pointerId, ev);
    if (ptrs.size === 1) drag = { x: ev.clientX, y: ev.clientY, vx: vb.x, vy: vb.y, moved: false };
  });
  svg.addEventListener('pointermove', ev => {
    if (!ptrs.has(ev.pointerId)) return;
    const prev = ptrs.get(ev.pointerId); ptrs.set(ev.pointerId, ev);
    if (ptrs.size === 2) { // pinch
      const [a, b] = [...ptrs.values()]; const other = a.pointerId === ev.pointerId ? b : a;
      const d0 = Math.hypot(prev.clientX - other.clientX, prev.clientY - other.clientY), d1 = Math.hypot(ev.clientX - other.clientX, ev.clientY - other.clientY);
      if (d0 > 0 && d1 > 0) { const m = toMap({ clientX: (ev.clientX + other.clientX) / 2, clientY: (ev.clientY + other.clientY) / 2 }); zoomAt(d0 / d1, m.x, m.y); }
      if (drag) drag.moved = true; return;
    }
    if (!drag) return;
    const r = svg.getBoundingClientRect(); const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 5) { drag.moved = true; svg.classList.add('drag'); if (!svg.hasPointerCapture(ev.pointerId)) svg.setPointerCapture(ev.pointerId); }
    if (drag.moved) { vb.x = drag.vx - dx / r.width * vb.w; vb.y = drag.vy - dy / r.height * vb.h; svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`); }
  });
  const end = ev => { ptrs.delete(ev.pointerId); if (!ptrs.size) { svg.classList.remove('drag'); if (drag && drag.moved) { drawMarks(); setTimeout(() => { drag = null; }, 0); } else drag = null; } };
  svg.addEventListener('pointerup', end); svg.addEventListener('pointercancel', end);
  $('#zin').onclick = () => zoomAt(1 / 1.3, vb.x + vb.w / 2, vb.y + vb.h / 2);
  $('#zout').onclick = () => zoomAt(1.3, vb.x + vb.w / 2, vb.y + vb.h / 2);
  $('#zfit').onclick = fit;
  window.addEventListener('resize', () => fit());

  // ---------- map: dynamic layers ----------
  function upcoming(p) {
    return (p.moments || []).filter(m => m.end >= S.now && m.start <= S.now + 120).sort((a, b) => a.start - b.start)[0] || null;
  }
  function drawMarks() {
    const scale = svg.getBoundingClientRect().width / vb.w;
    const mk = Math.min(2, Math.max(1, 0.7 / scale)); // keep markers a usable size on small screens
    const marks = $('#marks'), acc = $('#access'), route = $('#route'), you = $('#you');
    marks.innerHTML = ''; acc.innerHTML = ''; route.innerHTML = ''; you.innerHTML = '';
    const plan = S.go ? S.go.plan : S.plans[S.sel];
    const inPlan = new Set(plan ? plan.seq : []);
    const sigs = LM.activeSignals(S.signals, S.now);

    if (S.layers.access) {
      for (const e of D.edges.filter(e => e.steps)) {
        const a = D.nodes[e.a], b = D.nodes[e.b];
        el('line', { x1: a.x, y1: a.y, x2: b.x, y2: b.y, stroke: '#b3261e', 'stroke-width': 5, 'stroke-dasharray': '6 6' }, acc);
        const t = el('text', { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 - 12, class: 'lbl', 'text-anchor': 'middle', style: 'fill:#b3261e' }, acc); t.textContent = 'stairs';
      }
    }
    if (plan) {
      for (const L of plan.legs) {
        const d = 'M' + L.pts.map(p => `${p.x} ${p.y}`).join(' L');
        el('path', { d, fill: 'none', stroke: '#fffdf8', 'stroke-width': 13 * mk, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, route);
        el('path', { d, fill: 'none', stroke: '#b07a1e', 'stroke-width': 7 * mk, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', opacity: 0.9 }, route);
        el('path', { d, fill: 'none', stroke: '#fffdf8', 'stroke-width': 3 * mk, 'stroke-linecap': 'round', class: 'route' }, route);
      }
    }
    for (const p of D.places) {
      const isHome = p.kind === 'home';
      const mo = upcoming(p);
      const live = sigs.filter(s => s.place === p.id);
      const show = isHome || inPlan.has(p.id) || S.place === p.id || S.layers.places || (S.layers.moments && mo) || (S.layers.live && live.length);
      if (!show) continue;
      const K = KIND[p.kind] || KIND.quiet;
      const g = el('g', { class: 'mk', transform: `translate(${p.x} ${p.y}) scale(${mk})`, tabindex: 0, role: 'button', 'aria-label': p.name + (mo ? `, ${mo.label} at ${LM.clock(mo.start)}` : '') + (p.sponsored ? ', sponsored' : '') }, marks);
      if (S.layers.moments && mo) {
        el('circle', { r: 17, fill: 'none', stroke: '#b07a1e', 'stroke-width': 3, class: 'pulse' }, g);
        const soon = mo.start <= S.now ? 'now' : LM.clock(mo.start).replace(' pm', 'pm').replace(' am', 'am');
        const w = 8 + soon.length * 6.4;
        el('rect', { x: -w / 2, y: -42, width: w, height: 17, rx: 8, fill: '#b07a1e' }, g);
        const t = el('text', { y: -30, 'text-anchor': 'middle', style: 'font:700 10.5px Inter,sans-serif;fill:#fff' }, g); t.textContent = soon;
      }
      const big = inPlan.has(p.id) || S.place === p.id;
      el('circle', { r: big ? 19 : 15, fill: '#fffdf8', stroke: p.sponsored ? '#6a4c93' : K.c, 'stroke-width': 3, 'stroke-dasharray': p.sponsored ? '4 3' : '', class: 'dot' }, g);
      const gl = el('text', { y: 5.5, 'text-anchor': 'middle', style: `font-size:${big ? 17 : 14}px` }, g); gl.textContent = K.g;
      if (S.layers.access && (!p.stepFree || live.some(s => s.type === 'lift'))) {
        el('circle', { cx: 13, cy: 13, r: 7, fill: '#b3261e' }, g);
        const x = el('text', { x: 13, y: 16.5, 'text-anchor': 'middle', style: 'font:700 10px Inter;fill:#fff' }, g); x.textContent = '!';
      }
      if (S.layers.live && live.length) {
        let ox = 16;
        for (const s of live.slice(0, 2)) {
          const txt = s.icon + (s.type === 'line' ? ` ${s.minutes}m` : '');
          const w = 10 + txt.length * 7;
          el('rect', { x: ox, y: -30, width: w, height: 18, rx: 9, fill: s.confirmed ? '#2b5d8c' : '#fffdf8', stroke: '#2b5d8c', 'stroke-width': 1.5, 'stroke-dasharray': s.confirmed ? '' : '3 2' }, g);
          const t = el('text', { x: ox + w / 2, y: -17, 'text-anchor': 'middle', style: `font:700 10.5px Inter,sans-serif;fill:${s.confirmed ? '#fff' : '#2b5d8c'}` }, g); t.textContent = txt;
          ox += w + 3;
        }
      }
      if (inPlan.has(p.id)) {
        const n = plan.seq.indexOf(p.id) + 1;
        el('circle', { cx: -15, cy: -15, r: 9, fill: '#1f1c17' }, g);
        const t = el('text', { x: -15, y: -11.5, 'text-anchor': 'middle', style: 'font:700 11px Inter;fill:#fff' }, g); t.textContent = n;
      }
      if (scale > 0.62 || big || isHome) {
        const t = el('text', { y: (big ? 19 : 15) + 14, 'text-anchor': 'middle', class: 'lbl' }, g);
        t.textContent = p.name + (p.sponsored ? ' · Sponsored' : '');
      }
      g.addEventListener('click', () => { if (drag && drag.moved) return; openPlace(p.id); });
      g.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); openPlace(p.id); } });
    }
    // you are here
    const at = S.go ? (S.go.phase === 'at' ? byId[S.go.plan.seq[S.go.i]] : (S.go.i > 0 ? byId[S.go.plan.seq[S.go.i - 1]] : byId[D.trip.hotel])) : byId[D.trip.hotel];
    const yx = at.x - 24 * mk, yy = at.y - 22 * mk;
    el('circle', { cx: yx, cy: yy, r: 9 * mk, fill: '#2b5d8c', opacity: 0.35, class: 'pulse' }, you);
    el('circle', { cx: yx, cy: yy, r: 7 * mk, fill: '#2b5d8c', stroke: '#fff', 'stroke-width': 3 * mk }, you);
    $('#legend').innerHTML = `<span><i style="background:#2b5d8c"></i>You</span><span><i style="border:2px solid #b07a1e"></i>Moment soon</span><span><i style="background:#2b5d8c;border-radius:4px"></i>Confirmed report</span><span><i style="border:1.5px dashed #2b5d8c;border-radius:4px"></i>Unconfirmed</span><span><i style="border:2px dashed #6a4c93"></i>Sponsored</span>`;
  }

  // ---------- panel: tabs ----------
  function showTab(id) {
    $$('.tabs [role=tab]').forEach(b => b.setAttribute('aria-selected', String(b.id === 't-' + id)));
    $$('.view').forEach(v => { v.hidden = v.id !== 'v-' + id; });
    $('#askForm').hidden = id !== 'ask';
    if (id === 'live') renderLive();
    if (id === 'taste') renderTaste();
    $('#scroll').scrollTop = 0;
  }
  $$('.tabs [role=tab]').forEach(b => b.addEventListener('click', () => { tap(); showTab(b.id.slice(2)); }));

  // ---------- Ask ----------
  const msgs = [];
  function say(who, html) { msgs.push({ who, html }); renderMsgs(); }
  function renderMsgs() {
    $('#msgs').innerHTML = msgs.map(m => m.who === 'me' ? `<div class="msg me">${esc(m.html)}</div>` : `<div class="msg map"><span class="who">Living Maps</span>${m.html}</div>`).join('');
  }
  const SUGGEST = [
    'Two hours. Music, not much walking.',
    'More like the mousse I had yesterday',
    'Something sweet, then somewhere quiet to sit',
    'Surprise me',
    'Kids with us, step-free please',
    'Art and history, free things only',
  ];
  function renderChips(list) {
    $('#chips').innerHTML = (list || SUGGEST).map(t => `<button type="button" class="chip">${esc(t)}</button>`).join('');
    $$('#chips .chip').forEach(b => b.onclick = () => { tap(); ask(b.textContent); });
  }
  function ask(text) {
    if (S.go) { toast('Finish or stop the plan you are walking first.'); return; }
    text = (text || '').trim(); if (!text) return;
    say('me', text);
    const q = LM.parse(text);
    const hasWish = Object.keys(q.tags).length || q.surprise || q.taste;
    if (hasWish) { S.tags = q.tags; S.surprise = q.surprise; S.taste = q.taste; S.avoid = q.avoid; }
    else if (q.avoid.length) S.avoid = [...new Set([...S.avoid, ...q.avoid])];
    if (q.easy != null) S.easy = q.easy;
    if (q.stepFree != null) S.stepFree = q.stepFree;
    if (q.free != null) S.free = q.free;
    if (q.minutes) S.minutes = q.minutes;
    if (q.deadline) S.showAt = q.deadline;
    syncSettings();
    if (!hasWish && !Object.keys(S.tags).length && !S.surprise && !S.taste) {
      say('map', `Happy to plan your ${esc(LM.dur(deadline() - S.now))} before the show. What would make it worthwhile?` + heard(q));
      renderChips(['Music', 'Something to eat', 'More like what I had', 'Art and architecture', 'Somewhere quiet', 'Surprise me']);
      return;
    }
    S.asked = true;
    replan(true, q);
  }
  function heard(q) { return q && q.heard.length ? `<div class="heard">${q.heard.map(h => `<span>${esc(h)}</span>`).join('')}</div>` : ''; }
  function replan(announce, q) {
    if (!S.asked) { renderPlans(); return; }
    const before = S.plans.map(p => p.seq.join()).join('|');
    S.plans = LM.plan(ctx()); S.sel = 0;
    if (announce) {
      const left = deadline() - S.now;
      if (!S.plans.length) {
        say('map', `Nothing fits in ${esc(LM.dur(left))} with those limits. Try fewer limits, a later clock, or a different wish.` + heard(q));
      } else {
        const sig = LM.activeSignals(S.signals, S.now).filter(s => s.confirmed).length;
        const capped = deadline() < S.showAt - D.trip.show.buffer;
        let t = `Here ${S.plans.length === 1 ? 'is one way' : `are ${S.plans.length} ways`} to spend ${esc(LM.dur(left))}. Each gets you back to the Aurora by ${esc(LM.clock(deadline()))}` + (capped ? ', within the time you gave me.' : ', 15 minutes before “Tide”.');
        if (S.taste) t += ' I used your taste memory: what you loved, and what you did not.';
        if (sig) t += ` I have allowed for ${sig} live report${sig > 1 ? 's' : ''} from people nearby.`;
        say('map', t + heard(q));
      }
      renderChips(['Less walking', 'Something sweet too', 'No sweets', 'Make it free', 'Surprise me instead']);
    } else if (before && before !== S.plans.map(p => p.seq.join()).join('|')) {
      toast('Your plans changed with the new information.');
    }
    renderPlans(); drawMarks(); renderNudge();
  }
  function renderPlans() {
    const box = $('#plans');
    if (!S.plans.length) { box.innerHTML = ''; return; }
    box.innerHTML = S.plans.map((p, i) => planCard(p, i)).join('');
    $$('.plan', box).forEach((c, i) => {
      $('header', c).onclick = () => { tap(); S.sel = i; renderPlans(); drawMarks(); };
      $('.go', c).onclick = () => { tap(); startGo(i); };
      $$('[data-place]', c).forEach(a => a.onclick = ev => { ev.stopPropagation(); openPlace(a.dataset.place); });
    });
  }
  function planCard(p, i) {
    const km = (p.m / 1000).toFixed(1);
    let tl = '';
    p.stops.forEach((s, k) => {
      const L = p.legs[k];
      tl += `<li class="walk">🚶 ${Math.max(1, Math.round(L.minutes))} min · ${esc(L.names.join(' → ') || 'short walk')}${L.scenic ? ' · scenic' : ''}${L.steps ? ' · stairs' : ''}</li>`;
      tl += `<li class="stop" data-n="${k + 1}"><div class="t">${LM.clock(s.visit)}${s.wait > 0 ? ` (wait ${Math.round(s.wait)} min)` : ''} – ${LM.clock(s.leave)}</div>
        <a class="nm" href="#" data-place="${s.p.id}">${esc(s.p.name)}</a>${s.p.sponsored ? ' <span class="badge b-paid">Sponsored</span>' : ''}
        ${s.p.kind === 'food' ? dishLine(s.p.id, s.visit) : ''}
        <div class="why">${s.why.map(w => `<span class="${w.k}">${esc(w.t)}</span>`).join('')}</div></li>`;
    });
    const back = p.legs[p.legs.length - 1];
    tl += `<li class="walk">🚶 ${Math.max(1, Math.round(back.minutes))} min · ${esc(back.names.join(' → ') || 'short walk')}</li>`;
    tl += `<li class="end"><div class="t">${LM.clock(p.end)}</div><b>Back at the Aurora Theatre</b></li>`;
    return `<article class="plan${i === S.sel ? ' on' : ''}"><header><h3>${esc(p.title)}</h3><span class="sub">${esc(p.sub)}</span></header>
      <div class="stats">${p.stops.length} stop${p.stops.length > 1 ? 's' : ''} · ${km} km on foot · back ${LM.clock(p.end)}, <b>${LM.dur(S.showAt - p.end)} before the show</b></div>
      ${i === S.sel ? `<ol class="tl">${tl}</ol><button type="button" class="go">Start this plan</button>` : `<button type="button" class="go" style="background:#fff;color:#1f1c17;border:1px solid #d9cdb6">Start this plan</button>`}</article>`;
  }
  function dishLine(placeId, t) {
    const d = LM.bestDishes(placeId, t, S.reviews, S.signals).filter(x => !x.soldOut && x.score)[0];
    if (!d) return '';
    return `<div class="small">Order: <b>${esc(d.dish.name)}</b> <span class="stars">★ ${d.score.toFixed(1)}</span> (${d.n} reviews${d.nowScore != null ? `, ${d.nowScore.toFixed(1)} in the last 3 h` : ''})${d.fresh ? ' <span class="badge b-fresh">fresh now</span>' : ''}</div>`;
  }

  // ---------- nudges (speak first, only if allowed) ----------
  function renderNudge() {
    const box = $('#nudge');
    if (!S.speakFirst || S.go) { box.innerHTML = ''; return; }
    const n = LM.nudge(ctx(), S.dismissed);
    if (!n) { box.innerHTML = ''; return; }
    box.innerHTML = `<div class="nudge"><b>Starting in ${Math.round(n.lead)} min, ${Math.round(n.walk)} min away:</b> ${esc(n.mo.label)} at ${esc(n.p.name)}.
      <div class="vote" style="margin-top:8px"><button type="button" data-a="go">Take me</button><button type="button" data-a="later">Not now</button><button type="button" data-a="never">Never nudge me about ${esc(D.TAGS[n.p.tags[0]] || n.p.tags[0])}</button></div></div>`;
    $$('#nudge button').forEach(b => b.onclick = () => {
      tap();
      if (b.dataset.a === 'go') { takeMe(n.p.id); }
      if (b.dataset.a === 'later') S.dismissed.push(n.p.id);
      if (b.dataset.a === 'never') { S.learned[n.p.tags[0]] = -5; S.dismissed.push(n.p.id); toast('Got it. I will not bring that up again.'); }
      renderNudge();
    });
  }
  function takeMe(id) {
    const r = LM.plan(ctx({ only: [id] }));
    if (!r.length) { toast(`${byId[id].name} does not fit before your show right now.`); return; }
    S.asked = true; S.plans = r; S.sel = 0; closePlace(); showTab('ask');
    say('map', `Here is a direct trip to ${esc(byId[id].name)}, back by ${esc(LM.clock(r[0].end))}.`);
    renderPlans(); drawMarks();
  }

  // ---------- walking a plan ----------
  function startGo(i) {
    S.sel = i; S.go = { plan: S.plans[i], i: 0, phase: 'walk' }; S.caught = []; S.rated = [];
    renderPlans(); renderGo(); drawMarks(); renderNudge();
  }
  function renderGo() {
    const bar = $('#gobar'), G = S.go;
    if (!G) { bar.hidden = true; $('#reportBtn').hidden = false; return; }
    bar.hidden = false;
    const P = G.plan, home = G.i >= P.stops.length;
    if (G.phase === 'walk') {
      const L = P.legs[G.i], to = home ? 'the Aurora Theatre' : P.stops[G.i].p.name;
      bar.innerHTML = `<div class="grow"><b>Walk ${Math.max(1, Math.round(L.minutes))} min to ${esc(to)}</b><span class="small">${esc(L.names.join(' → '))}</span></div><button type="button" class="btn dark" id="goNext">Arrived</button><button type="button" class="btn" id="goStop">Stop</button>`;
    } else {
      const s = P.stops[G.i];
      bar.innerHTML = `<div class="grow"><b>At ${esc(s.p.name)} until ${LM.clock(s.leave)}</b><span class="small">${s.p.kind === 'food' ? 'Tell me what you had' : (s.moment ? esc(s.moment.label) : esc(s.p.blurb))}</span></div>${s.p.kind === 'food' ? '<button type="button" class="btn" id="goRate">What I had</button>' : ''}<button type="button" class="btn dark" id="goNext">Next</button>`;
    }
    $('#reportBtn').hidden = true;
    $('#goNext').onclick = () => { tap(); goNext(); };
    if ($('#goStop')) $('#goStop').onclick = () => { tap(); S.go = null; renderGo(); drawMarks(); renderPlans(); };
    if ($('#goRate')) $('#goRate').onclick = () => { tap(); openPlace(P.stops[G.i].p.id, true); };
  }
  function goNext() {
    const G = S.go, P = G.plan;
    if (G.phase === 'walk') {
      if (G.i >= P.stops.length) { S.now = P.end; finishGo(); return; }
      const s = P.stops[G.i]; S.now = s.visit; G.phase = 'at';
      if (s.moment) S.caught.push(`${s.moment.label} (${s.p.name})`);
    } else { S.now = P.stops[G.i].leave; G.i++; G.phase = 'walk'; }
    syncClock(); renderGo(); drawMarks();
  }
  function finishGo() {
    const P = S.go.plan; S.go = null; renderGo();
    const km = (P.m / 1000).toFixed(1);
    say('map', `<b>Your evening in Lumen Bay</b><br>${P.stops.map(s => esc(s.p.name)).join(' → ')}. ${km} km on foot, back at ${LM.clock(P.end)}.` +
      (S.caught.length ? `<br>You caught: ${S.caught.map(esc).join('; ')}.` : '') +
      (S.rated.length ? `<br>You rated: ${S.rated.map(esc).join('; ')}. It is in your taste memory.` : '') +
      `<br><span class="small">${S.taps} taps on your phone all evening. Enjoy the show.</span>`);
    S.asked = false; S.plans = []; renderPlans(); drawMarks(); syncClock(); showTab('ask');
  }

  // ---------- place sheet: dish-level live reviews, reports, write a review ----------
  function openPlace(id, rateMode) {
    tap(); S.place = id; drawMarks();
    const p = byId[id], live = LM.liveState(id, S.now, S.signals), sh = $('#sheet');
    const open = S.now >= p.open[0] && S.now < p.open[1];
    const rv = LM.placeReviews(id, S.now, S.reviews);
    const dishes = LM.bestDishes(id, S.now, S.reviews, S.signals);
    const revs = S.reviews.map((r, i) => ({ ...r, i, a: r.age + (S.now - D.trip.now) })).filter(r => r.place === id && r.a >= 0).sort((a, b) => a.a - b.a).slice(0, 6);
    const atHere = S.go && S.go.phase === 'at' && S.go.plan.seq[S.go.i] === id;
    const srcAge = p.src.age + (S.now - D.trip.now);
    sh.innerHTML = `<div class="hd"><button type="button" class="x" aria-label="Close">✕</button><h2>${esc(p.name)}</h2>
      <div class="small" style="margin-top:4px">${open ? `<span class="badge b-fresh">Open until ${LM.clock(p.open[1])}</span>` : `<span class="badge b-out">Closed${S.now < p.open[0] ? ' · opens ' + LM.clock(p.open[0]) : ''}</span>`}
      ${p.sponsored ? ' <span class="badge b-paid">Sponsored</span>' : ''} ${(p.stepFree && !live.liftOut) ? ' <span class="badge b-live">Step-free</span>' : ` <span class="badge b-out">${esc(live.liftOut ? 'Lift reported out' : (p.access || 'Not step-free'))}</span>`}
      ${rv.score ? ` <span class="stars">★ ${rv.score.toFixed(1)}</span> <span>(${rv.n})</span>` : ''}</div></div>
      <div class="scroll">
      <p style="margin-top:0">${esc(p.blurb)}</p>
      ${rateMode || atHere ? rateForm(p) : ''}
      ${live.all.length ? `<h2 class="sec">Live right now</h2>${live.all.map(sigRow).join('')}` : ''}
      ${(p.moments || []).length ? `<h2 class="sec">Moments today</h2>${momentList(p)}` : ''}
      ${dishes.length ? `<h2 class="sec">Dishes, ranked by recent reviews</h2><div class="card">${dishes.map(dishRow).join('')}</div><p class="small">Each review counts half as much every three days. Reviews posted at the venue during a visit count fully; others count 30%. A dish with few reviews is ranked as if it also had one average review, so a single five-star cannot top the list.</p>` : ''}
      <h2 class="sec">Latest reviews</h2>
      ${revs.length ? `<div class="card">${revs.map(r => `<div class="rev"><span class="stars">${'★'.repeat(r.stars)}${'☆'.repeat(5 - r.stars)}</span> ${r.dish ? `<b>${esc(dishById[r.dish].name)}</b> · ` : ''}<span class="small">${LM.ago(r.a)} · ${r.verified ? 'visit verified' : 'not verified'}</span><br>${esc(r.text)}</div>`).join('')}</div>` : '<p class="small">No reviews yet.</p>'}
      ${!(rateMode || atHere) ? `<details class="settings"><summary>Write a quick review</summary><div class="in">${reviewForm(p, false)}</div></details>` : ''}
      <h2 class="sec">Where this comes from</h2>
      <p class="small">${esc(p.src.name)} · checked ${LM.ago(Math.max(0, srcAge))}.${p.sponsored ? ' Sponsored partners pay for a label and a listing. They cannot pay for a rating, a review or a place in your plan.' : ''}</p>
      ${p.kind !== 'home' ? `<div class="row" style="gap:8px;margin-top:10px"><button type="button" class="btn dark" id="takeMe">Take me here</button><button type="button" class="btn" id="repHere">Report something</button></div>` : ''}
      </div>`;
    sh.hidden = false;
    $('.x', sh).onclick = closePlace;
    $$('.vote button', sh).forEach(wireVote);
    if ($('#takeMe')) $('#takeMe').onclick = () => { tap(); takeMe(id); };
    if ($('#repHere')) $('#repHere').onclick = () => { closePlace(); showTab('live'); const sel = $('#rPlace'); if (sel) { sel.value = id; sel.dispatchEvent(new Event('change')); } };
    wireReviewForms(sh, p, atHere);
    $('.x', sh).focus();
  }
  function closePlace() { S.place = null; $('#sheet').hidden = true; drawMarks(); }
  function momentList(p) {
    return (p.moments || []).filter(m => m.end >= S.now - 60).slice(0, 6).map(m => `<div class="small" style="padding:3px 0;${m.end < S.now ? 'opacity:.55' : ''}">◷ ${LM.clock(m.start)} · ${esc(m.label)}${m.start <= S.now && m.end >= S.now ? ' <span class="badge b-fresh">now</span>' : ''}</div>`).join('') || '<p class="small">Nothing more today.</p>';
  }
  function dishRow(d) {
    return `<div class="dish"><div><b>${esc(d.dish.name)}</b> <span class="small">$${d.dish.price}</span>${d.soldOut ? ' <span class="badge b-out">Sold out (reported)</span>' : ''}${d.fresh ? ' <span class="badge b-fresh">Fresh now (reported)</span>' : ''}
      <div class="small">${d.n} review${d.n === 1 ? '' : 's'}${d.nowScore != null ? ` · last 3 h: ★ ${d.nowScore.toFixed(1)} from ${d.recent.length}` : ''}</div></div>
      <div class="sc">${d.score ? `<span class="stars">★</span> ${d.score.toFixed(1)}` : '<span class="small">new</span>'}</div></div>`;
  }
  function stars(name) { return `<div class="seg" role="group" aria-label="Stars">${[1, 2, 3, 4, 5].map(n => `<button type="button" data-${name}="${n}" aria-pressed="false">${'★'.repeat(n)}</button>`).join('')}</div>`; }
  function reviewForm(p, verified) {
    const ds = D.dishes.filter(d => d.place === p.id);
    return `<div class="form" data-form="review">
      ${ds.length ? `<label>Dish<select data-f="dish"><option value="">The place in general</option>${ds.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join('')}</select></label>` : ''}
      ${stars('s')}
      <label>A line for the next person (optional)<input data-f="text" maxlength="120" placeholder="What should they know right now?"></label>
      <p class="small" style="margin:0">${verified ? 'Posted from the venue during your visit, so it is marked “visit verified”.' : 'You are not at this place in the prototype, so it is marked “not verified” and counts 30%.'} No name is shown.</p>
      <button type="button" class="btn dark" data-f="post">Post review</button></div>`;
  }
  function rateForm(p) {
    const ds = D.dishes.filter(d => d.place === p.id);
    if (!ds.length) return '';
    return `<div class="card" style="border-color:#b07a1e"><b>What did you have?</b><div class="form" data-form="had" style="margin-top:8px">
      <div class="seg" role="group" aria-label="Dish">${ds.map(d => `<button type="button" data-dish="${d.id}" aria-pressed="false">${esc(d.name)}</button>`).join('')}</div>
      ${stars('s')}
      <label class="r" style="display:flex;justify-content:space-between;align-items:center">Also share as a review (visit verified, no name)<input type="checkbox" class="tog" data-f="share"></label>
      <button type="button" class="btn dark" data-f="save">Save to my taste memory</button></div></div>`;
  }
  function wireReviewForms(root, p, atHere) {
    $$('[data-form]', root).forEach(f => {
      let st = 0, dish = '';
      $$('[data-s]', f).forEach(b => b.onclick = () => { st = +b.dataset.s; $$('[data-s]', f).forEach(x => x.setAttribute('aria-pressed', String(x === b))); });
      $$('[data-dish]', f).forEach(b => b.onclick = () => { dish = b.dataset.dish; $$('[data-dish]', f).forEach(x => x.setAttribute('aria-pressed', String(x === b))); });
      const post = $('[data-f=post]', f), save = $('[data-f=save]', f);
      if (post) post.onclick = () => {
        if (!st) { toast('Pick a star rating first.'); return; }
        const d = $('[data-f=dish]', f); const txt = $('[data-f=text]', f).value.trim();
        S.reviews.push({ place: p.id, dish: d && d.value ? d.value : null, stars: st, text: txt || (st >= 4 ? 'Good right now.' : 'Not great right now.'), age: D.trip.now - S.now, verified: !!atHere });
        toast('Posted. It counts from now, and fades over the next few days.'); openPlace(p.id); replan(false);
      };
      if (save) save.onclick = () => {
        if (!dish || !st) { toast('Pick the dish and a star rating.'); return; }
        S.history.unshift({ dish, when: 'Today, ' + LM.clock(S.now), rating: st, note: '' });
        S.rated.push(`${dishById[dish].name} ${'★'.repeat(st)}`);
        if ($('[data-f=share]', f).checked) S.reviews.push({ place: p.id, dish, stars: st, text: st >= 4 ? 'Had it just now. Recommend.' : 'Had it just now. Not for me.', age: D.trip.now - S.now, verified: true });
        toast('Saved to your taste memory.'); closePlace();
      };
    });
  }

  // ---------- Live: crowd reports ----------
  function sigRow(s) {
    const p = byId[s.place];
    const extra = s.type === 'line' ? ` · about ${s.minutes} min` : (s.dish ? ` · ${dishById[s.dish].name}` : '');
    const left = Math.max(0, 1 - s.age / s.ttl);
    const voted = S.voted.has(s.id);
    return `<div class="card"><div class="row"><div style="font-size:20px;width:26px;text-align:center" aria-hidden="true">${s.icon}</div><div class="grow">
      <b>${esc(s.label)}</b>${esc(extra)} · <a href="#" data-open="${p.id}">${esc(p.name)}</a>
      <div class="small">${LM.ago(s.age)} · ${s.confirms} confirm${s.confirms === 1 ? '' : 's'}${s.denies ? `, ${s.denies} say not anymore` : ''} · <span class="badge ${s.confirmed ? 'b-live' : 'b-un'}">${s.confirmed ? 'Confirmed' : 'Unconfirmed'}</span></div>
      <div class="bar" title="Time until this report expires"><i style="width:${Math.round(left * 100)}%"></i></div></div></div>
      <div class="vote" style="margin-top:8px">${voted ? '<span class="small">Thanks for checking.</span>' : `<button type="button" data-vote="${s.id}" data-v="1">Still true</button><button type="button" data-vote="${s.id}" data-v="0">Not anymore</button>`}</div></div>`;
  }
  function wireVote(b) {
    b.onclick = () => {
      tap(); const s = S.signals.find(x => x.id === b.dataset.vote); if (!s) return;
      if (b.dataset.v === '1') s.confirms++; else s.denies++;
      S.voted.add(s.id); toast('Thanks. Your answer updates the map for everyone nearby.');
      if (!$('#sheet').hidden && S.place) openPlace(S.place);
      renderLive(); replan(false); drawMarks(); badge();
    };
  }
  function renderLive() {
    const v = $('#v-live');
    const act = LM.activeSignals(S.signals, S.now).sort((a, b) => a.age - b.age);
    const options = D.places.filter(p => p.kind !== 'home').map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join('');
    v.innerHTML = `<h2 class="sec">Happening now · reported by people nearby</h2>
      <p class="hint">Like traffic reports, for experiences. A report expires on its own clock (a queue after 30 minutes, sold out after three hours). One report is shown as unconfirmed; plans rely on it only once a second person agrees.</p>
      ${act.length ? act.map(sigRow).join('') : '<p class="small">No live reports right now.</p>'}
      <h2 class="sec" id="reportHead">Report something</h2>
      <div class="card"><div class="form">
        <label>Where<select id="rPlace">${options}</select></label>
        <div class="seg" role="group" aria-label="What is happening" id="rType">${Object.entries(D.SIGNAL_TYPES).map(([k, t]) => `<button type="button" data-t="${k}" aria-pressed="false">${t.icon} ${esc(t.label)}</button>`).join('')}</div>
        <div id="rExtra"></div>
        <button type="button" class="btn dark" id="rSend">Send report</button>
        <p class="small" style="margin:0">Reports are anonymous. In a real product they would come only from people who are actually there.</p>
      </div></div>`;
    $$('[data-open]', v).forEach(a => a.onclick = ev => { ev.preventDefault(); openPlace(a.dataset.open); });
    $$('[data-vote]', v).forEach(wireVote);
    let type = '';
    const extra = () => {
      const pid = $('#rPlace').value, ds = D.dishes.filter(d => d.place === pid);
      $('#rExtra').innerHTML = type === 'line' ? '<label>About how long?<select id="rMin"><option>5</option><option selected>15</option><option>30</option><option>45</option></select></label>'
        : (type === 'soldout' || type === 'fresh') && ds.length ? `<label>Which dish?<select id="rDish">${ds.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join('')}</select></label>` : '';
    };
    $$('#rType button').forEach(b => b.onclick = () => { type = b.dataset.t; $$('#rType button').forEach(x => x.setAttribute('aria-pressed', String(x === b))); extra(); });
    $('#rPlace').onchange = extra;
    if (S.place) $('#rPlace').value = S.place;
    $('#rSend').onclick = () => {
      if (!type) { toast('Pick what is happening.'); return; }
      tap();
      const s = { id: 'u' + (S.signals.length + 1), place: $('#rPlace').value, type, age: D.trip.now - S.now, confirms: 1, denies: 0 };
      if ($('#rMin')) s.minutes = +$('#rMin').value;
      if ($('#rDish')) s.dish = $('#rDish').value;
      S.signals.push(s); S.voted.add(s.id);
      toast('Thanks. It shows as unconfirmed until someone nearby agrees.');
      renderLive(); replan(false); drawMarks(); badge();
    };
  }
  function badge() { const n = LM.activeSignals(S.signals, S.now).length; $('#liveN').textContent = n || ''; $('#liveN').hidden = !n; }
  $('#reportBtn').onclick = () => { tap(); closePlace(); showTab('live'); setTimeout(() => $('#reportHead').scrollIntoView({ block: 'start' }), 0); };

  // ---------- Taste memory ----------
  function renderTaste() {
    const v = $('#v-taste');
    const like = LM.moreLike(S.history, S.now, S.reviews, S.signals).slice(0, 5);
    const prof = LM.tasteProfile(S.history);
    v.innerHTML = `<h2 class="sec">What you had</h2>
      <p class="hint">Your taste memory. In a real product it would stay on your phone unless you choose to share a review.</p>
      ${S.history.length ? S.history.map((h, i) => { const d = dishById[h.dish]; return `<div class="card"><div class="row"><div class="grow"><b>${esc(d.name)}</b> · <a href="#" data-open="${d.place}">${esc(byId[d.place].name)}</a>
        <div class="small">${esc(h.when)} · <span class="stars">${'★'.repeat(h.rating)}${'☆'.repeat(5 - h.rating)}</span>${h.note ? ` · “${esc(h.note)}”` : ''}</div></div><button type="button" class="btn link" data-forget="${i}">Forget</button></div></div>`; }).join('') : '<p class="small">Nothing remembered. Rate a dish during a plan and it appears here.</p>'}
      ${S.history.length ? '<button type="button" class="btn link" id="forgetAll">Forget everything I had</button>' : ''}
      <h2 class="sec">More like what you loved, open now</h2>
      ${like.length ? like.map(l => `<div class="card"><div class="row"><div class="grow"><b>${esc(l.dish.name)}</b> · <a href="#" data-open="${l.place.id}">${esc(l.place.name)}</a>${l.place.sponsored ? ' <span class="badge b-paid">Sponsored</span>' : ''}
        <div class="small">Because you loved the ${esc(l.because.name.toLowerCase())}: ${esc(l.shared.join(', '))}${l.rv.score ? ` · <span class="stars">★ ${l.rv.score.toFixed(1)}</span> from ${l.rv.n}` : ''}</div></div>
        <button type="button" class="btn" data-go="${l.place.id}">Go</button></div></div>`).join('') : '<p class="small">Nothing similar is open right now.</p>'}
      ${prof.disliked.length ? `<h2 class="sec">What I steer away from</h2><p class="small">${prof.disliked.map(d => `${esc(d.name)} (you gave it ★${S.history.find(h => h.dish === d.id).rating}): I count similar dishes down.`).join('<br>')}</p>` : ''}
      <h2 class="sec">Add something you had</h2>
      <div class="card"><div class="form"><label>Dish<select id="tDish">${D.dishes.map(d => `<option value="${d.id}">${esc(d.name)} · ${esc(byId[d.place].name)}</option>`).join('')}</select></label>${stars('t')}<button type="button" class="btn dark" id="tAdd">Remember it</button></div></div>`;
    $$('[data-open]', v).forEach(a => a.onclick = ev => { ev.preventDefault(); openPlace(a.dataset.open); });
    $$('[data-go]', v).forEach(b => b.onclick = () => { tap(); takeMe(b.dataset.go); });
    $$('[data-forget]', v).forEach(b => b.onclick = () => { S.history.splice(+b.dataset.forget, 1); renderTaste(); replan(false); });
    if ($('#forgetAll')) $('#forgetAll').onclick = () => { S.history = []; renderTaste(); replan(false); toast('Forgotten.'); };
    let st = 0;
    $$('[data-t]', v).forEach(b => b.onclick = () => { st = +b.dataset.t; $$('[data-t]', v).forEach(x => x.setAttribute('aria-pressed', String(x === b))); });
    $('#tAdd').onclick = () => { if (!st) { toast('Pick a star rating.'); return; } S.history.unshift({ dish: $('#tDish').value, when: 'Today, ' + LM.clock(S.now), rating: st, note: '' }); renderTaste(); replan(false); };
  }

  // ---------- settings and clock ----------
  function syncSettings() {
    $('#optEasy').checked = S.easy; $('#optStep').checked = S.stepFree; $('#optFree').checked = S.free;
    $('#optAds').checked = S.hideSponsored; $('#optSpeak').checked = S.speakFirst; $('#optSer').value = S.serendipity;
    $('#showOut').textContent = LM.clock(S.showAt);
  }
  function syncClock() { $('#nowOut').textContent = LM.clock(S.now); badge(); }
  [['optEasy', 'easy'], ['optStep', 'stepFree'], ['optFree', 'free'], ['optAds', 'hideSponsored'], ['optSpeak', 'speakFirst']].forEach(([id, k]) => {
    $('#' + id).onchange = e => { tap(); S[k] = e.target.checked; replan(false); renderNudge(); };
  });
  $('#optSer').oninput = e => { S.serendipity = +e.target.value; };
  $('#optSer').onchange = () => replan(false);
  $$('[data-show]').forEach(b => b.onclick = () => { S.showAt += +b.dataset.show; syncSettings(); replan(false); });
  $$('[data-now]').forEach(b => b.onclick = () => {
    if (S.go) { toast('The clock follows your plan while you walk it.'); return; }
    tap(); S.now = Math.max(D.H(9), Math.min(D.H(22), S.now + +b.dataset.now)); syncClock(); replan(false); drawMarks(); renderNudge();
    if (!$('#v-live').hidden) renderLive();
  });
  $$('[data-layer]').forEach(b => b.onclick = () => { tap(); const k = b.dataset.layer; S.layers[k] = !S.layers[k]; b.setAttribute('aria-pressed', String(S.layers[k])); drawMarks(); });
  $('#askForm').onsubmit = ev => { ev.preventDefault(); tap(); const i = $('#askIn'); ask(i.value); i.value = ''; };
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !$('#sheet').hidden) closePlace(); });

  let tt;
  function toast(t) { const n = $('#toast'); n.textContent = t; n.hidden = false; clearTimeout(tt); tt = setTimeout(() => { n.hidden = true; }, 3200); }

  // ---------- start ----------
  // Deep links for demos: ?t=minutes sets the clock; ?q=… asks; #live, #taste, #why open a tab; ?place=id opens a place.
  const qs = new URLSearchParams(location.search);
  if (qs.get('t')) S.now = Math.max(D.H(9), Math.min(D.H(22), +qs.get('t') || D.trip.now));
  drawBase(); fit(); syncSettings(); syncClock();
  say('map', `Good ${S.now < D.H(17) ? 'afternoon' : 'evening'}. It is ${LM.clock(S.now)} in Lumen Bay and your show, “Tide”, is at ${LM.clock(S.showAt)}. That leaves ${LM.dur(deadline() - S.now)}. What are you in the mood for?`);
  renderChips(); renderPlans();
  if (qs.get('q')) ask(qs.get('q'));
  if (qs.get('place') && byId[qs.get('place')]) openPlace(qs.get('place'));
  const h = location.hash.slice(1); if (['live', 'taste', 'why'].includes(h)) showTab(h === 'why' ? 'about' : h);
  drawMarks();
})();
