// Living Maps — Live Pulse: community reports.
//
// THIS IS NOT LIVE. Every report below is a SIMULATED SAMPLE written for this prototype, except
// those marked src 'author' (the author's own trip, historical) or src 'osm' (a mapped fact from
// OpenStreetMap). The app labels each one. None comes from Yelp, Waze, Google or any user.
// Seeded samples are never negative about a real business; closures and outages enter only
// through the simulation panel, labelled "Simulated event".
//
// at   minutes since Day 1 00:00 of the scenario (Day 2 5:00 pm = 1440 + 1020)
// ttl  minutes the report stays in force; after that it is shown as expired and ignores.
// kind see LM_PULSE_KINDS (each kind has a default lifetime and a meaning for the planner)
var LM_PULSE_KINDS = {
  photo: { label: 'Photo', ttl: 360, effect: 'none' },
  dish: { label: 'Dish', ttl: 0, effect: 'quality' },          // 0 = historical, never "live"
  queue: { label: 'Queue', ttl: 45, effect: 'wait' },
  crowd: { label: 'Crowd', ttl: 45, effect: 'crowd' },
  closure: { label: 'Closed', ttl: 240, effect: 'closed' },
  entrance: { label: 'Entrance tip', ttl: 1440, effect: 'none' },
  boarding: { label: 'Boarding', ttl: 0, effect: 'none' },
  access: { label: 'Accessibility', ttl: 720, effect: 'none' },
  elevator: { label: 'Lift out', ttl: 240, effect: 'stepfree' },
  free: { label: 'Free', ttl: 0, effect: 'none' },
  event: { label: 'Happening', ttl: 90, effect: 'timely' },
  parking: { label: 'Parking', ttl: 180, effect: 'none' },
  quiet: { label: 'Quiet seating', ttl: 240, effect: 'quiet' },
  amenity: { label: 'Amenity', ttl: 1440, effect: 'none' },
  detour: { label: 'Worth the detour', ttl: 0, effect: 'quality' },
};
var LM_PULSE = [
  { id: 'r-mousse', place: 'caffe-lavazza', kind: 'dish', src: 'author', at: 1440 + 600, ttl: 0,
    text: 'Chocolate mousse in a jar at Caffè Lavazza: the find of the trip.', img: 'img/mousse.webp', imgRecon: true, exp: 'mousse' },
  { id: 'r-bread', place: 'amalfi', kind: 'dish', src: 'author', at: 1440 + 1140, ttl: 0,
    text: 'Fresh rosemary bread with whipped ricotta at Amalfi. Order it first.', img: 'img/bread-ricotta.webp', imgRecon: true, exp: 'bread-ricotta' },
  { id: 'r-board-ti', place: 'bus-sb-ti', kind: 'boarding', src: 'osm', at: 0, ttl: 0,
    text: 'Southbound Deuce: OpenStreetMap places the stop "Southbound Las Vegas at Treasure Island" on the Strip sidewalk in front of TI. Check the pole sign for the route.' },
  { id: 'r-board-harrahs', place: 'bus-nb-harrahs', kind: 'boarding', src: 'osm', at: 0, ttl: 0,
    text: 'Northbound Deuce from the Caesars area: OpenStreetMap puts "Northbound Las Vegas at Harrah\'s" across the Strip from Caesars. Cross by the pedestrian bridge.' },
  { id: 'r-fountains-free', place: 'fountains', kind: 'free', src: 'osm', at: 0, ttl: 0,
    text: 'Free to watch from the public sidewalk. Show times are on the Bellagio\'s own site.' },
  { id: 'r-cons-photo', place: 'conservatory', kind: 'photo', src: 'sample', at: 1440 + 990, ttl: 360,
    text: 'Photo from the walkway this afternoon: the display is in full colour.', img: 'img/conservatory.webp', imgRecon: true, confirms: 3, denies: 0 },
  { id: 'r-cons-calm', place: 'conservatory', kind: 'crowd', src: 'sample', at: 1440 + 1035, ttl: 45,
    text: 'Calm right now, plenty of room on the path.', confirms: 0, denies: 0 },
  { id: 'r-cons-busy', place: 'conservatory', kind: 'crowd', src: 'sample', at: 1440 + 1055, ttl: 45, level: 'busy',
    text: 'Busy: a slow shuffle through the main room.', confirms: 2, denies: 0 },
  { id: 'r-amalfi-wait', place: 'amalfi', kind: 'queue', src: 'sample', at: 1440 + 1110, ttl: 45, wait: 15,
    text: 'About 15 minutes for a table without a reservation.', confirms: 1, denies: 0 },
  { id: 'r-forum-old', place: 'forum-shops', kind: 'crowd', src: 'sample', at: 1440 + 900, ttl: 45, level: 'busy',
    text: 'Packed near the fountain hall this afternoon.', confirms: 2, denies: 0 },
  { id: 'r-eataly-detour', place: 'eataly', kind: 'detour', src: 'sample', at: 1440 + 700, ttl: 0,
    text: 'Walk through even if you are not hungry; the bakery counter is a show.', confirms: 4, denies: 0 },
  { id: 'r-cons-quiet', place: 'conservatory', kind: 'quiet', src: 'sample', at: 1440 + 960, ttl: 240,
    text: 'Benches along the edges of the garden if you need to sit.', confirms: 1, denies: 0 },
  { id: 'r-forum-rest', place: 'forum-shops', kind: 'amenity', src: 'sample', at: 1440 + 600, ttl: 1440,
    text: 'Restrooms signposted off the main hall.', confirms: 1, denies: 0 },
  { id: 'r-ti-park', place: 'ti-parking', kind: 'parking', src: 'sample', at: 2880 + 450, ttl: 180,
    text: 'Plenty of spaces on the upper levels this morning.', confirms: 1, denies: 0 },
  { id: 'r-stmarks-event', place: 'st-marks', kind: 'event', src: 'sample', at: 2880 + 1080, ttl: 90,
    text: 'A singer performing in the square now.', confirms: 1, denies: 0 },
  { id: 'r-bliss-photo', place: 'bliss-dance', kind: 'photo', src: 'sample', at: 1440 + 640, ttl: 360,
    text: 'Best photographed from the path to the south.', confirms: 2, denies: 0 },
  { id: 'r-access-tram', place: 'tram-bellagio', kind: 'access', src: 'osm', at: 0, ttl: 0,
    text: 'OpenStreetMap tags the ARIA Express stations wheelchair=yes.' },
];
if (typeof module !== 'undefined') module.exports = { LM_PULSE, LM_PULSE_KINDS };
