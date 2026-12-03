// Living Maps — the landing panorama, drawn from the real OpenStreetMap geometry the app bundles.
//
//   node scripts/living_maps/hero.mjs          write living-maps/hero.svg
//   node scripts/living_maps/hero.mjs --check  fail if it is stale (CI)
//
// The Las Vegas Strip seen south (left) to north (right): building footprints, streets and water
// from living-maps/app/data/geo.js. The blue line is the engine's own walking route from the
// Excalibur to the Mystère theatre (walkRoute on the OSM graph); the gold dashed branches are the
// engine's routes from that line to five real places — "a route that branches into possibilities".
// Nothing is typed: change the data or the engine and this picture changes with them.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const require = createRequire(import.meta.url);
const G = require(path.join(root, 'living-maps/app/data/geo.js'));
const L = require(path.join(root, 'living-maps/app/engine.js'));
const P = L.data.P;
const OUT = path.join(root, 'living-maps/hero.svg');

// View: latitude runs left→right (south→north), longitude top→bottom (west→east).
const LAT0 = 36.0915, LAT1 = 36.1275, LON0 = -115.1815, LON1 = -115.1640;
const W = 1600, H = Math.round(W * ((LON1 - LON0) * Math.cos(36.11 * Math.PI / 180)) / (LAT1 - LAT0));
const X = lat => (lat - LAT0) / (LAT1 - LAT0) * W, Y = lon => (lon - LON0) / (LON1 - LON0) * H;
const pt = ([lon, lat]) => `${X(lat).toFixed(1)} ${Y(lon).toFixed(1)}`;
const d = (c, close) => 'M' + c.map(pt).join('L') + (close ? 'Z' : '');
const inView = c => c.some(([lon, lat]) => lat > LAT0 - 0.002 && lat < LAT1 + 0.002 && lon > LON0 - 0.002 && lon < LON1 + 0.002);

// The engine's routes. Doors where they are mapped, else the place's point.
const door = id => { let p = P[id]; while (p) { if (p.door) return p.door; p = P[p.parent]; } return P[id].ll; };
const main = L.walkRoute(door('excalibur'), P.mystere.ll);
const branchTo = ['eataly', 'conservatory', 'amalfi', 'high-roller', 'venetian'];
const branches = branchTo.map(id => {
  const target = door(id);
  let best = null;
  for (const c of main.coords) { const m = L.metres([c[1], c[0]], target); if (!best || m < best.m) best = { c, m }; }
  const r = L.walkRoute([best.c[1], best.c[0]], target);
  return { id, coords: r ? r.coords : [best.c, [target[1], target[0]]], at: target };
});
const LABEL = { excalibur: 'Excalibur', mystere: 'Mystère', eataly: 'Eataly', conservatory: 'Conservatory', amalfi: 'Amalfi', 'high-roller': 'High Roller', venetian: 'The Venetian' };

const bld = G.buildings.filter(b => inView(b.c)).map(b => d(b.c, true)).join('');
const water = G.water.filter(w => inView(w.c)).map(w => d(w.c, true)).join('');
const roads = k => G.roads.filter(r => k.includes(r.k) && inView(r.c)).map(r => d(r.c)).join('');
const label = (id, ll, i, up) => {
  const x = X(ll[0]), y = Y(ll[1]), ty = up ? y - 18 : y + 30;
  return `<g class="pl" style="--i:${i}"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6"/><text x="${x.toFixed(1)}" y="${ty.toFixed(1)}">${LABEL[id]}</text></g>`;
};

const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" role="img" aria-labelledby="t d">
<title id="t">The Las Vegas Strip, south to north, with a route that branches into possibilities</title>
<desc id="d">Building footprints, streets and water from OpenStreetMap (© OpenStreetMap contributors, ODbL). A blue walking route runs from the Excalibur to the Mystère theatre; gold dashed branches lead to Eataly, the Bellagio Conservatory, Amalfi, the High Roller and The Venetian. Routes computed by the Living Maps engine on the OpenStreetMap walking graph.</desc>
<style>
.bg{fill:#081c1f}.bld{fill:#123236;stroke:#24504f;stroke-width:1}.wat{fill:#0f3f47}
.r1{stroke:#2a5653;stroke-width:1.2;fill:none}.r2{stroke:#3e706b;stroke-width:2.6;fill:none}.r3{stroke:#c8a24a;stroke-opacity:.45;stroke-width:4;fill:none}
.main{stroke:#5b9bff;stroke-width:7;fill:none;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:4000;stroke-dashoffset:4000;animation:draw 3.2s cubic-bezier(.4,0,.2,1) .3s forwards}
.glow{stroke:#5b9bff;stroke-opacity:.25;stroke-width:18;fill:none;stroke-linecap:round;stroke-linejoin:round}
.br{stroke:#e2c47a;stroke-width:4;fill:none;stroke-linecap:round;stroke-dasharray:9 9;opacity:0;animation:fade .8s ease forwards;animation-delay:calc(2.4s + var(--i) * .35s)}
.pl{opacity:0;animation:fade .8s ease forwards;animation-delay:calc(2.6s + var(--i) * .35s)}
.pl circle{fill:#f7f2e8;stroke:#c8a24a;stroke-width:3}.pl text{fill:#f7f2e8;font:600 22px Inter,system-ui,sans-serif;text-anchor:middle;paint-order:stroke;stroke:#081c1f;stroke-width:6px}
.end circle{fill:#5b9bff;stroke:#f7f2e8;stroke-width:4}.end text{fill:#f7f2e8;font:700 24px Inter,system-ui,sans-serif;text-anchor:middle;paint-order:stroke;stroke:#081c1f;stroke-width:6px}
@keyframes draw{to{stroke-dashoffset:0}}@keyframes fade{to{opacity:1}}
@media (prefers-reduced-motion:reduce){.main{animation:none;stroke-dashoffset:0}.br,.pl{animation:none;opacity:1}}
</style>
<rect class="bg" width="${W}" height="${H}"/>
<path class="wat" d="${water}"/>
<path class="bld" d="${bld}"/>
<path class="r1" d="${roads(['min', 'ter', 'link', 'ped'])}"/>
<path class="r2" d="${roads(['sec', 'pri'])}"/>
<path class="r3" d="${roads(['mw'])}"/>
<path class="glow" d="${d(main.coords)}"/>
${branches.map((b, i) => `<path class="br" style="--i:${i}" d="${d(b.coords)}"/>`).join('\n')}
<path class="main" pathLength="4000" d="${d(main.coords)}"/>
${branches.map((b, i) => label(b.id, b.at, i, Y(b.at[1]) < Y(b.coords[0][0]))).join('\n')}
<g class="end">${[['excalibur', door('excalibur')], ['mystere', P.mystere.ll]].map(([id, ll]) => `<circle cx="${X(ll[0]).toFixed(1)}" cy="${Y(ll[1]).toFixed(1)}" r="9"/><text x="${X(ll[0]).toFixed(1)}" y="${(Y(ll[1]) - 22).toFixed(1)}">${LABEL[id]}</text>`).join('')}</g>
</svg>
`;

if (process.argv.includes('--check')) {
  const cur = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8') : '';
  if (cur !== svg) { console.error('living-maps/hero.svg is stale — run: node scripts/living_maps/hero.mjs'); process.exit(1); }
  console.log('hero.svg current');
} else {
  fs.writeFileSync(OUT, svg);
  console.log(`wrote living-maps/hero.svg (${(svg.length / 1024).toFixed(0)} KB, ${W}×${H})`);
}
