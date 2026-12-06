import * as THREE from 'three';
import { Batch, mtx, UNIT_BOX, UNIT_CYL, rng } from '../world.js';
import { pbr, pbrGround, boxUVAll } from './pbr.js';
import { propClone, hasProp } from './props.js';
import { kitAdd, kitGroup } from './terminal.js';
import { MUSEUM as L } from './layouts.js';

// ---------------------------------------------------------------------------
// BLACKWOOD MUSEUM: original indoor map. A natural history museum after closing.
// Real rooms with walls, a roof, window openings, raised floors with stairs, and
// exhibits that double as cover. Interior partition walls and the buyable doorways
// come from MUSEUM.lines / MUSEUM.gates (built by ZombieMap with the plaster style);
// this file builds the shell, floors, roof, exhibits, the Engine Gallery and lighting.
// Raised walkable surfaces are colliders flagged `floor` (nav treats them as open);
// window openings get `noNav` colliders so the player can't climb out but the
// Drowned can still climb in.
// ---------------------------------------------------------------------------
const P2 = Math.PI / 2;
// Hero pieces come from tools/blender/build_museum.py (public/models/props/mu_*.glb). Each section keeps its colliders,
// raised floors and stairs, and builds the old box version only when its GLB is missing. Material names in the GLBs
// pick entries of the HM table (shared Poly Haven sets); baked AO (and the book spine tints) ride in the vertex colours.
function heroMats(W) {
  if (W._muHM) return W._muHM;
  const vc = { vertexColors: true };
  return (W._muHM = { // tile sizes must match TILE in build_museum.py
    stone: pbr('marble_01', 3, { ...vc, color: '#c8c0b0' }), plaster: pbr('painted_plaster_wall', 3, { ...vc, color: '#e0d4bc' }),
    stoneDark: pbr('marble_01', 2, { ...vc, color: '#4e4a44' }), marbleA: pbr('marble_01', 2, { ...vc, envMapIntensity: 0.8 }),
    marbleB: pbr('marble_01', 2, { ...vc, color: '#4a4640', envMapIntensity: 0.8 }), plate: pbr('metal_plate', 2, { ...vc, metalness: 0.5 }),
    wood: pbr('brown_planks_04', 2, vc), woodDark: new THREE.MeshStandardMaterial({ ...vc, color: '#2e2016', roughness: 0.8 }),
    brass: new THREE.MeshStandardMaterial({ ...vc, color: '#9a7a3a', metalness: 0.85, roughness: 0.35 }),
    iron: new THREE.MeshStandardMaterial({ ...vc, color: '#26282a', metalness: 0.7, roughness: 0.5 }),
    bone: new THREE.MeshStandardMaterial({ ...vc, color: '#d8ccb0', roughness: 0.75 }),
    glass: new THREE.MeshStandardMaterial({ color: '#9ab8c8', roughness: 0.05, metalness: 0.1, transparent: true, opacity: 0.22, depthWrite: false, side: THREE.DoubleSide }),
    window: new THREE.MeshStandardMaterial({ color: '#0c1220', emissive: '#3a4a70', emissiveIntensity: 0.35, roughness: 0.1, transparent: true, opacity: 0.45, depthWrite: false }), // the street shows through
    velvet: new THREE.MeshStandardMaterial({ ...vc, color: '#5a1418', roughness: 0.9 }), paper: new THREE.MeshStandardMaterial({ ...vc, color: '#a89878', roughness: 0.9 }),
    ceiling: new THREE.MeshStandardMaterial({ ...vc, color: '#8a8070', emissive: '#1c1712', roughness: 0.9, side: THREE.DoubleSide }),
    rust: pbr('rusty_metal_02', 2.5, { ...vc, metalness: 0.5 }), green: new THREE.MeshStandardMaterial({ ...vc, color: '#1e3a2c', metalness: 0.5, roughness: 0.5 }),
    book: new THREE.MeshStandardMaterial({ ...vc, color: '#6e5c48', roughness: 0.8 }),
    void: new THREE.MeshBasicMaterial({ color: '#050505' }), lamp: W.lampMat,
  });
}
function hero(W, n, x = 0, y = 0, z = 0, ry = 0) {
  const s = propClone(n); if (!s) return null; const H = heroMats(W);
  s.position.set(x, y, z); s.rotation.y = ry; s.userData.hero = n;
  s.traverse((o) => { if (!o.isMesh) return; const m = H[o.material.name]; if (m) o.material = m; o.castShadow = o.receiveShadow = true; });
  W.root.add(s); return s;
}
// second-pass exhibits (tools/blender/build_museum_kit.py): model: [collider w, h, d], then [x, z, ry] spots; overlaps are skipped
const SHOW = {
  bust: [[0.62, 2, 0.62], [-14.6, 24.6, P2], [14.6, 22, -P2], [-5, 17, 0], [5, 17, 0], [-6, 14.8, Math.PI], [6, 14.8, Math.PI], [14.8, 5, -P2], [-14.8, -5, P2]],
  urn: [[0.67, 1.85, 0.67], [-14.6, 38.4, P2], [14.6, 33.6, -P2], [-17.2, 5, -P2], [-17.2, 26, -P2], [14.8, -5, -P2], [-5.6, -14.8, 0]],
  armour: [[0.95, 2.3, 0.85], [-14.4, 27, P2], [14.4, 27, -P2], [-3.4, 14.6, Math.PI], [3.4, 14.6, Math.PI]],
  rope: [[2.1, 1, 0.3], [4, 23, 0], [6.2, 23, 0], [4, 29.6, 0], [-24, 18, 0], [-38, -20.4, 0], [25, -13.6, 0], [-2, 6.4, 0], [2, 6.4, 0]],
  skull: [[1.6, 1.9, 1.6], [-40, 22, 0.8], [-22, -8, -1]], globe: [[1.05, 1.3, 1.05], [-13, -24, 0], [13.4, -31, 1]], sarc: [[2.3, 1.1, 0.9], [-38, -22, 0], [-26, -28, 0.2]],
  cabinet: [[1.7, 1.15, 0.9], [-38, 30, 0], [-32, 24, P2], [-22, 34, 0], [-42, 2, P2], [-28, -14, 0], [22, 24, P2], [38, 22, 0], [40, 6, P2]],
  bench: [[2.2, 0.55, 0.8], [-4, 37, 0], [-10, 25, P2], [-34, 16, 0], [-34, -16, 0], [36, 14, P2], [22, -24, 0], [8, 8, 0.8], [-8, -8, 0.8]],
  desk: [[1.9, 1.15, 1], [-7, -32.6, 0], [8.4, -32.6, 0.1]], ladder: [[0.6, 2.5, 0.7], [-6, -19.6, 0], [9, -23.6, 0], [-9.5, -27.6, 0]],
  dynamo: [[2.6, 1.6, 1.4], [40, 30, 0.3], [22, 12, P2], [36, -14, 0]], diver: [[1, 2.15, 0.9], [18, 18, P2], [46, 10.5, -P2], [24, 36, 2.6]], crates: [[2, 0.9, 0.95], [-44, 36.4, 0.1], [20, -37, 0], [28, 37.6, 0]],
  // third pass: centrepieces for the open floors and furniture
  raptor: [[3.1, 2.1, 1.3], [-27, 25, 0.5], [-36, -10, 2.8]], tusks: [[2.3, 2.3, 2.1], [-30, 33, 2.6], [-38, -32, 0.5]], jaw: [[2.1, 2.4, 1], [-22, 14, -P2], [-30, -22, 0]], slabf: [[2.1, 2.2, 0.9], [-42, 14, P2], [-21, -24, -P2], [-36, 37.6, Math.PI]], nest: [[2.5, 1, 1.7], [-34, 20.5, 0], [-24, -33, 0]],
  engine: [[2.4, 2.9, 1.7], [30, 31, 0.2], [42, -4, -P2]], motor: [[3.1, 1.5, 1.6], [26, 18, 0.5], [40, 13, 2.2]], scope: [[1.3, 2.4, 1.6], [34, 24, 0.6], [24, -20, 2.4]], bench2: [[2.3, 1.8, 0.9], [34, 38.6, Math.PI], [26, -37.6, 0], [19, 4, P2]],
  cards: [[1.6, 1.5, 0.7], [-14.9, -22, P2], [14.9, -22, -P2], [4.6, -38.6, 0], [-4.6, -38.6, 0]], trolley: [[1.1, 1.15, 0.5], [-4, -30.4, 0.5], [5.2, -28.8, -0.4]], books: [[1, 0.5, 0.7], [-12.6, -20, 0.4], [11, -26.6, 2], [3.4, -32, 1], [-9, -35.8, 2.6]],
  clock: [[0.75, 2.5, 0.5], [14.8, 30.4, -P2], [-14.8, 18.6, P2], [3.6, -17, Math.PI]], palm: [[0.75, 1.2, 0.75], [-5.6, 38.4, 0], [5, 38.4, 1], [-14.6, 34.6, 0], [14.4, 18.4, 2], [-13.8, 13.8, 1], [13.8, -13.8, 2], [-13.8, -13.8, 0], [13.8, 10.4, 1]],
  statue: [[0.95, 2.9, 0.95], [-12, 11.4, 2.3], [11.6, -11.6, -0.8], [-11.6, -11.6, 0.8], [6.6, 33.6, -2.6]],
};
// no collider: [model, y, x, z, ry]. Rugs and floor inlay lie flat; the rest hangs from the ceiling, clear of heads
const SOFT = [['medal', 0.014, 0, 32.4, 0], ['medal', 0.014, 0, 10, 0], ['runner', 0.014, 0, 22, 0], ['runner', 0.014, -9, 0, 0], ['runner', 0.014, 9, 0, 0], ['rug', 0.014, -32, 13, P2], ['rug', 0.014, -24, 4, 0], ['rug', 0.014, -30, -27, P2], ['rug', 0.014, -7, -32.4, P2], ['rug', 0.014, 8.4, -32.4, P2], ['rug', 0.014, 0, -27, 0],
  ['ptero', 5.35, -30, 24, 0.7], ['ptero', 5.35, -34, -20, 2.4], ['pendant', 6.95, -8, 34, 0], ['pendant', 6.95, 8, 34, 0], ['pendant', 6.95, -8, 21, 0], ['pendant', 6.95, 8, 21, 0], ['pendant', 6.95, -24, 34, 0], ['pendant', 6.95, -40, 10, 0], ['pendant', 6.95, -24, -10, 0], ['pendant', 6.95, -40, -34, 0], ['pendant', 6.95, 24, 30, 0], ['pendant', 6.95, 40, 24, 0], ['pendant', 6.95, 24, -18, 0], ['pendant', 6.95, 40, -12, 0], ['pendant', 6.95, -8, -24, 0], ['pendant', 6.95, 8, -24, 0],
  ['flag', 6.95, -20, 22, P2], ['flag', 6.95, -20, -2, P2], ['flag', 6.95, -20, -22, P2], ['flag', 6.95, 20, 22, P2], ['flag', 6.95, 20, 8, P2], ['flag', 6.95, 20, -12, P2], ['flag', 6.95, -5, 29, 0], ['flag', 6.95, 5, 29, 0]];
function exhibits(W) {
  if (!hasProp('hb_mk_bust')) return; W.climbCap = 1.4; // the stairs and gallery are floors, so they still work
  const keep = [...L.gates.map((g) => [g.x, g.z, 3.6]), ...L.crateSpots.map((q) => [q[0], q[1], 2]), ...[...L.racks, ...L.kiosks].map((q) => [q[1], q[2], 2]), ...L.ammo.map((q) => [q[0], q[1], 1.6]), ...L.barriers.map((q) => [q[0] + q[2], q[1] + q[3], 2.2]), [...L.press, 3], [...L.power.slice(0, 2), 2.2], [...L.elec.panel, 1.6], ...L.beacons.map((q) => [q[0], q[1], 2]), ...L.song.spots.map((q) => [...q, 1.4])];
  for (const n in SHOW) { const [[w, h, d], ...spots] = SHOW[n]; for (const [x, z, ry] of spots) {
    const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)), X = w * c + d * s, Z = w * s + d * c;
    if (keep.some(([a, b, r]) => Math.hypot(Math.max(0, Math.abs(a - x) - X / 2), Math.max(0, Math.abs(b - z) - Z / 2)) < r * 0.75) || W.colliders.some((q) => q.minY < h && q.maxY > 0.2 && q.minX < x + X / 2 && q.maxX > x - X / 2 && q.minZ < z + Z / 2 && q.maxZ > z - Z / 2)) { (W.yardSkipped || (W.yardSkipped = [])).push([n, x, z]); continue; }
    if (kitAdd(W, 'hb_mk_' + n, x, 0.012, z, ry)) W.addCollider(x, h / 2, z, X, h, Z, ['bust', 'urn', 'statue', 'slabf'].includes(n) ? 'concrete' : ['armour', 'dynamo', 'diver', 'rope', 'engine', 'motor', 'scope'].includes(n) ? 'metal' : 'wood');
  } }
  for (const [n, y, x, z, ry] of SOFT) kitAdd(W, 'hb_mk_' + n, x, y, z, ry);
  W.fine = { list: [], mix: [[0.4, 'mk_bits0'], [0.75, 'mk_bits1'], [1, 'mk_bits2']] };
}

export function* buildMuseum(W) {
  const r = rng(1907);
  pbrGround(W, 'concrete_floor_worn_001', 4, '#8a8680'); // the street outside
  const M = { // Poly Haven CC0 sets (maps/pbr.js); tile sizes in metres
    stone: pbr('marble_01', 3, { color: '#c8c0b0' }),
    stoneDark: new THREE.MeshStandardMaterial({ color: '#4e4a44', roughness: 0.9 }),
    marbleA: pbr('marble_01', 2, { envMapIntensity: 0.8 }),
    marbleB: pbr('marble_01', 2, { color: '#4a4640', envMapIntensity: 0.8 }),
    marbleFloor: pbr('marble_tiles', 3, { envMapIntensity: 0.9 }),
    parquet: pbr('herringbone_parquet', 2.5),
    plate: pbr('metal_plate', 2, { metalness: 0.2, color: '#d8d0c4' }),
    wood: pbr('brown_planks_04', 2),
    woodDark: new THREE.MeshStandardMaterial({ color: '#2e2016', roughness: 0.8 }),
    brass: new THREE.MeshStandardMaterial({ color: '#9a7a3a', metalness: 0.85, roughness: 0.35 }),
    iron: new THREE.MeshStandardMaterial({ color: '#26282a', metalness: 0.7, roughness: 0.5 }),
    bone: new THREE.MeshStandardMaterial({ color: '#d8ccb0', roughness: 0.75 }),
    glass: new THREE.MeshStandardMaterial({ color: '#9ab8c8', roughness: 0.05, metalness: 0.1, transparent: true, opacity: 0.22, depthWrite: false }),
    window: new THREE.MeshStandardMaterial({ color: '#0c1220', emissive: '#3a4a70', emissiveIntensity: 0.35, roughness: 0.1 }),
    velvet: new THREE.MeshStandardMaterial({ color: '#5a1418', roughness: 0.9 }),
    paper: new THREE.MeshStandardMaterial({ color: '#a89878', roughness: 0.9 }),
    ceiling: new THREE.MeshStandardMaterial({ color: '#8a8070', emissive: '#1c1712', roughness: 0.9, side: THREE.DoubleSide }),
    rust: pbr('rusty_metal_02', 2.5, { metalness: 0.5 }),
    green: new THREE.MeshStandardMaterial({ color: '#1e3a2c', metalness: 0.5, roughness: 0.5 }),
    leaf: new THREE.MeshStandardMaterial({ color: '#1a2418', roughness: 1 }),
  };
  W.lampMat = new THREE.MeshStandardMaterial({ color: '#3a2a10', emissive: '#ffc070', emissiveIntensity: 0.15 }); // sconces: brighten with the power
  const b = new Batch();
  let fb = true; // build the box version of the current section (its hero GLB is missing)
  const solid = (x, y, z, w, h, d, mat, cmat = 'concrete') => { if (fb) b.add(UNIT_BOX, mat, mtx(x, y, z, 0, 0, 0, w, h, d)); return W.addCollider(x, y, z, w, h, d, cmat); };
  const deco = (x, y, z, w, h, d, mat, rx = 0, ry = 0, rz = 0) => { if (fb) b.add(UNIT_BOX, mat, mtx(x, y, z, rx, ry, rz, w, h, d)); };
  const cyl = (x, y, z, rad, h, mat, rx = 0, ry = 0, rz = 0) => { if (fb) b.add(UNIT_CYL, mat, mtx(x, y, z, rx, ry, rz, rad * 2, h, rad * 2)); };
  const floorBox = (x0, x1, z0, z1, h, mat) => { const c = solid((x0 + x1) / 2, h / 2, (z0 + z1) / 2, x1 - x0, h, z1 - z0, mat); c.floor = true; return c; };
  M.plate.color.setRGB(2.6, 2.4, 2.1); // the engine-hall plate is a near-black texture: lift it without another light
  const H = L.wallH, X = 48, Z = 40, T = 0.8;

  // ---------------- exterior shell with real window openings ----------------
  // Each outer wall is split around its barrier windows; a lintel spans each opening and a
  // player-only collider fills it (bullets pass, the Drowned climb through).
  const outer = [
    { axis: 'x', c: Z, from: -X - T / 2, to: X + T / 2 }, { axis: 'x', c: -Z, from: -X - T / 2, to: X + T / 2 },
    { axis: 'z', c: -X, from: -Z, to: Z }, { axis: 'z', c: X, from: -Z, to: Z },
  ];
  const winW = 1.8, winH = 2.3;
  const fbShell = fb = !hero(W, 'mu_shell'); // walls, doors, portico, ceiling, skylight, sconces, street
  for (const o of outer) {
    const holes = L.barriers.filter((q) => (o.axis === 'x' ? Math.abs(q[1] - o.c) < 0.5 : Math.abs(q[0] - o.c) < 0.5)).map((q) => (o.axis === 'x' ? q[0] : q[1])).sort((a, c) => a - c);
    let s = o.from; const segs = [];
    for (const h of holes) { segs.push([s, h - winW / 2]); s = h + winW / 2; } segs.push([s, o.to]);
    const put = (a0, a1, y0, y1) => { const len = a1 - a0, mid = (a0 + a1) / 2; const px = o.axis === 'x' ? mid : o.c, pz = o.axis === 'x' ? o.c : mid; const w = o.axis === 'x' ? len : T, d = o.axis === 'x' ? T : len; return solid(px, (y0 + y1) / 2, pz, w, y1 - y0, d, M.stone); };
    for (const [a0, a1] of segs) if (a1 - a0 > 0.01) put(a0, a1, 0, H + 0.6);
    for (const h of holes) {
      put(h - winW / 2, h + winW / 2, winH, H + 0.6); // lintel over the window
      const px = o.axis === 'x' ? h : o.c, pz = o.axis === 'x' ? o.c : h;
      const c = W.addCollider(px, winH / 2, pz, o.axis === 'x' ? winW : T, winH, o.axis === 'x' ? T : winW, 'wood'); c.noNav = true; c.fence = true;
      deco(px, 0.15, pz, o.axis === 'x' ? winW + 0.3 : T + 0.3, 0.3, o.axis === 'x' ? T + 0.3 : winW + 0.3, M.stoneDark); // sill
    }
    // tall arched-look display windows between, glowing faintly with moonlight
    for (let t = o.from + 4; t < o.to - 3; t += 8) {
      if (holes.some((h) => Math.abs(h - t) < 3)) continue; if (o.axis === 'x' && o.c > 0 && Math.abs(t) < 4) continue; // keep the front doors clear
      const inset = o.c > 0 ? -T / 2 - 0.02 : T / 2 + 0.02;
      if (o.axis === 'x') { deco(t, 4.2, o.c + inset, 2.2, 3.8, 0.04, M.window); deco(t, 6.2, o.c + inset * 1.5, 2.6, 0.25, 0.08, M.stoneDark); }
      else { deco(o.c + inset, 4.2, t, 0.04, 3.8, 2.2, M.window); deco(o.c + inset * 1.5, 6.2, t, 0.08, 0.25, 2.6, M.stoneDark); }
    }
  }
  // front doors (chained shut) and the facade
  for (const s of [-1, 1]) { deco(s * 1.3, 2.1, Z - T / 2 - 0.06, 2.4, 4.2, 0.12, M.woodDark); deco(s * 0.6, 2.2, Z - T / 2 - 0.14, 0.08, 0.6, 0.04, M.brass); }
  deco(0, 4.6, Z - T / 2 - 0.1, 6, 0.4, 0.2, M.stoneDark); deco(0, 1.6, Z - T / 2 - 0.16, 3, 0.06, 0.04, M.iron);
  for (let k = -4; k <= 4; k++) if (Math.abs(k) > 1) { cyl(k * 5.6, 4, Z + 1.2, 0.5, 8, M.stone); W.addCollider(k * 5.6, 4, Z + 1.2, 1, 8, 1, 'concrete'); }
  deco(0, 8.4, Z + 1.2, 52, 0.8, 3, M.stone);
  yield 'Museum shell';

  // ---------------- roof with a skylight over the rotunda ----------------
  const RY = H + 0.2, sk = 5;
  for (const [x0, x1, z0, z1] of [[-X, X, sk, Z], [-X, X, -Z, -sk], [-X, -sk, -sk, sk], [sk, X, -sk, sk]]) deco((x0 + x1) / 2, RY, (z0 + z1) / 2, x1 - x0 + 1, 0.4, z1 - z0 + (z1 === Z || z0 === -Z ? 1 : 0), M.ceiling);
  for (const s of [-1, 1]) { deco(s * sk, RY + 0.4, 0, 0.3, 0.8, sk * 2, M.iron); deco(0, RY + 0.4, s * sk, sk * 2, 0.8, 0.3, M.iron); }
  for (let k = -sk + 1.25; k < sk; k += 2.5) deco(k, RY + 0.4, 0, 0.08, 0.1, sk * 2, M.iron); // skylight mullions
  // coffered ceiling beams (rooms read as rooms, not boxes)
  for (let x = -X + 4; x < X; x += 8) deco(x, RY - 0.45, 0, 0.5, 0.5, Z * 2, M.stoneDark);
  yield 'Roof and skylight';

  // ---------------- floors (thin, no collision) ----------------
  const floorPlane = (x0, x1, z0, z1, mat, rep) => {
    if (mat.userData.tile) { // PBR set: scale the plane's UVs to world metres instead of cloning textures
      const g = new THREE.PlaneGeometry(x1 - x0, z1 - z0), uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (x1 - x0) / mat.userData.tile, uv.getY(i) * (z1 - z0) / mat.userData.tile);
      const p = new THREE.Mesh(g, mat); p.rotation.x = -P2; p.position.set((x0 + x1) / 2, 0.012, (z0 + z1) / 2); p.receiveShadow = true; p.userData.uvDone = true; W.root.add(p); return;
    }
    const m = mat.clone(); if (m.map) { m.map = m.map.clone(); m.map.needsUpdate = true; m.map.repeat.set((x1 - x0) / rep, (z1 - z0) / rep); m.map.wrapS = m.map.wrapT = THREE.RepeatWrapping; } const p = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, z1 - z0), m); p.rotation.x = -P2; p.position.set((x0 + x1) / 2, 0.012, (z0 + z1) / 2); p.receiveShadow = true; W.root.add(p); };
  floorPlane(-48, -16, -40, 40, M.parquet, 4); floorPlane(16, 48, -40, 40, M.plate, 3); floorPlane(-16, 16, -40, -16, M.parquet, 4);
  floorPlane(-16, 16, -16, 40, M.marbleFloor); // marble tiles, hall + rotunda
  yield 'Floors';

  // ---------------- ENTRANCE HALL ----------------
  // ticket desk, benches, columns, a hanging banner, the museum map
  fb = !hero(W, 'mu_hall');
  solid(9, 0.55, 26, 1.2, 1.1, 5, M.wood, 'wood'); deco(9, 1.12, 26, 1.4, 0.06, 5.3, M.marbleB); deco(10.2, 1.6, 26, 0.06, 1, 4, M.glass);
  deco(9, 1.18, 25, 0.4, 0.08, 0.3, M.paper); deco(9, 1.2, 27.2, 0.3, 0.25, 0.25, M.brass);
  for (const [x, z] of [[-9, 31], [6, 33]]) { solid(x, 0.25, z, 2.6, 0.5, 0.7, M.wood, 'wood'); deco(x, 0.6, z - 0.3, 2.6, 0.5, 0.08, M.wood); }
  for (const s of [-1, 1]) for (const z of [20, 34]) { cyl(s * 12, H / 2, z, 0.55, H, M.stone); W.addCollider(s * 12, H / 2, z, 1.1, H, 1.1, 'concrete'); deco(s * 12, 0.3, z, 1.5, 0.6, 1.5, M.stoneDark); }
  deco(0, 5.2, 16.45, 6, 2.2, 0.05, M.velvet); deco(0, 6.35, 16.5, 6.4, 0.1, 0.1, M.brass);
  deco(15.55, 2.2, 36, 0.05, 1.6, 2.4, M.paper); deco(15.6, 2.2, 36, 0.04, 1.75, 2.55, M.woodDark);
  yield 'Entrance Hall';

  // ---------------- ROTUNDA: raised dais, ring of columns, whale skeleton under the skylight ----------------
  fb = !hero(W, 'mu_rotunda');
  floorBox(-5, 5, -5, 5, 0.3, M.marbleB); floorBox(-4, 4, -4, 4, 0.6, M.marbleA);
  for (let k = 0; k < 12; k++) { const a = (k + 0.5) / 12 * Math.PI * 2, x = Math.cos(a) * 12.5, z = Math.sin(a) * 12.5; cyl(x, H / 2, z, 0.45, H, M.stone); W.addCollider(x, H / 2, z, 0.9, H, 0.9, 'concrete'); deco(x, 0.25, z, 1.2, 0.5, 1.2, M.stoneDark); deco(x, H - 0.3, z, 1.2, 0.6, 1.2, M.stoneDark); }
  // suspended whale skeleton (original procedural build): spine of vertebrae, ribs, jaw, flippers
  const sph = new THREE.SphereGeometry(0.5, 10, 8); // vertebra blob shared by the whale and dinosaur fallbacks
  if (!hero(W, 'mu_whale', 0, 5.1, 0, 0.5)) {
  const whale = new THREE.Group(); whale.position.set(0, 5.1, 0); whale.rotation.y = 0.5; W.root.add(whale);
  const bones = new Batch(); const wb = (geo, x, y, z, rx, ry, rz, sx, sy, sz) => bones.add(geo, M.bone, mtx(x, y, z, rx, ry, rz, sx, sy, sz));
  for (let i = 0; i < 26; i++) { const t = i / 25; const x = -9 + t * 18; const y = Math.sin(t * Math.PI) * 0.6 - t * 0.3; const s = 0.55 - Math.abs(t - 0.35) * 0.5;
    wb(sph, x, y, 0, 0, 0, 0, 0.5, s, s); if (i > 4 && i < 18) { const rib = 1.6 * Math.sin((i - 4) / 14 * Math.PI) + 0.4; for (const side of [-1, 1]) wb(UNIT_CYL, x, y - rib * 0.45, side * rib * 0.42, side * 0.9, 0, 0, 0.09, rib * 1.05, 0.09); } }
  wb(UNIT_BOX, 10.2, -0.1, 0, 0, 0, -0.08, 3.2, 0.35, 1.4); wb(UNIT_BOX, 10, -0.65, 0, 0, 0, 0.12, 3.0, 0.16, 1.2); // skull + lower jaw
  for (const side of [-1, 1]) wb(UNIT_BOX, 4, -1.1, side * 1.4, side * 0.5, 0.4 * side, 0.3, 2.2, 0.12, 0.6);
  wb(UNIT_BOX, -9.6, 0, 0, 0, 0, 0, 0.3, 0.2, 3.2); bones.build(whale);
  for (const [x, z] of [[-7, 0], [7, 0]]) b.add(UNIT_BOX, M.iron, mtx(x, 6.2, z, 0, 0, 0, 0.02, 2.2, 0.02)); // cables
  }
  // display plinths at the dais corners
  for (const [x, z] of [[-3, -3], [3, 3]]) { solid(x, 0.6 + 0.45, z, 0.8, 0.9, 0.8, M.stoneDark); deco(x, 1.75, z, 0.7, 0.5, 0.7, M.glass); }
  yield 'Rotunda';

  // ---------------- FOSSIL HALL: dinosaur on a low plinth, display cases, an ammonite ----------------
  fb = !hero(W, 'mu_fossil');
  floorBox(-35.5, -28.5, -2.5, 12.5, 0.38, M.stoneDark);
  if (fb) {
  const dino = new THREE.Group(); dino.position.set(-32, 0.38, 5); W.root.add(dino); const db = new Batch(); const dbx = (geo, x, y, z, rx, ry, rz, sx, sy, sz) => db.add(geo, M.bone, mtx(x, y, z, rx, ry, rz, sx, sy, sz));
  // a big two-legged predator: tail to skull along z, legs on posts (original build)
  for (let i = 0; i < 30; i++) { const t = i / 29; const z = -6.5 + t * 12; const y = 3.0 + Math.sin(t * Math.PI * 0.9) * 0.9 - (t < 0.4 ? (0.4 - t) * 3.5 : 0); const s = 0.18 + Math.sin(t * Math.PI) * 0.18; dbx(sph, 0, y, z, 0, 0, 0, s, s * 1.3, s * 0.9);
    if (t > 0.42 && t < 0.78) { const rib = 0.6 + Math.sin((t - 0.42) / 0.36 * Math.PI) * 0.6; for (const side of [-1, 1]) dbx(UNIT_CYL, side * rib * 0.35, y - rib * 0.5, z, 0, 0, side * 0.35, 0.06, rib * 1.1, 0.06); } }
  dbx(UNIT_BOX, 0, 4.3, 6.2, 0.25, 0, 0, 0.7, 0.8, 1.6); dbx(UNIT_BOX, 0, 3.85, 6.4, 0.45, 0, 0, 0.55, 0.15, 1.3); // skull + jaw
  for (let k = 0; k < 6; k++) dbx(UNIT_BOX, (k % 2 ? 0.2 : -0.2), 4.0, 5.8 + k * 0.17, 0, 0, 0, 0.03, 0.12, 0.03); // teeth
  for (const side of [-1, 1]) { dbx(UNIT_CYL, side * 0.55, 2.3, 0.6, -0.35, 0, 0, 0.32, 1.9, 0.32); dbx(UNIT_CYL, side * 0.55, 0.9, 0.2, 0.35, 0, 0, 0.22, 1.6, 0.22); dbx(UNIT_BOX, side * 0.55, 0.08, 0.6, 0, 0, 0, 0.4, 0.12, 0.9);
    dbx(UNIT_CYL, side * 0.4, 3.0, 3.8, 0.9, 0, 0, 0.08, 0.7, 0.08); }
  db.build(dino); }
  for (const side of [-1, 1]) { const c = W.addCollider(-32 + side * 0.55, 1.8, 5.4, 0.7, 3, 1.4, 'concrete'); }
  deco(-32, 0.8, -2.2, 0.06, 1.2, 0.06, M.iron); deco(-32, 1.4, -2.2, 1.1, 0.5, 0.05, M.paper); // placard
  // wall display cases with shelves of specimens
  for (const [x, z, ry] of [[-40, -38.6, 0], [-30, -38.6, 0], [-22, -38.6, 0], [-46.6, -12, P2], [-46.6, 14, P2], [-40, 38.6, 0], [-24, 38.6, 0]]) {
    const w = 4, d = 1, along = ry ? [d, w] : [w, d];
    solid(x, 0.45, z, along[0], 0.9, along[1], M.wood, 'wood'); W.colliders[W.colliders.length - 1].maxY = 2.1; deco(x, 1.45, z, along[0] - 0.1, 1.1, along[1] - 0.1, M.glass); deco(x, 2.05, z, along[0], 0.1, along[1], M.wood);
    for (let k = 0; k < 4; k++) { const o = -1.4 + k * 0.95; deco(ry ? x : x + o, 1.0 + (k % 2) * 0.12, ry ? z + o : z, 0.3, 0.2 + r() * 0.2, 0.3, r() < 0.5 ? M.bone : M.stoneDark); }
  }
  // ammonite exhibit on a stand
  solid(-24, 0.5, 20, 1.2, 1, 1.2, M.stoneDark); if (fb) { const amm = new THREE.Mesh(new THREE.TorusGeometry(0.7, 0.28, 10, 28, Math.PI * 1.8), M.stone); amm.position.set(-24, 1.8, 20); amm.rotation.y = 0.6; amm.castShadow = true; W.root.add(amm); }
  for (const [x, z] of [[-24, 8], [-40, -4]]) { solid(x, 0.25, z, 2.6, 0.5, 0.7, M.wood, 'wood'); }
  yield 'Fossil Hall';

  // ---------------- HALL OF ENGINES: locomotive, orrery, hanging biplane, raised Engine Gallery ----------------
  // locomotive along z: boiler, cab, smokestack, wheels on a short track
  fb = !hero(W, 'mu_engines');
  for (const s of [-0.72, 0.72]) deco(30 + s, 0.06, 10, 0.1, 0.12, 15, M.iron); for (let z = 3; z <= 17; z += 0.9) deco(30, 0.04, z, 2.4, 0.08, 0.25, M.woodDark);
  solid(30, 1.3, 10, 2.8, 1.6, 12, M.green, 'metal'); W.colliders[W.colliders.length - 1].maxY = 3.9;
  cyl(30, 2.6, 8.5, 1.15, 8, M.green, P2, 0, 0); cyl(30, 2.6, 4.4, 1.2, 0.2, M.iron, P2, 0, 0); cyl(30, 4.2, 5.6, 0.35, 1.6, M.iron); cyl(30, 4.0, 9, 0.4, 0.6, M.brass);
  deco(30, 3.0, 14.2, 2.8, 2.4, 3.2, M.green); deco(30, 4.3, 14.2, 3.2, 0.15, 3.6, M.iron);
  for (const s of [-1, 1]) for (const z of [6, 8.4, 10.8, 13]) cyl(30 + s * 1.45, 0.75, z, 0.75, 0.15, M.rust, 0, 0, P2);
  // orrery: brass rings and planets on a pedestal
  solid(25, 0.6, -16, 2.4, 1.2, 2.4, M.wood, 'wood'); const orr = new THREE.Group(); orr.position.set(25, 2.2, -16); W.root.add(orr);
  for (let k = 0; k < 4; k++) { const ring = new THREE.Mesh(new THREE.TorusGeometry(0.4 + k * 0.28, 0.015, 6, 40), M.brass); ring.rotation.x = P2; orr.add(ring); const pl = new THREE.Mesh(new THREE.SphereGeometry(0.06 + k * 0.02, 10, 8), M.stone); pl.position.set(0.4 + k * 0.28, 0, 0); pl.rotation.y = k; orr.add(pl); }
  const sun = new THREE.Mesh(new THREE.SphereGeometry(0.16, 14, 10), M.brass); orr.add(sun); W.orrery = orr;
  const ok = kitGroup(W, 'hb_mk_orrery'); if (ok) { orr.clear(); orr.add(ok); }
  // hanging biplane
  if (fb) {
  const plane = new THREE.Group(); plane.position.set(30, 5.4, -6); plane.rotation.set(0.05, -0.6, 0.08); W.root.add(plane);
  const pb = new Batch(); pb.add(UNIT_BOX, M.wood, mtx(0, 0, 0, 0, 0, 0, 0.9, 0.8, 6)); pb.add(UNIT_BOX, M.paper, mtx(0, 0.55, 0.8, 0, 0, 0, 9, 0.08, 1.4)); pb.add(UNIT_BOX, M.paper, mtx(0, -0.35, 0.8, 0, 0, 0, 8, 0.08, 1.3));
  pb.add(UNIT_BOX, M.paper, mtx(0, 0.2, -2.9, 0, 0, 0, 2.6, 0.06, 0.8)); pb.add(UNIT_BOX, M.paper, mtx(0, 0.6, -2.9, 0, 0, 0, 0.06, 0.8, 0.8)); pb.add(UNIT_CYL, M.woodDark, mtx(0, 0, 3.05, P2, 0, 0, 0.3, 0.2, 0.3));
  pb.add(UNIT_BOX, M.woodDark, mtx(0, 0, 3.15, 0, 0, 0.5, 2.2, 0.12, 0.04)); pb.build(plane);
  for (const [x, z] of [[-3, 0.8], [3, 0.8]]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.01, 1.4), M.iron); c.position.set(x, 1.3, z); plane.add(c); }
  }
  // the Engine Gallery: a raised floor in the north-east corner, stairs down to the hall floor, railings on the open edges
  const G = L.gallery; floorBox(G.x0, G.x1, G.z0, G.z1, G.h, M.plate);
  deco((G.x0 + G.x1) / 2, G.h / 2, G.z1 + 0.02, G.x1 - G.x0, G.h, 0.04, M.stoneDark);
  const [sx0, sx1] = G.stairX, steps = Math.round(G.h / 0.3), run = 0.45;
  for (let i = 1; i < steps; i++) { const h = i * 0.3, zFar = G.z1 + (steps - i) * run, zNear = zFar - run; floorBox(sx0, sx1, zNear, zFar, h, M.plate); deco((sx0 + sx1) / 2, h + 0.01, zNear + 0.03, sx1 - sx0, 0.02, 0.06, M.brass); }
  W.navRamps = [{ x0: sx0, x1: sx1, zLow: G.z1 + steps * run, zHigh: G.z1, h: G.h }];
  const stairEnd = G.z1 + (steps - 1) * run;
  const rail = (x0, x1, z0, z1, y0, y1) => { const w = Math.max(0.08, x1 - x0), d = Math.max(0.08, z1 - z0), cx = (x0 + x1) / 2, cz = (z0 + z1) / 2; W.addCollider(cx, (y0 + y1) / 2, cz, w, y1 - y0, d, 'metal'); deco(cx, y1 - 0.03, cz, w, 0.06, d, M.brass); for (let t = 0; t <= 1.0001; t += 0.125) deco(x0 + (x1 - x0) * t, (Math.max(y0, y1 - 1) + y1) / 2, z0 + (z1 - z0) * t, 0.04, Math.min(1, y1 - y0), 0.04, M.iron); };
  rail(G.x0, sx0, G.z1, G.z1, 0, G.h + 1); rail(sx1, G.x1, G.z1, G.z1, 0, G.h + 1); rail(G.x0, G.x0, G.z0, G.z1, 0, G.h + 1);
  rail(sx0 - 0.04, sx0 - 0.04, G.z1, stairEnd, 0, G.h); rail(sx1 + 0.04, sx1 + 0.04, G.z1, stairEnd, 0, G.h); // stair stringers
  // gallery exhibits: a steam engine flywheel and boxed parts
  const fw = new THREE.Mesh(new THREE.TorusGeometry(1.4, 0.18, 10, 32), M.iron); fw.position.set(36, G.h + 1.7, -37.5); fw.castShadow = true; W.root.add(fw); W.flywheel = fw; const fk = kitGroup(W, 'hb_mk_flywheel'); if (fk) { fk.position.copy(fw.position); W.root.remove(fw); W.root.add(fk); W.flywheel = fk; }
  solid(36, G.h + 0.5, -37.5, 1.2, 1, 1.2, M.iron, 'metal'); for (const [x, z] of [[44, -36], [45, -30]]) solid(x, G.h + 0.4, z, 1.2, 0.8, 1.2, M.wood, 'wood');
  if (fb) for (let z = -36; z <= 36; z += 9) { const g = new THREE.Mesh(new THREE.TorusGeometry(0.7, 0.12, 6, 12), M.brass); g.position.set(47.55, 5, z); g.rotation.y = P2; W.root.add(g); }
  yield 'Hall of Engines';

  // ---------------- ARCHIVES: shelving stacks, card catalogues, the vault around the Meteorite ----------------
  fb = !hero(W, 'mu_archive');
  const bookCols = [M.velvet, M.green, M.wood, M.paper, M.rust];
  for (const z of [-20.5, -24.5, -28.5]) for (const [x0, x1] of [[-12, -3], [3, 12]]) {
    solid((x0 + x1) / 2, 1.2, z, x1 - x0, 2.4, 0.7, M.woodDark, 'wood');
    for (let sh = 0; sh < 4; sh++) for (let x = x0 + 0.2; x < x1 - 0.2; x += 0.6) for (const side of [-1, 1]) if (r() < 0.8) deco(x + 0.25, 0.35 + sh * 0.58, z + side * 0.3, 0.5, 0.36 + r() * 0.1, 0.12, bookCols[Math.floor(r() * bookCols.length)]);
  }
  for (const x of [-14, 14]) { solid(x, 0.7, -18, 1.2, 1.4, 0.7, M.wood, 'wood'); for (let k = 0; k < 6; k++) deco(x - 0.4 + (k % 3) * 0.4, 0.45 + Math.floor(k / 3) * 0.5, -17.63, 0.3, 0.25, 0.02, M.brass); }
  // vault: heavy door frame and a round vault door swung open behind the Meteorite
  for (const s of [-1, 1]) { solid(s * 3.6, 2.2, -38.6, 0.8, 4.4, 1.4, M.iron, 'metal'); }
  deco(0, 4.6, -38.6, 8, 0.6, 1.4, M.iron);
  if (fb) { const vd = new THREE.Mesh(new THREE.CylinderGeometry(1.9, 1.9, 0.35, 32), M.iron); vd.rotation.set(P2, 0, 0); vd.position.set(5.6, 2.1, -37.6); vd.rotation.z = 0; vd.rotation.y = 1.2; vd.castShadow = true; W.root.add(vd); } else W.addCollider(5.6, 2.1, -37.2, 0.7, 3.8, 3.8, 'metal'); // the modelled door swings wider than the old one
  W.addCollider(5.6, 2.1, -37.2, 1.2, 3.8, 1.2, 'metal');
  yield 'Archives';

  exhibits(W);
  // ---------------- the street outside: iron railings, lamps, neighbouring buildings ----------------
  fb = fbShell;
  for (const [x0, x1, z0, z1] of [[-53, 53, 44.6, 45], [-53, 53, -45, -44.6], [-53, -52.6, -45, 45], [52.6, 53, -45, 45]]) { deco((x0 + x1) / 2, 0.9, (z0 + z1) / 2, x1 - x0, 1.8, z1 - z0, M.iron); }
  for (const [x, z, w, d, h] of [[0, 62, 120, 10, 18], [0, -62, 120, 10, 22], [-66, 0, 10, 100, 16], [66, 0, 10, 100, 20]]) { deco(x, h / 2, z, w, h, d, M.stoneDark); for (let k = 0; k < 18; k++) if (r() < 0.35) { const along = (r() - 0.5) * (w > d ? w : d) * 0.9; const y = 3 + Math.floor(r() * (h / 3.5)) * 3.2; if (w > d) deco(x + along, y, z - Math.sign(z) * (d / 2 + 0.02), 1.4, 1.8, 0.04, W.lampMat); else deco(x - Math.sign(x) * (w / 2 + 0.02), y, z + along, 0.04, 1.8, 1.4, W.lampMat); } }
  for (const [x, z] of [[-30, 43], [30, 43], [-51, 0], [51, 0], [0, -43]]) { cyl(x, 2.5, z, 0.08, 5, M.iron); deco(x, 5.1, z, 0.5, 0.4, 0.5, W.lampMat); }
  // wall sconces through the galleries (they light up when the power comes back)
  for (const [x, z, ax] of [[-47.5, -24, 'z'], [-47.5, 0, 'z'], [-47.5, 24, 'z'], [47.5, -24, 'z'], [47.5, 4, 'z'], [47.5, 24, 'z'], [-8, 39.5, 'x'], [8, 39.5, 'x'], [-6, -39.5, 'x'], [6, -39.5, 'x']]) deco(x, 3.6, z, ax === 'z' ? 0.16 : 0.5, 0.35, ax === 'z' ? 0.5 : 0.16, W.lampMat);
  b.build(W.root); boxUVAll(W.root);

  // interior lights: a few warm practicals, the Meteorite's green glow in the vault
  for (const [x, y, z, c, i, d] of [[0, 6, 28, '#ffc080', 16, 24], [-32, 6, 5, '#ffb070', 18, 28], [32, 6, 2, '#ffc890', 34, 42], [0, 5, -28, '#7aff9a', 12, 22], [0, 6.4, 0, '#c8d4ff', 10, 20], [36, 6.2, -24, '#ffb070', 20, 28]]) { const pl = new THREE.PointLight(c, i, d, 1.8); pl.position.set(x, y, z); W.scene.add(pl); }
  // a few swaying chandeliers (purely visual)
  for (const [x, z] of [[0, 28], [-32, 5], [32, 2]]) { const ch = new THREE.Group(); ch.position.set(x, H - 0.2, z); const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 1.2), M.iron); rod.position.y = -0.6; ch.add(rod); const ring = new THREE.Mesh(new THREE.TorusGeometry(0.7, 0.04, 6, 24), M.brass); ring.rotation.x = P2; ring.position.y = -1.2; ch.add(ring); for (let k = 0; k < 8; k++) { const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 6), W.lampMat); const a = k / 8 * Math.PI * 2; bulb.position.set(Math.cos(a) * 0.7, -1.1, Math.sin(a) * 0.7); ch.add(bulb); } W.root.add(ch); (W.swing || (W.swing = [])).push(ch); }
  yield 'Lighting';
}
