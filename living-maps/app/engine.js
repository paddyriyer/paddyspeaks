// Living Maps — the engine. ALL judgement lives here: intent, recommendation, routing, fares,
// commitments, Live Pulse, the simulation and the trip summary. app.js only draws.
//
// Pure: state in, state out. No DOM, no network, no storage, no clock of its own. Loadable in
// node (tests/engine.mjs) and in the page (classic script → window.LMX).
(function (root) {
  'use strict';
  const isNode = typeof module !== 'undefined' && module.exports;
  const D = isNode ? {
    places: require('./data/places.js'), transport: require('./data/transport.js'),
    exps: require('./data/experiences.js'), pulse: require('./data/pulse.js'),
    journey: require('./data/journey.js'), geo: require('./data/geo.js'),
  } : {
    places: root.LM_PLACES, transport: root.LM_TRANSPORT, exps: root.LM_EXPERIENCES,
    pulse: { LM_PULSE: root.LM_PULSE, LM_PULSE_KINDS: root.LM_PULSE_KINDS }, journey: root.LM_JOURNEY, geo: root.LM_GEO,
  };
  const PLACES = D.places, T = D.transport, EXPS = D.exps, JOURNEY = D.journey;
  const PULSE = D.pulse.LM_PULSE, KINDS = D.pulse.LM_PULSE_KINDS;
  const P = Object.fromEntries(PLACES.map(p => [p.id, p]));
  const FARE = Object.fromEntries(T.fares.map(f => [f.id, f]));
  const clone = o => JSON.parse(JSON.stringify(o));
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const round = (x, n = 0) => Math.round(x * 10 ** n) / 10 ** n;

  // ================================================================ time
  const DAY = 1440;
  function fmtTime(abs) {
    abs = Math.round(abs);
    const m = ((abs % DAY) + DAY) % DAY, h = Math.floor(m / 60), mm = m % 60;
    const h12 = ((h + 11) % 12) + 1;
    return `${h12}:${String(mm).padStart(2, '0')} ${h < 12 ? 'am' : 'pm'}`;
  }
  const dayOf = abs => Math.floor(abs / DAY) + 1;
  const fmtDay = abs => `Day ${dayOf(abs)} · ${fmtTime(abs)}`;
  const fmtDur = m => { m = Math.round(m); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ' ' + (m % 60) + ' min' : ''}`; };
  const money = x => x == null ? 'unknown' : x === 0 ? '$0' : '$' + (Number.isInteger(x) ? x : x.toFixed(2));

  // ================================================================ geometry and the walking graph
  function metres(a, b) { // a, b = [lat, lon]
    const R = 6371000, r = Math.PI / 180;
    const dLat = (b[0] - a[0]) * r, dLon = (b[1] - a[1]) * r;
    const s = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(s));
  }
  let G = null;
  function graph() {
    if (G) return G;
    const g = D.geo.graph, adj = g.nodes.map(() => []);
    g.edges.forEach((e, i) => { adj[e[0]].push(i); adj[e[1]].push(i); });
    const cell = 0.002, grid = new Map();
    g.nodes.forEach((n, i) => { // n = [lon, lat]
      const k = Math.floor(n[1] / cell) + ':' + Math.floor(n[0] / cell);
      if (!grid.has(k)) grid.set(k, []);
      grid.get(k).push(i);
    });
    G = { nodes: g.nodes, edges: g.edges, adj, grid, cell, cache: new Map() };
    return G;
  }
  function nearestNode(ll) {
    const g = graph(), cy = Math.floor(ll[0] / g.cell), cx = Math.floor(ll[1] / g.cell);
    let best = -1, bd = Infinity;
    for (let r = 1; r <= 4 && best < 0; r++) {
      for (let y = cy - r; y <= cy + r; y++) for (let x = cx - r; x <= cx + r; x++) {
        for (const i of g.grid.get(y + ':' + x) || []) {
          const n = g.nodes[i], d = metres(ll, [n[1], n[0]]);
          if (d < bd) { bd = d; best = i; }
        }
      }
    }
    return { i: best, d: bd };
  }
  // Dijkstra with a binary heap. avoidSteps drops edges tagged as steps.
  function shortest(a, b, avoidSteps) {
    const g = graph(), key = a + '>' + b + (avoidSteps ? 's' : '');
    if (g.cache.has(key)) return g.cache.get(key);
    const dist = new Float64Array(g.nodes.length).fill(Infinity), prev = new Int32Array(g.nodes.length).fill(-1);
    const heap = [[0, a]]; dist[a] = 0;
    const push = x => { heap.push(x); let i = heap.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } };
    const pop = () => { const top = heap[0], last = heap.pop(); if (heap.length) { heap[0] = last; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (r < heap.length && heap[r][0] < heap[m][0]) m = r; if (m === i) break; [heap[m], heap[i]] = [heap[i], heap[m]]; i = m; } } return top; };
    while (heap.length) {
      const [d, u] = pop();
      if (d > dist[u]) continue;
      if (u === b) break;
      for (const ei of g.adj[u]) {
        const e = g.edges[ei];
        if (avoidSteps && e[3]) continue;
        const v = e[0] === u ? e[1] : e[0], nd = d + e[2];
        if (nd < dist[v]) { dist[v] = nd; prev[v] = ei; push([nd, v]); }
      }
    }
    let res = null;
    if (dist[b] < Infinity) {
      const coords = [];
      let u = b;
      coords.push(g.nodes[b]);
      while (u !== a) {
        const e = g.edges[prev[u]], v = e[0] === u ? e[1] : e[0];
        const mid = e[4]; // intermediate points, ordered e[0] → e[1]
        if (e[0] === u) for (let k = 0; k < mid.length; k++) coords.push(mid[k]);
        else for (let k = mid.length - 1; k >= 0; k--) coords.push(mid[k]);
        coords.push(g.nodes[v]);
        u = v;
      }
      coords.reverse();
      res = { m: dist[b], coords };
    }
    g.cache.set(key, res);
    return res;
  }
  // Walking starts and ends at a mapped entrance: the place's own, else its building's (Amalfi is
  // reached through Caesars Palace's main entrance). Indoor paths are not modelled; mkOption adds
  // an indoor allowance and says so.
  const llOf = id => { let p = P[id]; for (let i = 0; i < 3 && p; i++, p = P[p.parent]) if (p.door) return p.door; return P[id].ll; };
  // A walking route between two points: snap each end to the graph, then walk the graph.
  function walkRoute(fromLL, toLL, opts = {}) {
    const a = nearestNode(fromLL), b = nearestNode(toLL);
    if (a.i < 0 || b.i < 0 || a.d > 600 || b.d > 600) return null;
    const r = a.i === b.i ? { m: 0, coords: [] } : shortest(a.i, b.i, opts.avoidSteps);
    if (!r) return null;
    const m = r.m + a.d + b.d;
    const coords = [[fromLL[1], fromLL[0]], ...r.coords, [toLL[1], toLL[0]]];
    return { m, coords, est: true };
  }
  const isStrip = p => p && p.prec !== 'regional' && p.region !== 'bay' && p.kind !== 'airport';

  // ================================================================ state
  const DEFAULT_PREFS = {
    budget: 60, timeMin: 120, party: 2, walk: 'normal', stepFree: false, veg: false, allergies: [],
    detour: 'some', novelty: 0.7, preferFree: true, avoidRideshare: false, notify: 'normal', memory: 'session',
    interests: { coffee: 0.5, dessert: 0.5, architecture: 0.5, music: 0.5, gardens: 0.5, art: 0.5, food: 0.5, photo: 0.4, quiet: 0.3, trains: 0.3 },
  };
  const DEFAULT_WEIGHTS = { relevance: 1, quality: 0.8, novelty: 0.6, cost: 0.6, effort: 0.8, timeliness: 0.5, confidence: 0.5 };
  const MODES = {
    navigate: { label: 'Navigate', desc: 'Only what the trip needs: routes, commitments and warnings. No suggestions.', curious: false },
    explore: { label: 'Explore', desc: 'Suggestions on request, ranked by your interests.', curious: true },
    surprise: { label: 'Surprise me', desc: 'Favours what you have not tried or asked for, and will go a little further for it.', curious: true, w: { novelty: 2.2, relevance: 0.6, effort: 0.5 } },
    slow: { label: 'Slow down', desc: 'Fewer stops, less walking, quiet places.', curious: true, w: { effort: 1.8, quality: 1 }, maxStops: 1 },
    optimize: { label: 'Optimize', desc: 'Least cost and effort for what you asked.', curious: true, w: { cost: 1.8, effort: 1.4, novelty: 0.3 } },
    dnd: { label: 'Do not disturb', desc: 'Silent unless a commitment is at risk.', curious: false },
  };
  const WALK_MAX = { low: 700, normal: 1600, high: 3200 };
  const PACE = { low: 60, normal: 75, high: 85 };

  function init(opts = {}) {
    const s = {
      v: 2, chapter: null, beat: 0, beatsDone: 0, clock: 1440 + 1065, loc: 'gilleys', region: 'strip',
      mode: 'explore', prefs: clone(DEFAULT_PREFS), weights: clone(DEFAULT_WEIGHTS),
      learned: [], rejected: { places: [], chains: [], tags: [] }, visited: [], experienced: [],
      passes: [], spend: [], commitments: [], plan: [], proposal: null, pending: [], quotes: {},
      reports: clone(PULSE), myReports: [], votes: {}, sim: { running: false, speed: 1, delays: {}, closed: [], moved: [] },
      log: [], notes: [], convo: [], ctx: {}, trace: null, traces: [], focus: null, dest: null,
      roadStops: [], decisions: [], private: false, stats: { accepted: 0, declined: 0, deferred: 0 },
    };
    if (opts.prefs) Object.assign(s.prefs, opts.prefs);
    if (opts.learned) s.learned = opts.learned.map(l => ({ ...l, approved: true, persisted: true }));
    applyLearned(s);
    return s;
  }
  function applyLearned(s) {
    for (const l of s.learned) {
      if (l.kind === 'reject-chain' && !s.rejected.chains.includes(l.value)) s.rejected.chains.push(l.value);
      if (l.kind === 'interest') s.prefs.interests[l.value] = Math.max(s.prefs.interests[l.value] || 0, 0.9);
    }
  }

  // ================================================================ Live Pulse
  function reportActive(s, r) {
    if (s.sim.closed.includes(r.id)) return false;
    if (r.at > s.clock) return false;                  // not yet written in the scenario's time
    if (!r.ttl) return true;                            // historical or mapped: always shown, never "live"
    return s.clock - r.at <= r.ttl;
  }
  function reportStatus(s, r) {
    if (r.at > s.clock) return 'future';
    if (!r.ttl) return r.src === 'author' ? 'historical' : r.src === 'osm' ? 'mapped' : 'standing';
    return s.clock - r.at <= r.ttl ? 'live' : 'expired';
  }
  // Confirmed = at least two confirmations and twice as many confirms as denials.
  const confirmed = r => (r.confirms || 0) >= 2 && (r.confirms || 0) >= 2 * (r.denies || 0);
  // For a place and a kind, the report the planner believes. Contradictions resolve by
  // confirmation first, then recency; the loser is kept and shown as contradicted.
  function belief(s, placeId, kinds) {
    const rs = s.reports.filter(r => r.place === placeId && kinds.includes(r.kind) && reportStatus(s, r) === 'live');
    if (!rs.length) return null;
    rs.sort((a, b) => (confirmed(b) - confirmed(a)) || (b.at - a.at));
    return { report: rs[0], contradicted: rs.slice(1), confirmed: confirmed(rs[0]) };
  }
  function pulseEffects(s, placeId) {
    const out = { wait: 0, closed: false, crowd: null, timely: false, stepFreeOut: false, notes: [] };
    const q = belief(s, placeId, ['queue']);
    if (q && q.report.wait) { out.wait = q.confirmed ? q.report.wait : Math.round(q.report.wait / 2); out.notes.push(`${q.confirmed ? 'Confirmed' : 'Unconfirmed'} queue report: about ${q.report.wait} min`); }
    const c = belief(s, placeId, ['crowd']);
    if (c) { out.crowd = c.report.level || 'calm'; out.notes.push(`${c.confirmed ? 'Confirmed' : 'Unconfirmed'}: ${c.report.text}${c.contradicted.length ? ` (${c.contradicted.length} older report${c.contradicted.length > 1 ? 's' : ''} disagree${c.contradicted.length > 1 ? '' : 's'})` : ''}`); }
    const cl = belief(s, placeId, ['closure']);
    if (cl && cl.confirmed) { out.closed = true; out.notes.push('Reported closed (simulated event, confirmed)'); }
    const el = belief(s, placeId, ['elevator']);
    if (el) { out.stepFreeOut = true; out.notes.push('Lift reported out of service (simulated event)'); }
    const ev = belief(s, placeId, ['event']);
    if (ev) { out.timely = true; out.notes.push(`Happening now: ${ev.report.text}`); }
    return out;
  }

  // ================================================================ fares and transport options
  function passValid(s, service, at) {
    return s.passes.filter(p => FARE[p.fare].service === service && p.from <= at && at < p.from + FARE[p.fare].validMin)
      .reduce((n, p) => n + p.count, 0);
  }
  // What the PARTY pays for one ride of `service` at time `at`, given passes already held.
  function rideCost(s, service, at) {
    const party = s.prefs.party;
    if (service === 'aria' || service === 'mandalay' || service === 'walk') return { total: 0, how: 'Free', known: true };
    if (service === 'deuce') {
      const covered = Math.min(party, passValid(s, 'deuce', at)), need = party - covered;
      return { total: need * FARE['rtc-2h'].price, covered, need, how: covered === party ? `Covered by ${covered === 1 ? 'your' : 'your ' + (['', 'one', 'two', 'three', 'four', 'five', 'six'][covered] || covered)} 24-hour pass${covered > 1 ? 'es' : ''}` : covered ? `${covered} covered by passes; ${need} × $6 two-hour pass` : `${need} × $6 two-hour pass`, known: true, fare: 'rtc-2h' };
    }
    if (service === 'monorail') {
      const covered = Math.min(party, passValid(s, 'monorail', at)), need = party - covered;
      return { total: round(need * FARE['mono-single-online'].price, 2), covered, need, how: `${need} × $5.50 online single ($6 at the station)`, known: true, fare: 'mono-single-online' };
    }
    if (service === 'rideshare') {
      const q = s.quotes.rideshare;
      return q != null ? { total: q, how: 'Your quote (per car)', known: true } : { total: null, how: T.services.rideshare.priceWhy, known: false };
    }
    return { total: null, how: 'Unknown', known: false };
  }
  function nearestOf(ids, ll) {
    let best = null;
    for (const id of ids) { const d = metres(ll, P[id].ll); if (!best || d < best.d) best = { id, d }; }
    return best;
  }
  function legWalk(s, fromLL, toLL, label) {
    const r = walkRoute(fromLL, toLL, { avoidSteps: s.prefs.stepFree });
    const pace = PACE[s.prefs.walk];
    if (!r) { const m = metres(fromLL, toLL) * 1.35; return { mode: 'walk', m, min: m / pace, coords: [[fromLL[1], fromLL[0]], [toLL[1], toLL[0]]], label, schematic: true }; }
    return { mode: 'walk', m: r.m, min: r.m / pace, coords: r.coords, label };
  }
  // Options for getting the party from one place to another, each explained.
  function transportOptions(s, fromId, toId, at = s.clock) {
    const a = P[fromId], b = P[toId], A = llOf(fromId), B = llOf(toId), out = [];
    if (!isStrip(a) || !isStrip(b)) return regionalOptions(s, fromId, toId, at);
    const indoor = (b.indoor ? 4 : 0) + (a.indoor ? 2 : 0);
    // Walk
    const w = legWalk(s, A, B, 'Walk');
    out.push(mkOption(s, 'walk', 'Walk', [w], { indoor, at }));
    // Deuce: board in the direction of travel
    const north = b.ll[0] > a.ll[0], stops = north ? T.services.deuce.stopsN : T.services.deuce.stopsS;
    const on = nearestOf(stops, A), off = nearestOf(stops, B);
    if (on && off && on.id !== off.id && on.d + off.d < 0.75 * w.m && (north ? P[off.id].ll[0] > P[on.id].ll[0] : P[off.id].ll[0] < P[on.id].ll[0])) {
      const ride = walkRoute(P[on.id].ll, P[off.id].ll) || { m: metres(P[on.id].ll, P[off.id].ll), coords: [] };
      const delay = s.sim.delays.deuce || 0;
      const legs = [legWalk(s, A, P[on.id].ll, 'Walk to ' + P[on.id].name),
        { mode: 'bus', m: ride.m, min: T.services.deuce.wait + delay + ride.m / T.services.deuce.speedMpm, wait: T.services.deuce.wait + delay, coords: ride.coords, label: `Deuce ${north ? 'northbound' : 'southbound'} to ${P[off.id].name}`, board: on.id, alight: off.id },
        legWalk(s, P[off.id].ll, B, 'Walk from the stop')];
      out.push(mkOption(s, 'deuce', `Deuce bus (${north ? 'north' : 'south'}bound)`, legs, { indoor, at, delay, service: 'deuce' }));
    }
    // Free trams: both ends within 450 m of stations on the same line
    for (const line of ['aria', 'mandalay']) {
      const st = T.services[line].stations, s1 = nearestOf(st, A), s2 = nearestOf(st, B);
      if (s1 && s2 && s1.id !== s2.id && s1.d < 450 && s2.d < 450) {
        const legs = [legWalk(s, A, P[s1.id].ll, 'Walk to ' + P[s1.id].name),
          { mode: 'tram', m: metres(P[s1.id].ll, P[s2.id].ll), min: T.services[line].wait + T.services[line].boardMin + metres(P[s1.id].ll, P[s2.id].ll) / T.services[line].speedMpm, wait: T.services[line].wait, coords: [[P[s1.id].ll[1], P[s1.id].ll[0]], [P[s2.id].ll[1], P[s2.id].ll[0]]], label: `${T.services[line].name} to ${P[s2.id].name}` },
          legWalk(s, P[s2.id].ll, B, 'Walk from the station')];
        out.push(mkOption(s, line, T.services[line].name, legs, { indoor, at, service: line, uncertain: T.services[line].hoursWhy }));
      }
    }
    // Monorail: only if it saves walking, i.e. both ends within 900 m of a station
    const st = T.services.monorail.stations, m1 = nearestOf(st, A), m2 = nearestOf(st, B);
    if (m1 && m2 && m1.id !== m2.id && m1.d < 900 && m2.d < 900) {
      const svc = T.services.monorail, rideM = metres(P[m1.id].ll, P[m2.id].ll);
      const legs = [legWalk(s, A, P[m1.id].ll, 'Walk to ' + P[m1.id].name),
        { mode: 'monorail', m: rideM, min: svc.wait + 2 * svc.boardMin + rideM / svc.speedMpm, wait: svc.wait, coords: [[P[m1.id].ll[1], P[m1.id].ll[0]], [P[m2.id].ll[1], P[m2.id].ll[0]]], label: `Monorail to ${P[m2.id].name}` },
        legWalk(s, P[m2.id].ll, B, 'Walk from the station')];
      out.push(mkOption(s, 'monorail', 'Las Vegas Monorail', legs, { indoor, at, service: 'monorail' }));
    }
    // Rideshare
    const drive = walkRoute(A, B) || { m: metres(A, B) * 1.4, coords: [] };
    out.push(mkOption(s, 'rideshare', 'Rideshare or taxi', [
      { mode: 'walk', m: 150, min: 4, coords: [], label: 'To the resort\'s pickup zone (set by the resort)' },
      { mode: 'car', m: drive.m * 1.3, min: T.services.rideshare.wait + (drive.m * 1.3) / T.services.rideshare.speedMpm, wait: T.services.rideshare.wait, coords: drive.coords, label: 'Ride' }],
    { indoor, at, service: 'rideshare', uncertain: 'Strip traffic and pickup zones vary; time is a rough estimate.' }));
    return rankOptions(s, out);
  }
  function mkOption(s, id, label, legs, o) {
    const min = legs.reduce((t, l) => t + l.min, 0) + (o.indoor || 0);
    const walkM = legs.filter(l => l.mode === 'walk').reduce((t, l) => t + l.m, 0);
    const wait = legs.reduce((t, l) => t + (l.wait || 0), 0);
    const transfers = Math.max(0, legs.filter(l => l.mode !== 'walk').length - 1);
    const cost = rideCost(s, o.service || 'walk', o.at);
    const reasons = [], warn = [];
    const maxWalk = WALK_MAX[s.prefs.walk];
    if (walkM > maxWalk) warn.push(`${round(walkM / 1000, 1)} km on foot is more than your walking setting (${round(maxWalk / 1000, 1)} km)`);
    if (o.delay) warn.push(`Includes a ${o.delay}-minute delay (simulated event)`);
    if (o.uncertain) warn.push(o.uncertain);
    if (s.prefs.stepFree && id === 'walk' && legs.some(l => l.schematic)) warn.push('Step-free path not confirmed');
    if (o.indoor) reasons.push(`+${o.indoor} min inside the resort (estimate; indoor paths not mapped)`);
    return { id, label, legs, min: Math.round(min), walkM: Math.round(walkM), wait, transfers, cost, reasons, warn, feasible: walkM <= maxWalk };
  }
  function rankOptions(s, opts) {
    const w = s.weights, optimize = s.mode === 'optimize';
    const minT = Math.min(...opts.map(o => o.min));
    for (const o of opts) {
      const c = o.cost.total == null ? 18 : o.cost.total;             // unknown price: rank it as if it were not cheap
      const tired = s.prefs.walk === 'low' ? 2 : 1;
      const avoid = s.prefs.avoidRideshare && o.id === 'rideshare' ? 25 : 0;      // a stated preference, not a ban
      o.score = round((o.min - minT) * 1 * (w.effort) + c * 2.2 * (w.cost) * (optimize ? 1.5 : 1) + (o.walkM / 100) * 0.9 * tired * w.effort + o.transfers * 3 + (o.warn.length ? 2 : 0) + (o.feasible ? 0 : 40) + avoid, 1);
      if (avoid) o.warn.push('You asked to avoid rideshare');
    }
    opts.sort((a, b) => a.score - b.score);
    const cheapest = opts.slice().sort((a, b) => (a.cost.total ?? 99) - (b.cost.total ?? 99))[0];
    opts.forEach((o, i) => {
      o.rank = i + 1;
      if (i === 0 && cheapest !== o && (cheapest.cost.total ?? 99) < (o.cost.total ?? 99)) o.reasons.unshift(`Not the cheapest: ${cheapest.label} costs ${money(cheapest.cost.total)} but takes ${cheapest.min} min and ${cheapest.walkM} m on foot.`);
      if (o.id === 'walk' && !o.feasible) o.reasons.unshift('Too far for your walking setting');
    });
    return opts;
  }
  // The road trip, the airport and the Bay Area: regional estimates only.
  function driveMin(a, b) { const t = T.services.drive; return metres(a, b) / 1000 * t.roadFactor / t.speedKmh * 60; }
  function regionalOptions(s, fromId, toId, at) {
    const A = P[fromId].ll, B = P[toId].ll, out = [];
    if (toId === 'las' || fromId === 'las') {
      const m = metres(A, B) * 1.5, min = T.services.rideshare.wait + m / T.services.rideshare.speedMpm;
      out.push({ id: 'rideshare', label: 'Rideshare or taxi', min: Math.round(min + 4), walkM: 150, wait: 8, transfers: 0, cost: rideCost(s, 'rideshare', at), reasons: ['Door to the terminal; the pickup zone is set by the resort'], warn: [], feasible: true, legs: [{ mode: 'car', m, min, coords: [[A[1], A[0]], [B[1], B[0]]], label: 'Ride (schematic line)', schematic: true }] });
      out.push({ id: 'transit', label: 'RTC bus to the airport', min: null, walkM: null, wait: null, transfers: null, cost: { total: null, known: false, how: 'Not modelled in this prototype: check rtcsnv.com for airport routes.' }, reasons: [], warn: ['Not modelled: no times or fares shown rather than guessed'], feasible: true, legs: [] });
      if (s.ctx.luggage) out[0].reasons.push('With a big suitcase, door to door beats a transfer');
      return out;
    }
    if (toId === 'sunnyvale' && (fromId === 'sfo' || fromId === 'sfo-bart')) {
      const m = metres(A, B) * 1.3;
      out.push({ id: 'rail', label: T.services.bayRail.name, min: null, walkM: 400, wait: null, transfers: s.ctx.luggage ? 2 : 1, cost: { total: null, known: false, how: 'Fares depend on Clipper and stations: check bart.gov and caltrain.com.' }, reasons: [T.services.bayRail.note], warn: [T.services.bayRail.minutesWhy].concat(s.ctx.luggage ? ['Two level changes with a big suitcase'] : []), feasible: true,
        legs: [{ mode: 'rail', m: metres(P['sfo-bart'].ll, P.millbrae.ll), min: null, coords: [[P['sfo-bart'].ll[1], P['sfo-bart'].ll[0]], [P.millbrae.ll[1], P.millbrae.ll[0]]], label: 'BART to Millbrae (schematic)', schematic: true },
          { mode: 'rail', m: metres(P.millbrae.ll, B), min: null, coords: [[P.millbrae.ll[1], P.millbrae.ll[0]], [B[1], B[0]]], label: 'Caltrain to Sunnyvale (schematic)', schematic: true }] });
      out.push({ id: 'rideshare', label: 'Rideshare or taxi', min: Math.round(8 + m / 900 * 1), walkM: 150, wait: 8, transfers: 0, cost: rideCost(s, 'rideshare', at), reasons: ['Door to door', 'Time is a rough estimate: Bay Area traffic varies by hour'], warn: [], feasible: true,
        legs: [{ mode: 'car', m, min: m / 900, coords: [[A[1], A[0]], [B[1], B[0]]], label: 'Ride (schematic line)', schematic: true }] });
      if (s.ctx.luggage) out[1].reasons.unshift('With a big suitcase, door to door avoids two level changes');
      return out;
    }
    const min = driveMin(A, B);
    out.push({ id: 'drive', label: 'Drive', min: Math.round(min), walkM: 0, wait: 0, transfers: 0, cost: { total: null, known: false, how: 'Fuel not estimated' }, reasons: [T.services.drive.note], warn: [], feasible: true, legs: [{ mode: 'car', m: metres(A, B), min, coords: [[A[1], A[0]], [B[1], B[0]]], label: 'Drive (schematic line)', schematic: true }] });
    return out;
  }
  // Best option to get somewhere, honouring the mode and settings.
  function travel(s, fromId, toId, at) {
    if (fromId === toId) return { id: 'here', label: 'You are here', min: 0, walkM: 0, cost: { total: 0, known: true }, legs: [], reasons: [], warn: [], feasible: true };
    const opts = transportOptions(s, fromId, toId, at);
    return opts.find(o => o.feasible && o.min != null) || opts[0];
  }

  // ================================================================ commitments and the timeline
  const activeCommitments = s => s.commitments.filter(c => c.status !== 'cancelled').sort((a, b) => a.at - b.at);
  function nextFixed(s, after = s.clock) { return activeCommitments(s).find(c => c.at > after && c.fixed); }
  // Walk the plan forward from now: arrive, stay, leave; then the next commitment.
  function schedule(s, plan = s.plan) {
    let t = s.clock, at = s.loc, total = { min: 0, walkM: 0, cost: 0, unknownCost: false };
    const items = [];
    for (const stop of plan) {
      const tr = travel(s, at, stop.place, t);
      const fx = pulseEffects(s, stop.place);
      const arrive = t + tr.min, dwell = (stop.dwell ?? P[stop.place].dwell ?? 20) + fx.wait;
      items.push({ type: 'stop', place: stop.place, arrive, leave: arrive + dwell, dwell, wait: fx.wait, via: tr, fx });
      total.min += tr.min + dwell; total.walkM += tr.walkM || 0;
      if (tr.cost.total == null) total.unknownCost = true; else total.cost += tr.cost.total;
      t = arrive + dwell; at = stop.place;
    }
    const c = nextFixed(s);
    let commit = null;
    if (c) {
      const tr = travel(s, at, c.place, t), target = c.at - c.buffer;
      const arrive = t + tr.min, latestLeave = target - tr.min;
      commit = { c, via: tr, arrive, target, latestLeave, slack: target - arrive, status: target - arrive < 0 ? 'risk' : target - arrive < 10 ? 'tight' : 'ok' };
      total.walkM += tr.walkM || 0;
      if (tr.cost.total == null) total.unknownCost = true; else total.cost += tr.cost.total;
    }
    return { items, commit, total, end: t, endAt: at };
  }
  // Arrival at a later commitment, through the plan and any fixed commitments on the way. A meal
  // between them is not a fixed length: it gets the time left once the walk onward is reserved,
  // down to MEAL_MIN (a planning assumption), and the answer says how long that leaves at the table.
  const MEAL_MIN = 45;
  function reachBy(s, plan, between, c, margin = 0) {
    let t = s.clock, at = s.loc;
    for (const x of plan) { const tr = travel(s, at, x.place, t); t += tr.min + (x.dwell ?? P[x.place].dwell ?? 20) + pulseEffects(s, x.place).wait; at = x.place; }
    const stops = [];
    for (const x of between) {
      const tr = travel(s, at, x.place, t), arrive = t + tr.min;
      stops.push({ c: x, arrive, late: Math.max(0, arrive - (x.at - x.buffer)), start: Math.max(arrive, x.at) });
      t = Math.max(arrive, x.at) + (P[x.place].dwell ?? 60); at = x.place;
    }
    const via = travel(s, at, c.place, t), target = c.at - c.buffer;
    if (stops.length) {
      const last = stops[stops.length - 1], usual = P[last.c.place].dwell ?? 60;
      last.table = Math.min(usual, Math.max(MEAL_MIN, target - via.min - margin - last.start));
      t = last.start + last.table; last.leaveBy = t;
    }
    const arrive = t + via.min;
    return { arrive, target, slack: target - arrive, via, from: at, leave: t, stops };
  }
  // Inserting a stop: where it goes, and what it does to time, cost, walking and commitments.
  function impact(s, placeId) {
    const before = schedule(s);
    let best = null;
    for (let i = 0; i <= s.plan.length; i++) {
      const plan = s.plan.slice(0, i).concat([{ place: placeId }], s.plan.slice(i));
      const after = schedule(s, plan);
      const key = (after.commit ? -after.commit.slack : 0) + after.total.walkM / 100;
      if (!best || key < best.key) best = { key, plan, after };
    }
    const a = best.after;
    return {
      plan: best.plan, before, after: a,
      delta: { min: a.total.min - before.total.min, walkM: a.total.walkM - before.total.walkM, cost: round(a.total.cost - before.total.cost, 2), unknownCost: a.total.unknownCost },
      feasible: !a.commit || a.commit.slack >= 0,
    };
  }

  // ================================================================ recommendation
  const TAG_WORDS = {
    coffee: /\b(coffee|espresso|latte|cappuccino|caf[eé])\b/, dessert: /\b(dessert|sweet|mousse|gelato|ice cream|pastr|chocolate|cake)\w*/,
    food: /\b(dinner|lunch|eat|food|hungry|restaurant|meal|brunch)\b/, architecture: /\b(architect\w*|building|design|statue)/,
    music: /\b(music|band|song|sing\w*|concert|live music)\b/, gardens: /\b(garden|flowers?|conservatory|botanical|plants?)\b/,
    art: /\b(art|sculpture|gallery|museum|painting)\b/, quiet: /\b(quiet|calm|peaceful|rest|sit down|relax)\b/,
    photo: /\b(photo|picture|instagram|view)\b/, shopping: /\b(shop|shopping|mall)\b/, pharmacy: /\b(cvs|pharmacy|drugstore|medicine)\b/,
    trains: /\btrains?\b/, show: /\b(show|performance)\b/,
  };
  function experiencesAt(placeId) { return EXPS.filter(e => e.place === placeId); }
  // Dish-level quality: a Bayesian average of review stars (prior 3.5, weight 2), with the
  // author's own experience counted as a verified 5. 0.5 when we know nothing.
  function quality(placeId, s) {
    const xs = experiencesAt(placeId);
    let sum = 0, n = 0;
    for (const e of xs) {
      if (e.src === 'author') { sum += 5; n += 1; }
      for (const r of e.reviews || []) { const w = r.verified ? 1 : 0.4; sum += r.stars * w; n += w; }
    }
    for (const r of (s ? s.myReports : []).filter(r => r.place === placeId && r.stars)) { sum += r.stars; n += 1; }
    if (!n) return { q: 0.5, n: 0, avg: null };
    const avg = (sum + 3.5 * 2) / (n + 2);
    return { q: clamp((avg - 3) / 2, 0, 1), n: round(n, 1), avg: round(sum / n, 1) };
  }
  const CURIOUS_KINDS = new Set(['cafe', 'food', 'sight', 'garden', 'show', 'museum', 'art', 'mall', 'street', 'restaurant', 'hotel', 'landmark']);
  function recommend(s, q = {}) {
    const mode = MODES[s.mode], w = Object.assign({}, s.weights);
    for (const [k, v] of Object.entries(mode.w || {})) w[k] = (w[k] || 0) * v;
    if (q.quality) w.quality *= 2.5;
    const tags = q.tags || [];
    const steps = [];
    let cands = PLACES.filter(p => isStrip(p) && CURIOUS_KINDS.has(p.kind) && p.tags && p.tags.length && p.id !== s.loc);
    if (tags.length) cands = cands.filter(p => p.tags.some(t => tags.includes(t)) || (tags.includes('free') && p.free));
    else cands = cands.filter(p => p.kind !== 'hotel' || p.tags.includes('architecture'));
    if (q.surprise) cands = cands.filter(p => !p.tags.every(t => t === 'hotel'));
    steps.push({ stage: 'Candidates', detail: `${cands.length} places on the Strip ${tags.length ? `tagged ${tags.join(' or ')}` : 'with something to experience'}` });
    const excluded = [], kept = [];
    const c = nextFixed(s);
    for (const p of cands) {
      const why = hardConstraint(s, p, q, c);
      if (why) excluded.push({ place: p.id, why }); else kept.push(p);
    }
    steps.push({ stage: 'Constraints', detail: `${excluded.length} excluded before scoring (visited, rejected, closed, out of time, too far, over budget)` });
    // A market and the café inside it are one stop: keep the more specific one.
    const ids = new Set(kept.map(p => p.id));
    const kept2 = kept.filter(p => !PLACES.some(c => c.parent === p.id && ids.has(c.id) && c.tags.some(t => tags.includes(t))));
    const ranked = kept2.map(p => scorePlace(s, p, tags, w, q)).sort((a, b) => b.score - a.score);
    const top = q.limit ? ranked.slice(0, q.limit) : ranked;
    steps.push({ stage: 'Ranking', detail: top.slice(0, 3).map(r => `${P[r.place].name} ${round(r.score * 100)}`).join(' · ') || 'nothing survived the constraints' });
    return { ranked: top, excluded, weights: w, steps };
  }
  function hardConstraint(s, p, q, c) {
    if (s.visited.includes(p.id)) {
      // A place you have been to can still offer something new: the mousse at the café where
      // you had coffee. Without such an experience it is out.
      const fresh = experiencesAt(p.id).some(e => !s.experienced.includes(e.id) && e.tags.some(t => (q.tags || []).includes(t)));
      if (!fresh) return 'Already visited';
    }
    if (s.rejected.places.includes(p.id)) return 'You turned this down';
    if (p.chain && s.rejected.chains.includes(p.chain)) return `You asked for no ${p.chain}`;
    if (p.tags.some(t => s.rejected.tags.includes(t))) return 'A kind of place you said no to';
    const fx = pulseEffects(s, p.id);
    if (fx.closed || s.sim.closed.includes(p.id)) return 'Reported closed (simulated event)';
    if (s.prefs.stepFree && fx.stepFreeOut) return 'Lift out of service and you need step-free (simulated event)';
    if (s.mode === 'navigate' && !q.forced) return 'Navigate mode: no suggestions';
    const tr = travel(s, s.loc, p.id, s.clock);
    if (!tr.feasible) return `Too far for your walking setting and no better option`;
    if (s.prefs.preferFree && s.prefs.budget <= 0 && p.paid) return 'Ticketed, and your budget is $0';
    const spent = s.spend.reduce((t, x) => t + x.amount, 0);
    if (tr.cost.total != null && tr.cost.total > s.prefs.budget - spent) return `Getting there (${money(tr.cost.total)}) is over your remaining budget`;
    // Diet and allergies: only what the experiences state. Unknown is not "safe".
    const dishes = experiencesAt(p.id).filter(e => e.kind === 'dish' && e.diet);
    if (dishes.length && (p.tags.includes('food') || p.tags.includes('dessert'))) {
      if (s.prefs.veg && !dishes.some(e => e.diet.veg)) return 'No vegetarian dish we hold data for';
      const al = s.prefs.allergies || [];
      if (al.length && dishes.every(e => al.some(a => (e.diet.contains || []).includes(a === 'peanut' ? 'nut' : a)))) return `Every dish we hold contains ${al.join(' or ')}`;
    }
    const DETOUR_MIN = { none: 10, some: 45, lots: Infinity };
    if (c) {
      const im = impact(s, p.id);
      q._impact = q._impact || {}; q._impact[p.id] = im;
      if (!im.feasible) return `Would put ${c.title} at risk: you would reach ${P[c.place].name} at ${fmtTime(im.after.commit.arrive)}, after your ${fmtTime(im.after.commit.target)} target`;
      const extra = im.delta.min - (p.dwell || 0);
      if (!q.forced && extra > DETOUR_MIN[s.prefs.detour || 'some']) return `A ${Math.round(extra)}-minute detour is more than your detour setting allows`;
    } else {
      const within = q.within || s.prefs.timeMin;
      const back = tr.min * 2 + (p.dwell || 20);
      if (within && back > within) return `Does not fit in ${fmtDur(within)} there and back (${fmtDur(back)})`;
    }
    return null;
  }
  const c0 = s => nextFixed(s);
  function scorePlace(s, p, tags, w, q) {
    const tr = travel(s, s.loc, p.id, s.clock), fx = pulseEffects(s, p.id), ql = quality(p.id, s);
    const interest = p.tags.reduce((m, t) => Math.max(m, s.prefs.interests[t] || 0), 0);
    const relevance = tags.length ? (p.tags.some(t => tags.includes(t)) ? 0.7 + 0.3 * interest : 0.3) : interest;
    const seenTags = new Set(s.visited.flatMap(id => (P[id] && P[id].tags) || []));
    const fresh = p.tags.filter(t => !seenTags.has(t)).length / p.tags.length;
    const familiar = p.chain ? 1 : 0.3;
    const novelty = s.prefs.novelty * (0.5 * fresh + 0.5 * (p.chain ? 0 : 1)) + (1 - s.prefs.novelty) * familiar;
    const novelty2 = s.mode === 'surprise' ? 0.5 * novelty + 0.5 * (1 - interest) : novelty;
    const costN = tr.cost.total == null ? 0.4 : 1 - clamp(tr.cost.total / 20, 0, 1);
    const costScore = costN * (p.paid ? 0.5 : p.free ? 1 : 0.8);
    // With a commitment ahead, effort is the DETOUR: extra walking and minutes versus going
    // straight there. Without one, it is the trip from here.
    const im = q._impact && q._impact[p.id];
    const effWalk = im ? Math.max(0, im.delta.walkM) : (tr.walkM || 0), effMin = im ? Math.max(0, im.delta.min - (p.dwell || 0)) : tr.min;
    const effort = 1 - 0.6 * clamp(effWalk / WALK_MAX[s.prefs.walk], 0, 1) - 0.4 * clamp(effMin / 45, 0, 1) - (s.mode === 'slow' && fx.crowd === 'busy' ? 0.3 : 0);
    let timely = 0.5 + (fx.timely ? 0.4 : 0) - (fx.wait ? clamp(fx.wait / 40, 0, 0.4) : 0) - (fx.crowd === 'busy' ? 0.2 : 0);
    if (s.mode === 'slow' && p.tags.includes('quiet')) timely += 0.2;
    const confidence = (p.prec === 'osm' ? 0.9 : 0.6) + (ql.n ? 0.1 : 0);
    const parts = { relevance, quality: ql.q, novelty: novelty2, cost: costScore, effort, timeliness: clamp(timely, 0, 1), confidence };
    const sumW = Object.values(w).reduce((a, b) => a + b, 0);
    const score = Object.entries(parts).reduce((t, [k, v]) => t + v * (w[k] || 0), 0) / sumW;
    const reasons = [];
    if (ql.n && ql.q > 0.6) reasons.push(`Dish-level reviews average ${ql.avg}★ (${experiencesAt(p.id).some(e => e.src === 'author') ? 'includes the author\'s own visit' : 'simulated samples'})`);
    if (tags.length && p.tags.some(t => tags.includes(t))) reasons.push(`Matches “${p.tags.filter(t => tags.includes(t)).join(', ')}”`);
    if (p.free) reasons.push('Free');
    if (!p.chain && p.kind === 'cafe') reasons.push('Independent or distinctive, not a chain');
    if (fx.timely) reasons.push('Something is happening there now (simulated report)');
    if (fx.wait) reasons.push(`Queue about ${fx.wait} min (report)`);
    if (fx.crowd === 'busy') reasons.push('Reported busy (simulated report)');
    if (im && im.delta.walkM < 300) reasons.push(`On your way to ${P[c0(s).place].name}`);
    reasons.push(`${tr.label}: ${tr.min} min${tr.walkM ? `, ${tr.walkM} m on foot` : ''}, ${tr.cost.total == null ? 'cost unknown' : money(tr.cost.total)} for ${s.prefs.party === 1 ? 'you' : 'the ' + s.prefs.party + ' of you'}`);
    return { place: p.id, score: round(score, 4), parts, via: tr, quality: ql, fx, reasons };
  }

  // ================================================================ intent
  const NUM = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, just: 1 };
  const ALIASES = [
    [/\blinq\b/, 'linq'], [/gilley/, 'gilleys'], [/\bcvs\b/, 'cvs-paris'], [/lavazza/, 'caffe-lavazza'], [/eataly/, 'eataly'], [/\bmousse\b/, 'caffe-lavazza'],
    [/amalfi/, 'amalfi'], [/\bbread|ricotta/, 'amalfi'], [/conservatory|botanical/, 'conservatory'], [/fountains?/, 'fountains'],
    [/forum shops?/, 'forum-shops'], [/caesars?/, 'caesars'], [/bellagio/, 'bellagio'], [/venetian expo|\bexpo\b|conference/, 'venetian-expo'],
    [/venetian/, 'venetian'], [/buddy v/, 'buddy-v'], [/myst[eè]re|theat(re|er)/, 'mystere'], [/treasure island|\bti\b/, 'ti'],
    [/new york|nyny/, 'nyny'], [/park mgm/, 'park-mgm'], [/excalibur|hotel|room/, 'excalibur'], [/bliss dance|sculpture/, 'bliss-dance'],
    [/starbucks/, 'starbucks-excalibur'], [/airport|\blas\b/, 'las'], [/\bsfo\b/, 'sfo'], [/sunnyvale|home/, 'sunnyvale'],
    [/tehachapi/, 'tehachapi'], [/mojave/, 'mojave'], [/seven magic|magic mountains/, 'seven-magic'], [/high roller/, 'high-roller'],
    [/st\.? mark/, 'st-marks'], [/eiffel|paris/, 'eiffel'],
  ];
  function findPlace(t) { for (const [re, id] of ALIASES) if (re.test(t)) return id; return null; }
  function tagsIn(t) { return Object.entries(TAG_WORDS).filter(([, re]) => re.test(t)).map(([k]) => k); }
  function num(t) { const m = t.match(/\b(\d+|one|two|three|four|five|six)\b/); return m ? (NUM[m[1]] || +m[1]) : null; }
  function money$(t) { const m = t.match(/\$\s?(\d+(?:\.\d+)?)/) || t.match(/(\d+(?:\.\d+)?)\s*(dollars|usd)/); return m ? +m[1] : null; }
  function clock$(t) {
    const m = t.match(/\b(\d{1,2})(?::(\d\d))?\s*(am|pm)\b/) || t.match(/\bat (\d{1,2})(?::(\d\d))?\b/);
    if (!m) return null;
    let h = +m[1]; const mm = +(m[2] || 0);
    if (m[3] === 'pm' && h < 12) h += 12; if (m[3] === 'am' && h === 12) h = 0;
    if (!m[3] && h < 8) h += 12;
    return h * 60 + mm;
  }
  // Ordered rules: the first match wins. Each returns { kind, ...slots }.
  const RULES = [
    [/^(help|what can you do|\?)$/, () => ({ kind: 'help' })],
    [/^(the train is fine|nothing|never mind|nevermind)$/, () => ({ kind: 'noop' })],
    [/\b(book|reserve a table|buy (the )?tickets?|pay for|order (food )?for me|call (them|the restaurant))\b/, () => ({ kind: 'unsupported', what: 'act' })],
    [/\b(weather|temperature|rain)\b/, () => ({ kind: 'unsupported', what: 'weather' })],
    [/\b(summary|wrap.?up the trip|trip summary|show my trip)\b/, () => ({ kind: 'summary' })],
    [/what (did|have) you learn(ed)?|what do you know about me/, () => ({ kind: 'learned' })],
    [/^(remember (that|it|this)|yes,? remember)/, () => ({ kind: 'approve-learn' })],
    [/^(just for (this|the) (session|trip)|only (for )?this (session|trip))/, () => ({ kind: 'session-learn' })],
    [/^forget (that|it|this)|^don'?t remember/, () => ({ kind: 'forget-learn' })],
    [/remember (i|that i) (like|prefer|want) (.+)/, (t, m) => ({ kind: 'remember-note', note: m[3] })],
    [/\b(rate|rated|give)\b.*\b([1-5])\b/, (t, m) => ({ kind: 'rate', stars: +m[2], place: findPlace(t), share: /\bshare\b/.test(t) && !/private|don'?t share/.test(t) })],
    [/^share my (dish )?reviews?/, () => ({ kind: 'share-all' })],
    [/keep everything private|private session/, () => ({ kind: 'private' })],
    [/(rideshare|uber|lyft|taxi).*(quote|is|costs?|for)\s*\$?\d+|quote is \$?\d+/, t => ({ kind: 'quote', amount: money$(t) || num(t) })],
    [/\b(bought|have|got|buy|buying|we'?ll get)\b.*\b(24|twenty.?four)[- ]?(h|hour)/, t => ({ kind: 'pass', fare: 'rtc-24h', count: /all three|three|3\b/.test(t) ? 3 : /both|two|2\b/.test(t) ? 2 : null })],
    [/\b(two|2)[- ]hour passes?\b/, t => ({ kind: 'pass', fare: 'rtc-2h', count: null })],
    [/\bwe are (\d|one|two|three|four|five)\b|party of (\d+)|(\d|two|three|four) of us|^just me$|travel(l)?ing alone/, t => ({ kind: 'party', n: /just me|alone/.test(t) ? 1 : num(t) })],
    [/(feet hurt|tired|less walking|can'?t walk|not much walking|easy pace|big suitcase|heavy (bag|luggage))/, t => ({ kind: 'walk', level: 'low', luggage: /suitcase|luggage|bag/.test(t) })],
    [/(walking is fine|walk more|love walking|happy to walk|just a backpack)/, t => ({ kind: 'walk', level: /more|love/.test(t) ? 'high' : 'normal' })],
    [/^(yes,? )?step.?free|wheelchair|no stairs|stroller/, () => ({ kind: 'stepfree', on: true })],
    [/\b(vegetarian|veggie|vegan)\b/, () => ({ kind: 'diet', veg: true })],
    [/(nut|peanut|gluten|dairy|shellfish|egg) allerg|allergic to (\w+)/, (t, m) => ({ kind: 'allergy', what: (t.match(/(nut|peanut|gluten|dairy|shellfish|egg)/) || [, m[2]])[1] })],
    [/remind me|add .* to (the )?check.?in|check.?in questions|ask about nuts/, t => ({ kind: 'defer', what: t })],
    [/\b(booking|reservation) (is )?confirmed\b|i checked/, () => ({ kind: 'verify-booking' })],
    [/reheat|microwave|leftovers?/, () => ({ kind: 'reheat' })],
    [/^(keep all|keep (all )?the stops)/, () => ({ kind: 'road-keep-all' })],
    [/^(just drive|skip all|no stops)/, () => ({ kind: 'road-skip-all' })],
    [/which (one|stop) is worth/, () => ({ kind: 'road-worth' })],
    [/\b(skip|remove|drop) (tehachapi|mojave|seven magic|magic mountains)/, t => ({ kind: 'road-skip', place: findPlace(t) })],
    [/^keep (tehachapi|mojave|seven magic)/, t => ({ kind: 'road-keep', place: findPlace(t), interest: /trains/.test(t) ? 'trains' : null })],
    [/protect (the )?(\d+ ?pm )?arrival|protect/, () => ({ kind: 'protect' })],
    [/arrival is flexible|flexible/, () => ({ kind: 'flexible' })],
    [/(where am i|i'?m lost|not sure where)/, () => ({ kind: 'where' })],
    [/\b(i'?m|i am|we'?re) (at|near|by|outside) (.+)/, t => ({ kind: 'locate', place: findPlace(t) })],
    [/(where do i board|where exactly|boarding point|which stop)/, () => ({ kind: 'boarding' })],
    [/which entrance|what entrance/, () => ({ kind: 'entrance' })],
    [/how far|how long (will it|does it) take|distance/, () => ({ kind: 'distance' })],
    [/less crowded|busy|crowded|queue|line long/, () => ({ kind: 'crowd' })],
    [/\b(will|can|do|would) (i|we) (still )?(make|catch|get to) (it|my|the|our)\b|still make (it|my|the)|in time for (my|the|our)|miss (my|the|our) (show|flight|session|dinner)/, t => ({ kind: 'make-it', what: /show|myst/.test(t) ? 'show' : /flight|plane/.test(t) ? 'flight' : /session|keynote/.test(t) ? 'session' : /dinner|reservation/.test(t) ? 'reservation' : null })],
    [/when should (we|i) (leave|go|finish)|wrap up|end dinner/, () => ({ kind: 'when-leave' })],
    [/recalculate|re.?plan/, () => ({ kind: 'recalc' })],
    [/compare parking|parking/, () => ({ kind: 'parking' })],
    [/badge/, t => ({ kind: /already have/.test(t) ? 'noop' : 'add-commit', what: 'badge', at: clock$(t) })],
    [/prioriti[sz]e (.+)/, (t, m) => ({ kind: 'prioritize', what: m[1] })],
    [/add (a )?(dinner )?reservation|reservation at/, t => ({ kind: 'add-commit', what: 'dinner', place: findPlace(t) || 'buddy-v', at: clock$(t) })],
    [/cancel (the )?(dinner|reservation)/, () => ({ kind: 'cancel-commit', what: 'dinner' })],
    [/^no reservation/, () => ({ kind: 'noop' })],
    [/\b(compare|options|ways? (to get|back|to)|how (do|can) (i|we) get|get to|take me to|directions?)\b/, t => ({ kind: 'route', place: findPlace(t.replace(/^.*?(to|back to)\s/, '')) || findPlace(t) })],
    [/when is paid better|is paid better|why not walk|cheapest/, () => ({ kind: 'paid-better' })],
    [/use the (free )?tram/, () => ({ kind: 'route', place: null, prefer: 'aria' })],
    [/\b(monorail)\b/, t => ({ kind: 'route', place: findPlace(t), prefer: 'monorail' })],
    [/^(just walk|let'?s walk|walk (it|instead))/, () => ({ kind: 'choose-mode', mode: 'walk' })],
    [/^(rideshare|uber|lyft|taxi|take a (taxi|rideshare))$/, () => ({ kind: 'choose-mode', mode: 'rideshare' })],
    [/^(keep the bus)/, () => ({ kind: 'choose-mode', mode: 'deuce' })],
    [/what now|what should (i|we) do/, () => ({ kind: 'what-now' })],
    [/^(no starbucks|not starbucks|no chains?|not a chain|something distinctive)|no starbucks|\bnot (another|a) chain\b|\bno chains\b/, () => ({ kind: 'reject-chain', chain: 'Starbucks' })],
    [/starbucks is fine/, () => ({ kind: 'accept-chain' })],
    [/(already|been to|visited|did|saw|done) (the )?(.+)/, t => ({ kind: 'visited', place: findPlace(t) })],
    [/^(add|include) (the )?(.+?)( stop)?$/, t => ({ kind: 'add', place: findPlace(t) })],
    [/order the bread|order it/, () => ({ kind: 'order', exp: 'bread-ricotta' })],
    [/show (me )?(the )?reviews?( for the (\w+))?|reviews/, t => ({ kind: 'reviews', place: findPlace(t) })],
    [/^why\b|explain|why this/, () => ({ kind: 'why' })],
    [/worth (the )?detour|is it worth/, () => ({ kind: 'worth' })],
    [/^(yes|yep|ok|okay|sure|do it|accept|sounds good|let'?s go|go ahead|yes,? go)\b/, () => ({ kind: 'accept' })],
    [/^(no|nope|nah|not now|decline|keep my plan|no thanks|skip)\b/, () => ({ kind: 'decline' })],
    [/^(later|maybe later|after the show)\b/, () => ({ kind: 'defer-proposal' })],
    [/something else|another (one|option)|other one/, () => ({ kind: 'another' })],
    [/do not disturb|don'?t disturb|quiet mode|stop suggesting/, () => ({ kind: 'mode', mode: 'dnd' })],
    [/surprise me|anything|something interesting|don'?t know what|whatever|surprise/, t => ({ kind: 'find', surprise: true, tags: tagsIn(t), within: /(\d+|two|three) hours?/.test(t) ? (num(t) || 2) * 60 : null })],
    [/somewhere quiet|quiet place|need to rest/, () => ({ kind: 'find', tags: ['quiet', 'gardens'] })],
    [/\bsomething free|free things?\b/, () => ({ kind: 'find', tags: ['free'] })],
    [/^(the )?[a-z'’ .-]{3,30}$/, t => (t.split(' ').length <= 3 && findPlace(t) ? { kind: 'add', place: findPlace(t) } : null)],
    [/^(architecture|music|gardens?|art|coffee)$/, t => ({ kind: 'find', tags: tagsIn(t), plan: true })],
    [/./, t => (tagsIn(t).length ? { kind: 'find', tags: tagsIn(t), quick: /quick|nearby|closest/.test(t), quality: /exceptional|best|great|excellent|amazing|really good|special/.test(t) } : null)],
    [/networking/, () => ({ kind: 'noop', note: 'networking' })],
    [/^(nothing|never mind|nevermind|the train is fine|no$)/, () => ({ kind: 'noop' })],
  ];
  function parse(text) {
    const t = String(text || '').toLowerCase().replace(/[’']/g, "'").replace(/\s+/g, ' ').trim();
    if (!t) return { kind: 'empty', text: t };
    for (const [re, fn] of RULES) {
      const m = t.match(re);
      if (m) { const r = fn(t, m); if (r) return Object.assign({ text: t, rule: String(re).slice(0, 60) }, r); }
    }
    return { kind: 'unknown', text: t };
  }

  // ================================================================ the conversation
  function reply(s, text, extra = {}) {
    s.convo.push(Object.assign({ who: 'map', text, at: s.clock }, extra));
    return s;
  }
  function learn(s, kind, value, text) {
    if (s.learned.some(l => l.kind === kind && l.value === value)) return null;
    const l = { id: 'l' + (s.learned.length + 1), kind, value, text, approved: false, at: s.clock };
    s.learned.push(l); s.ctx.lastLearn = l.id;
    return l;
  }
  function setProposal(s, placeId, why) {
    const im = impact(s, placeId), p = P[placeId];
    s.proposal = { place: placeId, plan: im.plan, delta: im.delta, feasible: im.feasible, commit: im.after.commit, why: why || '', at: s.clock };
    s.focus = placeId; s.ctx.lastPlace = placeId;
    return s.proposal;
  }
  // A report that slows a planned stop may make a similar place the better choice. Proposed, never applied.
  function swapFor(s, from) {
    if (!s.plan.some(x => x.place === from) || pulseEffects(s, from).wait < 15) return null;
    const tags = (P[from].tags || []).filter(t => t !== 'hotel');
    const before = schedule(s), rec = recommend(s, { tags });
    const near = id => metres(P[id].ll, P[from].ll);
    for (const r of rec.ranked.slice().sort((a, b) => near(a.place) - near(b.place))) {
      if (r.place === from || s.plan.some(x => x.place === r.place) || pulseEffects(s, r.place).wait) continue;
      const plan = s.plan.map(x => x.place === from ? { place: r.place } : x), after = schedule(s, plan);
      if (after.commit && before.commit && after.commit.slack <= before.commit.slack) continue;
      if (after.commit && after.commit.slack < 0) continue;
      s.proposal = { kind: 'swap', place: r.place, from, plan, after, commit: after.commit, feasible: true, why: 'no queue reported there', at: s.clock,
        delta: { min: after.total.min - before.total.min, walkM: after.total.walkM - before.total.walkM, cost: round(after.total.cost - before.total.cost, 2), unknownCost: after.total.unknownCost } };
      s.focus = r.place;
      reply(s, `Instead of ${P[from].name}: ${P[r.place].name}, with no queue reported.${after.commit ? ` ${after.commit.c.title}: ${after.commit.slack} min to spare instead of ${before.commit ? before.commit.slack : '?'}.` : ''} Swap them? Your plan stays as it is until you say yes.`, { proposal: true, opts: ['Yes, swap', 'Keep my plan', 'Will I still make my 9 PM show?'] });
      return s.proposal;
    }
    return null;
  }
  function proposalText(s) {
    const pr = s.proposal; if (!pr) return 'Nothing is waiting for your approval.';
    const p = P[pr.place], d = pr.delta, c = pr.commit;
    let t = `Proposed: add ${p.name}. +${fmtDur(d.min)}, +${d.walkM > 0 ? d.walkM : 0} m on foot, ${d.unknownCost ? 'cost partly unknown' : '+' + money(d.cost) + ' extra'}.`;
    if (c) t += ` ${c.c.title}: you would reach ${P[c.c.place].name} at ${fmtTime(c.arrive)} (target ${fmtTime(c.target)}, ${c.slack >= 0 ? c.slack + ' min to spare' : -c.slack + ' min late'}).`;
    return t + ' May I add it?';
  }
  function trace(s, req, intent, ctx, rec, proposed, approval, updated) {
    const tr = { request: req, intent: intent ? `${intent.kind}${intent.tags && intent.tags.length ? ' · ' + intent.tags.join(', ') : ''}${intent.place ? ' · ' + intent.place : ''}` : '—',
      rule: intent && intent.rule, context: ctx, candidates: rec ? rec.steps.find(x => x.stage === 'Candidates').detail : '—',
      constraints: rec ? rec.excluded.slice(0, 8).map(e => `${P[e.place].name}: ${e.why}`) : [], ranking: rec ? rec.ranked.slice(0, 5).map(r => ({ place: P[r.place].name, score: round(r.score * 100), parts: Object.fromEntries(Object.entries(r.parts).map(([k, v]) => [k, round(v * 100)])) })) : [],
      weights: rec ? Object.fromEntries(Object.entries(rec.weights).map(([k, v]) => [k, round(v, 2)])) : null,
      proposed: proposed || '—', approval: approval || '—', updated: updated || '—', at: s.clock };
    s.trace = tr; s.traces.unshift(tr); s.traces = s.traces.slice(0, 12);
  }
  function contextLine(s) {
    const c = nextFixed(s);
    return [`${fmtDay(s.clock)}`, `at ${P[s.loc] ? P[s.loc].name : s.loc}`, `party ${s.prefs.party}`, `mode ${MODES[s.mode].label}`, `walking ${s.prefs.walk}`, s.prefs.stepFree ? 'step-free' : null, s.prefs.veg ? 'vegetarian' : null, c ? `next: ${c.title} ${fmtTime(c.at)}` : null, s.visited.length ? `visited ${s.visited.length}` : null, s.rejected.chains.length ? `no ${s.rejected.chains.join(', ')}` : null].filter(Boolean).join(' · ');
  }

  // say(): one turn. The single entrance for guided replies, typed text and quick replies.
  function say(s0, text, opts = {}) {
    const s = clone(s0);
    s.convo.push({ who: 'you', text, at: s.clock });
    const it = opts.intent || parse(text);
    s.ctx.lastIntent = it.kind;
    const handler = H[it.kind] || H.unknown;
    const n0 = s.traces.length, t0 = s.traces[0];
    handler(s, it, text);
    if (s.traces.length === n0 && s.traces[0] === t0) trace(s, text, it, contextLine(s), null, s.proposal ? proposalText(s) : null, null, null);
    return s;
  }
  function showRecs(s, rec, it, lead) {
    s.ctx.lastRec = rec.ranked.slice(0, 5).map(r => r.place); s.ctx.lastTags = it.tags || [];
    if (!rec.ranked.length) {
      reply(s, `${lead ? lead + ' ' : ''}Nothing fits right now${rec.excluded.length ? ': ' + rec.excluded.slice(0, 3).map(e => `${P[e.place].name}: ${e.why.charAt(0).toLowerCase() + e.why.slice(1)}`).join('; ') : ''}.`, { recs: [], excluded: rec.excluded.slice(0, 6) });
      trace(s, it.text, it, contextLine(s), rec, null, null, 'No change');
      return;
    }
    const top = rec.ranked[0];
    s.focus = top.place; s.ctx.lastPlace = top.place;
    const lines = rec.ranked.slice(0, 3).map((r, i) => `${i + 1}. ${P[r.place].name} — ${r.reasons[0] || ''}`);
    reply(s, `${lead ? lead + '\n' : ''}${lines.join('\n')}`, { recs: rec.ranked.slice(0, 4), excluded: rec.excluded.slice(0, 6) });
    trace(s, it.text, it, contextLine(s), rec, null, null, 'Candidates shown on the map');
  }
  const ROAD = ['tehachapi', 'mojave', 'seven-magic'];
  // The road trip follows one corridor (CA-58 past Tehachapi and Mojave, then I-15 past Seven
  // Magic Mountains). A stop costs its detour off the corridor plus its dwell; the corridor itself
  // is driven either way. Both are planning assumptions, labelled.
  const CORRIDOR = ['sunnyvale', 'tehachapi', 'mojave', 'barstow', 'seven-magic', 'excalibur'];
  const BARSTOW = [34.8958, -117.0173];
  function roadPlan(s) {
    let t = s.clock, legs = [];
    for (let i = 1; i < CORRIDOR.length; i++) {
      const a = CORRIDOR[i - 1], b = CORRIDOR[i];
      const min = driveMin(a === 'barstow' ? BARSTOW : P[a].ll, b === 'barstow' ? BARSTOW : P[b].ll);
      t += min;
      if (P[b] && ROAD.includes(b)) {
        if (s.roadStops.includes(b)) { legs.push({ to: b, arrive: t, detour: P[b].detour, dwell: P[b].dwell }); t += P[b].detour + P[b].dwell; }
      }
    }
    return { legs, eta: t, stops: ROAD.filter(id => s.roadStops.includes(id)) };
  }
  function roadSummary(s) {
    const r = roadPlan(s), c = s.commitments.find(x => x.id === 'checkin');
    const late = c && r.eta > c.at;
    return `Arrive about ${fmtTime(r.eta)}${r.stops.length ? ` with ${r.stops.map(id => P[id].name.split(' (')[0]).join(', ')}` : ' with no stops'}${c ? (late ? ` — ${Math.round(r.eta - c.at)} min after your ${fmtTime(c.at)} target${c.fixed ? ' (protected)' : ''}` : `, before your ${fmtTime(c.at)} target`) : ''}. (Estimate: ${T.services.drive.note})`;
  }
  function roadWarn(s) {
    const r = roadPlan(s), c = s.commitments.find(x => x.id === 'checkin');
    if (!c || !c.fixed || r.eta <= c.at) return '';
    // which single removal saves the most and lands on time?
    const tries = r.stops.map(id => { const s2 = clone(s); s2.roadStops = s2.roadStops.filter(x => x !== id); return { id, eta: roadPlan(s2).eta }; }).sort((a, b) => a.eta - b.eta);
    const fix = tries.find(x => x.eta <= c.at) || tries[0];
    return fix ? ` To protect ${fmtTime(c.at)}: drop ${P[fix.id].name.split(' (')[0]} → ${fmtTime(fix.eta)}${fix.eta > c.at ? ' (still late; drop another)' : ''}. I will not drop it without asking.` : '';
  }
  // Handlers mutate the cloned state `s`.
  const H = {
    help(s) { reply(s, 'Ask for an experience (“exceptional coffee”, “something sweet”, “architecture”), a way somewhere (“how do I get to the Bellagio”), or tell me things (“we are 3”, “my feet hurt”, “I have a 24-hour bus pass”, “no Starbucks”). I propose; you approve.'); },
    empty() {},
    noop(s, it) { reply(s, it.note === 'networking' ? 'Noted. I will keep your 3:00 free for people, not places.' : 'Okay. Nothing changed.'); },
    unknown(s, it) {
      reply(s, `I did not understand “${it.text}”. This prototype uses a deterministic intent engine, not a language model, so it knows a fixed set of requests: experiences (coffee, dessert, food, architecture, music, gardens, art, quiet), getting somewhere, passes and party size, walking and step-free needs, diet, commitments, and approving or declining what I propose. Try “help”.`, { unsupported: true });
    },
    unsupported(s, it) {
      const why = it.what === 'weather' ? 'I have no weather data in this prototype, and I will not guess.' : 'I cannot book, buy or pay for anything: this prototype has no partner connections. In a product this would be an action you approve, through the venue\'s own system. I can add a reminder instead.';
      reply(s, why, { unsupported: true });
    },
    summary(s) { reply(s, 'Here is your trip so far.', { summary: true }); },
    learned(s) {
      const ls = s.learned.filter(l => l.approved || l.session);
      reply(s, ls.length ? 'What I learned: ' + ls.map(l => `${l.text}${l.approved ? ' (remembered)' : ' (this session only)'}`).join('; ') + '. Clear any of it in Settings → Memory.' : 'Nothing yet. I only keep what you approve.');
    },
    'approve-learn'(s) {
      const l = s.learned.find(x => x.id === s.ctx.lastLearn) || s.learned.slice().reverse().find(x => !x.approved);
      if (!l) return reply(s, 'There is nothing waiting to be remembered.');
      l.approved = true; l.session = false; s.stats.accepted++;
      reply(s, `Remembered: ${l.text}. ${s.private ? 'Private session: it will not be saved on this device.' : 'Saved on this device only; clear it any time.'}`, { effects: ['Preference saved'] });
    },
    'session-learn'(s) {
      const l = s.learned.find(x => x.id === s.ctx.lastLearn) || s.learned.slice().reverse().find(x => !x.approved);
      if (!l) return reply(s, 'Nothing to keep.');
      l.session = true; reply(s, `Kept for this session only: ${l.text}.`);
    },
    'forget-learn'(s) {
      const l = s.learned.find(x => x.id === s.ctx.lastLearn) || s.learned[s.learned.length - 1];
      if (!l) return reply(s, 'Nothing to forget.');
      s.learned = s.learned.filter(x => x !== l);
      if (l.kind === 'reject-chain') s.rejected.chains = s.rejected.chains.filter(c => c !== l.value);
      if (l.kind === 'interest') s.prefs.interests[l.value] = DEFAULT_PREFS.interests[l.value] ?? 0.5;
      reply(s, `Forgotten: ${l.text}.`, { effects: ['Preference removed'] });
    },
    'remember-note'(s, it) { const l = learn(s, 'note', it.note, `you like ${it.note}`); if (l) { l.approved = true; } reply(s, `Remembered: you like ${it.note}.`); },
    rate(s, it) {
      const place = it.place || s.ctx.lastPlace || s.focus;
      if (!place) return reply(s, 'Which place? Say “rate the mousse 5”.');
      const exp = EXPS.find(e => e.place === place && e.kind === 'dish') || EXPS.find(e => e.place === place);
      const r = { id: 'me' + (s.myReports.length + 1), place, kind: 'dish', src: 'you', at: s.clock, ttl: 0, stars: it.stars, exp: exp && exp.id, text: `${exp ? exp.name : P[place].name}: ${it.stars}★`, shared: !!it.share && !s.private, confirms: 0, denies: 0 };
      s.myReports.push(r);
      if (r.shared) s.reports.push(r);
      if (exp && !s.experienced.includes(exp.id)) s.experienced.push(exp.id);
      markVisited(s, place);
      const tag = ((exp && exp.tags) || P[place].tags || []).find(t => t === 'dessert' || t === 'food' || t === 'coffee');
      if (tag && it.stars >= 4) learn(s, 'interest', tag, tag === 'dessert' ? 'you love desserts made with care' : tag === 'food' ? 'you love simple Italian food done well' : 'you love distinctive coffee');
      reply(s, r.shared ? `Thanks. Your ${it.stars}★ is on the map at ${P[place].name}, labelled as yours and dated ${fmtDay(s.clock)}. It now counts in that dish's score.` : `Saved privately: ${it.stars}★. It shapes your suggestions but is not shared.${s.private ? ' (Private session: nothing is shared.)' : ''}`, { effects: [r.shared ? 'Contribution added to the map' : 'Private rating saved'] });
    },
    'share-all'(s) {
      if (s.private) return reply(s, 'This is a private session, so nothing is shared.');
      let n = 0; for (const r of s.myReports) if (!r.shared) { r.shared = true; s.reports.push(r); n++; }
      reply(s, n ? `Shared ${n} review${n > 1 ? 's' : ''}, labelled as yours.` : 'Nothing new to share: your ratings are already shared, or you have none.');
    },
    private(s) { s.private = true; reply(s, 'Private session: nothing you do now is saved or shared. Existing shared reviews stay until you remove them.', { effects: ['Private session on'] }); },
    quote(s, it) {
      s.quotes.rideshare = it.amount; reply(s, `Using your rideshare quote: ${money(it.amount)} per car. I will compare it as entered; I cannot check it.`, { effects: ['Rideshare quote set'] });
      if (s.dest) H.route(s, { kind: 'route', place: s.dest, text: it.text });
    },
    pass(s, it) {
      const n = it.count || s.prefs.party, f = FARE[it.fare];
      const prev = passValid(s, f.service, s.clock);
      s.passes.push({ fare: it.fare, count: n, from: s.clock });
      s.spend.push({ what: `${n} × ${f.product} (${T.services[f.service].name})`, amount: n * f.price, at: s.clock });
      s.decisions.push({ at: s.clock, text: `Bought ${n} × ${f.product}`, cost: n * f.price });
      reply(s, `${n} × ${f.product}: ${money(n * f.price)}, valid until ${fmtDay(s.clock + f.validMin)}. ${prev ? '' : 'Rides on the Deuce now cost you $0 extra while they last.'} Source: ${f.source} (checked ${f.checked}).`, { effects: ['Pass added', 'Incremental bus cost now $0'] });
      if (s.dest) H.route(s, { kind: 'route', place: s.dest, text: it.text, quiet: true });
    },
    party(s, it) {
      if (!it.n) return reply(s, 'How many of you? Say “we are 3”.');
      const was = s.prefs.party; s.prefs.party = it.n;
      if (was === it.n) return reply(s, it.n === 1 ? 'Still just you.' : `Still ${it.n} of you.`);
      reply(s, `Party size ${was} → ${it.n}. Every fare now counts ${it.n === 1 ? 'one person' : it.n + ' people'}.`, { effects: ['Fares recalculated'] });
      if (s.dest) H.route(s, { kind: 'route', place: s.dest, text: it.text, quiet: true });
    },
    walk(s, it) {
      s.prefs.walk = it.level; if (it.luggage) s.ctx.luggage = true;
      reply(s, it.level === 'low' ? `Less walking: anything over ${WALK_MAX.low} m on foot is now off the table unless there is no other way.${it.luggage ? ' Big suitcase noted.' : ''}` : 'Walking is fine. I will use your feet when they are the best option.', { effects: ['Walking tolerance: ' + it.level] });
      if (it.level === 'low') learn(s, 'walk', 'low', 'you prefer less walking');
      if (s.dest) H.route(s, { kind: 'route', place: s.dest, text: it.text, quiet: true });
      else if (s.ctx.lastTags && s.ctx.lastTags.length) showRecs(s, recommend(s, { tags: s.ctx.lastTags }), { text: it.text, kind: 'find', tags: s.ctx.lastTags }, 'Updated for less walking:');
    },
    stepfree(s, it) {
      s.prefs.stepFree = !!it.on;
      reply(s, 'Step-free: I avoid mapped steps and places with a reported lift outage. Resort interiors are not verified, and I will say so on each route.', { effects: ['Step-free routing on'] });
      if (s.dest) H.route(s, { kind: 'route', place: s.dest, text: it.text, quiet: true });
    },
    diet(s) {
      s.prefs.veg = true; learn(s, 'diet', 'veg', 'you eat vegetarian');
      const ok = EXPS.filter(e => e.kind === 'dish' && e.diet && e.diet.veg && P[e.place].tags.includes('food'));
      reply(s, `Vegetarian noted. Dishes I can vouch for nearby: ${ok.map(e => `${e.name} at ${P[e.place].name}`).join('; ')}. For anything else on the menu, I do not hold it: ask your server.`, { effects: ['Diet: vegetarian'] });
    },
    allergy(s, it) {
      s.prefs.allergies = Array.from(new Set(s.prefs.allergies.concat([it.what])));
      s.pending.push({ text: `Ask the server about ${it.what}s`, at: s.clock });
      reply(s, `${it.what[0].toUpperCase() + it.what.slice(1)} allergy noted. I hold no verified allergen data for any restaurant here, so I will not say a dish is safe. I added “ask the server about ${it.what}s” to your list.`, { effects: ['Allergy noted', 'Reminder added'] });
    },
    defer(s, it) {
      const what = /kitchenette/.test(it.text) ? 'Ask at check-in: does the room have a kitchenette or a microwave?' : /check.?in/.test(it.text) ? 'At check-in: confirm the booking' : /nuts?/.test(it.text) ? 'Ask the server about nuts' : it.text;
      s.pending.push({ text: what, at: s.clock }); s.stats.deferred++;
      reply(s, `Added to your list: “${what}”.`, { effects: ['Reminder added'] });
    },
    'verify-booking'(s) { s.notes.push('Booking verified by you'); reply(s, 'Marked as verified by you. I still cannot see it; the mark only records that you checked.', { effects: ['Booking: verified by you'] }); },
    reheat(s) {
      s.pending.push({ text: 'Ask the front desk about a fridge or microwave', at: s.clock });
      reply(s, 'I have no verified data on microwaves you can use at the Excalibur, so I will not send you looking for one. The front desk can tell you what the room offers. Added to your list.', { effects: ['Reminder added'] });
    },
    'road-keep-all'(s) { s.roadStops = ROAD.slice(); reply(s, roadSummary(s) + roadWarn(s)); },
    'road-skip-all'(s) { s.roadStops = []; s.stats.declined++; reply(s, roadSummary(s), { effects: ['Optional stops removed'] }); },
    'road-worth'(s) {
      const lines = ROAD.map(id => { const p = P[id]; return `${p.name}: about ${fmtDur(p.detour + p.dwell)} (${p.detour} min off the highway, ${p.dwell} min there) — ${p.note || (EXPS.find(e => e.place === id) || {}).story || ''}`; });
      reply(s, lines.join('\n') + (s.prefs.interests.trains > 0.5 ? '\nYou like trains, so Tehachapi ranks first.' : ''));
    },
    'road-skip'(s, it) { s.roadStops = s.roadStops.filter(x => x !== it.place); s.stats.declined++; reply(s, `${P[it.place].name} removed. ${roadSummary(s)}`, { effects: ['Stop removed', 'Arrival recalculated'] }); },
    'road-keep'(s, it) {
      if (!s.roadStops.includes(it.place)) s.roadStops.push(it.place);
      if (it.interest) { s.prefs.interests[it.interest] = 0.9; learn(s, 'interest', it.interest, 'you like ' + it.interest); }
      reply(s, `${P[it.place].name} stays. ${roadSummary(s)}${roadWarn(s)}`);
    },
    protect(s) {
      const c = s.commitments.find(x => x.id === 'checkin') || nextFixed(s) || activeCommitments(s)[0];
      if (!c) return reply(s, 'There is no commitment to protect yet.');
      c.fixed = true;
      reply(s, `Protected: ${c.title} by ${fmtTime(c.at)}. ${c.id === 'checkin' ? roadSummary(s) + roadWarn(s) : ''}`, { effects: ['Commitment protected'] });
    },
    flexible(s) { const c = s.commitments.find(x => x.id === 'checkin'); if (c) c.fixed = false; reply(s, 'Arrival is flexible: I will tell you the arrival time but not warn about it.'); },
    where(s) { reply(s, `You are set at ${P[s.loc].name}. This prototype never reads your real location: tell me a landmark (“I'm near Gilley's”) or tap the map.`); },
    locate(s, it) {
      if (!it.place) return reply(s, 'Which landmark? I know the resorts, Gilley\'s at TI, the CVS near Paris, the LINQ and the stations.');
      s.loc = it.place; s.focus = it.place;
      reply(s, `Located by landmark: ${P[it.place].name} (${P[it.place].prec === 'osm' ? 'OpenStreetMap position' : 'approximate'}). Not GPS — you told me.`, { effects: ['Location set by landmark'] });
    },
    boarding(s) {
      const tr = s.dest ? travel(s, s.loc, s.dest) : null;
      const leg = tr && tr.legs.find(l => l.mode === 'bus');
      const stop = leg ? P[leg.board] : P['bus-sb-ti'];
      s.focus = stop.id;
      reply(s, `Board at “${stop.name}” (OpenStreetMap node ${stop.osm.split('/')[1]}), heading ${stop.dir === 'N' ? 'north' : 'south'}. I show the stop where it is mapped; the exact pole and shelter are not verified — look for the RTC sign. ${rideCost(s, 'deuce', s.clock).how}.`);
    },
    entrance(s) {
      const p = P[s.loc];
      reply(s, p && p.doorNote ? p.doorNote : `I use the street-side point of ${p ? p.name : 'this place'} from OpenStreetMap. Indoor routes are not mapped, so I add a few minutes and do not draw a path inside.`);
    },
    distance(s) {
      const id = s.ctx.lastPlace || s.focus;
      if (!id || !P[id]) return reply(s, 'How far is what? Ask me for something first.');
      const tr = travel(s, s.loc, id);
      reply(s, `${P[id].name}: ${tr.walkM ? tr.walkM + ' m on foot, ' : ''}about ${tr.min} min ${tr.id === 'walk' ? 'on foot' : 'by ' + tr.label.toLowerCase()} from ${P[s.loc].name}. Estimated along mapped streets and bridges; indoor stretches are allowances, not routes.`, { route: tr });
      s.dest = id;
    },
    crowd(s) {
      const ids = [s.focus, 'conservatory', 'fountains'].filter((x, i, a) => x && a.indexOf(x) === i).slice(0, 2);
      const lines = ids.map(id => {
        const b = belief(s, id, ['crowd', 'queue']), all = s.reports.filter(r => r.place === id && ['crowd', 'queue'].includes(r.kind) && r.at <= s.clock);
        if (!b) return `${P[id].name}: no live report${all.length ? ` (${all.length} expired, no longer used)` : ''}.`;
        return `${P[id].name}: “${b.report.text}” — ${b.confirmed ? 'confirmed by ' + b.report.confirms : 'unconfirmed'}, ${s.clock - b.report.at} min ago${b.contradicted.length ? `. ${b.contradicted.length} report${b.contradicted.length > 1 ? 's' : ''} say${b.contradicted.length > 1 ? '' : 's'} otherwise (“${b.contradicted[0].text}”); I believe the ${b.confirmed ? 'confirmed' : 'newer'} one` : ''}.`;
      });
      reply(s, lines.join('\n') + '\nAll crowd reports here are simulated samples.', { pulse: true });
      if (ids.includes('fountains') && belief(s, 'conservatory', ['crowd']) && belief(s, 'conservatory', ['crowd']).report.level === 'busy') reply(s, 'The fountains are outdoors and need no queue; with the Conservatory busy, I would watch a fountain show first.');
    },
    // "Will I still make my 9 PM show?" — answered from the schedule, the transport options, the
    // walking it costs, the tickets held and how uncertain each estimate is. Never a promise.
    'make-it'(s, it) {
      const fixed = activeCommitments(s).filter(x => x.fixed && x.at > s.clock);
      const c = (it.what && fixed.find(x => x.kind === it.what)) || fixed[0];
      if (!c) return reply(s, 'There is no fixed commitment ahead, so nothing to miss.');
      const id = s.proposal && s.proposal.place && s.proposal.kind !== 'mode' ? s.proposal.place : null;
      const plan = id ? s.proposal.plan : s.plan, between = fixed.filter(x => x.at < c.at && x !== c);
      const band = travelBand(reachBy(s, plan, between, c).via);
      const run = p2 => reachBy(s, p2, between, c, band.plus);
      const k = run(plan), k0 = id ? run(s.plan) : null, worst = k.arrive + band.plus;
      const meal = k.stops.length ? k.stops[k.stops.length - 1] : null;
      const alts = transportOptions(s, k.from, c.place, k.leave).filter(o => o.min != null).slice(0, 3);
      const ticket = c.kind === 'show' ? ' Your ticket is held; I cannot see the box office, only the time you gave me.' : '';
      const verdict = meal && k.slack >= 0 ? `Yes, if you leave ${P[k.from].name.split(' (')[0]} by ${fmtTime(meal.leaveBy)}: ${k.via.label.toLowerCase()} takes about ${k.via.min} min, so you reach ${P[c.place].name.split(' (')[0]} around ${fmtTime(k.arrive)}, still before ${fmtTime(k.target)} if ${band.why}.`
        : k.slack < 0 ? `No: you would reach ${P[c.place].name} at ${fmtTime(k.arrive)}, ${-k.slack} min after your ${fmtTime(k.target)} target.`
        : worst > k.target ? `Probably, but it is tight: ${fmtTime(k.arrive)} on the estimate, up to ${fmtTime(worst)} if ${band.why}.`
        : `Yes, with margin: about ${fmtTime(k.arrive)} at ${P[c.place].name}, ${k.slack} min before your ${fmtTime(k.target)} target, and still in time if ${band.why}.`;
      const via = k.stops.map(x => ` ${x.c.title.replace(/ \(.*\)$/, '')} at ${fmtTime(x.c.at)}: ${x.late ? `you would arrive ${x.late} min late` : 'on time'}${x.table != null ? `, ${x.table} min at the table` : ''}.`).join('');
      const moved = k0 && k0.arrive !== k.arrive ? `; it moves your arrival from ${fmtTime(k0.arrive)} to ${fmtTime(k.arrive)}` : k0 && k0.stops.some((x, i) => x.table !== k.stops[i].table) ? `; dinner shortens from ${k0.stops[k0.stops.length - 1].table} to ${k.stops[k.stops.length - 1].table} min` : '';
      const walk = id ? ` ${s.proposal.delta.min < 0 ? 'It saves' : 'The detour costs'} ${fmtDur(Math.abs(s.proposal.delta.min))}${s.proposal.delta.walkM > 50 ? ` and ${s.proposal.delta.walkM} m more on foot` : ''}${moved}.` : '';
      const how = alts.length ? ` From ${P[k.from].name.split(' (')[0]}: ${alts.map(o => `${o.label} ${o.min} min${o.cost.total != null ? ', ' + money(o.cost.total) : ''}`).join('; ')}.` : '';
      reply(s, `${c.title.replace(/ \(.*\)$/, '')} at ${fmtTime(c.at)}${id ? ', with ' + P[id].name.split(' (')[0] : ''}: ${verdict}${via}${walk}${how}${ticket} Estimates, not a promise.`,
        { schedule: true, makeIt: { arrive: k.arrive, worst, target: k.target, slack: k.slack, place: id, commit: c.id }, opts: id ? ['Accept', 'Not now'] : undefined });
      trace(s, it.text || 'will I make it', it, contextLine(s), null, id ? `Add ${P[id].name}` : null, s.proposal ? 'Waiting for you' : null, 'No change: question answered');
    },
    'when-leave'(s) {
      const sc = schedule(s);
      if (!sc.commit) return reply(s, 'There is no fixed commitment ahead, so leave when you like.');
      const k = sc.commit;
      reply(s, `Work backward from ${k.c.title} at ${fmtTime(k.c.at)}: be at ${P[k.c.place].name} by ${fmtTime(k.target)}. ${k.via.label} takes about ${k.via.min} min, so leave ${P[sc.endAt].name} by ${fmtTime(k.latestLeave)}${k.slack < 0 ? ` — that is already ${-k.slack} min late` : ''}. Order the bill around ${fmtTime(k.latestLeave - 15)}. I cannot promise on-time arrival; this is an estimate.`, { schedule: true });
    },
    recalc(s) {
      const sc = schedule(s);
      reply(s, `Recalculated from ${fmtTime(s.clock)}: ${sc.items.length ? sc.items.map(i => `${P[i.place].name} ${fmtTime(i.arrive)}–${fmtTime(i.leave)}`).join(', ') + '. ' : ''}${sc.commit ? `${sc.commit.c.title}: arrive ${fmtTime(sc.commit.arrive)}, target ${fmtTime(sc.commit.target)} (${sc.commit.slack >= 0 ? sc.commit.slack + ' min to spare' : -sc.commit.slack + ' min late'}).` : 'No fixed commitment ahead.'}`, { schedule: true });
    },
    parking(s) {
      const lines = ['venetian-parking', 'ti-parking'].map(id => { const w = legWalk(s, P[id].ll, P['venetian-expo'].ll, ''); return `${P[id].name}: ${Math.round(w.m)} m, about ${Math.round(w.min) + 4} min on foot to the Expo (including 4 min inside, an estimate)`; });
      reply(s, lines.join('\n') + '\nParking rates are not held here: both resorts publish their own. The walk is the part I can measure.');
    },
    'add-commit'(s, it) {
      if (it.what === 'badge') {
        const at = (it.at != null ? dayStart(s) + it.at : dayStart(s) + 480);
        s.commitments.push({ id: 'badge', title: 'Badge pickup (check the event app for where)', place: 'venetian-expo', at, buffer: 0, fixed: true, kind: 'pickup', dur: 30 });
        return reply(s, `Added: badge pickup at ${fmtTime(at)}, 30 minutes, at the Venetian Expo. The room is whatever the event says.`, { effects: ['Commitment added'] });
      }
      const at = dayStart(s) + (it.at != null ? it.at : 1140);
      s.commitments.push({ id: 'dinner', title: `Dinner at ${P[it.place].name}`, place: it.place, at, buffer: 5, fixed: true, kind: 'reservation' });
      const tr = travel(s, 'venetian-expo', it.place, at - 30);
      reply(s, `Added: ${P[it.place].name} at ${fmtTime(at)}. I cannot see or make the reservation; this records that you have one. From the Expo it is ${tr.min} min ${tr.id === 'walk' ? 'on foot' : 'by ' + tr.label.toLowerCase()}: leave by ${fmtTime(at - 5 - tr.min)}.`, { effects: ['Commitment added'] });
    },
    'cancel-commit'(s) {
      const c = s.commitments.find(x => x.id === 'dinner' && x.status !== 'cancelled');
      if (!c) return reply(s, 'There is no dinner to cancel.');
      c.status = 'cancelled'; s.stats.declined++;
      reply(s, `Removed ${c.title} from your day. If you booked it, cancel it with the restaurant too: I cannot.`, { effects: ['Commitment cancelled', 'Timeline recalculated'] });
    },
    prioritize(s, it) {
      const keep = /agent/.test(it.what) ? 's-agents' : 's-stream', drop = keep === 's-agents' ? 's-stream' : 's-agents';
      const d = s.commitments.find(c => c.id === drop), k = s.commitments.find(c => c.id === keep);
      if (d) d.status = 'cancelled'; if (k) k.fixed = true;
      reply(s, `${k ? k.title : 'That session'} is now fixed; ${d ? d.title : 'the other'} is dropped from your timeline.`, { effects: ['Commitment fixed', 'Overlap resolved'] });
    },
    route(s, it) {
      const to = it.place || s.dest || s.ctx.lastPlace || (s.chapter === 'E' || s.chapter === 'F' ? 'mystere' : null);
      if (!to) return reply(s, 'Where to? Name a place.');
      if (to === s.loc) return reply(s, 'You are already there.');
      s.dest = to; s.focus = to;
      let opts = transportOptions(s, s.loc, to);
      if (it.prefer) { const pre = opts.find(o => o.id === it.prefer); if (pre) { opts = [pre].concat(opts.filter(o => o !== pre)); } else reply(s, `${T.services[it.prefer] ? T.services[it.prefer].name : it.prefer} does not serve this trip: its stations are too far from both ends.`); }
      s.ctx.options = opts.map(o => o.id);
      reply(s, `${P[s.loc].name} → ${P[to].name}, for ${s.prefs.party === 1 ? 'you' : s.prefs.party + ' people'}:`, { options: opts });
      trace(s, it.text || 'route', it, contextLine(s), null, `Best: ${opts[0].label}`, null, 'Options compared');
    },
    'paid-better'(s) {
      const to = s.dest || 'linq', opts = transportOptions(s, s.loc, to), walk = opts.find(o => o.id === 'walk'), best = opts[0];
      reply(s, `Cheapest is not always best. Walking to ${P[to].name} is $0 but ${walk.min} min and ${walk.walkM} m${walk.feasible ? '' : ', more than your walking setting'}. Paid is better when it saves your feet or protects a commitment, when the extra cost is $0 because a pass covers it, or when a group of tired people would otherwise split up. Right now my pick is ${best.label} (${best.min} min, ${money(best.cost.total)}).`);
    },
    'choose-mode'(s, it) {
      const to = s.dest || (nextFixed(s) || {}).place;
      if (!to) return reply(s, 'Okay.');
      const o = transportOptions(s, s.loc, to).find(x => x.id === it.mode);
      if (!o) return reply(s, 'That option does not serve this trip.');
      s.ctx.chosenMode = it.mode; s.decisions.push({ at: s.clock, text: `${o.label} to ${P[to].name}`, cost: o.cost.total, min: o.min });
      reply(s, `${o.label} to ${P[to].name}: ${o.min} min, ${o.walkM} m on foot, ${money(o.cost.total)}.${o.warn.length ? ' Note: ' + o.warn.join('; ') + '.' : ''}`, { route: o });
    },
    'what-now'(s) {
      const to = s.dest || (nextFixed(s) || {}).place || 'mystere';
      s.dest = to;
      const opts = transportOptions(s, s.loc, to), best = opts[0], bus = opts.find(o => o.id === 'deuce');
      s.proposal = { kind: 'mode', mode: best.id, place: to, delta: { min: best.min, walkM: best.walkM, cost: best.cost.total ?? 0 }, feasible: true, why: 'delay' };
      reply(s, `With the delay, the Deuce takes ${bus ? bus.min : '?'} min. Best now: ${best.label}, ${best.min} min, ${money(best.cost.total)}. Switch? (I will not change your plan without a yes.)`, { options: opts.slice(0, 3) });
    },
    'reject-chain'(s, it) {
      if (!s.rejected.chains.includes(it.chain)) s.rejected.chains.push(it.chain);
      const l = learn(s, 'reject-chain', it.chain, 'you prefer distinctive cafés to chains like ' + it.chain);
      s.stats.declined++;
      const rec = recommend(s, { tags: ['coffee'], quality: true });
      showRecs(s, rec, { text: it.text, kind: 'find', tags: ['coffee'] }, `${/starbucks/.test(it.text || '') ? 'No ' + it.chain : 'No chains'}. Distinctive coffee near you:`);
      if (l) s.convo[s.convo.length - 1].effects = ['Preference learned (not saved until you approve)', `${it.chain} removed from suggestions`];
    },
    'accept-chain'(s) { const r = recommend(s, { tags: ['coffee'], limit: 3 }); showRecs(s, r, { text: 'coffee', kind: 'find', tags: ['coffee'] }, 'Starbucks is fine, and close:'); },
    visited(s, it) {
      if (!it.place) return reply(s, 'Which place? I know the resorts and the LINQ.');
      markVisited(s, it.place);
      reply(s, `Marked ${P[it.place].name} as visited: it will not be suggested again.`, { effects: ['Visited'] });
    },
    add(s, it) {
      if (s.proposal && (!it.place || it.place === s.proposal.place)) return H.accept(s);
      const place = it.place || s.ctx.lastPlace;
      if (!place) return reply(s, 'Add what?');
      setProposal(s, place, 'you asked');
      reply(s, proposalText(s), { proposal: true });
      trace(s, it.text, it, contextLine(s), null, proposalText(s), 'Waiting for you', '—');
    },
    order(s, it) { const e = EXPS.find(x => x.id === it.exp); if (!s.experienced.includes(e.id)) s.experienced.push(e.id); markVisited(s, e.place); reply(s, `${e.name}: on its way. I will ask how it was.`); },
    reviews(s, it) {
      const place = it.place || s.ctx.lastPlace || s.focus;
      const xs = experiencesAt(place).filter(e => e.kind === 'dish');
      if (!xs.length) return reply(s, `I hold no dish-level reviews for ${P[place] ? P[place].name : 'that place'}.`);
      s.focus = place; s.ctx.lastPlace = place;
      reply(s, `Reviews are per dish at ${P[place].name}:`, { dishes: xs.map(e => e.id) });
    },
    why(s) {
      const tr = s.traces.find(t => t.ranking && t.ranking.length);
      if (!tr) return reply(s, 'Nothing to explain yet. Ask me for something first.');
      const top = tr.ranking[0];
      reply(s, `Why ${top.place}: score ${top.score} = ${Object.entries(top.parts).map(([k, v]) => `${k} ${v}`).join(', ')}, weighted by your settings. Hard constraints ran first: ${tr.constraints.length ? tr.constraints.slice(0, 3).join('; ') : 'nothing was excluded'}. The full pipeline is in “Behind the intelligence”.`, { why: true });
    },
    worth(s) {
      const id = s.ctx.lastPlace || s.focus, q = quality(id, s), tr = travel(s, s.loc, id);
      reply(s, `${P[id].name}: ${q.n ? `dish reviews average ${q.avg}★ over ${q.n} weighted reviews, including the author's own visit` : 'no reviews held'}. The detour is ${tr.min} min and ${tr.walkM} m from ${P[s.loc].name}, ${money(tr.cost.total)}. Worth it if you want something you will remember rather than something nearby.`);
    },
    accept(s) {
      const pr = s.proposal;
      if (!pr) return reply(s, 'There is nothing to approve right now.');
      if (pr.kind === 'mode') {
        s.ctx.chosenMode = pr.mode; s.sim.delays = {}; s.proposal = null; s.stats.accepted++;
        s.decisions.push({ at: s.clock, text: `Switched to ${pr.mode} after a simulated delay`, cost: pr.delta.cost });
        return reply(s, `Switched to ${pr.mode === 'walk' ? 'walking' : pr.mode}. Timeline updated.`, { effects: ['Route changed', 'Timeline recalculated'] });
      }
      s.plan = pr.plan; s.proposal = null; s.stats.accepted++;
      const sc = schedule(s);
      const named = P[pr.place].name + (pr.second ? ' and ' + P[pr.second].name : '');
      const verb = pr.kind === 'swap' ? `Swapped ${P[pr.from].name} for` : 'Added';
      s.decisions.push({ at: s.clock, text: `${verb} ${named}`, cost: pr.delta.cost, min: pr.delta.min });
      reply(s, `${verb} ${named}. ${sc.items.map(i => `${P[i.place].name} at ${fmtTime(i.arrive)}`).join(' → ')}${sc.commit ? `; ${sc.commit.c.title}: arrive ${fmtTime(sc.commit.arrive)} (target ${fmtTime(sc.commit.target)})` : ''}.`, { effects: ['Route changed', 'Timeline recalculated'], schedule: true });
      trace(s, 'yes', { kind: 'accept' }, contextLine(s), null, `Add ${P[pr.place].name}`, 'Approved by you', `Plan: ${s.plan.map(x => P[x.place].name).join(' → ')}`);
    },
    decline(s) {
      if (!s.proposal) { s.stats.declined++; return reply(s, 'Okay, nothing changed.'); }
      const p = s.proposal; s.proposal = null; s.stats.declined++;
      if (p.place && p.kind !== 'mode') s.rejected.places.push(p.place);
      reply(s, `Declined. Your plan is unchanged${s.plan.length ? ': ' + s.plan.map(x => P[x.place].name).join(' → ') : ''}.`, { effects: ['Plan preserved'] });
      trace(s, 'no', { kind: 'decline' }, contextLine(s), null, p.place ? 'Add ' + P[p.place].name : 'Switch mode', 'Declined by you', 'No change');
    },
    'defer-proposal'(s) {
      if (!s.proposal) return reply(s, 'Okay.');
      s.pending.push({ text: `Maybe later: ${P[s.proposal.place].name}`, at: s.clock, place: s.proposal.place });
      s.proposal = null; s.stats.deferred++; reply(s, 'Saved for later. Your plan is unchanged.', { effects: ['Deferred'] });
    },
    another(s) {
      const shown = s.ctx.lastRec || [], tags = s.ctx.lastTags || [];
      if (s.ctx.lastPlace) s.rejected.places.push(s.ctx.lastPlace);
      const rec = recommend(s, { tags });
      rec.ranked = rec.ranked.filter(r => !shown.slice(0, 1).includes(r.place));
      showRecs(s, rec, { text: 'something else', kind: 'find', tags }, 'Something else:');
    },
    mode(s, it) { s.mode = it.mode; reply(s, `${MODES[it.mode].label}: ${MODES[it.mode].desc}`, { effects: ['Mode: ' + MODES[it.mode].label] }); },
    find(s, it) {
      if (!MODES[s.mode].curious) return reply(s, `${MODES[s.mode].label} mode is on, so I am not suggesting places. Switch to Explore to get ideas.`);
      if (it.tags.includes('pharmacy')) return H.add(s, { kind: 'add', place: 'cvs-paris', text: it.text });
      const c = nextFixed(s);
      it.tags = it.tags.filter(t => t !== 'show');
      const q = { tags: it.tags, surprise: it.surprise, within: it.within, quality: it.quality };
      s.ctx.lastQuality = !!it.quality;
      const rec = recommend(s, q);
      let lead = '';
      if (it.surprise && !it.tags.length) {
        const top = rec.ranked.slice(0, 12), cats = [];
        for (const t of ['architecture', 'music', 'gardens', 'art', 'dessert', 'food']) if (top.some(r => P[r.place].tags.includes(t)) && cats.length < 3) cats.push(t);
        const skipped = rec.excluded.filter(e => e.why === 'Already visited' && metres(P[e.place].ll, P[s.loc].ll) < 1500).map(e => P[e.place].name.replace(/ \(.*\)$/, ''));
        const free = c ? schedule(s).commit.latestLeave - s.clock : null;
        s.ctx.lastTags = [];
        reply(s, `${free != null ? `You have about ${fmtDur(free)} before you need to head to ${P[c.place].name}. ` : ''}${skipped.length ? `You have already done ${skipped.slice(0, 2).join(' and ')}, so I left ${skipped.length > 1 ? 'them' : 'it'} out. ` : ''}${cats.length ? cats.map(x => x[0].toUpperCase() + x.slice(1)).join(', ').replace(/, ([^,]*)$/, ' or $1') + '?' : 'Here is what fits:'}`, { chips: cats.map(x => x[0].toUpperCase() + x.slice(1)), recs: rec.ranked.slice(0, 3), excluded: rec.excluded.slice(0, 6) });
        trace(s, it.text, it, contextLine(s), rec, null, null, 'Asked you to narrow it');
        return;
      }
      if (it.quick) { s.weights.effort = 1.6; }
      showRecs(s, rec, it, it.quick ? 'Closest first:' : (c ? `Fits before ${c.title} (${fmtTime(c.at)}):` : ''));
      if (it.quick) s.weights.effort = DEFAULT_WEIGHTS.effort;
      if ((it.plan || it.surprise) && rec.ranked.length) {
        // A curated detour: the top pick plus, if it fits, a second stop of the same kind.
        setProposal(s, rec.ranked[0].place, 'best match');
        if (MODES[s.mode].maxStops !== 1 && rec.ranked[1]) {
          const s2 = clone(s); s2.plan = s.proposal.plan;
          const im2 = impact(s2, rec.ranked[1].place);
          if (im2.feasible && metres(P[rec.ranked[0].place].ll, P[rec.ranked[1].place].ll) < 700) { s.proposal.plan = im2.plan; s.proposal.second = rec.ranked[1].place; s.proposal.delta = { min: s.proposal.delta.min + im2.delta.min, walkM: s.proposal.delta.walkM + im2.delta.walkM, cost: round(s.proposal.delta.cost + im2.delta.cost, 2), unknownCost: im2.delta.unknownCost }; s.proposal.commit = im2.after.commit; }
        }
        reply(s, proposalText(s).replace(/add ([^.]*)\./, (m0, n) => `add ${n}${s.proposal.second ? ' then ' + P[s.proposal.second].name : ''}.`), { proposal: true });
        trace(s, it.text, it, contextLine(s), rec, proposalText(s), 'Waiting for you', '—');
      }
    },
  };
  // Being somewhere means its walks and moments are done; dishes count only when you have them.
  function markVisited(s, id) {
    if (!s.visited.includes(id)) s.visited.push(id);
    for (const e of experiencesAt(id)) if (e.kind !== 'dish' && !s.experienced.includes(e.id)) s.experienced.push(e.id);
  }
  function dayStart(s) { return Math.floor(s.clock / DAY) * DAY; }

  // ================================================================ reducer (non-conversational actions)
  function act(s0, a) {
    const s = clone(s0);
    switch (a.type) {
      case 'chapter': return enterChapter(s, a.id);
      case 'free': { s.chapter = null; s.beat = 0; s.region = 'strip'; return s; }
      case 'clock': s.clock = a.to; return s;
      case 'tick': return tick(s, a.min);
      case 'pref': s.prefs[a.key] = a.value; return s;
      case 'interest': s.prefs.interests[a.key] = a.value; return s;
      case 'weight': s.weights[a.key] = a.value; return s;
      case 'mode': s.mode = a.mode; return s;
      case 'locate': s.loc = a.place; s.focus = a.place; return s;
      case 'focus': s.focus = a.place; s.ctx.lastPlace = a.place; return s;
      case 'propose': setProposal(s, a.place, a.why); reply(s, proposalText(s), { proposal: true }); return s;
      case 'report': return addReport(s, a.report);
      case 'vote': { const r = s.reports.find(x => x.id === a.id); if (r) { if (a.up) r.confirms = (r.confirms || 0) + 1; else r.denies = (r.denies || 0) + 1; s.votes[a.id] = a.up ? 'up' : 'down'; } return s; }
      case 'inject': return inject(s, a.event);
      case 'forget': { s.learned = s.learned.filter(l => l.id !== a.id); s.rejected.chains = s.rejected.chains.filter(c => s.learned.some(l => l.kind === 'reject-chain' && l.value === c)); return s; }
      case 'clear-memory': { s.learned = []; s.rejected = { places: [], chains: [], tags: [] }; s.prefs.interests = clone(DEFAULT_PREFS.interests); return s; }
      case 'private': s.private = !!a.on; return s;
      case 'remove-stop': { s.plan = s.plan.filter(x => x.place !== a.place); s.decisions.push({ at: s.clock, text: `Removed ${P[a.place].name}` }); return s; }
      case 'complete': { const st = s.plan.find(x => x.place === a.place); if (st) { s.plan = s.plan.filter(x => x !== st); markVisited(s, a.place); s.loc = a.place; } return s; }
      default: return s;
    }
  }
  function addReport(s, r) {
    const kind = KINDS[r.kind] || KINDS.photo;
    const rep = { id: 'u' + (s.myReports.length + 1), src: 'you', at: s.clock, ttl: r.ttl != null ? r.ttl : kind.ttl, confirms: 0, denies: 0, shared: !s.private, ...r };
    s.myReports.push(rep);
    if (rep.shared) s.reports.push(rep);
    if (rep.stars && rep.place) { const e = EXPS.find(x => x.place === rep.place && x.kind === 'dish'); if (e && !s.experienced.includes(e.id)) s.experienced.push(e.id); }
    s.log.push({ at: s.clock, text: `You added a ${kind.label.toLowerCase()} report at ${P[rep.place].name}${rep.shared ? '' : ' (private)'}` });
    return s;
  }
  // The clock moves: reports age, plan stops complete, deadlines approach.
  function tick(s, min) {
    const before = s.clock; s.clock += min;
    const sc = schedule(s);
    for (const it of sc.items) if (it.leave <= s.clock) { s.plan = s.plan.filter(x => x.place !== it.place); markVisited(s, it.place); s.loc = it.place; }
    for (const r of s.reports) if (r.ttl && r.at + r.ttl > before && r.at + r.ttl <= s.clock) s.log.push({ at: r.at + r.ttl, text: `Report expired: ${P[r.place].name} — “${r.text}”` });
    const k = schedule(s).commit;
    if (k && k.latestLeave - s.clock <= 15 && k.latestLeave - before > 15) notify(s, { essential: true, text: `Leave by ${fmtTime(k.latestLeave)} for ${k.c.title} (${fmtTime(k.c.at)}).` });
    return s;
  }
  function notify(s, n) {
    const allowed = n.essential || (s.mode !== 'dnd' && s.mode !== 'navigate' && s.prefs.notify !== 'off');
    s.log.push({ at: s.clock, text: (allowed ? '' : '[held] ') + n.text, essential: !!n.essential, held: !allowed });
    if (allowed) reply(s, n.text, { notice: true, essential: !!n.essential });
    return allowed;
  }
  const EVENTS = {
    photo: { label: 'New photo nearby', essential: false },
    queue: { label: 'A queue grows', essential: false },
    'bus-delay': { label: 'Bus delay', essential: true },
    elevator: { label: 'Lift out of service', essential: false },
    closure: { label: 'A venue closes', essential: true },
    'free-transit': { label: 'Free transit applies', essential: false },
    exhibition: { label: 'Something is happening', essential: false },
    deadline: { label: 'Deadline approaching', essential: true },
    'session-moved': { label: 'Session moved', essential: true },
  };
  function inject(s, ev) {
    const next = s.plan[0] ? s.plan[0].place : s.focus || 'conservatory';
    const mk = (place, kind, text, extra = {}) => { const r = { id: 'sim' + (s.reports.length + 1), place, kind, src: 'sim', at: s.clock, ttl: KINDS[kind].ttl, text, confirms: 2, denies: 0, ...extra }; s.reports.push(r); return r; };
    s.log.push({ at: s.clock, text: `Simulated event: ${EVENTS[ev].label}`, sim: true });
    switch (ev) {
      case 'photo': mk(next, 'photo', 'New photo from the path (simulated).'); notify(s, { text: `New photo at ${P[next].name} (simulated).` }); break;
      case 'queue': { mk(next, 'queue', 'Queue about 25 minutes (simulated).', { wait: 25 }); const k = schedule(s).commit; notify(s, { essential: k && k.status !== 'ok', text: `Queue at ${P[next].name}: about 25 min (simulated).${k && k.status !== 'ok' ? ` ${k.c.title} is now ${k.status === 'risk' ? 'at risk' : 'tight'}: ${-k.slack > 0 ? -k.slack + ' min late' : k.slack + ' min to spare'}. Drop the stop?` : ''}` }); if (k && k.status === 'risk') s.proposal = { kind: 'drop', place: next, delta: {}, feasible: true }; else swapFor(s, next); break; }
      case 'bus-delay': s.sim.delays.deuce = 15; notify(s, { essential: true, text: 'The Deuce is running 15 min late (simulated). Comparing other ways…' }); H['what-now'](s); break;
      case 'elevator': mk('caesar-statue', 'elevator', 'Pedestrian-bridge lift out of service near Caesars (simulated).'); notify(s, { text: 'Lift out near Caesars (simulated). Step-free plans avoid it.' }); break;
      case 'closure': { s.sim.closed.push(next); mk(next, 'closure', 'Closed for a private event (simulated).'); s.plan = s.plan.filter(x => x.place !== next); notify(s, { essential: true, text: `${P[next].name} closed (simulated). Removed from your plan.` }); const tags = (P[next].tags || []).filter(t => t !== 'photo'); const rec = recommend(s, { tags }); if (rec.ranked[0]) { setProposal(s, rec.ranked[0].place, 'replacement'); reply(s, 'Instead: ' + proposalText(s), { proposal: true }); } break; }
      case 'free-transit': notify(s, { text: 'The free ARIA Express tram links Park MGM, Crystals and Bellagio: it can replace a paid leg there (hours uncertain).' }); break;
      case 'exhibition': mk('st-marks', 'event', 'A singer is performing in the square for the next hour (simulated).'); if (notify(s, { text: 'Happening now at St. Mark\'s Square (simulated): a singer, free.' }) && MODES[s.mode].curious) { setProposal(s, 'st-marks', 'happening now'); reply(s, proposalText(s), { proposal: true }); } break;
      case 'deadline': { const k = schedule(s).commit; if (k) { s.clock = Math.max(s.clock, k.latestLeave - 10); notify(s, { essential: true, text: `Leave in 10 min for ${k.c.title}: by ${fmtTime(k.latestLeave)}.` }); } else notify(s, { essential: true, text: 'No deadline ahead.' }); break; }
      case 'session-moved': { const c = s.commitments.find(x => (x.id === 's-stream' || x.id === 's-agents') && x.status !== 'cancelled'); if (c) { c.at = dayStart(s) + 990; } notify(s, { essential: true, text: `${c ? c.title : 'Your session'} moved to 4:30 pm (simulated).` }); break; }
    }
    return s;
  }

  // ================================================================ chapters (guided journey)
  function enterChapter(s, id) {
    const ch = JOURNEY.chapters.find(c => c.id === id);
    s.chapter = id; s.beat = 0; s.clock = ch.start; s.loc = ch.loc; s.prefs.party = ch.party; s.region = ch.region || 'strip';
    s.plan = []; s.proposal = null; s.dest = ch.setup.dest || null; s.focus = ch.loc; s.ctx = {}; s.sim.delays = {};
    s.prefs.walk = 'normal'; s.prefs.stepFree = false;
    if (ch.setup.roadStops) s.roadStops = ch.setup.roadStops.slice();
    for (const v of ch.setup.visited || []) if (!s.visited.includes(v)) { markVisited(s, v); s.notes.push(`Scenario: ${P[v].name} visited earlier`); }
    for (const p of ch.setup.passes || []) if (!s.passes.some(x => x.fare === p.fare && x.from + FARE[x.fare].validMin > ch.start)) { s.passes.push(clone(p)); s.notes.push('Scenario: 24-hour bus passes bought earlier'); }
    for (const c of ch.setup.commitments || []) if (!s.commitments.some(x => x.id === c.id)) s.commitments.push(clone(c));
    s.convo.push({ who: 'chapter', text: `${ch.id} · ${ch.title}`, at: s.clock });
    return beatEnter(s);
  }
  function fill(s, txt) {
    return txt.replace(/\{(\w+)(?::([\w-]+))?\}/g, (m, k, arg) => {
      if (k === 'time') return fmtTime(s.clock);
      if (k === 'roadEta') return fmtTime(roadPlan(s).eta);
      if (k === 'dwell') return String(P[arg].dwell);
      if (k === 'checked') return T.retrieved;
      if (k === 'free') { const sc = schedule(s); return sc.commit ? fmtDur(sc.commit.latestLeave - s.clock) : 'the evening'; }
      if (k === 'latestLeave') { const sc = schedule(s); return sc.commit ? fmtTime(sc.commit.latestLeave) : '—'; }
      if (k === 'learnPrompt') { const l = s.learned.find(x => x.id === s.ctx.lastLearn && !x.approved); return l ? `I learned: ${l.text}. Remember it beyond this session?` : 'Nothing new learned. Remember anything?'; }
      if (k === 'proposalPrompt') return s.proposal ? proposalText(s) : 'Nothing to approve: nothing changed.';
      if (k === 'transportPrompt') { const o = s.dest ? transportOptions(s, s.loc, s.dest)[0] : null; if (o) { s.proposal = { kind: 'mode', mode: o.id, place: s.dest, delta: { min: o.min, walkM: o.walkM, cost: o.cost.total ?? 0 }, feasible: true }; } return o ? `My recommendation: ${o.label} to ${P[s.dest].name} — ${o.min} min, ${o.walkM} m on foot, ${money(o.cost.total)} extra for ${s.prefs.party === 1 ? 'you' : 'the ' + s.prefs.party + ' of you'}. ${o.reasons[0] || ''} Go?` : 'Where to?'; }
      return m;
    });
  }
  function currentBeat(s) {
    if (!s.chapter) return null;
    const ch = JOURNEY.chapters.find(c => c.id === s.chapter);
    return ch.beats[s.beat] ? { ch, beat: ch.beats[s.beat], n: JOURNEY.chapters.indexOf(ch) * 7 + s.beat + 1 } : null;
  }
  function beatEnter(s) {
    const b = currentBeat(s); if (!b) return s;
    if (b.beat.at != null) { if (b.beat.at > s.clock) tick(s, b.beat.at - s.clock); else s.clock = b.beat.at; }
    if (b.beat.loc) { s.loc = b.beat.loc; }
    if (b.beat.dest) s.dest = b.beat.dest;
    if (b.beat.propose && !s.proposal && !s.visited.includes(b.beat.propose) && !s.plan.some(x => x.place === b.beat.propose)) setProposal(s, b.beat.propose, 'scenario');
    if (b.beat.focus) s.focus = b.beat.focus;
    // When the beat would repeat what the map just said (a proposal it already made), the beat
    // adopts that message instead of saying it twice.
    const txt = fill(s, b.beat.map), prev = s.convo[s.convo.length - 1];
    if (prev && prev.who === 'map' && !prev.beat && (prev.text === txt || (b.beat.map === '{proposalPrompt}' && prev.proposal && s.proposal))) Object.assign(prev, { beat: b.n, opts: b.beat.opts });
    else reply(s, txt, { beat: b.n, opts: b.beat.opts });
    if (b.beat.inject) inject(s, b.beat.inject);
    return s;
  }
  // Answer the current beat (with a suggested reply or free text), then move to the next.
  function answer(s0, text) {
    let s = say(s0, text);
    if (!s.chapter) return s;
    s.beatsDone = (s.beatsDone || 0) + 1;
    const ch = JOURNEY.chapters.find(c => c.id === s.chapter);
    s.beat += 1;
    if (s.beat >= ch.beats.length) {
      const i = JOURNEY.chapters.indexOf(ch);
      if (ch.id === 'B' && !s.visited.includes('caffe-lavazza') && s.plan.some(x => x.place === 'caffe-lavazza')) { s.visited.push('caffe-lavazza'); }
      if (ch.id === 'D') markVisited(s, 'linq');
      for (const st of s.plan) markVisited(s, st.place);
      s.plan = [];
      if (i + 1 < JOURNEY.chapters.length) { s.convo.push({ who: 'chapter-end', text: `End of ${ch.id}. Next: ${JOURNEY.chapters[i + 1].id} · ${JOURNEY.chapters[i + 1].title}`, at: s.clock, next: JOURNEY.chapters[i + 1].id }); }
      else s.convo.push({ who: 'chapter-end', text: 'End of the journey.', at: s.clock, final: true });
      s.beat = ch.beats.length;
      return s;
    }
    return beatEnter(s);
  }

  // ================================================================ the trip summary (computed, never typed)
  function summary(s) {
    const spent = s.spend.reduce((t, x) => t + x.amount, 0);
    // Savings: what the same Deuce rides would have cost with 2-hour passes, from the decisions log.
    const busRides = s.decisions.filter(d => /deuce|bus/i.test(d.text)).length;
    const pass24 = s.passes.filter(p => p.fare === 'rtc-24h').reduce((t, p) => t + p.count, 0);
    const saving = pass24 ? Math.max(0, (busRides + 1) * FARE['rtc-2h'].price * pass24 / Math.max(1, s.prefs.party) - pass24 * FARE['rtc-24h'].price) : 0;
    const commits = s.commitments.filter(c => c.status !== 'cancelled');
    return {
      places: s.visited.filter(id => P[id] && P[id].kind !== 'bus' && P[id].kind !== 'tram').map(id => P[id].name),
      experiences: s.experienced.map(id => EXPS.find(e => e.id === id).name),
      contributions: s.myReports.map(r => ({ text: r.text, shared: r.shared, place: P[r.place].name })),
      learned: s.learned.map(l => ({ text: l.text, saved: !!l.approved })),
      decisions: s.decisions.map(d => ({ when: fmtDay(d.at), text: d.text, cost: d.cost })),
      spent, saving: round(saving, 2),
      commitments: commits.map(c => ({ title: c.title, when: fmtDay(c.at), fixed: c.fixed })),
      declined: s.stats.declined, deferred: s.pending.map(p => p.text), accepted: s.stats.accepted,
      interactions: s.convo.filter(m => m.who === 'you').length, beats: s.beatsDone || 0,
    };
  }

  // ================================================================ uncertainty, nudges, anchors, the journey model
  // How late an estimate could plausibly run: walking pace varies a little; a bus may have just
  // left; a ride has to find you. Assumptions from data/transport.js, labelled as such.
  function travelBand(tr) {
    if (!tr || !tr.legs) return { plus: 0, why: 'nothing changes' };
    const modes = new Set(tr.legs.map(l => l.mode));
    let plus = Math.max(2, Math.round((tr.min || 0) * 0.12)), why = 'you walk a little slower';
    if (modes.has('bus')) { plus += T.services.deuce.wait; why = 'the bus has just left'; }
    else if (modes.has('monorail')) { plus += T.services.monorail.wait; why = 'a train has just left'; }
    else if (modes.has('car')) { plus += T.services.rideshare.wait; why = 'the pickup takes longer'; }
    return { plus, why };
  }
  // The map starts the conversation: one suggestion that fits the interests, the time left and the
  // mode, as a proposal that changes nothing until approved. Held in Navigate / Do not disturb.
  const NUDGE_LEAD = { architecture: 'An architectural experience', gardens: 'A garden', music: 'Live music', art: 'A work of art', dessert: 'Something sweet', coffee: 'Exceptional coffee', food: 'A meal' };
  function nudge(s0, o = {}) {
    const s = clone(s0);
    const tag = o.tag || Object.entries(s.prefs.interests).filter(([k]) => NUDGE_LEAD[k]).sort((a, b) => b[1] - a[1])[0][0];
    const rec = recommend(s, { tags: [tag] });
    const pick = rec.ranked.find(r => r.place !== s.loc && !s.plan.some(x => x.place === r.place) && impact(s, r.place).feasible && !s.pending.some(p => p.place === r.place));
    if (!pick) { s.log.push({ at: s.clock, text: 'Nothing worth interrupting for' }); return s; }
    const im = impact(s, pick.place);
    const text = `${NUDGE_LEAD[tag]} nearby may fit your interests: ${P[pick.place].name}, about ${fmtDur(im.delta.min)} with the walk. Would you like to explore it?`;
    if (!notify(s, { text })) return s;
    setProposal(s, pick.place, 'the map noticed it');
    const last = s.convo[s.convo.length - 1];
    Object.assign(last, { initiated: true, place: pick.place, opts: ['Will I still make my 9 PM show?', 'Show me', 'Not now'] });
    trace(s, '(the map started this)', { kind: 'nudge', tags: [tag] }, contextLine(s), rec, proposalText(s), 'Waiting for you', 'No change until you approve');
    return s;
  }
  function bearing(a, b) {
    const r = Math.PI / 180, y = Math.sin((b[1] - a[1]) * r) * Math.cos(b[0] * r);
    const x = Math.cos(a[0] * r) * Math.sin(b[0] * r) - Math.sin(a[0] * r) * Math.cos(b[0] * r) * Math.cos((b[1] - a[1]) * r);
    return (Math.atan2(y, x) / r + 360) % 360;
  }
  // What the Spatial view anchors around a position: each item has a real bearing and distance from
  // the mapped point, and a layer so navigation, discovery and safety never look alike.
  //   nav       the next stop, the commitment, the boarding point for the planned ride
  //   discover  places with something to experience (a dish, a moment), ranked by interest
  //   safety    live step-free problems, closures and crowds (simulated events are labelled)
  //   pulse     other live community reports
  function anchors(s, o = {}) {
    const here = o.ll || P[s.loc].ll, radius = o.radius || 650, out = [];
    const near = id => metres(here, P[id].ll);
    const next = s.plan[0] && s.plan[0].place, c = nextFixed(s), prop = s.proposal && s.proposal.place;
    const add = (id, layer, extra = {}) => {
      if (!P[id] || out.some(a => a.place === id && a.layer === layer)) return;
      const d = near(id); if (d > (extra.far ? 6000 : radius) || d < 25) return;
      out.push(Object.assign({ place: id, layer, name: P[id].name.replace(/ \\((inside|the) [^)]*\\)$/, ''), dist: Math.round(d), bearing: Math.round(bearing(here, P[id].ll)), inside: P[id].prec === 'inside' }, extra));
    };
    if (prop) add(prop, 'nav', { role: 'Proposed · needs approval', far: true, proposed: true });
    if (next) add(next, 'nav', { role: 'Next stop', far: true });
    if (c) add(c.place, 'nav', { role: `${c.title} · ${fmtTime(c.at)}`, far: true });
    const ride = s.dest ? transportOptions(s, s.loc, s.dest).find(x => x.legs.some(l => l.mode === 'bus')) : null;
    if (ride) { const st = ride.legs.find(l => l.mode === 'bus'); if (st && st.board) add(st.board, 'nav', { role: 'Board here' }); }
    for (const r of s.reports.filter(r => reportStatus(s, r) === 'live')) {
      const k = r.kind, layer = ['elevator', 'closure', 'crowd', 'access'].includes(k) ? 'safety' : 'pulse';
      add(r.place, layer, { report: r.id, role: (KINDS[k] || {}).label || k, text: r.text, src: r.src });
    }
    const rec = recommend(s, { tags: o.tags || [] });
    for (const r of rec.ranked.slice(0, o.limit || 6)) {
      const e = experiencesAt(r.place).find(x => x.kind === 'dish' && x.img) || experiencesAt(r.place)[0];
      add(r.place, 'discover', { role: e ? e.name : (r.reasons[0] || ''), exp: e ? e.id : null, score: round(r.score * 100) });
    }
    for (const id of s.rejected.places) { const a = out.find(x => x.place === id); if (a) a.dimmed = 'You declined this'; }
    return out.sort((a, b) => a.dist - b.dist);
  }
  // The journey model: everything a recommendation may weigh, gathered in one place, each item with
  // where it came from. What the prototype cannot know is said, not guessed.
  function model(s) {
    const c = nextFixed(s), sc = schedule(s);
    const passes = s.passes.filter(p => p.from + FARE[p.fare].validMin > s.clock).map(p => `${p.count} × ${FARE[p.fare].product} (until ${fmtDay(p.from + FARE[p.fare].validMin)})`);
    return [
      { key: 'location', label: 'Where you are', value: P[s.loc].name, src: 'You told me, or the scenario' },
      { key: 'history', label: 'Journey so far', value: s.visited.filter(id => P[id] && !['bus', 'tram', 'monorail'].includes(P[id].kind)).map(id => P[id].name.split(' (')[0]).join(' · ') || 'Nothing yet', src: 'Visits in this session' },
      { key: 'experiences', label: 'Experiences had', value: s.experienced.map(id => EXPS.find(e => e.id === id).name).slice(-4).join(' · ') || 'None yet', src: 'What you did or rated' },
      { key: 'prefs', label: 'Preferences', value: Object.entries(s.prefs.interests).filter(([, v]) => v >= 0.7).map(([k]) => k).join(', ') || 'Not stated', src: 'Learned with your approval' },
      { key: 'intent', label: 'Right now', value: s.proposal ? `Considering ${P[s.proposal.place] ? P[s.proposal.place].name : 'a change'}` : s.ctx.lastTags && s.ctx.lastTags.length ? `Looking for ${s.ctx.lastTags.join(', ')}` : 'Open', src: 'This conversation' },
      { key: 'budget', label: 'Budget', value: `${money(s.prefs.budget)} for extras · spent ${money(s.spend.reduce((t, x) => t + x.amount, 0))}`, src: 'Settings' },
      { key: 'tickets', label: 'Tickets and reservations', value: activeCommitments(s).map(x => `${x.title} ${fmtDay(x.at)}`).join(' · ') || 'None', src: 'You told me; I cannot see bookings' },
      { key: 'time', label: 'Time available', value: c && sc.commit ? `${fmtDur(Math.max(0, sc.commit.latestLeave - s.clock))} before leaving for ${c.title}` : 'Open', src: 'Worked back from the next commitment' },
      { key: 'transport', label: 'Transport you hold', value: passes.join(' · ') || 'No passes', src: 'You told me' },
      { key: 'diet', label: 'Dietary needs', value: [s.prefs.veg ? 'vegetarian' : null].concat(s.prefs.allergies.map(a => a + ' allergy')).filter(Boolean).join(', ') || 'None stated', src: 'Private: never shared with reports', private: true },
      { key: 'walk', label: 'Walking', value: `${s.prefs.walk} (up to ${round(WALK_MAX[s.prefs.walk] / 1000, 1)} km a leg)`, src: 'Settings' },
      { key: 'access', label: 'Accessibility', value: s.prefs.stepFree ? 'Step-free routes' : 'No needs stated', src: 'Settings' },
      { key: 'weather', label: 'Weather', value: 'Not connected', src: 'No weather service in this prototype: nothing is shown rather than invented', unknown: true },
      { key: 'commitments', label: 'Fixed commitments', value: activeCommitments(s).filter(x => x.fixed).map(x => `${x.title} ${fmtTime(x.at)}`).join(' · ') || 'None', src: 'You told me' },
      { key: 'open', label: 'Unresolved', value: s.pending.map(p => p.text).concat(s.proposal ? ['A proposal waits for you'] : []).join(' · ') || 'Nothing', src: 'This conversation' },
    ];
  }

  // A "Search on Google" link for a real place: the visitor's own browser opens google.com in a new
  // tab, where live hours, menus, prices and reviews are Google's, not this prototype's. Nothing is
  // fetched, and no Google data enters the app. Only real places get a link (all of PLACES is real).
  function searchQuery(id) {
    const p = P[id]; if (!p) return null;
    let q = p.name.replace(/\(inside ([^)]*)\)/, '$1').replace(/[()]/g, ' ').replace(/[↔/]/g, ' ');
    if (p.kind === 'bus') q = 'RTC bus stop ' + q;
    if (!p.region && !/Las Vegas/.test(q)) q += ' Las Vegas';
    return q.replace(/\s+/g, ' ').trim();
  }
  const searchUrl = id => { const q = searchQuery(id); return q ? 'https://www.google.com/search?q=' + encodeURIComponent(q) : null; };

  root.LMX = {
    data: { PLACES, P, T, EXPS, JOURNEY, KINDS, FARE, EVENTS, MODES, WALK_MAX, DEFAULT_PREFS, DEFAULT_WEIGHTS },
    init, act, say, answer, parse, recommend, transportOptions, travel, schedule, impact, summary,
    reportStatus, reportActive, belief, pulseEffects, quality, walkRoute, metres, roadPlan, currentBeat, fill,
    fmtTime, fmtDay, fmtDur, money, experiencesAt, contextLine, proposalText, nextFixed, activeCommitments, rideCost,
    searchQuery, searchUrl, travelBand, nudge, anchors, model, bearing,
  };
  if (isNode) module.exports = root.LMX;
})(typeof window !== 'undefined' ? window : globalThis);
