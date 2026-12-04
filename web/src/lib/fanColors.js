// Lightstick colours for an artist's stage, by slug or name. Only groups with a well-known fan or lightstick
// colour are listed; everyone else gets the TicketNest holographic mix (undefined = the stage's default).
const FAN = {
  bts: [[157, 92, 255], [205, 160, 255]],
  blackpink: [[255, 84, 164], [255, 176, 214]],
  seventeen: [[250, 170, 182], [132, 168, 240]],
  twice: [[255, 164, 108], [255, 62, 156]],
  bigbang: [[255, 200, 48], [255, 232, 150]],
  exo: [[255, 240, 214], [196, 214, 240]],
  nct: [[130, 255, 96], [200, 255, 150]],
}
export const fanColors = (name) => FAN[(name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-')]
