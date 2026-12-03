// Living Maps — transport services and fare rules.
//
// Two kinds of fact live here and are never mixed:
//   fares[]       published prices, each with its source URL, the date we read it, what it
//                 applies to and what it does not. Prices change: the app shows the date.
//   assumptions   speeds, waits and walking pace this prototype uses to estimate times. None
//                 is a published timetable; every screen that uses one says "estimate".
// An unknown is stored as null with a reason, and the app shows the reason.
var LM_TRANSPORT = {
  retrieved: '2026-12-03',
  services: {
    walk: { name: 'Walk', kind: 'walk', speedMpm: 75, note: 'Along mapped streets, footpaths and pedestrian bridges (OpenStreetMap). Indoor resort paths are not modelled.' },
    deuce: {
      name: 'RTC Deuce (bus)', kind: 'bus', operator: 'Regional Transportation Commission of Southern Nevada',
      speedMpm: 200, wait: 12, boardMin: 1,
      stopsS: ['bus-sb-ti', 'bus-sb-mirage', 'bus-sb-caesars', 'bus-sb-bellagio', 'bus-sb-parkmgm', 'bus-sb-excalibur'],
      stopsN: ['bus-nb-mgm', 'bus-nb-polo', 'bus-nb-ph', 'bus-nb-paris', 'bus-nb-harrahs', 'bus-nb-venetian'],
      access: 'RTC buses are wheelchair accessible (kneeling, ramp).',
      note: 'Runs along Las Vegas Boulevard. Strip traffic varies widely; ride times are estimates.',
    },
    monorail: {
      name: 'Las Vegas Monorail', kind: 'monorail', operator: 'Las Vegas Monorail',
      speedMpm: 450, wait: 6, boardMin: 4,
      stations: ['mono-mgm', 'mono-horseshoe', 'mono-flamingo', 'mono-linq', 'mono-convention', 'mono-westgate', 'mono-sahara'],
      access: 'Stations are behind the east-side resorts; allow time to walk through the resort to the platform.',
      note: 'East of the Strip. Useful for the Convention Center; less so for west-side resorts.',
    },
    aria: {
      name: 'ARIA Express (free tram)', kind: 'tram', operator: 'MGM Resorts', free: true,
      speedMpm: 300, wait: 5, boardMin: 2,
      stations: ['tram-park-mgm', 'tram-crystals', 'tram-bellagio'],
      hours: null, hoursWhy: 'Published hours differ between sources we read (one says 8 am–2 am daily, another Mon–Thu 8 am–9 pm). Check MGM Resorts before relying on it.',
    },
    mandalay: {
      name: 'Mandalay Bay–Luxor–Excalibur tram (free)', kind: 'tram', operator: 'MGM Resorts', free: true,
      speedMpm: 300, wait: 6, boardMin: 2,
      stations: ['tram-excalibur', 'tram-mandalay'],
      hours: null, hoursWhy: 'Schedules we read conflict. The northbound line stops at Luxor; the express runs Mandalay Bay ↔ Excalibur.',
    },
    rideshare: {
      name: 'Rideshare or taxi', kind: 'car', speedMpm: 330, wait: 8, boardMin: 3,
      price: null, priceWhy: 'No published fare: prices vary by time and demand. Enter a quote from your app and the comparison will use it.',
      note: 'Resorts have designated rideshare pickup zones, often in the garage; the zone is set by the resort, not this map.',
    },
    drive: { name: 'Drive', kind: 'car', speedKmh: 95, roadFactor: 1.25,
      note: 'straight-line distance between corridor points × 1.25 at 95 km/h, plus each stop\'s assumed detour; a planning estimate, not a road route.' },
    bayRail: {
      name: 'BART to Millbrae, then Caltrain', kind: 'rail',
      legs: [
        { from: 'sfo-bart', to: 'millbrae', by: 'BART', minutes: null },
        { from: 'millbrae', to: 'sunnyvale', by: 'Caltrain', minutes: null },
      ],
      minutesWhy: 'Depends on which trains connect at Millbrae; check the BART and Caltrain planners.',
      note: 'Cross-platform transfer at Millbrae. Pay with Clipper (the Next Generation Clipper launched on 2025-12-10).',
    },
  },
  fares: [
    { id: 'rtc-2h', service: 'deuce', product: '2-hour pass', price: 6, per: 'person', validMin: 120,
      applies: 'RTC Strip & Downtown Express and the Deuce, visitor fare', notFor: 'Residential (local) fares are lower and need eligibility.',
      buy: 'rideRTC app, ticket machines at stops', source: 'https://rtcws.rtcsnv.com/mobile/geoFares.html', checked: '2026-12-03' },
    { id: 'rtc-24h', service: 'deuce', product: '24-hour pass', price: 8, per: 'person', validMin: 1440,
      applies: 'RTC Strip & Downtown Express and the Deuce, visitor fare; valid 24 hours from activation', notFor: 'Not valid on the Monorail or the resort trams (the trams are free anyway).',
      buy: 'rideRTC app, ticket machines at stops', source: 'https://rtcws.rtcsnv.com/mobile/geoFares.html', checked: '2026-12-03' },
    { id: 'rtc-3d', service: 'deuce', product: '3-day pass', price: 20, per: 'person', validMin: 4320,
      applies: 'RTC Strip & Downtown Express and the Deuce, visitor fare', notFor: '',
      buy: 'rideRTC app, ticket machines at stops', source: 'https://rtcws.rtcsnv.com/mobile/geoFares.html', checked: '2026-12-03' },
    { id: 'mono-single-online', service: 'monorail', product: 'Single ride (online eTicket)', price: 5.5, per: 'person', validMin: 0,
      applies: 'One ride, bought online before travel', notFor: 'At the station a single ride is $6.',
      buy: 'lvmonorail.com', source: 'https://www.lvmonorail.com/ticket-information/', checked: '2026-12-03' },
    { id: 'mono-single-station', service: 'monorail', product: 'Single ride (station)', price: 6, per: 'person', validMin: 0,
      applies: 'One ride, bought at a station machine', notFor: '',
      buy: 'Station ticket machines', source: 'https://www.lvmonorail.com/ticket-information/', checked: '2026-12-03' },
    { id: 'mono-1day-online', service: 'monorail', product: '24-hour pass (online)', price: 13.45, per: 'person', validMin: 1440,
      applies: 'Unlimited rides for 24 hours from first gate use', notFor: 'At the station the 1-day pass is $15.',
      buy: 'lvmonorail.com', source: 'https://www.lvmonorail.com/ticket-information/', checked: '2026-12-03' },
    { id: 'tram-free', service: 'aria', product: 'Free', price: 0, per: 'person', validMin: 0, applies: 'ARIA Express', notFor: '', source: 'MGM Resorts (free resort tram)', checked: '2026-12-03' },
    { id: 'tram-free-mb', service: 'mandalay', product: 'Free', price: 0, per: 'person', validMin: 0, applies: 'Mandalay Bay–Luxor–Excalibur tram', notFor: '', source: 'MGM Resorts (free resort tram)', checked: '2026-12-03' },
  ],
  childFree: { monorail: 'Children 5 and under ride free (lvmonorail.com).' },
  assumptions: [
    'Walking pace: 75 m a minute; 60 when you ask for an easy pace.',
    'Deuce: an average wait of 12 minutes and 200 m a minute on the Strip. Not a timetable.',
    'Monorail: an average wait of 6 minutes, plus 4 minutes to reach the platform through the resort.',
    'Free trams: an average wait of 5–6 minutes. Their hours are uncertain, so plans that need one show a fallback.',
    'Rideshare: an 8-minute wait and 330 m a minute; no price until you enter a quote.',
  ],
};
if (typeof module !== 'undefined') module.exports = LM_TRANSPORT;
