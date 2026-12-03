/* Living Maps: the fictional district of Lumen Bay.
   Every place, event, time and source below is INVENTED for this prototype.
   It is inspired by an evening on a resort boulevard, not a map of one.
   Times are minutes after midnight. Coordinates are on a 1000 x 1000 canvas. */
(function (root) {
  'use strict';

  const H = (h, m) => h * 60 + (m || 0);

  // Street intersections: three avenues (West Promenade, the Boulevard, East Lane)
  // crossed by five streets.
  const COLS = { W: 200, C: 500, E: 800 };
  const ROWS = [120, 330, 540, 750, 920];
  const nodes = {};
  for (const [k, x] of Object.entries(COLS)) ROWS.forEach((y, i) => { nodes[k + (i + 1)] = { x, y }; });

  // Edges. flags: steps (stairs on a pedestrian bridge), scenic, shaded, indoor, wait (minutes at a crossing)
  const E = (a, b, name, f) => Object.assign({ a, b, name }, f || {});
  const edges = [
    E('W1', 'W2', 'Canal Walk', { scenic: true, shaded: true }),
    E('W2', 'W3', 'Canal Walk', { scenic: true, shaded: true }),
    E('W3', 'W4', 'West Promenade'), E('W4', 'W5', 'West Promenade'),
    E('C1', 'C2', 'the Boulevard'), E('C2', 'C3', 'the Boulevard'),
    E('C3', 'C4', 'the Boulevard'), E('C4', 'C5', 'the Boulevard'),
    E('E1', 'E2', 'East Lane'), E('E2', 'E3', 'East Lane'),
    E('E3', 'E4', 'East Lane', { shaded: true }), E('E4', 'E5', 'East Lane'),
    E('W1', 'C1', 'North Road'), E('C1', 'E1', 'North Road', { wait: 2 }),
    E('W2', 'C2', 'Canal Street'), E('C2', 'E2', 'Canal Street footbridge', { steps: true }),
    E('W3', 'C3', 'Plaza Way'), E('C3', 'E3', 'Mosaic Passage', { scenic: true, shaded: true, indoor: true }),
    E('W4', 'C4', 'Garden Row'), E('C4', 'E4', 'Garden Row footbridge', { steps: true }),
    E('W5', 'C5', 'South Arc'), E('C5', 'E5', 'South Arc', { wait: 2 }),
    E('C4', 'E5', 'Palm Court path', { scenic: true, shaded: true }),
  ];

  // Moments that repeat: the lagoon fountain runs on the hour and half hour.
  const fountainMoments = [];
  for (let h = 12; h < 24; h++) for (const m of [0, 30]) fountainMoments.push({ start: H(h, m), end: H(h, m + 6), label: 'Fountain show' });

  // src.age is minutes since the fact was last confirmed (at the prototype's start time).
  const places = [
    { id: 'aurora', name: 'Hotel Aurora & Aurora Theatre', kind: 'home', x: 880, y: 600, at: 'E3', tags: [], dwell: 0, cost: 0, stepFree: true, open: [0, H(24)], pop: 1,
      blurb: 'Where you are staying. Your show, “Tide”, is in the theatre downstairs.', src: { name: 'Your booking', kind: 'you', age: 0 } },

    { id: 'velluto', name: 'Caffè Velluto', kind: 'food', x: 575, y: 285, at: 'C2', tags: ['dessert', 'coffee'], dwell: 20, cost: 1, stepFree: true, open: [H(7), H(23)], pop: 0.5,
      blurb: 'An espresso bar inside a food hall. Chocolate mousse served in small glass jars.',
      moments: [{ start: H(17), end: H(17, 40), label: 'A fresh tray of mousse jars comes out' }], src: { name: 'Venue feed', kind: 'venue', age: 8 } },
    { id: 'forno', name: 'Forno Sole', kind: 'food', x: 270, y: 600, at: 'W3', tags: ['food', 'bread'], dwell: 35, cost: 2, stepFree: true, open: [H(11, 30), H(22)], pop: 0.6,
      blurb: 'A trattoria with a wood oven. Warm bread with whipped ricotta is the thing people come back for.',
      moments: [{ start: H(17, 30), end: H(18), label: 'Bread out of the wood oven' }], src: { name: 'Venue feed', kind: 'venue', age: 25 } },
    { id: 'atrium', name: 'Glass Atrium Conservatory', kind: 'garden', x: 425, y: 470, at: 'C3', tags: ['garden', 'quiet', 'architecture', 'free'], dwell: 20, cost: 0, stepFree: true, open: [H(9), H(21)], pop: 0.7,
      blurb: 'A cool glasshouse of palms and orchids under an iron-and-glass dome.', src: { name: 'City open data', kind: 'city', age: 2880 } },
    { id: 'rehearsal', name: 'Harbor Hall', kind: 'music', x: 760, y: 165, at: 'E1', tags: ['music', 'free'], dwell: 30, cost: 0, stepFree: true, open: [H(15, 50), H(16, 50)], pop: 0.2,
      blurb: 'The resident orchestra opens its afternoon rehearsal to the public. Doors close when it starts.',
      moments: [{ start: H(16), end: H(16, 10), label: 'Open orchestra rehearsal' }], src: { name: 'Venue feed', kind: 'venue', age: 40 } },
    { id: 'trio', name: 'Plaza Steps', kind: 'music', x: 545, y: 585, at: 'C3', tags: ['music', 'free', 'lively', 'outdoor'], dwell: 20, cost: 0, stepFree: true, open: [H(17, 15), H(18, 15)], pop: 0.45,
      blurb: 'A jazz trio plays most evenings. You can listen from the plaza without climbing the steps.',
      moments: [{ start: H(17, 15), end: H(17, 55), label: 'Live jazz trio' }], src: { name: 'Community report', kind: 'community', age: 190 } },
    { id: 'fountain', name: 'Lagoon Fountain', kind: 'view', x: 650, y: 410, at: 'C3', tags: ['view', 'free', 'kids'], dwell: 10, cost: 0, stepFree: true, open: [H(11), H(24)], pop: 0.95,
      blurb: 'Water and light, set to music. Everyone finds this one.', moments: fountainMoments, src: { name: 'Venue schedule', kind: 'venue', age: 300 } },
    { id: 'neon', name: 'Neon Archive', kind: 'art', x: 135, y: 245, at: 'W2', tags: ['art', 'history', 'architecture'], dwell: 50, cost: 2, stepFree: false, open: [H(10), H(19)], pop: 0.4,
      access: 'Gravel paths in the sign yard', blurb: 'A yard of rescued signs from demolished hotels, relit one by one.',
      moments: [{ start: H(16, 30), end: H(16, 40), label: 'Guided tour of the sign yard' }, { start: H(17, 30), end: H(17, 40), label: 'Guided tour of the sign yard' }], src: { name: 'Venue feed', kind: 'venue', age: 120 } },
    { id: 'terrace', name: 'Skyline Terrace', kind: 'view', x: 875, y: 785, at: 'E4', tags: ['view', 'quiet'], dwell: 25, cost: 1, stepFree: true, open: [H(12), H(23)], pop: 0.6,
      blurb: 'A rooftop garden reached by lift. The best seat for the sunset over the ridge.',
      moments: [{ start: H(18, 22), end: H(18, 48), label: 'Sunset over the ridge, 6:42 pm' }], src: { name: 'Sun calculator', kind: 'computed', age: 0 } },
    { id: 'mosaic', name: 'Mosaic Passage', kind: 'art', x: 700, y: 520, at: 'E3', tags: ['architecture', 'art', 'free'], dwell: 10, cost: 0, stepFree: true, open: [H(6), H(24)], pop: 0.3,
      blurb: 'A cool tiled arcade that joins Plaza Way to East Lane. Look up.', src: { name: 'City open data', kind: 'city', age: 43200 } },
    { id: 'bookshop', name: 'Lantern Bookshop', kind: 'quiet', x: 290, y: 770, at: 'W4', tags: ['books', 'quiet'], dwell: 20, cost: 0, stepFree: true, open: [H(10), H(18)], pop: 0.15,
      blurb: 'Two floors of travel writing and armchairs nobody asks you to leave.', src: { name: 'Venue feed', kind: 'venue', age: 1440 } },
    { id: 'vinyl', name: 'Vinyl Vault', kind: 'music', x: 215, y: 875, at: 'W5', tags: ['music', 'shopping', 'quiet'], dwell: 25, cost: 0, stepFree: true, open: [H(12), H(21)], pop: 0.2,
      blurb: 'A record shop with listening booths. Headphones on, world off.', src: { name: 'Venue feed', kind: 'venue', age: 600 } },
    { id: 'gelato', name: 'Gelato Lab', kind: 'food', x: 420, y: 700, at: 'C4', tags: ['dessert', 'kids'], dwell: 15, cost: 1, stepFree: true, open: [H(11), H(23)], pop: 0.7, sponsored: true,
      blurb: 'Gelato made in front of you. A paying partner of Living Maps.', src: { name: 'Partner feed', kind: 'partner', age: 5 } },
    { id: 'chapel', name: 'Chapel of Small Hours', kind: 'quiet', x: 115, y: 455, at: 'W3', tags: ['architecture', 'quiet', 'history'], dwell: 15, cost: 0, stepFree: false, open: [H(9), H(18)], pop: 0.1,
      access: 'Three steps at the door', blurb: 'A tiny adobe chapel older than every hotel around it.', src: { name: 'City open data', kind: 'city', age: 10080 } },
    { id: 'alley', name: 'Painted Alley', kind: 'art', x: 355, y: 160, at: 'C1', tags: ['art', 'free', 'outdoor'], dwell: 15, cost: 0, stepFree: true, open: [0, H(24)], pop: 0.35,
      blurb: 'A service alley turned open-air gallery. The murals change every spring.', src: { name: 'Community report', kind: 'community', age: 4320 } },
    { id: 'market', name: 'Night Market Hall', kind: 'food', x: 610, y: 885, at: 'C5', tags: ['food', 'lively', 'kids'], dwell: 30, cost: 1, stepFree: true, open: [H(17), H(23)], pop: 0.8,
      blurb: 'Thirty stalls under one roof. Loud, bright and good value.', src: { name: 'Venue feed', kind: 'venue', age: 60 } },
    { id: 'planetarium', name: 'Star Dome', kind: 'science', x: 790, y: 885, at: 'E5', tags: ['science', 'kids'], dwell: 35, cost: 2, stepFree: true, open: [H(10), H(20)], pop: 0.4,
      blurb: 'A small planetarium. Shows start on the hour.', moments: [{ start: H(16, 50), end: H(17), label: 'Planetarium show' }, { start: H(17, 50), end: H(18), label: 'Planetarium show' }], src: { name: 'Venue feed', kind: 'venue', age: 90 } },
    { id: 'courtyard', name: 'Shade Courtyard', kind: 'quiet', x: 600, y: 700, at: 'C4', tags: ['quiet', 'rest', 'free'], dwell: 15, cost: 0, stepFree: true, open: [0, H(24)], pop: 0.2,
      blurb: 'Benches, misting fans and a water fountain. A place to sit that costs nothing.', src: { name: 'City open data', kind: 'city', age: 20160 } },
    { id: 'mall', name: 'Galleria Flagship', kind: 'shop', x: 385, y: 355, at: 'C2', tags: ['shopping'], dwell: 30, cost: 1, stepFree: true, open: [H(10), H(22)], pop: 0.9, sponsored: true,
      blurb: 'A large shopping arcade. A paying partner of Living Maps.', src: { name: 'Partner feed', kind: 'partner', age: 3 } },
    { id: 'garden', name: 'Palm Court Garden', kind: 'garden', x: 690, y: 835, at: 'C5', tags: ['garden', 'quiet', 'free', 'outdoor', 'kids'], dwell: 20, cost: 0, stepFree: true, open: [H(6), H(22)], pop: 0.5,
      blurb: 'Date palms, shaded paths and a children’s splash pad.', src: { name: 'City open data', kind: 'city', age: 20160 } },
  ];

  // Dishes: the map ranks the dish, not only the restaurant.
  // flavour tags drive "more like what I had".
  const D = (id, place, name, price, flavour, extra) => Object.assign({ id, place, name, price, flavour }, extra || {});
  const dishes = [
    D('mousse', 'velluto', 'Chocolate mousse in a jar', 7, ['chocolate', 'creamy', 'sweet', 'cold']),
    D('affogato', 'velluto', 'Affogato', 6, ['coffee', 'creamy', 'sweet', 'cold']),
    D('cornetto', 'velluto', 'Pistachio cornetto', 5, ['pastry', 'sweet', 'nutty']),
    D('ricotta', 'forno', 'Warm bread with whipped ricotta', 12, ['bread', 'creamy', 'cheese', 'warm']),
    D('cacio', 'forno', 'Cacio e pepe', 21, ['pasta', 'cheese', 'savoury', 'warm']),
    D('tiramisu', 'forno', 'Tiramisu', 10, ['coffee', 'creamy', 'sweet', 'chocolate']),
    D('fiordilatte', 'gelato', 'Fior di latte gelato', 6, ['creamy', 'sweet', 'cold']),
    D('darkchoc', 'gelato', 'Dark chocolate sorbet', 6, ['chocolate', 'sweet', 'cold']),
    D('bao', 'market', 'Braised pork bao', 9, ['savoury', 'warm', 'bread']),
    D('elote', 'market', 'Grilled street corn', 7, ['savoury', 'cheese', 'spicy', 'warm']),
    D('mochi', 'market', 'Black sesame mochi', 6, ['sweet', 'nutty', 'cold']),
  ];

  // Reviews: short, dish-level, timestamped. age = minutes ago. verified = posted at the venue
  // during a visit (the phone was there), not proof of purchase.
  const R = (place, dish, stars, text, age, verified) => ({ place, dish, stars, text, age, verified });
  const reviews = [
    R('velluto', 'mousse', 5, 'Dense, not too sweet. Get it before the evening rush.', 35, true),
    R('velluto', 'mousse', 5, 'The jar is tiny. Worth every spoonful.', 260, true),
    R('velluto', 'mousse', 2, 'Today’s batch was grainy. Ask if a fresh tray is coming.', 75, true),
    R('velluto', 'affogato', 4, 'Strong espresso, good gelato.', 1500, true),
    R('velluto', 'cornetto', 3, 'Fine. The mousse is the reason to come.', 4300, false),
    R('forno', 'ricotta', 5, 'Bread straight from the oven. The ricotta is whipped to order.', 18, true),
    R('forno', 'ricotta', 5, 'I came back for this twice in one trip.', 2900, true),
    R('forno', 'cacio', 3, 'Over-salted tonight.', 140, true),
    R('forno', 'cacio', 5, 'Silky. Tossed at the table.', 9000, true),
    R('forno', 'tiramisu', 4, 'Light and boozy.', 5000, false),
    R('gelato', 'fiordilatte', 4, 'Clean milk flavour.', 50, true),
    R('gelato', 'darkchoc', 5, 'Tastes like 80% chocolate, no dairy.', 400, false),
    R('market', 'bao', 5, 'Pillowy. Queue moves fast.', 12, true),
    R('market', 'elote', 4, 'Messy and great.', 95, true),
    R('market', 'mochi', 3, 'Good, a bit chewy.', 2000, true),
    R('terrace', null, 5, 'Got here at 6:20 and found a seat. Sunset was unreal.', 1440, true),
    R('trio', null, 5, 'They played two Monk tunes. Free and lovely.', 1500, true),
    R('neon', null, 4, 'Tour guide knows every sign’s story. Wear flat shoes.', 3000, true),
    R('rehearsal', null, 5, 'Sat ten metres from the cellos. Free!', 2880, true),
    R('atrium', null, 4, 'Ten degrees cooler inside. A real break.', 600, true),
  ];

  // Live crowd reports (the Waze idea, for experiences). age = minutes ago,
  // confirms/denies from other people nearby. ttl = how long a report of this type lives.
  const SIGNAL_TYPES = {
    line:    { label: 'Queue', icon: '⏳', ttl: 30, verb: 'reported a queue' },
    soldout: { label: 'Sold out', icon: '✕', ttl: 180, verb: 'reported sold out' },
    fresh:   { label: 'Fresh batch', icon: '✦', ttl: 45, verb: 'reported a fresh batch' },
    music:   { label: 'Music on', icon: '♪', ttl: 40, verb: 'reported live music' },
    crowded: { label: 'Very busy', icon: '●', ttl: 30, verb: 'reported it very busy' },
    quiet:   { label: 'Quiet now', icon: '○', ttl: 40, verb: 'reported it quiet' },
    lift:    { label: 'Lift out of service', icon: '⚠', ttl: 240, verb: 'reported the lift out' },
    closed:  { label: 'Closed early', icon: '⛔', ttl: 240, verb: 'reported it closed' },
  };
  const S = (id, place, type, age, confirms, denies, extra) => Object.assign({ id, place, type, age, confirms, denies }, extra || {});
  const signals = [
    S('s1', 'velluto', 'line', 6, 3, 0, { minutes: 15 }),
    S('s2', 'terrace', 'lift', 22, 4, 0),
    S('s3', 'forno', 'fresh', 4, 2, 0, { dish: 'ricotta' }),
    S('s4', 'fountain', 'crowded', 9, 6, 1),
    S('s5', 'chapel', 'closed', 50, 1, 0),
    S('s6', 'gelato', 'soldout', 30, 2, 0, { dish: 'darkchoc' }),
    S('s7', 'atrium', 'quiet', 14, 2, 0),
  ];

  // What you ate earlier on this trip: the map's taste memory (kept on this device in the product).
  const history = [
    { dish: 'mousse', when: 'Yesterday, 9:10 pm', rating: 5, note: 'Unforgettable. Find me more like this.' },
    { dish: 'ricotta', when: 'Yesterday, 1:30 pm', rating: 5, note: 'The bread was still warm.' },
    { dish: 'cacio', when: 'Two days ago', rating: 2, note: 'Too salty for me.' },
  ];

  const TAGS = {
    music: 'music', food: 'food', dessert: 'something sweet', coffee: 'coffee', art: 'art', architecture: 'architecture',
    history: 'history', garden: 'gardens', quiet: 'quiet', view: 'views', books: 'books', shopping: 'shopping',
    science: 'science', kids: 'kids', lively: 'lively', rest: 'a place to sit', free: 'free', outdoor: 'outdoors', bread: 'bread',
  };

  root.LM_DATA = {
    nodes, edges, places, dishes, reviews, signals, SIGNAL_TYPES, history, TAGS, H,
    district: 'Lumen Bay',
    trip: { hotel: 'aurora', show: { name: 'Tide', at: H(19, 30), buffer: 15 }, now: H(15, 45) },
  };
})(typeof window !== 'undefined' ? window : globalThis);
