// Living Maps — motion. Draws movement on the world; decides nothing and changes nothing.
//
// Two kinds of motion, both labelled on screen as simulated:
//   playback  A traveller (a walking figure, a bus, a car, a train) travels the route the app
//             hands it — the approved plan, or a route being compared — on a playback clock of
//             its own. The playback clock is not the journey's clock: it never moves the
//             visitor's state, the plan or the time. Times shown are the plan's estimates; where
//             the plan holds no time (a schematic rail leg), the clock shows none.
//   city life Illustrative headlights, tail lights, people on the pavements and the monorail,
//             moving along the bundled OpenStreetMap roads, footways and the monorail line.
//             Not traffic data, not crowd data: the counts and speeds are invented for the
//             picture, and the label on screen says so.
// Both stop under prefers-reduced-motion (playback then steps leg by leg).
(function (root) {
  'use strict';
  const MX = 111320 * Math.cos(36.11 * Math.PI / 180), MY = 110540;   // metres per degree near the Strip
  const dm = (a, b) => Math.hypot((b[0] - a[0]) * MX, (b[1] - a[1]) * MY);
  const brg = (a, b) => (Math.atan2((b[0] - a[0]) * MX, (b[1] - a[1]) * MY) * 180 / Math.PI + 360) % 360;
  const VERB = { walk: 'Walking', bus: 'On the Deuce', car: 'Riding', tram: 'On the tram', monorail: 'On the monorail', rail: 'On the train', dwell: 'At', wait: 'Waiting' };
  const ICON = {
    walk: '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="6" r="3.4"/><path class="tb" d="M16 10.5v9"/><path class="la" d="M16 19.5l-4 7.5"/><path class="lb" d="M16 19.5l4 7.5"/><path class="aa" d="M16 12.5l-4.5 5"/><path class="ab" d="M16 12.5l4.5 5"/></svg>',
    car: '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="10" y="4" width="12" height="24" rx="5"/><rect class="gl" x="12" y="9" width="8" height="5" rx="1.5"/><rect class="gl" x="12" y="19" width="8" height="4" rx="1.5"/><circle class="hl" cx="12.5" cy="5.5" r="1.4"/><circle class="hl" cx="19.5" cy="5.5" r="1.4"/></svg>',
    bus: '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="9" y="2" width="14" height="28" rx="3.5"/><rect class="gl" x="11" y="5" width="10" height="4" rx="1"/><path class="gl" d="M11 12h10M11 16h10M11 20h10M11 24h10"/><circle class="hl" cx="11.5" cy="3.4" r="1.1"/><circle class="hl" cx="20.5" cy="3.4" r="1.1"/></svg>',
    train: '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="10" y="1" width="12" height="30" rx="6"/><rect class="gl" x="12" y="5" width="8" height="5" rx="2"/><path class="gl" d="M12 15h8M12 20h8M12 25h8"/></svg>',
  };
  const iconFor = m => (m === 'walk' || m === 'dwell' || m === 'wait' ? 'walk' : m === 'car' ? 'car' : m === 'bus' ? 'bus' : 'train');

  function Motion(o) {
    this.o = o; this.reduced = !!o.reduced; this.life = { on: false }; this.pb = null; this._raf = 0; this._last = 0; this._dash = 0;
  }
  Motion.prototype.gl = function () { const m = this.o.map(); return m && m.map && !m.svg ? m.map : null; };
  Motion.prototype.ready = function () { const g = this.gl(); return !!(g && g.isStyleLoaded && g.getSource('lm-plan')); };

  // ------------------------------------------------------------------ layers
  Motion.prototype.attach = function () {
    const g = this.gl(); if (!g) return;
    const empty = { type: 'FeatureCollection', features: [] };
    const add = (id, layer, before) => { const src = layer.source || id; if (!g.getSource(src)) g.addSource(src, { type: 'geojson', data: empty }); if (!g.getLayer(id)) g.addLayer(Object.assign({ id, source: src }, layer), before && g.getLayer(before) ? before : undefined); };
    // City life sits under the routes and over the 3D buildings, so the lights stay visible at dusk.
    const under = 'lm-options';
    // A soft glow under each light, so headlights read as light at dusk, not as dots.
    add('lm-life-glow', { type: 'circle', source: 'lm-life', filter: ['!=', ['get', 'k'], 'ped'], paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, 4, 15, 9, 18, 18],
      'circle-color': ['match', ['get', 'k'], 'head', '#ffd98a', 'tail', '#ff3b4e', 'train', '#a78bfa', '#ffffff'],
      'circle-blur': 1, 'circle-opacity': 0.55, 'circle-pitch-alignment': 'map' } }, under);
    add('lm-life', { type: 'circle', paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, ['match', ['get', 'k'], 'train', 2.4, 'ped', 1, 1.5], 15, ['match', ['get', 'k'], 'train', 4, 'ped', 2, 3], 18, ['match', ['get', 'k'], 'train', 7, 'ped', 3.2, 4.4]],
      'circle-color': ['match', ['get', 'k'], 'head', '#fff4d6', 'tail', '#ff4d5e', 'ped', '#9fd8ff', 'train', '#c4b5fd', '#ffffff'],
      'circle-blur': ['match', ['get', 'k'], 'ped', 0.2, 0.55],
      'circle-opacity': ['match', ['get', 'k'], 'ped', 0.75, 0.95],
      'circle-pitch-alignment': 'map' } }, under);
    // The playback path (the whole route, faint) and trail (where the traveller has been, bright).
    add('lm-path', { type: 'line', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#38bdf8', 'line-width': ['interpolate', ['linear'], ['zoom'], 13, 3, 18, 8], 'line-opacity': 0.45, 'line-dasharray': [0.6, 1.4] } });
    add('lm-trail', { type: 'line', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#e0f2fe', 'line-width': ['interpolate', ['linear'], ['zoom'], 13, 3, 18, 8], 'line-opacity': 0.9 } });
    if (!this._bound) { this._bound = true; g.on('dragstart', () => { if (this.pb && this.pb.follow) { this.pb.follow = false; this._hud(); } }); }
    this._loop();
  };

  // ------------------------------------------------------------------ city life
  Motion.prototype.setLife = function (on) {
    this.life.on = !!on && !this.reduced;
    if (this.life.on && !this.life.agents) this._seed();
    const g = this.gl(); if (g && g.getSource('lm-life') && !this.life.on) g.getSource('lm-life').setData({ type: 'FeatureCollection', features: [] });
    this._loop();
  };
  Motion.prototype._seed = function () {
    const G = root.LM_GEO; if (!G) { this.life.agents = []; return; }
    const lines = (list) => list.map(c => { const cum = [0]; for (let i = 1; i < c.length; i++) cum.push(cum[i - 1] + dm(c[i - 1], c[i])); return { c, cum, len: cum[cum.length - 1] }; }).filter(l => l.len > 60);
    // Busiest near the Strip: only roads and footways around Las Vegas Boulevard carry life.
    const near = c => c.some(m => m[0] > -115.1795 && m[0] < -115.1625 && m[1] > 36.093 && m[1] < 36.128);
    const roads = lines(G.roads.filter(r => ['mw', 'pri', 'sec', 'ter', 'link'].includes(r.k) && near(r.c)).map(r => r.c));
    const feet = lines(G.graph.edges.filter(e => e[2] > 25).map(e => [G.graph.nodes[e[0]]].concat(e[4], [G.graph.nodes[e[1]]])).filter(near));
    const mono = lines(G.rail.filter(r => r.k === 'monorail').map(r => r.c));
    const pick = (arr) => { const tot = arr.reduce((t, l) => t + l.len, 0); let r = Math.random() * tot; for (const l of arr) { r -= l.len; if (r <= 0) return l; } return arr[arr.length - 1]; };
    const agents = [];
    const spawn = (kind, pool, n, speed) => { for (let i = 0; i < n && pool.length; i++) { const l = pick(pool); agents.push({ kind, pool, l, d: Math.random() * l.len, dir: Math.random() < 0.5 ? 1 : -1, v: speed[0] + Math.random() * (speed[1] - speed[0]) }); } };
    spawn('car', roads, 260, [12, 24]);      // metres per second, illustrative (sped up for the picture)
    spawn('ped', feet, 320, [1.6, 2.6]);
    spawn('train', mono, 2, [22, 22]);
    this.life.agents = agents; this.life.pick = pick;
  };
  function along(l, d) {
    let i = 1; while (i < l.cum.length - 1 && l.cum[i] < d) i++;
    const a = l.c[i - 1], b = l.c[i], seg = l.cum[i] - l.cum[i - 1] || 1, f = Math.max(0, Math.min(1, (d - l.cum[i - 1]) / seg));
    return { p: [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f], a, b };
  }
  // Right-hand traffic: each direction keeps to its own side of the centre line.
  function offset(p, a, b, dir, m) {
    const dx = (b[0] - a[0]) * MX, dy = (b[1] - a[1]) * MY, n = Math.hypot(dx, dy) || 1;
    const rx = dy / n * dir, ry = -dx / n * dir;
    return [p[0] + rx * m / MX, p[1] + ry * m / MY];
  }
  Motion.prototype._lifeFrame = function (dt) {
    const g = this.gl(); if (!g || !g.getSource('lm-life')) return;
    const feats = [], A = this.life.agents || [];
    for (const ag of A) {
      ag.d += ag.dir * ag.v * dt;
      if (ag.d < 0 || ag.d > ag.l.len) {
        if (ag.kind === 'train') { ag.dir = -ag.dir; ag.d = Math.max(0, Math.min(ag.l.len, ag.d)); }
        else { ag.l = this.life.pick(ag.pool); ag.d = ag.dir > 0 ? 0 : ag.l.len; }
      }
      const { p, a, b } = along(ag.l, ag.d);
      if (ag.kind === 'car') {
        const q = offset(p, a, b, ag.dir, 4), ux = (b[0] - a[0]) * MX, uy = (b[1] - a[1]) * MY, n = Math.hypot(ux, uy) || 1;
        const back = [q[0] - ag.dir * ux / n * 4 / MX, q[1] - ag.dir * uy / n * 4 / MY];
        feats.push(pt(q, 'head'), pt(back, 'tail'));
      } else if (ag.kind === 'train') {
        for (let k = 0; k < 4; k++) { const s = along(ag.l, Math.max(0, Math.min(ag.l.len, ag.d - ag.dir * k * 14))); feats.push(pt(s.p, 'train')); }
      } else feats.push(pt(offset(p, a, b, ag.dir, 2), 'ped'));
    }
    g.getSource('lm-life').setData({ type: 'FeatureCollection', features: feats });
  };

  // ------------------------------------------------------------------ playback
  // segs: [{ mode, coords: [[lon,lat]...] | null, min, label, kind: 'move'|'dwell'|'wait', place }]
  // o: { start (abs minutes or null), title, speed, follow, street }
  Motion.prototype.play = function (segs, o = {}) {
    this.stop(true);
    const g = this.gl(); if (!g) return false;
    let pos = null; const S = [];
    for (const s of segs) {
      const c = s.coords && s.coords.length > 1 ? s.coords : null;
      if (c && !pos) pos = c[0];
      if (s.kind === 'move' && c) {
        const cum = [0]; for (let i = 1; i < c.length; i++) cum.push(cum[i - 1] + dm(c[i - 1], c[i]));
        S.push(Object.assign({}, s, { c, cum, len: cum[cum.length - 1] })); pos = c[c.length - 1];
      } else S.push(Object.assign({}, s, { kind: s.kind === 'move' ? 'wait' : s.kind, c: null, at: pos }));
    }
    if (!pos || !S.length) return false;
    for (const s of S) if (!s.at && s.c) s.at = s.c[0];
    let p0 = null; for (const s of S) { if (s.c) { p0 = s.c[0]; break; } }
    for (const s of S) { if (!s.at) s.at = p0; else break; }
    // Real milliseconds per simulated minute: moving minutes play at the chosen pace; time spent
    // waiting or at a stop is skipped through quickly and said to be skipped.
    const moveMin = S.filter(s => s.kind === 'move').reduce((t, s) => t + (s.min || s.len / 80), 0);
    const base = Math.max(90, Math.min(1000, 36000 / Math.max(1, moveMin)));
    for (const s of S) { const m = s.min != null ? s.min : (s.len ? s.len / 400 : 2); s.dur = s.kind === 'move' ? m * base : Math.min(2600, 500 + m * base * 0.12); s.simMin = s.min; }
    const el = document.createElement('div'); el.className = 'trav'; el.setAttribute('aria-hidden', 'true');
    this.pb = { orig: segs, S, o, i: 0, t: 0, speed: o.speed || 1, follow: o.follow !== false, el, playing: true, trail: [], hdg: null, clock: o.start != null ? o.start : null, clockOk: o.start != null, simDone: 0 };
    this.pb.marker = new root.maplibregl.Marker({ element: el, anchor: 'center', rotationAlignment: 'map', pitchAlignment: 'viewport' }).setLngLat(S[0].c ? S[0].c[0] : S[0].at).addTo(g);
    try { if (g.getLayer('lm-dot')) g.setLayoutProperty('lm-dot', 'visibility', 'none'); } catch (e) {}
    try { if (g.getSource('lm-path')) g.getSource('lm-path').setData({ type: 'FeatureCollection', features: S.filter(x => x.c).map(x => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: x.c } })) }); } catch (e) {}
    document.body.classList.add('playback-on');
    if (this.reduced) { this.pb.playing = false; this._stepTo(0); this._hud(); return true; }
    this._hud(); this._loop();
    return true;
  };
  Motion.prototype.stop = function (quiet) {
    const pb = this.pb; if (!pb) return;
    if (pb.marker) pb.marker.remove();
    this.pb = null; document.body.classList.remove('playback-on');
    const g = this.gl();
    if (g) { try { for (const id of ['lm-trail', 'lm-path']) if (g.getSource(id)) g.getSource(id).setData({ type: 'FeatureCollection', features: [] }); if (g.getLayer('lm-dot')) g.setLayoutProperty('lm-dot', 'visibility', 'visible'); } catch (e) {} }
    if (this.o.onStop) this.o.onStop(quiet);
    this._hud();
  };
  Motion.prototype.toggle = function () { const pb = this.pb; if (!pb) return; if (this.reduced) { this._stepTo(pb.i + 1); return; } if (pb.done) { this.replay(); return; } pb.playing = !pb.playing; this._hud(); this._loop(); };
  Motion.prototype.replay = function () { const pb = this.pb; if (pb) this.play(pb.orig, Object.assign({}, pb.o, { speed: pb.speed, follow: true })); };
  Motion.prototype.setSpeed = function (k) { if (this.pb) { this.pb.speed = k; this._hud(); } };
  Motion.prototype.setFollow = function (on) { if (this.pb) { this.pb.follow = on; this._hud(); } };
  Motion.prototype.state = function () {
    const pb = this.pb; if (!pb) return null;
    const s = pb.S[Math.min(pb.i, pb.S.length - 1)];
    return { seg: pb.i, segs: pb.S.length, mode: s.mode, kind: s.kind, label: s.label, playing: pb.playing, done: !!pb.done, follow: pb.follow, speed: pb.speed, pos: pb.pos, clock: pb.clockOk ? pb.clockNow : null, icon: iconFor(s.kind === 'move' ? s.mode : s.kind) };
  };
  // Reduced motion: no animation; each press moves to the end of the next leg.
  Motion.prototype._stepTo = function (i) {
    const pb = this.pb; if (!pb) return;
    if (i >= pb.S.length) { pb.done = true; this._hud(); return; }
    pb.i = i; pb.t = pb.S[i].dur; this._place(pb.S[i], 1); this._hud();
  };
  Motion.prototype._place = function (s, f) {
    const pb = this.pb; let p, h = pb.hdg;
    if (s.c) {
      const d = f * s.len; let i = 1; while (i < s.cum.length - 1 && s.cum[i] < d) i++;
      const a = s.c[i - 1], b = s.c[i], seg = s.cum[i] - s.cum[i - 1] || 1, k = Math.max(0, Math.min(1, (d - s.cum[i - 1]) / seg));
      p = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
      if (dm(a, b) > 1) h = brg(a, b);
      pb.trail.length = pb.trailBase || 0;
      pb.trail.push(...s.c.slice(0, i), p);
    } else p = s.at;
    pb.pos = p;
    if (h != null) pb.hdg = pb.hdg == null ? h : pb.hdg + (((h - pb.hdg + 540) % 360) - 180) * 0.12;
    // The simulated clock: start + minutes of the legs done + this leg's share. No time where the plan holds none.
    if (pb.clockOk) {
      if (s.simMin == null) pb.clockOk = false;
      else pb.clockNow = pb.clock + pb.simDone + s.simMin * f;
    }
    const icon = iconFor(s.kind === 'move' ? s.mode : s.kind);
    if (pb.el.dataset.icon !== icon) { pb.el.dataset.icon = icon; pb.el.innerHTML = `<span class="tv-halo"></span><span class="tv-ico">${ICON[icon]}</span>`; }
    pb.el.classList.toggle('moving', s.kind === 'move' && pb.playing);
    const g = this.gl(), mb = g ? g.getBearing() : 0;
    const ico = pb.el.querySelector('.tv-ico');
    if (icon === 'walk') { ico.style.transform = `scaleX(${pb.hdg != null && ((pb.hdg - mb + 360) % 360) > 180 ? -1 : 1})`; pb.marker.setRotationAlignment('viewport'); pb.marker.setRotation(0); }
    else { pb.marker.setRotationAlignment('map'); pb.marker.setRotation(pb.hdg || 0); ico.style.transform = ''; }
    pb.marker.setLngLat(p);
    if (g && g.getSource('lm-trail') && pb.trail.length > 1) g.getSource('lm-trail').setData({ type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: pb.trail } }] });
    if (pb.follow && g) {
      const street = this.o.street && this.o.street();
      const padding = this.o.pad ? this.o.pad() : undefined;
      if (street) g.jumpTo({ center: p, bearing: pb.hdg != null ? pb.hdg : g.getBearing(), pitch: 78, zoom: 18.6, padding: { top: 0, bottom: 0, left: 0, right: 0 } });
      else { const reg = s.len > 30000 || (s.c && dm(s.c[0], s.c[s.c.length - 1]) > 30000); g.jumpTo({ center: p, zoom: reg ? 8.6 : 17.1, pitch: reg ? 40 : 60, bearing: pb.hdg != null && !reg ? pb.hdg : reg ? 0 : g.getBearing(), padding }); }
    }
    if (this.o.onFrame) this.o.onFrame(p, pb.hdg);
  };
  Motion.prototype._pbFrame = function (dt) {
    const pb = this.pb; if (!pb || !pb.playing || pb.done) return;
    pb.t += dt * 1000 * pb.speed;
    let s = pb.S[pb.i];
    while (pb.t >= s.dur) {
      this._place(s, 1);
      pb.t -= s.dur;
      if (s.simMin != null) pb.simDone += s.simMin;
      pb.trailBase = pb.trail.length;
      if (pb.i + 1 >= pb.S.length) { pb.done = true; pb.playing = false; pb.el.classList.remove('moving'); this._hud(); return; }
      pb.i++; s = pb.S[pb.i]; this._hud();
    }
    this._place(s, s.dur ? pb.t / s.dur : 1);
    if (!this._hudT || performance.now() - this._hudT > 250) this._hudClock();
  };

  // ------------------------------------------------------------------ the playback panel
  Motion.prototype._hud = function () {
    const h = this.o.hud; if (!h) return;
    const st = this.state();
    if (!st) { h.hidden = true; h.innerHTML = ''; return; }
    const pb = this.pb, s = pb.S[Math.min(pb.i, pb.S.length - 1)];
    const what = pb.done ? 'Arrived — in the playback' : s.kind === 'move' ? `${VERB[s.mode] || 'Moving'}${s.label ? ' · ' + s.label : ''}` : s.kind === 'dwell' ? `At ${s.label}${s.min ? ` · ${Math.round(s.min)} min, skipped through` : ''}` : `${s.label || 'Waiting'}${s.min ? ` · ${Math.round(s.min)} min${s.assumed ? ' (assumed)' : ''}, skipped through` : ''}`;
    h.hidden = false;
    h.innerHTML = `<div class="pb-row"><span class="pb-ico" aria-hidden="true">${ICON[st.icon]}</span>
      <span class="pb-what"><small>${esc(pb.o.title || 'Playback')} · simulated</small><b id="pbWhat">${esc(what)}</b></span>
      <span class="pb-ck" id="pbClock" aria-label="Playback clock"></span></div>
      <div class="pb-bar" aria-hidden="true">${pb.S.map((x, j) => `<i class="${x.kind}${j < pb.i || pb.done ? ' done' : j === pb.i ? ' on' : ''}" style="flex:${Math.max(1, x.dur)}"></i>`).join('')}</div>
      <div class="pb-ctl"><button type="button" id="pbToggle" aria-pressed="${pb.playing}">${this.reduced ? (pb.done ? 'Done' : 'Next leg') : pb.done ? 'Replay' : pb.playing ? 'Pause' : 'Play'}</button>
      ${this.reduced ? '' : [1, 2, 4].map(k => `<button type="button" class="sp" data-pbspeed="${k}" aria-pressed="${pb.speed === k}">${k}×</button>`).join('')}
      <button type="button" id="pbFollow" aria-pressed="${pb.follow}">${pb.follow ? 'Following' : 'Follow'}</button><button type="button" id="pbStop">Close</button></div>
      <p class="pb-note"><span class="pb-long">Simulated playback of ${esc(pb.o.what || 'this route')}: estimated times, sped up. </span>Not your location, not live; your plan does not change.</p>`;
    this._hudClock();
  };
  Motion.prototype._hudClock = function () {
    this._hudT = performance.now();
    const c = this.o.hud && this.o.hud.querySelector('#pbClock'); if (!c || !this.pb) return;
    const pb = this.pb;
    c.textContent = pb.clockOk && pb.clockNow != null ? '≈ ' + this.o.fmt(pb.clockNow) : pb.o.start != null ? 'time not modelled' : '';
  };

  // ------------------------------------------------------------------ one loop for everything
  Motion.prototype._loop = function () {
    if (this._raf || this.reduced) return;
    this._last = performance.now();
    const step = now => {
      const dt = Math.min(0.1, (now - this._last) / 1000); this._last = now;
      const live = this.life.on && this.ready() && !document.hidden, pb = this.pb && this.pb.playing;
      if (!live && !pb && !this._marching()) { this._raf = 0; return; }
      if (live) { this._acc = (this._acc || 0) + dt; if (this._acc >= 1 / 30) { this._lifeFrame(this._acc); this._acc = 0; } }
      if (pb) this._pbFrame(dt);
      this._march(now);
      this._raf = requestAnimationFrame(step);
    };
    this._raf = requestAnimationFrame(step);
  };
  // The proposal's amber dashes march: proposed, moving, not yet yours.
  const DASH = [[0, 1.2, 1.2], [0.3, 1.2, 0.9], [0.6, 1.2, 0.6], [0.9, 1.2, 0.3], [1.2, 1.2, 0], [0, 0.3, 1.2, 0.9], [0, 0.6, 1.2, 0.6], [0, 0.9, 1.2, 0.3]];
  Motion.prototype._marching = function () { return !!this.proposal; };
  Motion.prototype.setProposal = function (on) { this.proposal = !!on && !this.reduced; this._loop(); };
  Motion.prototype._march = function (now) {
    const g = this.gl(); if (!g || !g.getLayer('lm-proposal')) return;
    const k = Math.floor(now / 90) % DASH.length; if (k === this._dash) return; this._dash = k;
    try { g.setPaintProperty('lm-proposal', 'line-dasharray', DASH[k]); } catch (e) {}
  };
  Motion.prototype.kick = function () { this._loop(); };
  function pt(p, k) { return { type: 'Feature', properties: { k }, geometry: { type: 'Point', coordinates: p } }; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
  root.LMMotion = Motion;
  root.LMMotion.metres = dm;
})(window);
