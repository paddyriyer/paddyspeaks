"""Build the bundled geography for Living Maps (living-maps/app/data/geo.js).

The app draws its map from OpenFreeMap vector tiles when they load. When they do not
(offline, blocked, no WebGL) it draws this bundled layer instead, so the map is never
blank, and the journey engine always routes walking over it.

Source: OpenStreetMap, through the editing API's /map call (bbox tiles of 0.01°), which
is the data an OSM editor sees. © OpenStreetMap contributors, ODbL 1.0.

    python3 scripts/living_maps/geo.py --cache /tmp/lm-osm          # download + build
    python3 scripts/living_maps/geo.py --cache /tmp/lm-osm --offline # rebuild from cache

What it writes (all coordinates [lon, lat], 5 decimals ≈ 1 m):
  roads     drawable street lines by class (motorway … pedestrian), simplified
  water     the lake in front of the Bellagio and other mapped water
  buildings large building footprints (the resorts); names kept for labels
  rail      the Monorail and the free trams (OSM tags railway=monorail / funicular)
  graph     a walking graph: intersections + edges with their geometry and length in metres.
            Walkable = streets other than motorways, pedestrian ways, footways, paths and
            steps that are not tagged indoor or on a non-ground level. Indoor resort paths are
            deliberately left out: the app never draws a route through a building it cannot
            see.
"""
import argparse, datetime, glob, json, math, os, sys, time, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'living-maps', 'app', 'data', 'geo.js')
LATS = [36.090, 36.100, 36.110, 36.120]
LONS = [-115.185, -115.175, -115.165]
BB = (36.088, -115.186, 36.131, -115.155)      # what we keep (lat0, lon0, lat1, lon1)
UA = 'paddyspeaks-living-maps-build/1.0'

DRAW = {'motorway': 'mw', 'trunk': 'mw', 'motorway_link': 'link', 'trunk_link': 'link',
        'primary': 'pri', 'primary_link': 'link', 'secondary': 'sec', 'secondary_link': 'link',
        'tertiary': 'ter', 'tertiary_link': 'link', 'unclassified': 'min', 'residential': 'min',
        'pedestrian': 'ped'}   # footways are drawn from the walking graph, not twice
WALK = {'trunk', 'primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary',
        'tertiary_link', 'unclassified', 'residential', 'pedestrian', 'footway', 'path',
        'steps', 'living_street', 'service'}


def download(cache):
    os.makedirs(cache, exist_ok=True)
    for la in LATS:
        for lo in LONS:
            f = os.path.join(cache, f't_{la:.3f}_{lo:.3f}.xml')
            if os.path.exists(f) and os.path.getsize(f) > 1000:
                continue
            url = (f'https://api.openstreetmap.org/api/0.6/map?bbox='
                   f'{lo:.3f},{la:.3f},{lo + 0.01:.3f},{la + 0.01:.3f}')
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=120) as r, open(f, 'wb') as w:
                w.write(r.read())
            print('downloaded', f)
            time.sleep(1.5)


def load(cache):
    nodes, ways, rels = {}, {}, {}
    files = sorted(glob.glob(os.path.join(cache, 't_*.xml')))
    if len(files) != len(LATS) * len(LONS):
        sys.exit(f'expected {len(LATS) * len(LONS)} tiles in {cache}, found {len(files)}')
    for f in files:
        for el in ET.parse(f).getroot():
            if el.get('id') is None:
                continue
            i = int(el.get('id'))
            tags = {t.get('k'): t.get('v') for t in el.findall('tag')}
            if el.tag == 'node':
                nodes[i] = (float(el.get('lon')), float(el.get('lat')))
            elif el.tag == 'way':
                ways[i] = ([int(n.get('ref')) for n in el.findall('nd')], tags)
            elif el.tag == 'relation':
                rels[i] = ([(m.get('type'), int(m.get('ref')), m.get('role')) for m in el.findall('member')], tags)
    return nodes, ways, rels


def metres(a, b):
    lat = math.radians((a[1] + b[1]) / 2)
    dx = (b[0] - a[0]) * 111320 * math.cos(lat)
    dy = (b[1] - a[1]) * 110540
    return math.hypot(dx, dy)


def simplify(pts, tol=1.5):
    """Douglas–Peucker in metres."""
    if len(pts) < 3:
        return pts
    def perp(p, a, b):
        ab = metres(a, b)
        if ab == 0:
            return metres(p, a)
        # area method
        lat = math.radians(a[1])
        ax, ay = 0, 0
        bx, by = (b[0] - a[0]) * 111320 * math.cos(lat), (b[1] - a[1]) * 110540
        px, py = (p[0] - a[0]) * 111320 * math.cos(lat), (p[1] - a[1]) * 110540
        return abs(bx * py - by * px) / ab
    dmax, idx = 0, 0
    for i in range(1, len(pts) - 1):
        d = perp(pts[i], pts[0], pts[-1])
        if d > dmax:
            dmax, idx = d, i
    if dmax > tol:
        return simplify(pts[:idx + 1], tol)[:-1] + simplify(pts[idx:], tol)
    return [pts[0], pts[-1]]


def r5(p):
    return [round(p[0], 5), round(p[1], 5)]


def inbb(p):
    return BB[0] <= p[1] <= BB[2] and BB[1] <= p[0] <= BB[3]


def build(nodes, ways, rels):
    roads, rail, buildings, water = [], [], [], []
    walk_ways = []
    for wid, (nds, t) in ways.items():
        pts = [nodes[n] for n in nds if n in nodes]
        if len(pts) < 2 or not any(inbb(p) for p in pts):
            continue
        hw = t.get('highway')
        indoor = t.get('indoor') or t.get('level') not in (None, '0') or t.get('tunnel') == 'building_passage' and False
        if hw in DRAW and not t.get('indoor'):
            if hw == 'service':
                continue
            roads.append({'k': DRAW[hw], 'n': t.get('name', ''), 'b': 1 if t.get('bridge') else 0,
                          'c': [r5(p) for p in simplify(pts)]})
        if hw in WALK and not indoor and t.get('foot') != 'no' and t.get('access') not in ('private', 'no'):
            if hw == 'service' and t.get('service') in ('parking_aisle', 'drive-through'):
                continue
            walk_ways.append((wid, [n for n in nds if n in nodes], hw))
        if t.get('railway') in ('monorail', 'funicular', 'light_rail'):
            name = t.get('name', '')
            line = 'monorail' if t['railway'] == 'monorail' else (
                'aria' if 'Aria' in name else 'mandalay' if 'Mandalay' in name else 'tram')
            rail.append({'k': line, 'n': name, 'c': [r5(p) for p in simplify(pts, 1)]})
        if t.get('natural') == 'water' and nds[0] == nds[-1]:
            water.append({'n': t.get('name', ''), 'c': [r5(p) for p in simplify(pts, 1)]})
        if t.get('building') and nds[0] == nds[-1] and len(pts) > 3:
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            if (max(xs) - min(xs)) * (max(ys) - min(ys)) > 6e-7:
                buildings.append({'n': t.get('name', ''), 'c': [r5(p) for p in simplify(pts, 2)]})
    for rid, (mem, t) in rels.items():
        if t.get('type') != 'multipolygon':
            continue
        kind = 'water' if t.get('natural') == 'water' else 'b' if t.get('building') else None
        if not kind:
            continue
        for typ, ref, role in mem:
            if typ == 'way' and role == 'outer' and ref in ways:
                pts = [nodes[n] for n in ways[ref][0] if n in nodes]
                if len(pts) > 3 and any(inbb(p) for p in pts):
                    item = {'n': t.get('name', ''), 'c': [r5(p) for p in simplify(pts, 2)]}
                    (water if kind == 'water' else buildings).append(item)

    # ---- walking graph: split ways at shared nodes, contract the rest ----
    use = {}
    for _, nds, _ in walk_ways:
        for k, n in enumerate(nds):
            use[n] = use.get(n, 0) + (2 if k in (0, len(nds) - 1) else 1)
    ids, gnodes, edges = {}, [], []
    def nid(n):
        if n not in ids:
            ids[n] = len(gnodes)
            gnodes.append(r5(nodes[n]))
        return ids[n]
    for wid, nds, hw in walk_ways:
        seg = [nds[0]]
        for n in nds[1:]:
            seg.append(n)
            if use[n] > 1 or n == nds[-1]:
                pts = [nodes[x] for x in seg]
                length = sum(metres(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
                mid = [r5(p) for p in simplify(pts, 1.5)[1:-1]]
                edges.append([nid(seg[0]), nid(seg[-1]), round(length, 1), 1 if hw == 'steps' else 0, mid])
                seg = [n]
    # keep the largest connected component only (islands are inside-resort fragments)
    adj = {}
    for k, e in enumerate(edges):
        adj.setdefault(e[0], []).append(e[1]); adj.setdefault(e[1], []).append(e[0])
    seen, best = set(), set()
    for s in adj:
        if s in seen:
            continue
        comp, stack = {s}, [s]
        while stack:
            x = stack.pop()
            for y in adj[x]:
                if y not in comp:
                    comp.add(y); stack.append(y)
        seen |= comp
        if len(comp) > len(best):
            best = comp
    remap, nodes2 = {}, []
    for i, p in enumerate(gnodes):
        if i in best:
            remap[i] = len(nodes2); nodes2.append(p)
    edges2 = [[remap[a], remap[b], L, st, mid] for a, b, L, st, mid in edges if a in remap and b in remap]
    return {'roads': roads, 'rail': rail, 'buildings': buildings, 'water': water,
            'graph': {'nodes': nodes2, 'edges': edges2}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache', required=True)
    ap.add_argument('--offline', action='store_true')
    a = ap.parse_args()
    if not a.offline:
        download(a.cache)
    geo = build(*load(a.cache))
    geo['meta'] = {
        'source': 'OpenStreetMap (editing API /map, 12 tiles of 0.01°)',
        'licence': '© OpenStreetMap contributors, ODbL 1.0',
        'retrieved': datetime.date.today().isoformat() if not a.offline else os.environ.get('LM_GEO_DATE', datetime.date.fromtimestamp(os.path.getmtime(glob.glob(os.path.join(a.cache, 't_*.xml'))[0])).isoformat()),
        'bbox': BB,
        'walk': 'Streets except motorways, pedestrian ways, footways, paths and steps; indoor and upper-level ways excluded; largest connected component.',
    }
    body = json.dumps(geo, separators=(',', ':'), ensure_ascii=False)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w') as f:
        f.write('// GENERATED by scripts/living_maps/geo.py from OpenStreetMap. Do not edit.\n'
                '// © OpenStreetMap contributors, ODbL 1.0 — https://www.openstreetmap.org/copyright\n'
                'var LM_GEO = ' + body + ';\nif (typeof module !== "undefined") module.exports = LM_GEO;\n')
    g = geo['graph']
    print(f"wrote {OUT}: {os.path.getsize(OUT) // 1024} KB; roads {len(geo['roads'])}, rail {len(geo['rail'])}, "
          f"buildings {len(geo['buildings'])}, water {len(geo['water'])}, graph {len(g['nodes'])} nodes / {len(g['edges'])} edges")


if __name__ == '__main__':
    main()
