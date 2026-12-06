// Living Maps — the Spatial view. Anchors what matters to the physical world; decides nothing.
//
// Three sources, always labelled on screen:
//   street   SIMULATED: the 3D map at eye height. Anchors are projected from their real
//            coordinates by the map's own camera, so they stay on their buildings as you turn.
//   camera   Your camera, after you press "Use camera" (never before). Anchors are placed by
//            bearing from your SET location (this prototype never reads GPS) and the compass,
//            where the device offers one. Not spatial tracking: no depth, no surfaces, so the
//            view says "approximate".
//   compass  No 3D map and no camera: the same bearing layout on a plain horizon.
// Nothing here is a recording: the camera image never leaves the page and is not stored.
(function (root) {
  'use strict';
  const FOV = 62;                                  // assumed horizontal field of view, degrees
  const ICON = { nav: '➜', discover: '✦', safety: '!', pulse: '●' };
  const LAYER = { nav: 'Navigation', discover: 'Discovery', safety: 'Safety', pulse: 'Community' };
  const norm = d => ((d % 360) + 540) % 360 - 180;    // -180..180

  function Spatial(o) {
    this.o = o; this.el = o.el; this.hud = o.hud; this.video = o.video;
    this.source = 'street'; this.heading = 0; this.items = []; this.stream = null; this._orient = null;
  }
  Spatial.prototype.enter = function (here, facing) {
    this.here = here; this.active = true; this.el.hidden = false; this.hud.hidden = false;
    this.heading = facing || 0;
    const map = this.o.map();
    if (this.source === 'camera' && this.stream) { this._hud(); return this.draw(); }
    this.source = map && map.street(here, this.heading, { fly: true }) ? 'street' : 'compass';
    this._hud(); this.draw();
  };
  Spatial.prototype.exit = function () { this.active = false; this.el.hidden = true; this.hud.hidden = true; this.stopCamera(); };
  Spatial.prototype.setItems = function (items, here) { this.items = items; if (here) this.here = here; if (this.active) this.draw(); };
  // Playback: the simulated traveller's position stands in for "here", so distances count down as
  // it walks. null returns to the set location. Never a real position.
  Spatial.prototype.follow = function (ll) {
    if (ll) { this.moving = ll; } else { this.moving = null; }
    if (this.active) this.draw();
  };
  Spatial.prototype.turn = function (deg) {
    const map = this.o.map();
    if (this.source === 'street' && map) { map.rotate(deg); return; }
    this.heading = (this.heading + deg + 360) % 360; this.draw(); this._hud();
  };
  Spatial.prototype.useCamera = async function () {
    const v = this.video;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { this.o.toast('No camera access in this browser: staying with the simulated view.'); return; }
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
    } catch (e) { this.o.toast('Camera not allowed: staying with the simulated view.'); this.stream = null; return; }
    v.srcObject = this.stream; v.hidden = false; try { await v.play(); } catch (e) {}
    this.source = 'camera'; document.body.classList.add('camera-on');
    const DOE = root.DeviceOrientationEvent;
    const listen = () => {
      this._orient = ev => {
        const h = ev.webkitCompassHeading != null ? ev.webkitCompassHeading : ev.absolute && ev.alpha != null ? 360 - ev.alpha : null;
        if (h != null) { this.heading = h; this.compass = true; this.draw(); this._hudFacing(); }
      };
      root.addEventListener('deviceorientationabsolute', this._orient); root.addEventListener('deviceorientation', this._orient);
    };
    if (DOE && typeof DOE.requestPermission === 'function') { try { if (await DOE.requestPermission() === 'granted') listen(); } catch (e) {} } else listen();
    this._hud(); this.draw();
  };
  Spatial.prototype.stopCamera = function () {
    if (this.stream) for (const t of this.stream.getTracks()) t.stop();
    this.stream = null; this.video.hidden = true; this.video.srcObject = null; document.body.classList.remove('camera-on');
    if (this._orient) { root.removeEventListener('deviceorientationabsolute', this._orient); root.removeEventListener('deviceorientation', this._orient); this._orient = null; }
    if (this.source === 'camera') { this.source = 'street'; if (this.active) this.enter(this.here, this.heading); }
  };
  // Where each anchor sits on screen, and whether it is in view.
  Spatial.prototype._place = function (a, W, H) {
    const map = this.o.map();
    if (this.source === 'street' && map) {
      const diff = norm(a.bearing - map.bearing());
      if (Math.abs(diff) > 70) return null;
      const p = map.project(a.ll); if (!p) return null;
      return { x: p.x, y: p.y, diff };
    }
    const diff = norm(a.bearing - this.heading);
    if (Math.abs(diff) > FOV / 2 + 6) return null;
    const horizon = H * 0.46, lift = Math.min(1, a.dist / 900);
    return { x: W / 2 + diff / (FOV / 2) * (W / 2), y: horizon + 60 - lift * 120, diff };
  };
  Spatial.prototype.draw = function () {
    if (!this.active) return;
    const W = this.el.clientWidth || innerWidth, H = this.el.clientHeight || innerHeight;
    const placed = [];
    const from = this.moving;
    for (const a0 of this.items) {
      const a = from && a0.ll ? Object.assign({}, a0, { dist: Math.round(metres(from, a0.ll)), bearing: bearingOf(from, a0.ll) }) : a0;
      const pos = this._place(a, W, H);
      if (!pos || pos.x < -80 || pos.x > W + 80 || pos.y < 60 || pos.y > H - 40) continue;
      placed.push(Object.assign({ a }, pos));
    }
    // Keep cards legible: nearer anchors win the lower slots; farther ones step up.
    placed.sort((p, q) => p.a.dist - q.a.dist);
    const taken = [];
    for (const p of placed) {
      let y = p.y;
      for (let i = 0; i < 6 && taken.some(t => Math.abs(t.x - p.x) < 150 && Math.abs(t.y - y) < 58); i++) y -= 60;
      p.y = Math.max(70, y); taken.push(p);
    }
    const sel = this.o.selected && this.o.selected();
    this.el.innerHTML = placed.map(p => {
      const a = p.a, near = a.dist < 250 ? ' near' : a.dist > 600 ? ' far' : '';
      const min = Math.max(1, Math.round(a.dist / 75));
      return `<button type="button" class="anc l-${a.layer}${near}${a.proposed ? ' prop' : ''}${a.dimmed ? ' dim' : ''}${a.src === 'sim' ? ' sim' : ''}${sel === a.place ? ' sel' : ''}" data-place="${a.place}" style="left:${Math.round(p.x)}px;top:${Math.round(p.y)}px"
        aria-label="${esc(LAYER[a.layer])}: ${esc(a.name)}, ${a.dist} metres, ${esc(a.role || '')}${a.src === 'sim' ? ', simulated' : ''}">
        <span class="ai" aria-hidden="true">${ICON[a.layer]}</span><span class="at"><b>${esc(a.name)}</b><small>${esc(a.role || '')}${a.src === 'sim' ? ' · simulated' : ''}${a.dimmed ? ' · ' + esc(a.dimmed) : ''}</small></span><span class="ad">${a.dist < 1000 ? a.dist + ' m' : (a.dist / 1000).toFixed(1) + ' km'} · ${min} min</span><i class="ast" aria-hidden="true"></i></button>`;
    }).join('') + (placed.length ? '' : `<p class="anc-empty">Turn to look around: nothing anchored in this direction.</p>`);
  };
  Spatial.prototype._hud = function () {
    const msg = {
      street: '<b>Simulated street view.</b> The 3D map at eye height, from OpenStreetMap: not a camera, not a photograph. Anchors sit on their real coordinates.',
      camera: '<b>Your camera, approximate anchors.</b> Placed by bearing from your set location and the compass; no spatial tracking on this device. Nothing is recorded.',
      compass: '<b>Simulated compass view.</b> No 3D map here: anchors are placed by bearing from your set location.',
    }[this.source];
    this.hud.innerHTML = `<p class="sh-truth">${msg}</p>
      <div class="sh-row"><button type="button" class="ghost" data-turn="-30" aria-label="Turn left">⟲</button><span class="facing" id="facing"></span><button type="button" class="ghost" data-turn="30" aria-label="Turn right">⟳</button>
      ${this.source === 'camera' ? '<button type="button" class="ghost" data-cam="off">Stop camera</button>' : '<button type="button" class="ghost" data-cam="on" title="Asks your browser for the camera. Nothing is recorded or sent.">Use camera</button>'}</div>
      <p class="sh-safe">Look up from the screen to cross streets. Spatial hides cards when you start talking to Companion.</p>
      <div class="legend"><span class="l-nav">Navigation</span><span class="l-discover">Discovery</span><span class="l-safety">Safety</span><span class="l-pulse">Community</span></div>`;
    this._hudFacing();
  };
  Spatial.prototype._hudFacing = function () {
    const f = this.hud.querySelector('#facing'); if (!f) return;
    const map = this.o.map(), h = this.source === 'street' && map ? (map.bearing() + 360) % 360 : this.heading;
    const card = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][Math.round(h / 45) % 8];
    f.textContent = `Facing ${card} ${Math.round(h)}°${this.source === 'camera' && !this.compass ? ' (no compass: turn with the arrows)' : ''}`;
  };
  function metres(a, b) { const k = Math.cos(a[0] * Math.PI / 180); return Math.hypot((b[1] - a[1]) * 111320 * k, (b[0] - a[0]) * 110540); }
  function bearingOf(a, b) { const k = Math.cos(a[0] * Math.PI / 180); return (Math.atan2((b[1] - a[1]) * k, b[0] - a[0]) * 180 / Math.PI + 360) % 360; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
  root.LMSpatial = Spatial;
})(window);
