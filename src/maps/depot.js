import * as THREE from 'three';
import { Batch, mtx, UNIT_BOX, UNIT_CYL, rng } from '../world.js';
import { propClone, hasProp } from './props.js';
import { kitAdd } from './terminal.js';
import { pbr, pbrGround, boxUVAll } from './pbr.js';

// ---------------------------------------------------------------------------
// ASHFALL DEPOT: original second map. A dead mining town at night.
//   Rail Yard (south, start) · Depot Station (centre) · Sawmill (west) ·
//   Smeltworks (east) · Mine Mouth (north, Furnace Heart + boss).
// Zone partitions, gates, barriers and stations come from DEPOT in layouts.js;
// this file only builds scenery and colliders, keeping clear of those spots.
// Hero pieces come from tools/blender/build_depot.py (public/models/props/ad_*.glb). Each section keeps its
// colliders and builds the old box version only when its GLB is missing. Material names in the GLBs pick entries
// of the HM table (shared Poly Haven sets); baked AO and soot/rust wear ride in the vertex colours.
// ---------------------------------------------------------------------------
function heroMats(W) {
  if (W._adHM) return W._adHM;
  const vc = { vertexColors: true };
  return (W._adHM = { // tile sizes must match TILE in build_depot.py
    brick: pbr('brick_wall_02', 3, vc), rock: pbr('coast_land_rocks_01', 3, { ...vc, color: '#a8a098' }),
    plank: pbr('brown_planks_04', 2.2, vc), plankDark: pbr('brown_planks_04', 2.2, { ...vc, color: '#5a4a3c' }),
    steel: pbr('metal_plate', 1.5, { ...vc, color: '#6a6460', metalness: 0.7 }),
    iron: new THREE.MeshStandardMaterial({ ...vc, color: '#2a2a2c', metalness: 0.7, roughness: 0.5 }),
    rust: pbr('rusty_metal_02', 2.5, { ...vc, metalness: 0.5 }), car: pbr('rusty_metal_02', 2.5, { ...vc, metalness: 0.5 }),
    carGreen: pbr('rusty_metal_02', 2.5, { ...vc, color: '#7a9a84', metalness: 0.45 }),
    tin: pbr('rusty_corrugated_iron', 3, { ...vc, metalness: 0.45, side: THREE.DoubleSide }),
    concrete: pbr('concrete_wall_001', 3, vc), slate: pbr('roof_slates_02', 2, { ...vc, color: '#5c606a' }), bark: pbr('bark_brown_02', 2, vc),
    cut: new THREE.MeshStandardMaterial({ ...vc, color: '#b08a5a', roughness: 0.9 }),
    face: pbr('painted_plaster_wall', 3, { ...vc, color: '#d8d0bc' }), ash: pbr('brown_mud_dry', 3, { ...vc, color: '#7a7470' }),
    coal: new THREE.MeshStandardMaterial({ ...vc, color: '#161514', roughness: 0.6, metalness: 0.1 }),
    fire: new THREE.MeshStandardMaterial({ color: '#301000', emissive: '#ff6a1a', emissiveIntensity: 2.2 }),
    void: new THREE.MeshBasicMaterial({ color: '#030202' }), lamp: W.lampMat,
  });
}
// place a hero GLB (every piece is modelled at its map position)
function hero(W, n) {
  const s = propClone(n); if (!s) return null; const H = heroMats(W); s.userData.hero = n;
  s.traverse((o) => { if (!o.isMesh) return; const m = H[o.material.name]; if (m) o.material = m; o.castShadow = o.receiveShadow = true; });
  W.root.add(s); return s;
}

// second-pass props (tools/blender/build_depot_kit.py): model: [collider w, h, d], then [x, z, ry] spots; overlaps are skipped
const YARD = {
  loco: [[9.9, 2.9, 2.7], [12, 30, 0]], handcar: [[2.1, 1.1, 1.5], [6, 50, 0]], signal: [[0.8, 7, 0.8], [-4.5, 33, 0], [23, 46.6, Math.PI]],
  sleepers: [[2.3, 0.95, 2.3], [-7, 26.4, 0.1], [44, 54.4, 0.2], [-50, 25.6, 0]], rails: [[5, 0.35, 1], [19, 34.4, 0.05], [-34, 54.4, 0], [-8, -27, 0.2]],
  coalpile: [[2.5, 1.1, 2.5], [-52.6, 50.4, 0], [52, 13, 1], [40, -17, 2], [-34, -54, 1]],
  barrels: [[1.4, 0.9, 1.2], [-20.4, 13, 0], [20.6, -15, 2], [-9.5, -18.2, 1], [36, 22.4, 0], [-55, 56.4, 2], [12, -23, 0.5]],
  crates: [[1.8, 1.1, 0.9], [10.5, -17.8, 0.1], [-25, -17.6, 0], [-6.5, 43, 0.4], [52, 57, 0], [-24, 17.6, 0], [-48, -24, 0.3]],
  orecart: [[1.6, 1.2, 1], [-20, -45, 0.4], [11, -37, 1.2], [25.5, -54, 0.2], [44, -43, 2.4]], baggage: [[1.9, 1.05, 1.1], [13.4, -3.6, 0.5], [-13, 7, 0.1]],
  forge: [[1.7, 0.85, 0.6], [24.6, 15.6, 0.1], [-45, -7, 1.4]], ingots: [[1.2, 0.6, 1], [32.6, -17.4, 0.1], [47.6, 16.6, 0], [28.6, -16.8, 0.2]],
  winch: [[2.7, 1.3, 1.5], [9, -44, 0.3], [-50, -46, 1.2]], props: [[2.7, 1.0, 1.7], [-12, -30.5, 0.1], [17, -29, 1.4], [-27, -50, 0.5], [51, -31, 0], [-46, 15.4, 0]], sluice: [[4.5, 1.1, 0.9], [31, -30, 0.3], [-38, -38, -0.2]],
  lantern: [[0.2, 2.1, 0.2], [-5.6, -50.6, 0], [5.4, -49.6, 3.1], [-24, -31, 0], [28, -42, 1], [-46, -34, 2], [47, -26, 0], [-8, 37.4, 0], [17.6, 43, 3], [-41, 46, 1], [52, 33, 0], [-25, 9, 0], [-50, 2.6, 2], [26, 8, 2], [11, 12, 0]],
  pole: [[0.34, 7.6, 0.34], [-56, 23.6, 0], [-34.5, 23.6, 0], [-15.5, 23.6, 0], [5, 23.6, 0], [26, 23.6, 0], [46, 23.6, 0]],
};
function depotYard(W) {
  if (!hasProp('hb_dk_loco')) return; W.climbCap = 1.4; // nothing to stand on out of the horde's reach
  for (const n in YARD) { const [[w, h, d], ...spots] = YARD[n]; for (const [x, z, ry] of spots) {
    const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)), X = w * c + d * s, Z = w * s + d * c;
    if (W.colliders.some((q) => q.minY < h && q.maxY > 0.3 && q.minX < x + X / 2 && q.maxX > x - X / 2 && q.minZ < z + Z / 2 && q.maxZ > z - Z / 2)) { (W.yardSkipped || (W.yardSkipped = [])).push([n, x, z]); continue; }
    if (kitAdd(W, 'hb_dk_' + n, x, 0, z, ry)) W.addCollider(x, h / 2, z, X, h, Z, ['loco', 'handcar', 'rails', 'orecart', 'ingots', 'signal'].includes(n) ? 'metal' : n === 'coalpile' ? 'concrete' : 'wood');
  } }
  // lantern glow and the pool of light under it: two draws for all of them, no real lights
  const lit = YARD.lantern.slice(1).filter(([x, z]) => !(W.yardSkipped || []).some((q) => q[0] === 'lantern' && q[1] === x && q[2] === z)).map(([x, z, ry]) => [x + 0.4 * Math.cos(ry), z - 0.4 * Math.sin(ry)]);
  const c = document.createElement('canvas'); c.width = c.height = 128; const k = c.getContext('2d'), gr = k.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.25, 'rgba(255,255,255,.35)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); k.fillStyle = gr; k.fillRect(0, 0, 128, 128);
  const o = { map: new THREE.CanvasTexture(c), color: '#ff9a3c', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }, pg = new THREE.BufferGeometry();
  pg.setAttribute('position', new THREE.Float32BufferAttribute(lit.flatMap(([x, z]) => [x, 1.63, z]), 3)); W.root.add(new THREE.Points(pg, new THREE.PointsMaterial({ ...o, size: 1.5, opacity: 0.8 })));
  const pb = new Batch(), pm = new THREE.MeshBasicMaterial({ ...o, opacity: 0.16, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), disc = new THREE.PlaneGeometry(7, 7).rotateX(-Math.PI / 2); for (const [x, z] of lit) pb.add(disc, pm, mtx(x, 0.05, z)); pb.build(W.root, { cast: false, receive: false });
  // wide low tops (coal, ore bins, buffer stops): too broad for a lunge to reach the middle, so they can't be stood on
  for (const q of W.colliders) { const w = q.maxX - q.minX, d = q.maxZ - q.minZ; if (!q.floor && q.maxY > 0.9 && q.maxY <= 1.4 && Math.max(w, d) > 2.4 && Math.min(w, d) > 1.5) q.maxY = 1.45; }
  W.fine = { list: [], mix: [[0.4, 'weeds'], [0.62, 'dk_bits0'], [0.82, 'dk_bits1'], [1, 'dk_bits2']] };
}

export function* buildDepot(W) {
  const r = rng(2024);
  pbrGround(W, 'brown_mud_dry', 6, '#9a9088'); // ash-dusted dirt
  const M = { // Poly Haven CC0 sets (maps/pbr.js); tile sizes in metres
    brick: pbr('brick_wall_02', 3),
    rock: pbr('coast_land_rocks_01', 3, { color: '#a8a098', flatShading: true }),
    timber: pbr('brown_planks_04', 2.2),
    timberDark: pbr('brown_planks_04', 2.2, { color: '#5a4a3c' }),
    rail: new THREE.MeshStandardMaterial({ color: '#5a5450', metalness: 0.8, roughness: 0.35 }),
    rust: pbr('rusty_metal_02', 2.5, { metalness: 0.5 }),
    green: pbr('rusty_metal_02', 2.5, { color: '#7a9a84', metalness: 0.45 }),
    iron: new THREE.MeshStandardMaterial({ color: '#2a2a2c', metalness: 0.7, roughness: 0.5 }),
    roof: pbr('rusty_corrugated_iron', 3, { metalness: 0.45, side: THREE.DoubleSide }),
    stone: pbr('concrete_wall_001', 3),
    glowFire: new THREE.MeshStandardMaterial({ color: '#301000', emissive: '#ff6a1a', emissiveIntensity: 2.2 }),
    void: new THREE.MeshBasicMaterial({ color: '#030202' }),
    bark: new THREE.MeshStandardMaterial({ color: '#4a3424', roughness: 1 }), cut: new THREE.MeshStandardMaterial({ color: '#b08a5a', roughness: 0.9 }),
  };
  W.lampMat = new THREE.MeshStandardMaterial({ color: '#3a2a10', emissive: '#ffa040', emissiveIntensity: 0.15 });
  const b = new Batch();
  let fb = true; // build the box version of the current section (its hero GLB is missing)
  const add = (g, m, x) => { if (fb) b.add(g, m, x); };
  const solid = (x, y, z, w, h, d, mat, cmat = 'metal', ry = 0) => { add(UNIT_BOX, mat, mtx(x, y, z, 0, ry, 0, w, h, d)); const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)); return W.addCollider(x, y, z, w * c + d * s, h, w * s + d * c, cmat); };

  // ---- perimeter: brick walls south/east/west, a rock cliff over the mine to the north ----
  const fbBounds = fb = !hero(W, 'ad_bounds');
  for (const [x, z, w, d] of [[0, 62, 128, 2], [-62, 0, 2, 124], [62, 0, 2, 124]]) solid(x, 2.5, z, w, 5, d, M.brick, 'concrete');
  for (let x = -62; x <= 62; x += 7) { const h = 9 + r() * 7; add(UNIT_BOX, M.rock, mtx(x, h / 2 - 1, -63.5 - r() * 1.5, r() * 0.3, r(), r() * 0.3, 8 + r() * 3, h, 5 + r() * 2)); }
  W.addCollider(0, 6, -63, 128, 12, 2, 'concrete');
  if (!fbBounds) for (const s of [-1, 1]) W.addCollider(s * 4.7, 2.5, -61.2, 2.8, 5, 1.8, 'concrete'); // rock buttresses beside the portal
  yield 'Depot walls';

  // ---- rail yard: tracks, boxcars, signal hut, water tower ----
  fb = !hero(W, 'ad_yard');
  for (const tz of [30, 50]) {
    for (const s of [-0.72, 0.72]) add(UNIT_BOX, M.rail, mtx(0, 0.09, tz + s, 0, 0, 0, 120, 0.12, 0.09));
    for (let x = -59; x <= 59; x += 1.2) add(UNIT_BOX, M.timberDark, mtx(x, 0.04, tz, 0, (r() - 0.5) * 0.06, 0, 0.28, 0.08, 2.4));
  }
  if (!fb) { // pieces only the GLB has: buffer stops, the water tower ladder, the coal stage
    for (const tz of [30, 50]) for (const s of [-1, 1]) W.addCollider(s * 59.4, 0.6, tz, 1.6, 1.2, 2.8, 'metal');
    W.addCollider(47.97, 4.1, 44, 0.12, 8.2, 0.5, 'metal'); W.addCollider(-57, 0.9, 44, 2.4, 1.8, 5, 'concrete');
  }
  const boxcar = (x, z, mat) => {
    solid(x, 0.75, z, 11.5, 0.5, 2.8, M.iron); // chassis
    add(UNIT_BOX, mat, mtx(x, 2.35, z, 0, 0, 0, 12, 2.7, 2.9)); add(UNIT_BOX, M.roof, mtx(x, 3.78, z, 0, 0, 0, 12.2, 0.16, 3.1));
    W.colliders[W.colliders.length - 1].maxY = 3.86;
    for (const s of [-1, 1]) for (const k of [-4.2, 4.2]) add(UNIT_CYL, M.iron, mtx(x + k, 0.45, z + s * 0.72, Math.PI / 2, 0, 0, 0.8, 0.12, 0.8));
    add(UNIT_BOX, M.timberDark, mtx(x, 2.2, z + 1.47, 0, 0, 0, 3, 2.2, 0.04)); // sliding door
  };
  boxcar(-34, 30, M.rust); boxcar(36, 30, M.green); boxcar(-22, 50, M.green); boxcar(30, 50, M.rust);
  solid(-14, 1.5, 40, 3.2, 3, 3.2, M.timber, 'wood'); add(UNIT_BOX, M.roof, mtx(-14, 3.15, 40, 0, 0, 0.12, 3.8, 0.12, 3.8));
  for (const [dx, dz] of [[-1.6, -1.6], [1.6, -1.6], [-1.6, 1.6], [1.6, 1.6]]) { add(UNIT_BOX, M.iron, mtx(46 + dx, 4, 44 + dz, 0, 0, 0, 0.25, 8, 0.25)); W.addCollider(46 + dx, 4, 44 + dz, 0.4, 8, 0.4, 'metal'); }
  add(UNIT_CYL, M.timber, mtx(46, 10, 44, 0, 0, 0, 4.2, 4, 4.2)); add(UNIT_CYL, M.roof, mtx(46, 12.3, 44, 0, 0, 0, 4.6, 0.6, 4.6));
  yield 'Rail yard';

  // ---- depot station: raised platform, canopy, ticket hall ----
  fb = !hero(W, 'ad_station');
  add(UNIT_BOX, M.stone, mtx(0, 0.17, 1, 0, 0, 0, 24, 0.34, 6)); W.addCollider(0, 0.17, 1, 24, 0.34, 6, 'concrete');
  for (const x of [-10, -4, 4, 10]) for (const z of [-1.4, 3.4]) { add(UNIT_CYL, M.iron, mtx(x, 2.3, z, 0, 0, 0, 0.22, 4, 0.22)); W.addCollider(x, 2.3, z, 0.3, 4, 0.3, 'metal'); }
  add(UNIT_BOX, M.roof, mtx(0, 4.35, 1, 0.06, 0, 0, 25, 0.12, 7.5));
  for (const x of [-7, 0, 7]) solid(x, 0.57, 2.4, 2.2, 0.45, 0.5, M.timber, 'wood');
  solid(-9, 2.75, -13, 14, 5.5, 6, M.brick, 'concrete'); add(UNIT_BOX, M.roof, mtx(-9, 5.7, -13, 0, 0, 0, 15, 0.3, 7));
  for (const x of [-14, -10, -6, -3]) add(UNIT_BOX, W.lampMat, mtx(x, 2.6, -9.98, 0, 0, 0, 1.4, 1.6, 0.04)); // lit windows when power returns
  add(UNIT_CYL, M.iron, mtx(6, 2, -6, 0, 0, 0, 0.18, 4, 0.18)); W.addCollider(6, 2, -6, 0.3, 4, 0.3, 'metal'); add(UNIT_CYL, M.stone, mtx(6, 4.2, -6, Math.PI / 2, 0, 0, 1, 0.2, 1));
  yield 'Depot station';

  // ---- sawmill: open shed with saw table, log piles ----
  fb = !hero(W, 'ad_mill');
  for (const [x, z] of [[-44, -16], [-32, -16], [-44, -8.5], [-32, -8.5]]) { add(UNIT_BOX, M.timber, mtx(x, 2.3, z, 0, 0, 0, 0.35, 4.6, 0.35)); W.addCollider(x, 2.3, z, 0.45, 4.6, 0.45, 'wood'); }
  add(UNIT_BOX, M.roof, mtx(-38, 4.7, -12.2, 0, 0, 0.1, 13.5, 0.15, 9));
  solid(-38, 0.5, -12.2, 6, 1, 1.2, M.timber, 'wood'); add(UNIT_CYL, M.rail, mtx(-38, 1.0, -12.2, Math.PI / 2, 0, 0, 1.4, 0.04, 1.4));
  const logs = (x, z) => { for (let row = 0; row < 3; row++) for (let i = 0; i < 3 - row; i++) { const y = 0.45 + row * 0.8, oz = z + (i - (2 - row) / 2) * 0.9; add(UNIT_CYL, M.bark, mtx(x, y, oz, 0, 0, Math.PI / 2, 0.85, 6, 0.85)); add(UNIT_CYL, M.cut, mtx(x + 3.01, y, oz, 0, 0, Math.PI / 2, 0.8, 0.02, 0.8)); } W.addCollider(x, 1.2, z, 6, 2.4, 2.8, 'wood'); };
  logs(-28, 13); logs(-48, -2); logs(-30, 3);
  if (!fb) W.addCollider(-41.5, 0.47, -14.8, 2.8, 0.95, 1.0, 'wood'); // lumber stack under the shed
  yield 'Sawmill';

  // ---- smeltworks: chimneys, furnace, slag pots ----
  fb = !hero(W, 'ad_smelt');
  for (const [x, z] of [[28, 12], [50, -12]]) { add(UNIT_CYL, M.brick, mtx(x, 11, z, 0, 0, 0, 2.6, 22, 2.6)); W.addCollider(x, 11, z, 2.6, 22, 2.6, 'concrete'); add(UNIT_CYL, M.iron, mtx(x, 22.2, z, 0, 0, 0, 3, 0.5, 3)); }
  solid(46, 2.5, 10, 8, 5, 5, M.brick, 'concrete'); add(UNIT_BOX, M.iron, mtx(46, 5.3, 10, 0, 0, 0, 8.4, 0.6, 5.4));
  add(UNIT_BOX, M.glowFire, mtx(41.98, 1.4, 10, 0, 0, 0, 0.04, 1.6, 2.6)); // furnace mouth
  for (const [x, z] of [[26, -6], [30, -9], [24, 2]]) { add(UNIT_CYL, M.iron, mtx(x, 0.6, z, 0, 0, 0, 1.6, 1.2, 1.6)); W.addCollider(x, 0.6, z, 1.6, 1.2, 1.6, 'metal'); add(UNIT_CYL, M.glowFire, mtx(x, 1.21, z, 0, 0, 0, 1.2, 0.02, 1.2)); }
  if (!fb) { // flue trestle legs and the two ore bins on the north partition
    for (const s of [-0.6, 0.6]) W.addCollider(48 + s, 4.2, -1, 0.4, 8.4, 0.4, 'metal');
    for (const x of [48, 53]) W.addCollider(x, 0.5, -17.75, 4.25, 1.0, 2.0, 'concrete');
  }
  yield 'Smeltworks';

  // ---- mine mouth: timber portal into the cliff, ore carts, boulders ----
  fb = !hero(W, 'ad_mine');
  add(UNIT_BOX, M.void, mtx(0, 2.6, -60.9, 0, 0, 0, 6, 5.2, 0.1));
  for (const s of [-1, 1]) { add(UNIT_BOX, M.timber, mtx(s * 3.3, 2.8, -60.5, 0, 0, 0, 0.5, 5.6, 0.5)); W.addCollider(s * 3.3, 2.8, -60.5, 0.6, 5.6, 0.6, 'wood'); }
  add(UNIT_BOX, M.timber, mtx(0, 5.7, -60.5, 0, 0, 0, 7.4, 0.6, 0.6));
  for (const [x, z] of [[-28, -32], [32, -34]]) { // carts are part of ad_mine
    for (const s of [-0.5, 0.5]) add(UNIT_BOX, M.rail, mtx(x, 0.06, z + s, 0, 0, 0, 10, 0.1, 0.08));
    solid(x, 0.75, z, 2, 1.1, 1.3, M.rust); for (let k = 0; k < 6; k++) add(UNIT_BOX, M.rock, mtx(x + (r() - 0.5) * 1.4, 1.4, z + (r() - 0.5) * 0.8, r(), r(), r(), 0.45, 0.35, 0.4));
  }
  fb = fbBounds; // the boulders are part of ad_bounds
  for (const [x, z, s] of [[-44, -40, 2.4], [40, -38, 2], [-6, -32, 1.4]]) { add(UNIT_BOX, M.rock, mtx(x, s * 0.4, z, r(), r() * 3, r(), s * 1.6, s, s * 1.4)); W.addCollider(x, s * 0.4, z, s * 1.4, s, s * 1.3, 'concrete'); }
  yield 'Mine mouth';

  // ---- sodium lamp posts (light up with the power; part of ad_bounds) ----
  fb = fbBounds;
  for (const [x, z] of [[-12, 26], [12, 26], [-30, 0], [30, -2], [-20, -36], [20, -36], [0, 56]]) {
    add(UNIT_CYL, M.iron, mtx(x, 3.5, z, 0, 0, 0, 0.18, 7, 0.18)); W.addCollider(x, 3.5, z, 0.3, 7, 0.3, 'metal');
    add(UNIT_BOX, M.iron, mtx(x + 0.6, 7, z, 0, 0, 0, 1.4, 0.12, 0.2)); add(UNIT_BOX, W.lampMat, mtx(x + 1.1, 6.88, z, 0, 0, 0, 0.5, 0.1, 0.3));
  }
  b.build(W.root); boxUVAll(W.root);
  // a handful of warm practical lights; the moon does the rest
  for (const [x, y, z, c, i, d] of [[0, 6.5, 26, '#ffa040', 16, 26], [0, 4, 1, '#ffb060', 10, 20], [40, 2, 10, '#ff6a1a', 22, 22], [0, 4, -52, '#ff7a30', 14, 24]]) { const pl = new THREE.PointLight(c, i, d, 1.8); pl.position.set(x, y, z); W.scene.add(pl); }
  depotYard(W);
  yield 'Lamps';
}
