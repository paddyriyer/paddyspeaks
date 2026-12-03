// Living Maps — the image library. Every image is ILLUSTRATIVE: AI-generated, never a visitor's
// photograph and never a photograph of the place on a given day. The app shows each one with its
// note. `from` records where the file came from so it can be replaced without guessing.
//
// The current files are crops of the author's own concept boards (generated artwork; the boards'
// interface overlays are cut away). They are small. docs/LIVING-MAPS.md § Images lists the slots,
// the brief for each and how to replace them at full resolution.
var LM_IMAGERY = {
  places: {
    caesars: { src: 'img/lib/caesars-forecourt.webp', w: 292, h: 283, alt: 'Classical statues and columns at a resort forecourt at dusk', note: 'Illustrative image (AI-generated), not a photograph of Caesars Palace', from: 'Concept board 04, Caesars panel' },
    'caesar-statue': { src: 'img/lib/caesars-forecourt.webp', w: 292, h: 283, alt: 'A marble statue in front of classical columns', note: 'Illustrative image (AI-generated), not a photograph of the statue', from: 'Concept board 04, Caesars panel' },
    amalfi: { src: 'img/lib/amalfi-bread-ricotta.webp', w: 578, h: 313, alt: 'Golden rosemary bread beside a bowl of whipped ricotta', note: 'Illustrative image (AI-generated), recreated from the author\'s dish; not a photograph', from: 'Concept board 01, Amalfi panel' },
    'bus-sb-ti': { src: 'img/lib/deuce-stop-gilleys.webp', w: 555, h: 313, alt: 'A double-decker bus at a Strip bus stop beside a saloon sign', note: 'Illustrative image (AI-generated). It does not show where the stop is: the map does, from OpenStreetMap', from: 'Concept board 04, bus panel' },
    gilleys: { src: 'img/lib/deuce-stop-gilleys.webp', w: 555, h: 313, alt: 'A saloon sign and a bus stop on the Strip sidewalk', note: 'Illustrative image (AI-generated), not a photograph', from: 'Concept board 04, bus panel' },
    sfo: { src: 'img/lib/sfo-terminal.webp', w: 292, h: 273, alt: 'A traveller with a suitcase in a bright airport concourse', note: 'Illustrative image (AI-generated), not a photograph of SFO', from: 'Concept board 04, SFO panel' },
    'sfo-bart': { src: 'img/lib/sfo-terminal.webp', w: 292, h: 273, alt: 'An airport concourse', note: 'Illustrative image (AI-generated), not a photograph', from: 'Concept board 04, SFO panel' },
  },
};
if (typeof module !== 'undefined' && module.exports) module.exports = LM_IMAGERY;
