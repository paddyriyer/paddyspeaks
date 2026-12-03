// Living Maps — the map canvas. Draws what the engine decided; decides nothing.
//
// Three tiers, never a blank screen:
//   1. MapLibre GL + OpenFreeMap vector tiles (online; © OpenMapTiles, data © OpenStreetMap)
//   2. MapLibre GL + the bundled OpenStreetMap layer in data/geo.js (offline, or tiles blocked)
//   3. An SVG drawing of the same bundled layer (no WebGL)
// Places are HTML buttons in every tier, so they are keyboard-reachable and labelled.
(function (root) {
  'use strict';
  const STYLE = { light: 'https://tiles.openfreemap.org/styles/positron', dark: 'https://tiles.openfreemap.org/styles/dark' };
  const STRIP = [[-115.1835, 36.0905], [-115.1585, 36.1295]];
  const C = { route: '#1f6feb', proposal: '#c8a24a', walk: '#1f6feb', teal: '#0f3b3e' };
  const OSM_ATTR = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';

  function LMMap(el, opts) {
    this.el = el; this.opts = opts || {}; this.markers = new Map(); this.tier = 0; this.onSelect = () => {};
    this.theme = opts.theme || 'light'; this.reduced = !!opts.reducedMotion; this._anim = null; this._routes = { plan: [], proposal: [], options: [] };
  }
  LMMap.prototype.start = function () {
    const ok = root.maplibregl && (() => { try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch (e) { return false; } })();
    if (!ok || this.opts.forceSvg) return this._svg(ok ? 'Simple map: drawing the bundled OpenStreetMap layer without WebGL.' : 'No WebGL in this browser: drawing the bundled OpenStreetMap layer.');
    const offline = this.opts.forceOffline || (typeof navigator !== 'undefined' && navigator.onLine === false);
    return offline ? this._gl(localStyle(this.theme), 2, 'Offline: drawing the bundled OpenStreetMap layer (retrieved ' + root.LM_GEO.meta.retrieved + ').') : this._gl(STYLE[this.theme], 1);
  };
  LMMap.prototype._status = function (tier, note) {
    this.tier = tier; if (this.opts.onTier) this.opts.onTier(tier, note || '');
  };
  LMMap.prototype._gl = function (style, tier, note) {
    const self = this;
    let fellBack = false;
    const fallback = why => { if (fellBack || self.tier === 2) return; fellBack = true; try { self.map.setStyle(localStyle(self.theme)); } catch (e) {} self._status(2, why); self.map.once('styledata', () => self._layers()); };
    this.map = new root.maplibregl.Map({ container: this.el, style, bounds: STRIP, fitBoundsOptions: { padding: 20 }, attributionControl: false, dragRotate: false, pitchWithRotate: false, maxZoom: 19, minZoom: 4 });
    this.map.addControl(new root.maplibregl.AttributionControl({ compact: true, customAttribution: tier === 2 ? OSM_ATTR + ' (bundled)' : undefined }), 'bottom-right');
    this.map.addControl(new root.maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    this.map.keyboard.enable();
    this._status(tier, note);
    const timer = tier === 1 ? setTimeout(() => { if (!self.map.isStyleLoaded()) fallback('Map tiles did not load in time: drawing the bundled OpenStreetMap layer.'); }, 8000) : null;
    this.map.on('error', e => {
      const msg = String((e && e.error && e.error.message) || '');
      if (tier === 1 && !fellBack && /fetch|Failed|NetworkError|style|tiles\.openfreemap/i.test(msg)) { clearTimeout(timer); fallback('Map tiles unavailable: drawing the bundled OpenStreetMap layer.'); }
    });
    this.map.on('load', () => { clearTimeout(timer); if (tier === 1) self._tint(); self._layers(); if (self.opts.onReady) self.opts.onReady(); });
    return this;
  };
  // Warm the vector basemap toward the palette without hiding its information.
  LMMap.prototype._tint = function () {
    const m = this.map, dark = this.theme === 'dark';
    const set = (id, prop, v) => { try { if (m.getLayer(id)) m.setPaintProperty(id, prop, v); } catch (e) {} };
    set('background', 'background-color', dark ? '#0b1f22' : '#f6f1e7');
    set('water', 'fill-color', dark ? '#123a40' : '#cfe1df');
    set('building', 'fill-color', dark ? '#16302f' : '#ebe3d3');
  };
  LMMap.prototype._layers = function () {
    const m = this.map;
    const add = (id, src, layer) => { if (!m.getSource(src)) m.addSource(src, { type: 'geojson', data: fc([]) }); if (!m.getLayer(id)) m.addLayer(Object.assign({ id, source: src }, layer)); };
    add('lm-options', 'lm-options', { type: 'line', paint: { 'line-color': '#7a8a8c', 'line-width': 3, 'line-opacity': 0.55, 'line-dasharray': [1, 1.5] } });
    add('lm-plan-casing', 'lm-plan', { type: 'line', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#ffffff', 'line-width': 8, 'line-opacity': 0.9 } });
    add('lm-plan', 'lm-plan', { type: 'line', filter: ['==', ['get', 'mode'], 'walk'], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': C.route, 'line-width': 5 } });
    add('lm-plan-transit', 'lm-plan', { type: 'line', filter: ['!=', ['get', 'mode'], 'walk'], paint: { 'line-color': C.route, 'line-width': 5, 'line-dasharray': [2, 1] } });
    // The proposal sits ABOVE the plan: where they share a street, its gold dashes stay visible.
    add('lm-proposal', 'lm-proposal', { type: 'line', layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': C.proposal, 'line-width': 5, 'line-dasharray': [1.2, 1.2] } });
    add('lm-dot', 'lm-dot', { type: 'circle', paint: { 'circle-radius': 6, 'circle-color': '#ffffff', 'circle-stroke-color': C.route, 'circle-stroke-width': 3 } });
    this._redraw();
  };
  LMMap.prototype._redraw = function () {
    if (this.svg) return this._svgDraw();
    const m = this.map; if (!m || !m.getSource('lm-plan')) return;
    m.getSource('lm-plan').setData(fc(this._routes.plan));
    m.getSource('lm-proposal').setData(fc(this._routes.proposal));
    m.getSource('lm-options').setData(fc(this._routes.options));
  };
  // routes: arrays of { coords: [[lon,lat]...], mode }
  LMMap.prototype.setRoutes = function (r) {
    this._routes = { plan: (r.plan || []).filter(x => x.coords && x.coords.length > 1), proposal: (r.proposal || []).filter(x => x.coords && x.coords.length > 1), options: (r.options || []).filter(x => x.coords && x.coords.length > 1) };
    this._redraw(); this._animate();
  };
  // A dot travels the planned route; still under reduced motion.
  LMMap.prototype._animate = function () {
    cancelAnimationFrame(this._anim);
    const line = [].concat(...this._routes.plan.map(x => x.coords));
    const src = this.map && this.map.getSource && this.map.getSource('lm-dot');
    if (!src) return;
    if (line.length < 2 || this.reduced) { src.setData(fc(line.length ? [{ point: line[0] }] : [])); return; }
    const segs = []; let total = 0;
    for (let i = 1; i < line.length; i++) { const d = Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]); segs.push(d); total += d; }
    const dur = 9000, t0 = performance.now();
    const step = now => {
      let d = ((now - t0) % dur) / dur * total, i = 0;
      while (i < segs.length && d > segs[i]) { d -= segs[i]; i++; }
      if (i >= segs.length) i = segs.length - 1;
      const f = segs[i] ? d / segs[i] : 0, a = line[i], b = line[i + 1] || a;
      src.setData(fc([{ point: [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f] }]));
      this._anim = requestAnimationFrame(step);
    };
    this._anim = requestAnimationFrame(step);
  };
  // places: [{ id, ll, label, kind, state: 'normal'|'muted'|'rec'|'focus'|'commit'|'here', rank, badge }]
  LMMap.prototype.setPlaces = function (places) {
    const keep = new Set();
    for (const p of places) {
      keep.add(p.id);
      let mk = this.markers.get(p.id);
      if (!mk) {
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'mk'; b.dataset.id = p.id;
        b.addEventListener('click', e => { e.stopPropagation(); this.onSelect(p.id); });
        mk = { el: b, p };
        if (this.map && !this.svg) {
          const wrap = document.createElement('div'); wrap.className = 'mkw'; wrap.appendChild(b);   // MapLibre owns the wrapper's classes
          mk.gl = new root.maplibregl.Marker({ element: wrap, anchor: 'bottom' }).setLngLat([p.ll[1], p.ll[0]]).addTo(this.map);
          for (const a of ['tabindex', 'role', 'aria-label']) wrap.removeAttribute(a);   // the button inside is the control
        }
        this.markers.set(p.id, mk);
      }
      if (mk.gl && (mk.p.ll[0] !== p.ll[0] || mk.p.ll[1] !== p.ll[1])) mk.gl.setLngLat([p.ll[1], p.ll[0]]);
      mk.p = p;
      const b = mk.el;
      b.className = `mk k-${p.kind} s-${p.state}${p.badge ? ' has-badge' : ''}`;
      b.setAttribute('aria-label', p.aria || p.label);
      b.innerHTML = `<span class="pin">${p.rank ? p.rank : ''}</span><span class="lbl">${esc(p.label)}</span>${p.badge ? `<span class="badge">${esc(p.badge)}</span>` : ''}`;
    }
    for (const [id, mk] of this.markers) if (!keep.has(id)) { if (mk.gl) mk.gl.remove(); else if (mk.el.parentNode) mk.el.remove(); this.markers.delete(id); }
    if (this.svg) this._svgDraw();
  };
  LMMap.prototype.fit = function (lls, pad) {
    if (!lls.length) return;
    const xs = lls.map(l => l[1]), ys = lls.map(l => l[0]);
    const b = [[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]];
    if (this.svg) { this._svgView(b); return; }
    if (!this.map) return;
    const c = this.map.getContainer(), pd = Object.assign({ top: 60, bottom: 60, left: 60, right: 60 }, typeof pad === 'number' ? { top: pad, bottom: pad, left: pad, right: pad } : pad || {});
    // never let the padding swallow the map (small screens)
    const fitW = c.clientWidth - pd.left - pd.right, fitH = c.clientHeight - pd.top - pd.bottom;
    if (fitW < 80) { pd.left = pd.right = Math.max(10, (c.clientWidth - 80) / 2); }
    if (fitH < 80) { const k = Math.max(0, c.clientHeight - 80) / Math.max(1, pd.top + pd.bottom); pd.top *= k; pd.bottom *= k; }
    const span = Math.max(b[1][0] - b[0][0], b[1][1] - b[0][1]);
    this.map.fitBounds(b, { padding: pd, duration: this.reduced ? 0 : 800, maxZoom: span < 0.002 ? 16 : 16.5 });
  };
  LMMap.prototype.resize = function () { if (this.map && !this.svg) this.map.resize(); };

  // ---------------------------------------------------------------- tier 3: SVG
  LMMap.prototype._svg = function (note) {
    this.svg = true; this._status(3, note);
    this.el.classList.add('svgmap');
    this.el.innerHTML = '<svg class="svgbase" role="img" aria-label="Map of the Las Vegas Strip drawn from OpenStreetMap data"></svg><div class="svgmk"></div><p class="svgattr">' + OSM_ATTR + ' (bundled)</p>';
    this._view = { x0: STRIP[0][0], y0: STRIP[0][1], x1: STRIP[1][0], y1: STRIP[1][1] };
    let drag = null;
    this.el.addEventListener('pointerdown', e => { if (e.target.closest('.mk')) return; drag = { x: e.clientX, y: e.clientY, v: Object.assign({}, this._view) }; });
    window.addEventListener('pointerup', () => { drag = null; });
    this.el.addEventListener('pointermove', e => {
      if (!drag) return; const r = this.el.getBoundingClientRect(), v = drag.v;
      const dx = (e.clientX - drag.x) / r.width * (v.x1 - v.x0), dy = (e.clientY - drag.y) / r.height * (v.y1 - v.y0);
      this._view = { x0: v.x0 - dx, x1: v.x1 - dx, y0: v.y0 + dy, y1: v.y1 + dy }; this._svgDraw();
    });
    this.el.addEventListener('wheel', e => { e.preventDefault(); this._zoom(e.deltaY > 0 ? 1.2 : 1 / 1.2); }, { passive: false });
    setTimeout(() => { this._svgDraw(); if (this.opts.onReady) this.opts.onReady(); }, 0);
    return this;
  };
  LMMap.prototype._zoom = function (f) { const v = this._view, cx = (v.x0 + v.x1) / 2, cy = (v.y0 + v.y1) / 2; this._view = { x0: cx - (cx - v.x0) * f, x1: cx + (v.x1 - cx) * f, y0: cy - (cy - v.y0) * f, y1: cy + (v.y1 - cy) * f }; this._svgDraw(); };
  LMMap.prototype._svgView = function (b) { const px = (b[1][0] - b[0][0]) * 0.15 + 0.002, py = (b[1][1] - b[0][1]) * 0.15 + 0.002; this._view = { x0: b[0][0] - px, x1: b[1][0] + px, y0: b[0][1] - py, y1: b[1][1] + py }; this._svgDraw(); };
  LMMap.prototype._svgDraw = function () {
    const svg = this.el.querySelector('.svgbase'); if (!svg) return;
    const r = this.el.getBoundingClientRect(), W = r.width || 800, Hh = r.height || 600;
    // keep aspect: expand the view to the box
    const v = this._view, k = Math.cos(36.11 * Math.PI / 180);
    let vw = (v.x1 - v.x0) * k, vh = v.y1 - v.y0;
    if (vw / vh > W / Hh) { const nh = vw * Hh / W, cy = (v.y0 + v.y1) / 2; v.y0 = cy - nh / 2; v.y1 = cy + nh / 2; } else { const nw = vh * W / Hh / k, cx = (v.x0 + v.x1) / 2; v.x0 = cx - nw / 2; v.x1 = cx + nw / 2; }
    const X = lon => (lon - v.x0) / (v.x1 - v.x0) * W, Y = lat => (v.y1 - lat) / (v.y1 - v.y0) * Hh;
    const path = c => c.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('');
    const G = root.LM_GEO;
    if (!this._base || this._baseKey !== JSON.stringify(v) + W + Hh) {
      const w = { mw: 5, pri: 4, sec: 3, ter: 2.5, link: 1.5, min: 1.5, ped: 2 };
      this._base = `<rect width="${W}" height="${Hh}" class="sv-bg"/>` +
        G.water.map(x => `<path class="sv-water" d="${path(x.c)}Z"/>`).join('') +
        G.buildings.map(x => `<path class="sv-bld" d="${path(x.c)}Z"/>`).join('') +
        G.graph.edges.filter((e, i) => i % 1 === 0).map(e => `<path class="sv-foot" d="${path([G.graph.nodes[e[0]]].concat(e[4], [G.graph.nodes[e[1]]]))}"/>`).join('') +
        G.roads.map(x => `<path class="sv-road" stroke-width="${w[x.k] || 1}" d="${path(x.c)}"/>`).join('') +
        G.rail.filter(x => x.k !== 'tram').map(x => `<path class="sv-rail sv-${x.k}" d="${path(x.c)}"/>`).join('');
      this._baseKey = JSON.stringify(v) + W + Hh;
    }
    const rt = this._routes;
    svg.setAttribute('viewBox', `0 0 ${W} ${Hh}`);
    svg.innerHTML = this._base + rt.options.map(x => `<path class="sv-opt" d="${path(x.coords)}"/>`).join('') + rt.plan.map(x => `<path class="sv-plan${x.mode === 'walk' ? '' : ' sv-transit'}" d="${path(x.coords)}"/>`).join('') + rt.proposal.map(x => `<path class="sv-prop" d="${path(x.coords)}"/>`).join('');
    const holder = this.el.querySelector('.svgmk');
    for (const [, mk] of this.markers) {
      if (mk.el.parentNode !== holder) holder.appendChild(mk.el);
      const x = X(mk.p.ll[1]), y = Y(mk.p.ll[0]);
      mk.el.style.left = x + 'px'; mk.el.style.top = y + 'px';
      mk.el.hidden = x < -40 || y < -40 || x > W + 40 || y > Hh + 40;
    }
  };

  // ---------------------------------------------------------------- the bundled style (tier 2)
  function localStyle(theme) {
    const G = root.LM_GEO, d = theme === 'dark';
    const feats = (arr, f) => fc(arr.map(x => ({ coords: x.c, props: f(x) })));
    const poly = arr => ({ type: 'FeatureCollection', features: arr.map(x => ({ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [x.c] } })) });
    const walk = { type: 'FeatureCollection', features: G.graph.edges.map(e => ({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: [G.graph.nodes[e[0]]].concat(e[4], [G.graph.nodes[e[1]]]) } })) };
    return {
      version: 8, sources: {
        water: { type: 'geojson', data: poly(G.water) }, bld: { type: 'geojson', data: poly(G.buildings) },
        roads: { type: 'geojson', data: feats(G.roads, x => ({ k: x.k })) }, walk: { type: 'geojson', data: walk },
        rail: { type: 'geojson', data: feats(G.rail.filter(x => x.k !== 'tram'), x => ({ k: x.k })) },
      },
      layers: [
        { id: 'bg', type: 'background', paint: { 'background-color': d ? '#0b1f22' : '#f6f1e7' } },
        { id: 'water', type: 'fill', source: 'water', paint: { 'fill-color': d ? '#123a40' : '#cfe1df' } },
        { id: 'bld', type: 'fill', source: 'bld', paint: { 'fill-color': d ? '#16302f' : '#e7dfcd', 'fill-outline-color': d ? '#24443f' : '#d6ccb6' } },
        { id: 'walk', type: 'line', source: 'walk', paint: { 'line-color': d ? '#2b4a48' : '#d8cfbf', 'line-width': 1 } },
        { id: 'roads', type: 'line', source: 'roads', layout: { 'line-cap': 'round' }, paint: { 'line-color': d ? '#3b5a57' : '#ffffff', 'line-width': ['match', ['get', 'k'], 'mw', 6, 'pri', 5, 'sec', 4, 'ter', 3, 2] } },
        { id: 'rail', type: 'line', source: 'rail', paint: { 'line-color': ['match', ['get', 'k'], 'monorail', '#7b5ea7', '#5d8a6b'], 'line-width': 2, 'line-dasharray': [2, 1] } },
      ],
    };
  }
  function fc(items) {
    return { type: 'FeatureCollection', features: items.map(x => x.point ? { type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: x.point } } : { type: 'Feature', properties: Object.assign({ mode: x.mode || 'walk' }, x.props || {}), geometry: { type: 'LineString', coordinates: x.coords } }) };
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
  root.LMMap = LMMap;
})(window);
