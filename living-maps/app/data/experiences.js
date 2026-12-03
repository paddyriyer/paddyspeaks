// Living Maps — experiences: what happens at a place (a dish, a show, a walk through a room).
// The unit of intelligence is the experience, not the pin.
//
// src  'author'  the author's own experience on the trip this scenario reconstructs
//                (named in the essay "You Mapped the World"). Historical, not live.
//      'place'   a plain description of what the place is, from its own public identity
//                (a free conservatory, a sculpture). No claim about today.
// reviews: every review here is a SIMULATED SAMPLE written for the prototype. They are
// labelled so on every screen, are never negative about a real business, and are never
// presented as coming from Yelp, Google, Tripadvisor or anyone else.
// img: 'recon' images are AI-generated reconstructions, labelled on every screen.
var LM_EXPERIENCES = [
  { id: 'mousse', place: 'caffe-lavazza', name: 'Chocolate mousse served in a jar', kind: 'dish', tags: ['dessert'],
    src: 'author', diet: { veg: true, contains: ['dairy'], unknown: 'Egg and other allergens: ask at the counter.' },
    img: 'img/mousse.webp', imgNote: 'AI reconstruction, not a photo of the dish', price: null,
    story: 'The author\'s find on this trip: a chocolate mousse in a jar at Caffè Lavazza, inside Eataly at Park MGM. Good enough to start an argument with a phone.',
    reviews: [
      { stars: 5, text: 'Dense, not too sweet; the jar makes it easy to carry out.', ago: 26 * 60, verified: true },
      { stars: 5, text: 'Worth the walk through the market.', ago: 50 * 60, verified: true },
      { stars: 4, text: 'Rich. Share one if you just had lunch.', ago: 4 * 24 * 60, verified: false },
    ] },
  { id: 'espresso', place: 'caffe-lavazza', name: 'Espresso at an Italian coffee bar', kind: 'dish', tags: ['coffee'],
    src: 'place', diet: { veg: true, contains: [] }, img: 'img/espresso.webp', imgNote: 'AI reconstruction, not a photo of the venue',
    story: 'A Lavazza coffee bar inside Eataly: espresso the Italian way, standing or seated.',
    reviews: [
      { stars: 5, text: 'Proper espresso, pulled short.', ago: 3 * 60, verified: true },
      { stars: 4, text: 'Busy mid-morning; the counter moves fast.', ago: 20 * 60, verified: true },
    ] },
  { id: 'bread-ricotta', place: 'amalfi', name: 'Fresh rosemary bread with whipped ricotta', kind: 'dish', tags: ['food'],
    src: 'author', diet: { veg: true, contains: ['dairy', 'gluten'], unknown: 'Nuts and other allergens: ask your server.' },
    img: 'img/bread-ricotta.webp', imgNote: 'AI reconstruction, not the author\'s photo',
    story: 'The author\'s other find: fresh bread with whipped ricotta at Amalfi, inside Caesars Palace.',
    reviews: [
      { stars: 5, text: 'Warm bread, the ricotta whipped light. Order it first.', ago: 2 * 24 * 60, verified: true },
      { stars: 5, text: 'Could have made a meal of it.', ago: 5 * 24 * 60, verified: true },
    ] },
  { id: 'starbucks-coffee', place: 'starbucks-excalibur', name: 'Coffee you already know', kind: 'dish', tags: ['coffee'],
    src: 'place', diet: { veg: true, contains: [] }, reviews: [{ stars: 4, text: 'Fast, familiar, right in the resort.', ago: 90, verified: true }] },
  { id: 'cpc-coffee', place: 'central-park-cafe', name: 'Coffee and pastries', kind: 'dish', tags: ['coffee'], src: 'place', diet: { veg: true, contains: [] },
    reviews: [{ stars: 4, text: 'Handy before the bridge to Park MGM.', ago: 6 * 60, verified: true }] },
  { id: 'milano-coffee', place: 'gran-caffe-milano', name: 'Coffee bar', kind: 'dish', tags: ['coffee'], src: 'place', diet: { veg: true, contains: [] },
    reviews: [{ stars: 4, text: 'Good cappuccino; seats were free.', ago: 9 * 60, verified: false }] },
  { id: 'aria-pastry', place: 'aria-patisserie', name: 'Pastry and coffee', kind: 'dish', tags: ['coffee', 'dessert'], src: 'place', diet: { veg: true, contains: ['dairy', 'gluten'] },
    reviews: [{ stars: 5, text: 'Beautiful pastries; a calm corner.', ago: 30 * 60, verified: true }] },
  { id: 'bellagio-pastry', place: 'bellagio-patisserie', name: 'Patisserie counter', kind: 'dish', tags: ['dessert'], src: 'place', diet: { veg: true, contains: ['dairy', 'gluten'] },
    reviews: [{ stars: 4, text: 'Pretty and pricey; the chocolate is the thing.', ago: 3 * 24 * 60, verified: true }] },
  // ---- moments and walks (free unless marked) ----
  { id: 'conservatory-walk', place: 'conservatory', name: 'Walk through the Conservatory', kind: 'moment', tags: ['gardens', 'quiet', 'photo'], src: 'place',
    img: 'img/conservatory.webp', imgNote: 'AI reconstruction of a botanical display; the real one changes with the season',
    story: 'A free glass-roofed garden inside the Bellagio. The displays change with the seasons; we do not know the current one.' },
  { id: 'fountains-show', place: 'fountains', name: 'A fountain show from the sidewalk', kind: 'moment', tags: ['music', 'show', 'photo'], src: 'place',
    img: 'img/fountains.webp', imgNote: 'AI reconstruction',
    story: 'Water set to music on the lake in front of the Bellagio, free from the Las Vegas Blvd sidewalk. Show times: check the Bellagio site.' },
  { id: 'forum-ceilings', place: 'forum-shops', name: 'The Forum Shops\' painted sky and statues', kind: 'moment', tags: ['architecture', 'photo'], src: 'place',
    img: 'img/caesars.webp', imgNote: 'AI reconstruction of Roman-style resort architecture',
    story: 'A shopping street dressed as ancient Rome under a painted sky. Free to walk.' },
  { id: 'caesar-forecourt', place: 'caesar-statue', name: 'Caesars forecourt: statues and fountains', kind: 'moment', tags: ['architecture', 'photo'], src: 'place',
    story: 'The classical forecourt on the Strip side of Caesars Palace, free and outdoors.' },
  { id: 'st-marks', place: 'st-marks', name: 'St. Mark\'s Square under a painted sky', kind: 'moment', tags: ['architecture', 'music'], src: 'place',
    story: 'The Venetian\'s indoor square and canal. Street performers appear here at times; schedules are not held here.' },
  { id: 'liberty', place: 'liberty', name: 'The Statue of Liberty replica', kind: 'moment', tags: ['architecture', 'photo'], src: 'place' },
  { id: 'bliss', place: 'bliss-dance', name: 'Bliss Dance, a 40-foot sculpture', kind: 'moment', tags: ['art', 'photo'], src: 'place',
    story: 'A tall steel-mesh dancer in The Park, between New York-New York and Park MGM. Free, outdoors.' },
  { id: 'eiffel-view', place: 'eiffel', name: 'The Eiffel Tower replica from the street', kind: 'moment', tags: ['architecture', 'photo'], src: 'place' },
  { id: 'eataly-walk', place: 'eataly', name: 'A walk through an Italian market', kind: 'moment', tags: ['food', 'market'], src: 'place',
    story: 'Counters, a bakery and coffee in one hall at Park MGM. Free to walk through.' },
  { id: 'linq-walk', place: 'linq', name: 'The LINQ Promenade', kind: 'moment', tags: ['music', 'shopping', 'food'], src: 'place' },
  { id: 'gondola', place: 'gondolas', name: 'A gondola ride (ticketed)', kind: 'moment', tags: ['music', 'photo'], src: 'place', paid: true },
  { id: 'gallery', place: 'bellagio-gallery', name: 'The Bellagio Gallery of Fine Art (ticketed)', kind: 'moment', tags: ['art'], src: 'place', paid: true },
  { id: 'high-roller', place: 'high-roller', name: 'High Roller observation wheel (ticketed)', kind: 'moment', tags: ['view'], src: 'place', paid: true },
  { id: 'tehachapi-trains', place: 'tehachapi', name: 'Freight trains looping over themselves', kind: 'moment', tags: ['trains', 'history'], src: 'place',
    img: 'img/desert.webp', imgNote: 'AI reconstruction of a desert railway',
    story: 'A railway spiral where a long train passes over its own tail. No timetable for visitors.' },
  { id: 'mojave-hangars', place: 'mojave', name: 'Aviation history at a desert airport', kind: 'moment', tags: ['aviation', 'history'], src: 'place' },
  { id: 'seven-magic', place: 'seven-magic', name: 'Seven painted boulder towers in the desert', kind: 'moment', tags: ['art', 'photo'], src: 'place',
    story: 'A large public art installation just off I-15, free and outdoors.' },
  { id: 'mystere-show', place: 'mystere', name: 'Mystère (your ticket)', kind: 'moment', tags: ['show'], src: 'place', paid: true },
];
if (typeof module !== 'undefined') module.exports = LM_EXPERIENCES;
