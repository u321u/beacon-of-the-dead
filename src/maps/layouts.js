// Map layouts for Beacon of the Dead. Each layout is plain data read by World (environment), ZombieMap
// (gates, barriers, stations, quest) and ZombiesMode (objectives, boss). Both maps are original.
const P2 = Math.PI / 2;

export const HARBOR = {
  id: 'harbor', title: 'THE TERMINAL', tagline: 'Survive the Drowned. Restore power. Break the tide.',
  bestKey: 'deadtide.best', loops: [['rain_loop', 0.55], ['harbor_loop', 0.5]],
  bounds: { minX: -64, maxX: 64, minZ: -97, maxZ: 62 }, ground: null, ambient: 'zambient', coreLabel: 'Terminal',
  intro: 'Hold the Gatehouse. Earn points. Open the terminal.', lossTitle: 'THE TIDE TOOK YOU', songMsg: 'A bell rings out over the water',
  zoneNames: { gate: 'Gatehouse Lot', plaza: 'Crane Plaza', west: 'West Stacks', east: 'East Stacks', docks: 'Harbor Docks', pier: 'Pier 9' },
  zoneAt(x, z) {
    if (z < -59) return 'pier'; if (z > 34) return 'gate'; if (z < -30) return 'docks';
    if (Math.abs(x) < 14) return z > -20 ? 'plaza' : 'docks';
    return x < 0 ? 'west' : 'east';
  },
  startZone: 'gate', start: [-2, 50], fenceStyle: 'chain',
  gates: [
    { id: 'gA', x: 0, z: 34, w: 6, axis: 'x', cost: 750, a: 'gate', b: 'plaza' },
    { id: 'gB', x: -40, z: 34, w: 6, axis: 'x', cost: 1000, a: 'gate', b: 'west' },
    { id: 'gD', x: -14, z: 16.8, w: 3.6, axis: 'z', cost: 1000, a: 'plaza', b: 'west' },
    { id: 'gE', x: 14, z: 2, w: 3.6, axis: 'z', cost: 1250, a: 'plaza', b: 'east' },
    { id: 'gF', x: 0, z: -20, w: 6, axis: 'x', cost: 1250, a: 'plaza', b: 'docks', slide: -1 },
    { id: 'gG', x: -40, z: -30, w: 6, axis: 'x', cost: 1250, a: 'west', b: 'docks' },
    { id: 'gH', x: 40, z: -30, w: 6, axis: 'x', cost: 1250, a: 'east', b: 'docks' },
    { id: 'gI', x: 0, z: -58.6, w: 11.6, axis: 'x', cost: 1500, a: 'docks', b: 'pier', barricade: true },
  ],
  lines: [{ axis: 'x', c: 34, from: -61, to: 61 }, { axis: 'z', c: -14, from: -30, to: 34 }, { axis: 'z', c: 14, from: -30, to: 34 }, { axis: 'x', c: -20, from: -14, to: 14 }, { axis: 'x', c: -30, from: -61, to: -14 }, { axis: 'x', c: -30, from: 14, to: 61 }],
  barriers: [
    [-20, 58.6, 0, -1, 'gate'], [22, 58.6, 0, -1, 'gate'],
    [-60.6, 12, 1, 0, 'west'], [-60.6, -18, 1, 0, 'west'],
    [60.6, 22, -1, 0, 'east'], [60.6, -10, -1, 0, 'east'],
    [-30, -58.3, 0, 1, 'docks', true], [30, -58.3, 0, 1, 'docks', true],
    [-5.9, -72, 1, 0, 'pier', true], [5.9, -86, -1, 0, 'pier', true],
  ],
  racks: [['smg', 10, 57.6, Math.PI], ['ar', 12.7, 26, -P2], ['sg', -59.4, 0, P2], ['lmg', 59.4, 10, -P2]],
  ammo: [[-10, 57.95, Math.PI], [-13.35, 26, P2], [-26, -30.65, Math.PI], [26, -30.65, Math.PI], [-42.2, 8, P2], [25.8, -12, P2], [1.8, 13, P2], [-59.2, 52, P2]],
  crateSpots: [[6, -10, 0], [-30, -6, P2], [27.5, 14, P2], [-9, -50, 0], [20, 44, 0]],
  kiosks: [['hammerfall', -11.5, -15, P2], ['quickhands', -56, 22, P2], ['ironhide', 56, -20, -P2], ['secondwind', 24, -55, 0],
    ['deadeye', -11.5, -11.6, P2], ['longstride', -56, -6, P2], ['blastproof', 56, -2, -P2], ['packmule', 36, -55, 0]],
  press: [-20, -55], power: [59.5, 30, -P2], powerZone: 'east',
  crane: { panel: [10.2, -3.5] },
  elec: { x: 0, z: -20, half: 3.4, panel: [5, -18.2], label: 'electrify the dock gate' },
  beacons: [[-27, 20, 'West Stacks'], [-40, -50, 'Harbor Docks'], [0, -84, 'Pier 9']],
  reactor: { x: 0, z: -92, prompt: 'OVERLOAD THE REACTOR', where: 'the reactor at the end of Pier 9' },
  song: { kind: 'bell', spots: [[-53, -42], [43, 46], [-31, 26]] },
  boss: { name: 'THE TIDE WARDEN', sub: 'It came up with the reactor surge', spawn: [0, -45], win: 'THE TIDE IS BROKEN', winObj: 'The tide is broken. Survive as long as you like.' },
  showcase: { title: [[0, 4.5, 45], [-9, 6, -8]], shift: [0, 22], spots: [[-3, 6, 0.1, 0], [-0.6, 3.5, -0.2, 1], [1.8, 7, 0.3, 2], [-5.5, 2, 0.4, 3]], cam: [3, 3.2, 20], look: [0, 1.6, 0] },
  props: ['hb_container', 'hb_container_dent', 'hb_container20', 'hb_container_open', 'hb_container_lite', 'hb_container_far', 'hb_crane', 'hb_spreader', 'hb_stacker', // hero pieces
    'hb_gatehouse', 'hb_quay', 'hb_pier', 'hb_ship', 'hb_ship_far', 'hb_sts', 'hb_mast', 'hb_jersey', 'hb_drum', // (tools/blender/build_terminal.py)
    ...['fence_bay', 'fence_post', 'gate6', 'gate36', 'gate6_posts', 'gate36_posts', 'window', 'window_water', 'board0', 'board1', 'board2', 'rack', 'ammo', 'checkpoint', 'barricade', 'breaker', 'panel', 'coilpost',
      'reactor', 'lighttower', 'pallets', 'reel', 'dumpster', 'lashbin', 'tyres', 'cone', 'tarp', 'drain',
      'stackfit', 'cranefit', 'litter0', 'litter1', 'litter2', 'weeds', 'locks', 'rope', 'luggage', 'shroud', 'gascage', 'hydrant', 'signpost', 'lifering', 'handtruck'].map((n) => 'hb_' + n), // second pass (tools/blender/build_terminal_kit.py)
    'wooden_crate_01', 'ocean_buoy', 'dock_crate', 'dock_bollard'], // + Forma dock props (tools/props/texture_props.py)
};

// ASHFALL DEPOT: a dead mining town at night. Rail yard → station → sawmill / smeltworks → mine mouth.
export const DEPOT = {
  id: 'depot', title: 'ASHFALL DEPOT', tagline: 'Ash is falling on the old mining town. Light the furnaces. Wake the Foreman.',
  bestKey: 'deadtide.best.depot', loops: [['harbor_loop', 0.35]],
  bounds: { minX: -64, maxX: 64, minZ: -64, maxZ: 64 }, ground: '#6e665e', ambient: 'zdepot', coreLabel: 'Depot',
  intro: 'Hold the Rail Yard. Earn points. Light the furnaces.', lossTitle: 'BURIED IN ASH', songMsg: 'A lantern flickers back to life',
  zoneNames: { yard: 'Rail Yard', station: 'Depot Station', mill: 'Sawmill', smelt: 'Smeltworks', mine: 'Mine Mouth' },
  zoneAt(x, z) {
    if (z > 20) return 'yard'; if (z < -20) return 'mine';
    if (Math.abs(x) < 18) return 'station';
    return x < 0 ? 'mill' : 'smelt';
  },
  startZone: 'yard', start: [0, 46], fenceStyle: 'wall',
  gates: [
    { id: 'dA', x: 0, z: 20, w: 6, axis: 'x', cost: 750, a: 'yard', b: 'station' },
    { id: 'dB', x: -40, z: 20, w: 6, axis: 'x', cost: 1000, a: 'yard', b: 'mill' },
    { id: 'dC', x: 40, z: 20, w: 6, axis: 'x', cost: 1250, a: 'yard', b: 'smelt' },
    { id: 'dD', x: -18, z: 0, w: 4, axis: 'z', cost: 1000, a: 'station', b: 'mill' },
    { id: 'dE', x: 18, z: 0, w: 4, axis: 'z', cost: 1000, a: 'station', b: 'smelt' },
    { id: 'dF', x: 0, z: -20, w: 6, axis: 'x', cost: 1500, a: 'station', b: 'mine' },
    { id: 'dG', x: -40, z: -20, w: 6, axis: 'x', cost: 1250, a: 'mill', b: 'mine' },
    { id: 'dH', x: 40, z: -20, w: 6, axis: 'x', cost: 1250, a: 'smelt', b: 'mine' },
  ],
  lines: [{ axis: 'x', c: 20, from: -60, to: 60 }, { axis: 'x', c: -20, from: -60, to: 60 }, { axis: 'z', c: -18, from: -20, to: 20 }, { axis: 'z', c: 18, from: -20, to: 20 }],
  barriers: [
    [-24, 58.6, 0, -1, 'yard'], [26, 58.6, 0, -1, 'yard'],
    [-58.6, 8, 1, 0, 'mill'], [-58.6, -10, 1, 0, 'mill'],
    [58.6, 10, -1, 0, 'smelt'], [58.6, -8, -1, 0, 'smelt'],
    [-30, -58.6, 0, 1, 'mine'], [30, -58.6, 0, 1, 'mine'],
  ],
  racks: [['smg', -8, 21.5, 0], ['ar', 16.5, 10, -P2], ['sg', -57.5, 14, P2], ['lmg', 57.5, -14, -P2]],
  ammo: [[22, 20.65, 0], [-17.35, -10, P2], [-18.65, -12, -P2], [18.65, 12, P2], [-22, -20.65, Math.PI], [-58, -60.2, 0], [27, -18.2, 0], [-28, 5.8, 0], [-3, -8.2, 0], [58.2, 39, -P2]],
  crateSpots: [[8, 6, 0], [-34, -6, P2], [34, 4, P2], [-12, -40, 0], [24, 40, 0]],
  kiosks: [['hammerfall', -16.5, 10, P2], ['quickhands', -57, -2, P2], ['ironhide', 57, 2, -P2], ['secondwind', 12, 57, Math.PI],
    ['deadeye', 16.5, -10, -P2], ['longstride', -14, -57, 0], ['blastproof', 46, -57, 0], ['packmule', -46, 57, Math.PI]],
  press: [20, -50], power: [-57.5, -15.5, P2], powerZone: 'mill',
  crane: null,
  elec: { x: 0, z: -20, half: 3.4, panel: [5, -18.2], label: 'electrify the mine gate' },
  beacons: [[-40, 8, 'Sawmill'], [40, -6, 'Smeltworks'], [-36, 40, 'Rail Yard']],
  reactor: { x: 0, z: -54, prompt: 'STOKE THE FURNACE HEART', where: 'the Furnace Heart in the mine mouth' },
  song: { kind: 'lantern', spots: [[-52, 40], [52, -40], [12, -14]] },
  boss: { name: 'THE ASH FOREMAN', sub: 'He climbed out of the furnace', spawn: [0, -40], win: 'THE FURNACE GOES COLD', winObj: 'The Foreman is ash. Survive as long as you like.' },
  showcase: { title: [[-1, 1.9, 45], [4, 4.6, 22]], spots: [[-3, 36, 0.1, 0], [-0.6, 33.5, -0.2, 1], [1.8, 37, 0.3, 2], [-5.5, 32, 0.4, 3]], cam: [3, 3.2, 50], look: [0, 1.6, 30] },
  props: ['ad_bounds', 'ad_station', 'ad_yard', 'ad_mill', 'ad_smelt', 'ad_mine',
    ...['door6', 'door4', 'rail6', 'rail4', 'window', 'pier', 'bay0', 'bay1', 'bay2', 'bay3', 'loco', 'handcar', 'sleepers', 'rails', 'coalpile', 'signal', 'pole', 'barrels', 'crates', 'orecart', 'baggage', 'forge', 'ingots', 'heart', 'winch', 'props', 'sluice', 'lantern', 'bits0', 'bits1', 'bits2'].map((n) => 'hb_dk_' + n), // build_depot_kit.py
    'hb_board0', 'hb_board1', 'hb_board2', 'hb_rack', 'hb_ammo', 'hb_breaker', 'hb_panel', 'hb_coilpost', 'hb_weeds'], // hero pieces (tools/blender/build_depot.py)
};

// BLACKWOOD MUSEUM: an original indoor map. A natural history museum locked in for the night.
//   Entrance Hall (start, south) · Rotunda (centre, skylight + raised dais) · Fossil Hall (west) ·
//   Hall of Engines (east, raised Engine Gallery reached by stairs) · Archives (north, the Meteorite vault).
// Building footprint x -48..48, z -40..40; a narrow street outside where the Drowned gather at the windows.
export const MUSEUM = {
  id: 'museum', title: 'BLACKWOOD MUSEUM', tagline: 'Locked in after closing. Something in the vault is waking up.',
  bestKey: 'deadtide.best.museum', loops: [['harbor_loop', 0.22]],
  bounds: { minX: -53, maxX: 53, minZ: -45, maxZ: 45 }, ground: '#3e3a36', ambient: 'zmuseum', coreLabel: 'Museum',
  intro: 'Hold the Entrance Hall. Earn points. Open the galleries.', lossTitle: 'ADDED TO THE COLLECTION', songMsg: 'A music box starts to play',
  zoneNames: { hall: 'Entrance Hall', rotunda: 'Rotunda', fossils: 'Fossil Hall', machines: 'Hall of Engines', archive: 'Archives', outside: 'Street' },
  zoneAt(x, z) {
    if (Math.abs(x) > 48 || Math.abs(z) > 40) return 'outside';
    if (z > 16 && Math.abs(x) < 16) return 'hall'; if (z < -16 && Math.abs(x) < 16) return 'archive';
    if (Math.abs(x) < 16) return 'rotunda'; return x < 0 ? 'fossils' : 'machines';
  },
  startZone: 'hall', start: [0, 35], fenceStyle: 'wall', wallStyle: 'plaster', wallH: 7,
  gates: [
    { id: 'mA', x: 0, z: 16, w: 5, axis: 'x', cost: 750, a: 'hall', b: 'rotunda' },
    { id: 'mB', x: -16, z: 30, w: 4, axis: 'z', cost: 1000, a: 'hall', b: 'fossils' },
    { id: 'mC', x: 16, z: 30, w: 4, axis: 'z', cost: 1000, a: 'hall', b: 'machines' },
    { id: 'mD', x: -16, z: 0, w: 4, axis: 'z', cost: 1000, a: 'rotunda', b: 'fossils' },
    { id: 'mE', x: 16, z: 0, w: 4, axis: 'z', cost: 1250, a: 'rotunda', b: 'machines' },
    { id: 'mF', x: 0, z: -16, w: 5, axis: 'x', cost: 1500, a: 'rotunda', b: 'archive' },
    { id: 'mG', x: -16, z: -30, w: 4, axis: 'z', cost: 1250, a: 'fossils', b: 'archive' },
    { id: 'mH', x: 16, z: -30, w: 4, axis: 'z', cost: 1250, a: 'machines', b: 'archive' },
  ],
  lines: [{ axis: 'x', c: 16, from: -16, to: 16 }, { axis: 'x', c: -16, from: -16, to: 16 }, { axis: 'z', c: -16, from: -40, to: 40 }, { axis: 'z', c: 16, from: -40, to: 40 }],
  barriers: [
    [-10, 40, 0, -1, 'hall'], [10, 40, 0, -1, 'hall'],
    [-48, 20, 1, 0, 'fossils'], [-48, -20, 1, 0, 'fossils'],
    [48, 15, -1, 0, 'machines'], [48, -10, -1, 0, 'machines'],
    [-8, -40, 0, 1, 'archive'], [8, -40, 0, 1, 'archive'],
  ],
  racks: [['smg', -15.4, 22, P2], ['ar', 15.4, -8, -P2], ['sg', -47.4, 8, P2], ['lmg', 47.4, 4, -P2]],
  ammo: [[-9, 16.65, 0], [-16.65, 14, -P2], [16.65, -14, P2], [8, -16.65, Math.PI], [-15.35, -8, P2], [-37.2, -5, P2], [39.5, -39.15, 0, 2.4], [12, 13.2, Math.PI], [5.2, 28, -P2]],
  crateSpots: [[-8, 24, 0], [0, -9.5, 0], [-24, -18, P2], [24, -4, P2], [0, -23, P2]],
  kiosks: [['hammerfall', -15.3, 8, P2], ['quickhands', -47.3, 30, P2], ['ironhide', 47.3, -20, -P2], ['secondwind', 11, -38.3, 0],
    ['deadeye', -15.3, -35, P2], ['longstride', -47.3, -30, P2], ['blastproof', 16.7, -36, P2], ['packmule', -4, 38.3, Math.PI]],
  press: [-11, -37], power: [47.3, 30, -P2], powerZone: 'machines',
  crane: null,
  elec: { x: 0, z: -16, half: 2.5, panel: [5, -14.2], label: 'electrify the archive doorway' },
  beacons: [[-32, 28, 'Fossil Hall'], [0, 0, 'Rotunda'], [36, 20, 'Hall of Engines']],
  reactor: { x: 0, z: -35, prompt: 'TOUCH THE METEORITE', where: 'the Meteorite in the Archives vault' },
  song: { kind: 'lantern', spots: [[-44, -37], [44, 36], [-13, 37]] },
  boss: { name: 'THE CURATOR', sub: 'Something old woke up inside the vault', spawn: [0, -25], win: 'THE MUSEUM IS QUIET', winObj: 'The Curator is dust. Survive as long as you like.' },
  showcase: { title: [[0.5, 2.8, 15], [-6, 4, -5]], shift: [-6, -19], spots: [[-3, 24, 0.1, 0], [-0.6, 22, -0.2, 1], [1.8, 25, 0.3, 2], [-5.5, 21, 0.4, 3]], cam: [3, 3.2, 38], look: [0, 1.6, 20] },
  // raised floors (walkable tops; the space under them is solid) - used by world nav and the builder
  gallery: { x0: 30, x1: 47.6, z0: -39.6, z1: -26, h: 2.4, stairX: [40, 43] },
  props: ['mu_shell', 'mu_hall', 'mu_rotunda', 'mu_whale', 'mu_fossil', 'mu_engines', 'mu_archive', // hero pieces (tools/blender/build_museum.py)
    ...['door5', 'door4', 'case5', 'case4', 'bay0', 'bay1', 'bay2', 'bay3', 'pilaster', 'window', 'bust', 'urn', 'skull', 'armour', 'globe', 'rope', 'cabinet', 'bench', 'desk', 'ladder', 'sarc', 'dynamo', 'diver', 'crates', 'stand', 'flywheel', 'orrery', 'bits0', 'bits1', 'bits2', 'raptor', 'ptero', 'tusks', 'jaw', 'slabf', 'nest', 'engine', 'motor', 'scope', 'bench2', 'cards', 'trolley', 'books', 'clock', 'palm', 'statue', 'medal', 'pendant', 'flag', 'rug', 'runner'].map((n) => 'hb_mk_' + n), // build_museum_kit.py
    'hb_board0', 'hb_board1', 'hb_board2', 'hb_rack', 'hb_ammo', 'hb_breaker', 'hb_panel', 'hb_coilpost'],
};

// SALTMARROW LIGHTHOUSE: an original island map cut off by the storm.
//   Wreck Beach (start, south) · Cannery (centre) · Ice House (west) · Keeper's Cottage (east) ·
//   Tidal Caves (north-west, floods at high tide) · Lighthouse (north-east, the lamp is a weapon).
// Quest: power the ice-house generator, repair the radio, foghorn and lamp lens, then signal the passing ship.
// The tide and the lamp live in maps/saltmarrow.js.
export const SALTMARROW = {
  id: 'saltmarrow', title: 'SALTMARROW LIGHTHOUSE', tagline: 'Cut off by the storm. The tide is rising. Something keeps the light.',
  bestKey: 'deadtide.best.saltmarrow', loops: [['rain_loop', 0.7], ['harbor_loop', 0.45]],
  bounds: { minX: -64, maxX: 64, minZ: -64, maxZ: 64 }, ground: '#7a705c', ambient: 'zambient', coreLabel: 'Island',
  intro: 'Hold Wreck Beach. Earn points. Watch the tide.', lossTitle: 'LOST TO THE TIDE', songMsg: 'A ship\'s bell tolls in the fog',
  zoneNames: { beach: 'Wreck Beach', cannery: 'Cannery', ice: 'Ice House', cottage: "Keeper's Cottage", caves: 'Tidal Caves', light: 'Lighthouse' },
  zoneAt(x, z) {
    if (z > 20) return 'beach'; if (z < -20) return x < 0 ? 'caves' : 'light';
    if (Math.abs(x) < 18) return 'cannery';
    return x < 0 ? 'ice' : 'cottage';
  },
  startZone: 'beach', start: [0, 46], fenceStyle: 'wall', wallTex: 'coast_land_rocks_01', // dry-stone island walls
  gates: [
    { id: 'sA', x: 0, z: 20, w: 6, axis: 'x', cost: 750, a: 'beach', b: 'cannery' },
    { id: 'sB', x: -40, z: 20, w: 6, axis: 'x', cost: 1000, a: 'beach', b: 'ice' },
    { id: 'sC', x: 40, z: 20, w: 6, axis: 'x', cost: 1000, a: 'beach', b: 'cottage' },
    { id: 'sD', x: -18, z: 0, w: 4, axis: 'z', cost: 1000, a: 'cannery', b: 'ice' },
    { id: 'sE', x: 18, z: 0, w: 4, axis: 'z', cost: 1000, a: 'cannery', b: 'cottage' },
    { id: 'sF', x: -9, z: -20, w: 6, axis: 'x', cost: 1250, a: 'cannery', b: 'caves' },
    { id: 'sG', x: 9, z: -20, w: 6, axis: 'x', cost: 1500, a: 'cannery', b: 'light' },
    { id: 'sH', x: -40, z: -20, w: 6, axis: 'x', cost: 1250, a: 'ice', b: 'caves' },
    { id: 'sI', x: 40, z: -20, w: 6, axis: 'x', cost: 1250, a: 'cottage', b: 'light' },
    { id: 'sJ', x: 0, z: -42, w: 5, axis: 'z', cost: 1000, a: 'caves', b: 'light' },
  ],
  // the two east-west walls run to the map edge (+-64): stopping at +-60 left a walkable strip at each end, so the
  // player could leave Wreck Beach around the wall into the Ice House or the Keeper's Cottage without opening a gate
  lines: [{ axis: 'x', c: 20, from: -64, to: 64 }, { axis: 'x', c: -20, from: -64, to: 64 }, { axis: 'z', c: -18, from: -20, to: 20 }, { axis: 'z', c: 18, from: -20, to: 20 }, { axis: 'z', c: 0, from: -60, to: -20 }],
  barriers: [
    [-24, 58.6, 0, -1, 'beach', true], [26, 58.6, 0, -1, 'beach', true], // up out of the surf
    [-58.6, 8, 1, 0, 'ice'], [-58.6, -10, 1, 0, 'ice'],
    [58.6, 10, -1, 0, 'cottage'], [58.6, -8, -1, 0, 'cottage'],
    [-30, -58.6, 0, 1, 'caves', true], [30, -58.6, 0, 1, 'light'],
  ],
  racks: [['smg', -8, 21.5, 0], ['ar', 16.5, 10, -P2], ['sg', -57.5, 14, P2], ['lmg', 57.5, -14, -P2]],
  ammo: [[22, 20.65, 0], [-17.35, -10, P2], [-18.65, -12, -P2], [18.65, 12, P2], [-22, -20.65, Math.PI], [-58, -60.2, 0], [27, -18.2, 0], [-28, 5.8, 0], [-3, -8.2, 0], [58.2, 39, -P2]],
  crateSpots: [[8, 6, 0], [-34, -6, P2], [34, 4, P2], [-12, -40, 0], [24, 40, 0]],
  kiosks: [['hammerfall', -16.5, 10, P2], ['quickhands', -57, -2, P2], ['ironhide', 57, 2, -P2], ['secondwind', 12, 57, Math.PI],
    ['deadeye', 16.5, -10, -P2], ['longstride', -14, -57, 0], ['blastproof', 46, -57, 0], ['packmule', -46, 57, Math.PI]],
  press: [48, -30], power: [-57.5, -15.5, P2], powerZone: 'ice',
  crane: null,
  elec: { x: 0, z: 8, half: 3, panel: [5, 10.5], label: 'start the cannery grinder' },
  beacons: [[-40, 0, 'the radio (Ice House)'], [40, -2, "the foghorn (Keeper's Cottage)"], [-36, -40, 'the lamp lens (Tidal Caves)']],
  reactor: { x: 30, z: -43, prompt: 'SIGNAL THE PASSING SHIP', where: 'the lighthouse door' },
  song: { kind: 'bell', spots: [[-52, 40], [52, -40], [12, -14]] },
  boss: { name: 'THE KEEPER', sub: 'He never let the light go out', spawn: [30, -34], win: 'THE LIGHT IS YOURS', winObj: 'The Keeper has fallen. Survive as long as you like.' },
  showcase: { title: [[1, 2.4, 49], [-4, 5.5, 10]], spots: [[-3, 36, 0.1, 0], [-0.6, 33.5, -0.2, 1], [1.8, 37, 0.3, 2], [-5.5, 32, 0.4, 3]], cam: [3, 3.2, 50], look: [0, 1.6, 30] },
  // the island's own systems (maps/saltmarrow.js)
  props: ['sm_lighthouse', 'sm_cottage', 'sm_cannery', 'sm_icehouse', 'sm_wreck', 'sm_shore', // hero pieces (tools/blender/build_saltmarrow.py)
    'coastal_cliff_01', 'coast_rocks_01', 'coast_rocks_02', 'rock_moss_set_01', 'wooden_barrels_01', 'wooden_crate_01', 'wooden_lantern_01', 'lifebuoy', 'ocean_buoy', 'modular_wooden_pier',
    ...['anchor', 'arch0', 'arch1', 'bay0', 'bay1', 'bay2', 'bay3', 'bits0', 'bits1', 'bits2', 'capstan', 'chest', 'compr', 'door4', 'door5', 'door6', 'dory', 'drift', 'fishbox', 'garden', 'graves', 'gut', 'horn', 'ice', 'labels', 'lantern', 'lens', 'logs', 'mast', 'netrack', 'oil', 'outcrop', 'picket', 'pier', 'pool', 'pots', 'rail4', 'rail5', 'rail6', 'retort', 'ribs', 'signal', 'sled', 'slip', 'spikes', 'tins', 'tuft0', 'tuft1', 'upboat', 'walk', 'wash', 'well', 'window'].map((n) => 'hb_sk_' + n), // build_saltmarrow_kit.py
    'hb_board0', 'hb_board1', 'hb_board2', 'hb_rack', 'hb_ammo', 'hb_breaker', 'hb_panel', 'hb_coilpost'],
  tide: { regions: [[-62, 62, 44, 62], [-62, -1, -62, -21]], period: 170, high: 0.38, slow: 0.55 },
  lamp: { x: 30, z: -50, r: 4.5, h: 24, panel: [23.4, -48], cost: 1500, dur: 25, cd: 90, reach: 46 },
};

export const LAYOUTS = { harbor: HARBOR, depot: DEPOT, museum: MUSEUM, saltmarrow: SALTMARROW };
function pick() { try { const m = new URLSearchParams(location.search).get('map'); if (m && LAYOUTS[m]) return m; const s = localStorage.getItem('deadtide.map'); if (s && LAYOUTS[s]) return s; } catch {} return 'harbor'; }
export const MAP_ID = pick();
export const LAYOUT = LAYOUTS[MAP_ID];
// Switching maps rebuilds the whole world, so it is done with a reload into the chosen map.
export function selectMap(id) { try { localStorage.setItem('deadtide.map', id); } catch {} const u = new URL(location.href); u.searchParams.set('map', id); location.href = u.toString(); }
