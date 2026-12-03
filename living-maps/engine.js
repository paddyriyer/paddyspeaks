/* Living Maps engine: pure functions, no DOM. Loaded by the page and by tests/engine.mjs.
   Routing, live crowd reports, dish-level review scores, taste memory, request parsing
   and the planner. Deterministic: the same inputs always give the same plans. */
(function (root) {
  'use strict';
  const D = root.LM_DATA;
  const M_PER_PX = 1.1;
  const byId = Object.fromEntries(D.places.map(p => [p.id, p]));
  const dishById = Object.fromEntries(D.dishes.map(d => [d.id, d]));

  // ---------- time ----------
  function clock(t) {
    t = Math.round(t);
    const h = Math.floor(t / 60) % 24, m = t % 60;
    return `${((h + 11) % 12) + 1}:${String(m).padStart(2, '0')} ${h < 12 ? 'am' : 'pm'}`;
  }
  function dur(min) {
    min = Math.round(min);
    if (min < 60) return `${min} min`;
    const h = Math.floor(min / 60), m = min % 60;
    return m ? `${h} h ${m} min` : `${h} h`;
  }
  function ago(min) {
    min = Math.round(min);
    if (min < 1) return 'just now';
    if (min < 60) return `${min} min ago`;
    if (min < 1440) return `${Math.round(min / 60)} h ago`;
    return `${Math.round(min / 1440)} d ago`;
  }

  // ---------- live crowd reports ----------
  // A report ages with the simulated clock. It is "confirmed" once two or more people
  // agree and agreement clearly outweighs disagreement; one report is "unconfirmed".
  function signalState(s, now) {
    const T = D.SIGNAL_TYPES[s.type];
    const age = s.age + (now - D.trip.now);
    if (age < 0 || age >= T.ttl) return null;
    const net = s.confirms - s.denies;
    if (net <= 0) return null;
    const confirmed = s.confirms >= 2 && s.confirms >= 2 * s.denies;
    return { ...s, age, ttl: T.ttl, label: T.label, icon: T.icon, confirmed, freshness: 1 - age / T.ttl };
  }
  function activeSignals(signals, now) {
    return signals.map(s => signalState(s, now)).filter(Boolean);
  }
  // What the live reports change about a place right now.
  function liveState(placeId, now, signals) {
    const st = { closed: null, liftOut: null, queue: 0, queueSig: null, crowded: null, quiet: null, music: null, fresh: [], soldOut: [], all: [] };
    for (const s of activeSignals(signals, now)) {
      if (s.place !== placeId) continue;
      st.all.push(s);
      if (s.type === 'closed') st.closed = s;
      if (s.type === 'lift') st.liftOut = s;
      if (s.type === 'line') { st.queue = Math.max(st.queue, s.minutes || 10); st.queueSig = s; }
      if (s.type === 'crowded') st.crowded = s;
      if (s.type === 'quiet') st.quiet = s;
      if (s.type === 'music') st.music = s;
      if (s.type === 'fresh') st.fresh.push(s);
      if (s.type === 'soldout' && s.dish) st.soldOut.push(s.dish);
    }
    return st;
  }

  // ---------- reviews: score the dish, weight the recent and the verified ----------
  const HALF_LIFE = 3 * 1440; // a review's weight halves every three days
  function reviewScore(list, now) {
    let w = 0, sum = 0, recent = [], n = 0;
    for (const r of list) {
      const age = r.age + (now - D.trip.now);
      if (age < 0) continue; // not written yet at this simulated time
      const wt = (r.verified ? 1 : 0.3) * Math.pow(0.5, age / HALF_LIFE);
      w += wt; sum += wt * r.stars; n++;
      if (age <= 180) recent.push({ ...r, age });
    }
    if (!n) return { score: null, rank: null, n: 0, recent: [] };
    recent.sort((a, b) => a.age - b.age);
    const nowScore = recent.length ? recent.reduce((s, r) => s + r.stars, 0) / recent.length : null;
    // Ranking pulls a thin record toward a neutral prior, so one glowing review cannot outrank
    // three good ones. The displayed score stays the plain weighted average.
    const rank = (sum + PRIOR_W * PRIOR) / (w + PRIOR_W);
    return { score: sum / w, rank, n, recent, nowScore };
  }
  const PRIOR = 3.5, PRIOR_W = 1;
  function dishReviews(dishId, now, reviews) { return reviewScore(reviews.filter(r => r.dish === dishId), now); }
  function placeReviews(placeId, now, reviews) { return reviewScore(reviews.filter(r => r.place === placeId), now); }
  function bestDishes(placeId, now, reviews, signals) {
    const live = liveState(placeId, now, signals);
    return D.dishes.filter(d => d.place === placeId).map(d => {
      const rv = dishReviews(d.id, now, reviews);
      return { dish: d, ...rv, soldOut: live.soldOut.includes(d.id), fresh: live.fresh.some(s => s.dish === d.id) };
    }).sort((a, b) => (b.rank || 0) - (a.rank || 0));
  }

  // ---------- taste memory: more like what I had ----------
  function jaccard(a, b) {
    const A = new Set(a), B = new Set(b);
    let i = 0; for (const x of A) if (B.has(x)) i++;
    return i / (A.size + B.size - i || 1);
  }
  function tasteProfile(history) {
    const liked = history.filter(h => h.rating >= 4).map(h => dishById[h.dish]).filter(Boolean);
    const disliked = history.filter(h => h.rating <= 2).map(h => dishById[h.dish]).filter(Boolean);
    return { liked, disliked };
  }
  // Dishes like the ones you loved, available now, excluding the exact dishes you already had.
  function moreLike(history, now, reviews, signals, opts) {
    const { liked, disliked } = tasteProfile(history);
    const had = new Set(history.map(h => h.dish));
    const out = [];
    for (const d of D.dishes) {
      if (had.has(d.id) && !(opts && opts.includeHad)) continue;
      const p = byId[d.place];
      if (!(now >= p.open[0] && now < p.open[1])) continue;
      const live = liveState(p.id, now, signals);
      if (live.soldOut.includes(d.id) || (live.closed && live.closed.confirmed)) continue;
      let best = null, sim = 0;
      for (const l of liked) { const j = jaccard(d.flavour, l.flavour); if (j > sim) { sim = j; best = l; } }
      if (!best || sim < 0.3) continue;
      const anti = Math.max(0, ...disliked.map(x => jaccard(d.flavour, x.flavour)));
      const rv = dishReviews(d.id, now, reviews);
      const shared = d.flavour.filter(f => best.flavour.includes(f));
      out.push({ dish: d, place: p, because: best, shared, sim, anti, rv, score: sim * 2 + (rv.rank ? (rv.rank - 3) * 0.4 : 0) - anti });
    }
    return out.sort((a, b) => b.score - a.score);
  }

  // ---------- routing ----------
  function buildGraph(opts, now, signals) {
    const adj = {};
    const add = (a, b, e) => { (adj[a] = adj[a] || []).push({ to: b, e }); (adj[b] = adj[b] || []).push({ to: a, e }); };
    const pt = id => D.nodes[id] || byId[id];
    for (const e of D.edges) {
      if (opts.stepFree && e.steps) continue;
      const a = D.nodes[e.a], b = D.nodes[e.b];
      add(e.a, e.b, { ...e, m: Math.hypot(a.x - b.x, a.y - b.y) * M_PER_PX });
    }
    for (const p of D.places) {
      const n = D.nodes[p.at];
      add(p.id, p.at, { name: 'entrance', m: Math.hypot(p.x - n.x, p.y - n.y) * M_PER_PX });
    }
    return { adj, pt, speed: opts.easy ? 55 : 78 };
  }
  function shortest(g, src) {
    const dist = { [src]: 0 }, prev = {}, meters = { [src]: 0 }, done = new Set();
    for (;;) {
      let u = null, best = Infinity;
      for (const k in dist) if (!done.has(k) && dist[k] < best) { best = dist[k]; u = k; }
      if (u === null) break;
      done.add(u);
      for (const { to, e } of g.adj[u] || []) {
        const mins = e.m / g.speed + (e.wait || 0);
        const cost = mins * (e.scenic ? 0.88 : 1); // prefer the walk that is itself worth taking
        if (dist[u] + cost < (dist[to] ?? Infinity)) {
          dist[to] = dist[u] + cost; prev[to] = { from: u, e }; meters[to] = meters[u] + e.m;
        }
      }
    }
    return { dist, prev, meters };
  }
  function leg(g, sp, from, to) {
    const ids = [to], es = [];
    let cur = to;
    while (cur !== from) { const p = sp.prev[cur]; if (!p) return null; es.unshift(p.e); cur = p.from; ids.unshift(cur); }
    const m = es.reduce((s, e) => s + e.m, 0);
    const minutes = es.reduce((s, e) => s + e.m / g.speed + (e.wait || 0), 0);
    const names = [...new Set(es.map(e => e.name).filter(n => n !== 'entrance'))];
    return { from, to, m, minutes, pts: ids.map(id => g.pt(id)), names, scenic: es.some(e => e.scenic), steps: es.some(e => e.steps), shaded: es.some(e => e.shaded) };
  }

  // ---------- understanding the request ----------
  const WORDS = { one: 1, two: 2, three: 3, four: 4, five: 5, an: 1, a: 1 };
  const KEYWORDS = [
    [/\b(music|jazz|concert|live|band|orchestra|records?|vinyl)\b/, 'music'],
    [/\b(art|gallery|murals?|museum|neon|signs)\b/, 'art'],
    [/\b(architecture|buildings?|design|tiles?)\b/, 'architecture'],
    [/\b(dessert|sweet|chocolate|mousse|gelato|ice cream|cake|tiramisu)\b/, 'dessert'],
    [/\b(coffee|espresso|cafe|café)\b/, 'coffee'],
    [/\b(food|eat|hungry|dinner|lunch|snack|bread|pasta|bite|dish|dishes)\b/, 'food'],
    [/\b(quiet|calm|peaceful|relax|rest|sit|tired|break)\b/, 'quiet'],
    [/\b(garden|plants|green|nature|park|palms?)\b/, 'garden'],
    [/\b(view|sunset|skyline|photos?|rooftop)\b/, 'view'],
    [/\b(history|historic|old|vintage)\b/, 'history'],
    [/\b(books?|bookshop|read)\b/, 'books'],
    [/\b(shop|shopping|buy)\b/, 'shopping'],
    [/\b(science|stars|planetarium|space)\b/, 'science'],
  ];
  function parse(text, base) {
    const t = ' ' + (text || '').toLowerCase().replace(/[’']/g, "'") + ' ';
    const r = { tags: {}, avoid: [], minutes: null, deadline: null, easy: null, stepFree: null, free: null, surprise: false, kids: null, taste: false, heard: [] };
    for (const [re, tag] of KEYWORDS) {
      const m = t.match(re);
      if (!m) continue;
      const neg = new RegExp(`\\b(no|not|without|skip|avoid|hate)\\s+(\\w+\\s+)?${m[0].trim()}`).test(t);
      if (neg) r.avoid.push(tag); else r.tags[tag] = 1;
    }
    let m;
    if ((m = t.match(/(\d+(?:\.\d+)?|one|two|three|four|five|an|a)\s*(?:and a half\s*)?(hours?|hrs?|h)\b/))) {
      r.minutes = (WORDS[m[1]] || parseFloat(m[1])) * 60 + (/and a half/.test(m[0]) ? 30 : 0);
    } else if ((m = t.match(/half an hour/))) r.minutes = 30;
    else if ((m = t.match(/(\d+)\s*(min|mins|minutes)\b/))) r.minutes = +m[1];
    if ((m = t.match(/(?:show|back|before|by|until|dinner|reservation)[^0-9]{0,12}(\d{1,2})(?::(\d{2}))?\s*(am|pm)?/))) {
      let h = +m[1]; const mm = +(m[2] || 0);
      if ((m[3] === 'pm' || (!m[3] && h < 12 && h >= 1)) && h < 12) h += 12;
      r.deadline = h * 60 + mm;
    }
    if (/not (much|a lot of) walk|little walk|short walk|tired|sore feet|easy pace|slow/.test(t)) r.easy = true;
    if (/wheelchair|step[- ]?free|no stairs|stroller|pram|walker|mobility/.test(t)) r.stepFree = true;
    if (/\b(free|no money|cheap|budget)\b/.test(t)) r.free = true;
    if (/surprise|anything|wild ?card|dealer's choice|you choose|whatever/.test(t)) r.surprise = true;
    if (/\b(kids?|children|family|son|daughter)\b/.test(t)) { r.kids = true; r.tags.kids = 1; }
    if (/what i had|what i ate|like (the|that) (mousse|bread|ricotta)|more like|similar|same kind|i loved/.test(t)) { r.taste = true; r.tags.food = r.tags.food || 0.6; r.tags.dessert = r.tags.dessert || 0.6; }
    if (r.tags.dessert && !r.tags.food) r.tags.food = 0.3;
    const T = D.TAGS;
    Object.keys(r.tags).filter(k => k !== 'kids').forEach(k => r.heard.push(T[k] || k));
    if (r.taste) r.heard.push('more like what you loved');
    if (r.avoid.length) r.heard.push('not ' + r.avoid.map(k => T[k] || k).join(', '));
    if (r.minutes) r.heard.push(dur(r.minutes));
    if (r.deadline) r.heard.push('back by ' + clock(r.deadline));
    if (r.easy) r.heard.push('easy pace');
    if (r.stepFree) r.heard.push('step-free');
    if (r.free) r.heard.push('free things');
    if (r.kids) r.heard.push('with kids');
    if (r.surprise) r.heard.push('surprise me');
    return r;
  }

  // ---------- the planner ----------
  // ctx: { now, deadline, tags, avoid, easy, stepFree, free, serendipity (0..1), hideSponsored,
  //        history, reviews, signals, learned (tag -> weight from feedback) }
  function scoreStop(p, arrive, ctx, mode, covered) {
    covered = covered || new Set();
    const live = liveState(p.id, arrive, ctx.signals);
    const why = [];
    if (ctx.avoid.some(a => p.tags.includes(a))) return null;
    if (ctx.hideSponsored && p.sponsored) return null;
    if (live.closed && live.closed.confirmed) return null;
    const stepFree = p.stepFree && !live.liftOut;
    if (ctx.stepFree && !stepFree) return null;
    if (ctx.free && p.cost > 0) return null;

    let rel = 0; const matched = [];
    for (const t of p.tags) {
      const w = ((ctx.tags[t] || 0) + (ctx.learned[t] || 0)) * (covered.has(t) ? 0.3 : 1); // a second stop for the same wish counts less
      if (w > 0) { rel += w; if (ctx.tags[t]) matched.push(D.TAGS[t] || t); }
    }
    // Taste memory: a dish here like one you loved.
    let taste = null;
    if (ctx.taste || ctx.tags.food || ctx.tags.dessert) {
      const like = moreLike(ctx.history, arrive, ctx.reviews, ctx.signals, { includeHad: true }).filter(x => x.place.id === p.id)[0];
      if (like) { taste = like; rel += (ctx.taste ? 1.6 * like.sim + 0.5 : 0.8 * like.sim) * (covered.has('#taste') ? 0.3 : 1); }
    }
    if (matched.length) why.push({ k: 'match', t: 'Matches: ' + matched.join(', ') });
    if (taste) why.push({ k: 'taste', t: taste.dish.id === taste.because.id ? `You rated the ${taste.dish.name.toLowerCase()} here ${'★'.repeat(5)}` : `Like the ${taste.because.name.toLowerCase()} you loved: ${taste.dish.name}` });

    // Moments: only if the arrival falls in the window, and only on a trustworthy source.
    let moment = null, wait = 0;
    for (const mo of p.moments || []) {
      if (arrive <= mo.end && arrive + 12 >= mo.start) { moment = mo; wait = Math.max(0, mo.start - arrive); break; }
    }
    const visit = arrive + wait;
    if (visit < p.open[0] || visit + p.dwell > p.open[1]) return null;
    let mb = 0;
    if (moment) {
      const age = p.src.age + (arrive - D.trip.now);
      const stale = p.src.kind === 'community' ? age > 360 : age > 1440 && p.src.kind !== 'computed';
      if (!stale) { mb = 1.1; why.push({ k: 'moment', t: `Only now: ${moment.label}, ${clock(moment.start)}` }); }
      else why.push({ k: 'warn', t: `${moment.label} is on an old report, so I am not counting on it` });
    }
    // Live crowd signals.
    let live_b = 0;
    for (const f of live.fresh) { live_b += 0.6; why.push({ k: 'live', t: `${f.confirms} people say: fresh ${dishById[f.dish] ? dishById[f.dish].name.toLowerCase() : 'batch'} (${ago(f.age)})` }); }
    if (live.music) { live_b += 0.5; why.push({ k: 'live', t: `Live music reported ${ago(live.music.age)}` }); }
    if (live.quiet && (ctx.tags.quiet || ctx.easy)) { live_b += 0.4; why.push({ k: 'live', t: `Reported quiet ${ago(live.quiet.age)}` }); }
    if (live.crowded) { live_b -= 0.4; why.push({ k: 'warn', t: `Very busy: ${live.crowded.confirms} reports in the last ${Math.max(1, Math.round(live.crowded.age))} min` }); }
    if (live.queueSig) why.push({ k: 'warn', t: `Queue about ${live.queue} min (${live.queueSig.confirms} reports, ${ago(live.queueSig.age)}); I added it to the time` });
    if (live.closed) { live_b -= 0.8; why.push({ k: 'warn', t: `1 person reported it closed ${ago(live.closed.age)}; unconfirmed` }); }
    if (live.liftOut && !ctx.stepFree) why.push({ k: 'warn', t: `Lift reported out of service (${live.liftOut.confirms} reports); stairs only` });
    // Reviews: right now beats all-time.
    const rv = placeReviews(p.id, arrive, ctx.reviews);
    let rb = 0;
    if (rv.rank) rb = (rv.rank - 3.5) * 0.25;
    if (rv.nowScore != null && rv.recent.length) { rb += (rv.nowScore - 3.5) * 0.2; }

    const novelty = 1 - p.pop;
    const ser = mode === 'wild' ? 1.4 : ctx.serendipity;
    const value = 2 * rel + mb + live_b + rb + ser * novelty * 1.4 - (p.cost >= 2 ? 0.15 : 0);
    if (p.sponsored) why.push({ k: 'paid', t: 'Sponsored partner. It pays to be listed; it cannot pay for its rating or its place in your plan.' });
    if (mode === 'wild' && rel === 0) why.push({ k: 'wild', t: 'Not what you asked for. Few visitors find it, and it fits your time.' });
    if (p.access && !ctx.stepFree) why.push({ k: 'warn', t: p.access });
    return { p, rel, value, visit, wait: wait + live.queue, leave: visit + live.queue + p.dwell, moment: mb ? moment : null, why, live, rv, taste, novelty };
  }

  function plan(ctx) {
    const g = buildGraph({ stepFree: ctx.stepFree, easy: ctx.easy }, ctx.now, ctx.signals);
    const sp = {}; const S = id => (sp[id] = sp[id] || shortest(g, id));
    const home = D.trip.hotel;
    const cand = D.places.filter(p => p.kind !== 'home');
    const walkPen = ctx.easy ? 0.09 : 0.035;
    const maxWalk = ctx.easy ? 2200 : 4200;

    function evaluate(seq, mode) {
      let t = ctx.now, cur = home, m = 0, walkMin = 0, value = 0, idle = 0; const stops = [], legs = [], covered = new Set();
      for (const id of seq) {
        const L = leg(g, S(cur), cur, id); if (!L) return null;
        const arrive = t + L.minutes;
        const st = scoreStop(byId[id], arrive, ctx, mode, covered); if (!st) return null;
        if (!(mode === 'wild' || st.rel > 0 || ctx.surprise)) return null; // best fit and easy pace only include what you asked for
        byId[id].tags.forEach(x => { if (ctx.tags[x]) covered.add(x); }); if (st.taste) covered.add('#taste');
        legs.push(L); stops.push(st); m += L.m; walkMin += L.minutes; value += st.value; idle += st.wait;
        t = st.leave; cur = id;
      }
      const back = leg(g, S(cur), cur, home); if (!back) return null;
      legs.push(back); m += back.m; walkMin += back.minutes;
      const end = t + back.minutes;
      if (end > ctx.deadline || m > maxWalk) return null;
      const score = value - walkMin * walkPen - idle * 0.02 + (legs.some(l => l.scenic) ? 0.15 : 0);
      return { seq, stops, legs, m, walkMin, end, spare: ctx.deadline - end, score };
    }
    function search(mode, maxLen) {
      const ids = cand.map(p => p.id), out = [];
      const rec = (seq) => {
        if (seq.length) { const r = evaluate(seq, mode); if (!r) return; out.push(r); }
        if (seq.length >= maxLen) return;
        for (const id of ids) if (!seq.includes(id)) rec([...seq, id]);
      };
      rec([]);
      return out.sort((a, b) => b.score - a.score || a.m - b.m || a.seq.join().localeCompare(b.seq.join()));
    }
    const same = (a, b) => a && b && a.seq.length === b.seq.length && a.seq.every(x => b.seq.includes(x));
    const overlap = (a, b) => a.seq.filter(x => b.seq.includes(x)).length;

    if (ctx.only) { const r = evaluate(ctx.only, 'wild'); return r ? [{ id: 'here', title: 'Take me there', sub: 'Just this stop, back before your show', ...r }] : []; }
    const best = search('fit', 3);
    const A = best[0] || null;
    let B = null;
    if (A) {
      const pool = search('fit', 2).map(r => ({ ...r, eScore: r.score - r.walkMin * 0.06 })).sort((a, b) => b.eScore - a.eScore);
      B = pool.find(r => !same(r, A) && r.score >= A.score * 0.45 && r.m < A.m) || pool.find(r => !same(r, A)) || null;
    }
    const wild = search('wild', 3).filter(r => r.stops.some(s => s.rel === 0 && s.novelty >= 0.5));
    const C = wild.find(r => (!A || overlap(r, A) < Math.min(2, r.seq.length)) && (!B || !same(r, B))) || null;
    const plans = [];
    if (A) plans.push({ id: 'best', title: 'Best fit', sub: 'The strongest match for what you asked', ...A });
    if (B) plans.push({ id: 'easy', title: 'Easy pace', sub: 'Less walking, fewer stops', ...B });
    if (C) plans.push({ id: 'wild', title: 'Wildcard', sub: 'One thing you would not have searched for', ...C });
    return plans;
  }

  // Proactive nudge: one, only when something matching starts soon and close by.
  function nudge(ctx, dismissed) {
    const g = buildGraph({ stepFree: ctx.stepFree, easy: ctx.easy }, ctx.now, ctx.signals);
    const sp = shortest(g, D.trip.hotel);
    let best = null;
    for (const p of D.places) {
      if (dismissed.includes(p.id) || ctx.avoid.some(a => p.tags.includes(a))) continue;
      const rel = p.tags.reduce((s, t) => s + (ctx.tags[t] || 0) + (ctx.learned[t] || 0), 0);
      if (rel <= 0) continue;
      const L = leg(g, sp, D.trip.hotel, p.id); if (!L) continue;
      for (const mo of p.moments || []) {
        const lead = mo.start - ctx.now;
        if (lead >= L.minutes && lead <= 30 && (!best || lead < best.lead)) best = { p, mo, lead, walk: L.minutes };
      }
    }
    return best;
  }

  root.LM = { clock, dur, ago, parse, plan, nudge, liveState, activeSignals, placeReviews, dishReviews, bestDishes, moreLike, tasteProfile, byId, dishById, M_PER_PX };
})(typeof window !== 'undefined' ? window : globalThis);
