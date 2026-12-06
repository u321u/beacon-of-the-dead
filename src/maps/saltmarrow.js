import * as THREE from 'three';
import { Batch, mtx, UNIT_BOX, UNIT_CYL, rng } from '../world.js';
import { SALTMARROW } from './layouts.js';
import { hasProp, placeProp, propClone } from './props.js';
import { pbr, pbrGround, boxUVAll } from './pbr.js';
import { kitAdd, lampGlow } from './terminal.js';

// shared GLSL: value noise for the sand and sea patches
const NOISE = 'float smH(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }\n'
  + 'float smN(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(smH(i), smH(i + vec2(1, 0)), f.x), mix(smH(i + vec2(0, 1)), smH(i + vec2(1, 1)), f.x), f.y); }\n';
const worldPos = (s, v) => { s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nvarying vec3 ${v};`).replace('#include <worldpos_vertex>', `#include <worldpos_vertex>\n${v} = (modelMatrix * vec4(transformed, 1.0)).xyz;`); };
// sand: darker, glossier wet sand toward the surf and in the flooding caves, plus broad tonal drift so the 5 m tile never reads as a grid
function sandShader(mat) {
  mat.onBeforeCompile = (s) => {
    worldPos(s, 'vSandW');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vSandW;\n${NOISE}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec2 sw = vSandW.xz; float edge = smN(sw * vec2(0.12, 0.3)) * 4.0;
        float wet = smoothstep(49.0, 61.0, sw.y + edge) + 0.5 * (1.0 - smoothstep(-25.0, -19.0, sw.y - edge)) * (1.0 - smoothstep(-6.0, -1.0, sw.x));
        wet = clamp(wet, 0.0, 1.0) * (1.0 - smoothstep(0.8, 2.0, vSandW.y));
        diffuseColor.rgb *= mix(1.0, 0.6, wet) * (0.84 + 0.3 * smN(sw * 0.045)) * (0.94 + 0.12 * smN(sw * 0.31));`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = mix(roughnessFactor, 0.3, wet);');
  };
}
// sea: one flat plane; travelling wave slopes bend the normal, a foam wash breaks along the shoreline (z ~ 63.6)
function seaShader(mat, time, foam) {
  mat.customProgramCacheKey = () => 'smSea' + foam;
  mat.onBeforeCompile = (s) => {
    s.uniforms.time = time; worldPos(s, 'vSeaW');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform float time;\nvarying vec3 vSeaW;\n${NOISE}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec2 sp = vSeaW.xz; float t = time;
        float d = sp.y - 63.6 - 0.7 * sin(sp.x * 0.11 + t * 0.25) - 0.5 * smN(sp * 0.2);
        float wash = 0.5 + 0.5 * sin(d * 2.6 - t * 1.4 + smN(sp * 0.35) * 3.0);
        float fm = ${foam ? '(1.0 - smoothstep(0.0, 3.2, d)) * smoothstep(-0.6, 0.2, d) * (0.35 + 0.65 * wash) * smoothstep(0.25, 0.6, smN(sp * 0.9 + vec2(t * 0.2, 0.0)) + 0.3)' : '0.0'};
        diffuseColor.rgb = mix(diffuseColor.rgb * (1.0 - 0.35 * smoothstep(70.0, 130.0, sp.y)), vec3(0.78, 0.84, 0.82), fm);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = mix(roughnessFactor, 0.75, fm);')
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        vec2 sg = vec2(0.0);
        sg += 0.05 * cos(dot(sp, vec2(0.13, 0.42)) - t * 1.1) * vec2(0.13, 0.42);
        sg += 0.04 * cos(dot(sp, vec2(-0.37, 0.21)) - t * 1.4) * vec2(-0.37, 0.21);
        sg += 0.025 * cos(dot(sp, vec2(0.71, 0.9)) - t * 2.1) * vec2(0.71, 0.9);
        sg += 0.012 * cos(dot(sp, vec2(-1.6, 1.3)) - t * 3.0) * vec2(-1.6, 1.3);
        normal = normalize((viewMatrix * vec4(normalize(vec3(-sg.x, 1.0, -sg.y)), 0.0)).xyz);`);
  };
}

// ---------------------------------------------------------------------------
// SALTMARROW LIGHTHOUSE: original island map (layout data: SALTMARROW in layouts.js).
//   Wreck Beach (south, start) · Cannery (centre) · Ice House (west) · Keeper's Cottage (east) ·
//   Tidal Caves (north-west) · Lighthouse (north-east).
// buildSaltmarrow: scenery and colliders, clear of every station spot in the layout.
// saltmarrowExtras: the island's own systems - the tide that floods the beach and caves, and the lighthouse lamp.
// ---------------------------------------------------------------------------
// second-pass dressing (tools/blender/build_saltmarrow_kit.py): model: [collider w, h, d], then [x, z, ry] spots; overlaps are skipped
const P2 = Math.PI / 2, YARD = {
  // Wreck Beach
  ribs: [[8.4, 2.3, 2.4], [38, 34, 0.15]], dory: [[3.9, 1, 1.6], [-12, 41, 0.5], [20, 33, 2.7], [-52, 48, 1.2], [-30, 53, 0.1], [34, 53, 2.9], [10, -46, 0.8]], upboat: [[3.7, 1.35, 1.6], [7, 34, 0.2], [52, 46, 1.4]], netrack: [[4.2, 2.2, 1.1], [-19, 25.6, 0], [28, 26, 0.1], [-54, 30, P2], [16, -24.8, 0], [-50, 17, 0]],
  capstan: [[1.6, 1.2, 1.6], [-4, 49, 0], [44, 50, 1], [12, -33, 0]], anchor: [[2.2, 2.2, 1.8], [13, 39, 0.6], [-46, 27, 2], [19, -46, 1], [46, -52, 2.4]], drift: [[3.2, 0.38, 1.2], [-16, 52, 0.3], [32, 46, 2.8], [2, 41, 1.1], [56, 27, 1.4], [-34, -47, 0.5], [-10, -24.6, 0.1], [-45, 53, 0.3], [18, 53, 2], [50, -26, 0.4]],
  pots: [[1.9, 0.95, 1.6], [-27, 27, 0], [15, 24.6, 3], [34, 24, 0.4], [-9.6, 46, 1.2], [-21, 16, 0.3], [22, -24.6, 0], [56.4, 22.6, 3], [40, -54, 0], [4, -52, 1], [-28, 17, 2], [53, -56, 1]], fishbox: [[1.9, 0.7, 1.5], [11, 28, 0.3], [-31, 24.4, 0], [-15, 4, P2], [13.6, -5, P2], [3, 12, 0.4], [-24, 14, 0.5], [-36, 16, 0.2], [9.4, 1.6, 1.2], [-3, -14, 0.3]],
  // Cannery
  retort: [[2.9, 1.8, 2], [-9, -10, 0], [-4.6, 15, Math.PI], [9.4, -15.4, 0]], tins: [[1.7, 0.9, 1.1], [12, 2.6, 0.1], [13, -16, 1.5], [-13.6, -16, 0.2], [6.6, 15.8, 0], [-2, 9, 0.5], [13.6, 10.4, 0]], gut: [[2.4, 1.15, 1], [-6, 3.4, 0], [5, -6, 0.05], [-12, 7.4, 0], [7, 5.6, P2], [-9, 14, 0.1]], labels: [[1.7, 1.8, 1], [15.6, 5, -P2], [-15.6, -5, P2], [2.4, -17.2, 0], [26, 17.6, Math.PI], [-26, 10, 0.3], [40, -33, 0.2], [8, 15.6, 0.2]],
  // Ice House
  ice: [[2.4, 1.15, 1.3], [-32, -15, 0.1], [-47, 3, 0.3], [-27, -8, 1.4], [-50, -14, 0], [-22, -2, 0.2], [-54, -6, 1.5], [-44, 8, 1]], compr: [[2.5, 1.6, 1.4], [-40, -17.6, 0], [-30, 13, 0.2], [-52, -18, 0]], sled: [[1.8, 1, 1.1], [-36, 8, 0.5], [-24, -15, 2], [-52, 7, 1], [-31, -1.6, 1]],
  // Keeper's Cottage
  picket: [[3, 1, 0.2], [34.4, -3, 0], [37.4, -3, 0], [46.8, -3, 0], [49.8, -3, 0], [33, -4.6, P2], [33, -7.6, P2], [33, -10.6, P2], [51.2, -4.6, P2], [51.2, -13.6, P2]], garden: [[2.6, 1.9, 2.2], [35.6, -6.6, P2], [25, 8, 0.1], [54, -2, P2]], graves: [[4.2, 1, 1.9], [50, 15.6, Math.PI], [28, -15, 0], [12, -57.6, 0]], well: [[1.7, 2.3, 1.7], [44, 5, 0.4]], wash: [[4.1, 2.2, 0.5], [36, 12, 0.3], [26, -10, P2]], logs: [[2.6, 1.6, 1.2], [49.6, -17.6, 0], [24, -6, P2], [23, 16.6, 0]],
  // Tidal Caves
  spikes: [[1.5, 1.6, 1.3], [-38, -27, 0], [-56, -42, 1], [-21, -41, 2], [-33, -55, 0.5], [-12, -50, 3], [-57, -26, 1.4], [-4, -38, 2.4], [-28, -27, 1], [-45, -38, 2], [-16, -33, 0], [-54, -53, 1], [-39, -56, 2]], pool: [[2.6, 0.3, 2], [-24, -35, 0.2], [-41, -46, 1], [-8, -44, 2], [-50, -56, 0], [-31, -40, 1], [-17, -54, 0], [-53, -27, 2]], chest: [[2.1, 1, 0.9], [-57, -36, P2], [-3, -58, 0], [-43.6, -56.6, 0.2]],
  outcrop: [[2.8, 1.2, 2.2], [-46, -27, 0], [-18, -38, 1.5], [-31, -52, 3], [-56, -47, 2], [-11, -56, 0.6], [-22, -24.4, 3], [12, -50, 0], [40, -47.6, 1.6], [56, -50, 3], [5, -27, 2], [30, -24.4, 0], [53, -33, 1], [-24, 37, 0], [34, 41, 1.5], [50, 24.4, 0], [-57, 40, 1.6], [22, 46, 3], [-28, 2, 0], [-56, 18, 1], [32, 16, 0], [54, 14, 2], [30, -8, 3]],
  // Lighthouse
  mast: [[0.8, 8, 0.8], [17, -40, 0.4]], horn: [[2.3, 1.9, 1.7], [52, -46, -0.5], [14, -54, 0.6], [36, -30, 2.6]], oil: [[1.4, 1, 1.2], [36.4, -52, 0], [25, -56, 1], [9, -30, 0], [-34, -17.6, 0], [57, -24, 1], [20, -55, 1], [44, -24.4, 0], [-24, -18, 0]], lens: [[1.3, 1.7, 1.2], [38, -44, 0.4], [21, -44, 0]],
  lantern: [[0.2, 2.1, 0.2], [-6, 37, 0], [9, 50, 2], [-26, 46, 0.6], [26, 37, 3], [47, 40, 1], [-50, 38, 0], [-23, 4, 2], [-46, 14, 1], [-33, -5, 0], [26, 1, 0], [38, 2, 2], [52, 8, 3], [-14, -27, 0], [-37, -35, 2], [-48, -45, 1], [-24, -56, 0], [8, -38, 1], [24, -36, 2], [42, -38, 0], [54, -36, 3], [-2, 5, 0], [10, -11, 2], [-28, -45, 1], [-54, -38, 0], [14, -28, 2], [36, -56, 1], [-8, 12, 1], [12, 13, 3], [-12, -7, 0], [-40, 5.5, 2], [-55, 3, 1]],
};
// rock arches over the cave paths, [k, x, z, ry] with ry 0 or a quarter turn: two solid legs and the span
const ARCH = [[0, -40, -25.6, 0], [1, -22, -44, P2], [0, -36, -50, 0], [1, -10, -35.6, P2], [0, -54, -33.6, 0], [0, -46, -42, P2], [1, -14, -51.6, 0], [0, 16, -35, P2]];
// no collider: [model, y, x, z, ry]
const SOFT = [[0, 24.5], [0, 28.5], [0, 32.5], [0, 38], [0, 42], [-40, 24.5], [-40, 28.5], [40, 24.5], [40, 15.5], [40, 11.5], [42, 0], [42, -4.4], [9, -24.5], [40, -24.5], [30, -40]].map(([x, z]) => ['walk', 0.01, x, z, P2]);
function islandYard(W) {
  if (!hasProp('hb_sk_dory')) return; W.climbCap = 1.4; const L = SALTMARROW; // nothing to stand on out of the horde's reach
  const keep = [[0, 46, 4], ...L.gates.map((g) => [g.x, g.z, 4.4]), ...L.crateSpots.map((q) => [q[0], q[1], 2.4]), ...[...L.racks, ...L.kiosks].map((q) => [q[1], q[2], 2.4]), ...L.ammo.map((q) => [q[0], q[1], 1.8]), ...L.barriers.map((q) => [q[0] + q[2], q[1] + q[3], 3]), [...L.press, 3.4], [...L.power.slice(0, 2), 2.4], [...L.elec.panel, 1.8], ...L.beacons.map((q) => [q[0], q[1], 2.4]), ...L.song.spots.map((q) => [...q, 1.6]), [L.reactor.x, L.reactor.z, 3], [...L.lamp.panel, 2]];
  const free = (x, z, X, Z, h) => !keep.some(([a, b, r]) => Math.hypot(Math.max(0, Math.abs(a - x) - X / 2), Math.max(0, Math.abs(b - z) - Z / 2)) < r * 0.75) && !W.colliders.some((q) => q.minY < h && q.maxY > 0.2 && q.minX < x + X / 2 && q.maxX > x - X / 2 && q.minZ < z + Z / 2 && q.maxZ > z - Z / 2);
  const skip = (n, x, z) => (W.yardSkipped || (W.yardSkipped = [])).push([n, x, z]), lit = [];
  for (const [k, x, z, ry] of ARCH) {
    const legs = [-4, 4].map((o) => (ry ? [x, z + o, 2.8, 2.4] : [x + o, z, 2.4, 2.8])); if (!legs.every(([a, b, X, Z]) => free(a, b, X, Z, 4))) { skip('arch' + k, x, z); continue; }
    if (!kitAdd(W, 'hb_sk_arch' + k, x, 0, z, ry)) continue;
    for (const [a, b, X, Z] of legs) W.addCollider(a, 2, b, X, 4, Z, 'concrete'); W.addCollider(x, 5 + k * 0.5, z, ry ? 2 : 6, 1.4, ry ? 6 : 2, 'concrete');
  }
  for (const n in YARD) { const [[w, h, d], ...spots] = YARD[n]; for (const [x, z, ry] of spots) {
    const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)), X = w * c + d * s, Z = w * s + d * c; if (!free(x, z, X, Z, h)) { skip(n, x, z); continue; }
    if (!kitAdd(W, 'hb_sk_' + n, x, 0, z, ry)) continue; if (n === 'lantern') lit.push([x + 0.4 * Math.cos(ry), z - 0.4 * Math.sin(ry)]);
    if (h > 0.34) W.addCollider(x, h / 2, z, X, h, Z, ['anchor', 'retort', 'tins', 'gut', 'compr', 'horn', 'oil'].includes(n) ? 'metal' : ['ribs', 'ice', 'graves', 'well', 'spikes'].includes(n) ? 'concrete' : 'wood');
  } }
  for (const [n, y, x, z, ry] of SOFT) kitAdd(W, 'hb_sk_' + n, x, y, z, ry);
  // wide low tops (boats, rocks, barrels): too broad for a lunge to reach the middle, so they can't be stood on
  for (const q of W.colliders) { const w = q.maxX - q.minX, d = q.maxZ - q.minZ; if (!q.floor && q.minY < 0.3 && q.maxY > 0.4 && q.maxY < 0.62) q.maxY = 0.38; /* logs: step over them */ else if (!q.floor && q.minY < 0.3 && q.maxY > 0.6 && q.maxY <= 1.4 && Math.max(w, d) > 2.2 && Math.min(w, d) > 1.5) q.maxY = 1.45; }
  lampGlow(W, lit); const r = rng(77), list = [];   // marram grass over the dry sand, away from the surf and the cannery floor
  for (let i = 0; i < 420; i++) { const x = -58 + r() * 116, z = -19 + r() * 66; if (z < 20 && Math.abs(x) < 18) continue; if (Math.sin(x * 0.23) + Math.sin(z * 0.31 + x * 0.1) > 0.1) list.push([i % 2 ? 'sk_tuft0' : 'sk_tuft1', x, z, r() * 6]); }
  W.fine = { list, mix: [[0.35, 'sk_tuft0'], [0.6, 'sk_bits0'], [0.8, 'sk_bits1'], [1, 'sk_bits2']] };
}

export function* buildSaltmarrow(W) {
  const r = rng(1887);
  pbrGround(W, 'damp_beach_sand', 5, '#c8bca8'); // the island floor: damp beach sand
  const M = {
    rock: pbr('coast_land_rocks_01', 3, { flatShading: true }),
    wetRock: pbr('coast_land_rocks_01', 3, { color: '#8a9090', roughness: 0.45, flatShading: true }),
    moss: pbr('mossy_rock', 2.5, { flatShading: true }),
    plank: pbr('brown_planks_04', 2.2),
    plankDark: pbr('brown_planks_04', 2.2, { color: '#6a5a4a' }),
    hull: pbr('rusty_metal_02', 3, { color: '#b8c8c4', metalness: 0.4 }),
    rust: pbr('rusty_metal_02', 2.5, { metalness: 0.5 }),
    tin: pbr('rusty_corrugated_iron', 2.5, { metalness: 0.5 }),
    iron: new THREE.MeshStandardMaterial({ color: '#26282a', metalness: 0.7, roughness: 0.5 }),
    roof: pbr('rusty_corrugated_iron', 3, { metalness: 0.45, side: THREE.DoubleSide }),
    white: pbr('painted_plaster_wall', 3), red: pbr('painted_plaster_wall', 3, { color: '#c0342a' }),
    ice: new THREE.MeshStandardMaterial({ color: '#a8d0dc', roughness: 0.15, metalness: 0.05, transparent: true, opacity: 0.8 }),
    kelp: new THREE.MeshStandardMaterial({ color: '#2a3a1c', roughness: 0.5 }),
    glass: new THREE.MeshStandardMaterial({ color: '#1a2a2a', emissive: '#ffe8a0', emissiveIntensity: 0.4, roughness: 0.1 }),
    void: new THREE.MeshBasicMaterial({ color: '#030405' }),
  };
  W.lampMat = new THREE.MeshStandardMaterial({ color: '#3a2a10', emissive: '#ffc070', emissiveIntensity: 0.15 });
  const b = new Batch();
  const solid = (x, y, z, w, h, d, mat, cmat = 'metal', ry = 0) => { b.add(UNIT_BOX, mat, mtx(x, y, z, 0, ry, 0, w, h, d)); const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)); return W.addCollider(x, y, z, w * c + d * s, h, w * s + d * c, cmat); };
  // hero pieces (tools/blender/build_saltmarrow.py): their material names pick these shared PBR sets; the baked
  // ambient occlusion rides in the vertex colours. A missing GLB falls back to the box version below.
  const vc = { vertexColors: true };
  const HM = {
    white: pbr('painted_plaster_wall', 3, { ...vc, color: '#ece8de' }), red: pbr('painted_plaster_wall', 3, { ...vc, color: '#b8302a' }),
    stone: pbr('castle_wall_slates', 2.5, vc), slate: pbr('roof_slates_02', 2, vc), concrete: pbr('concrete_wall_001', 3, vc),
    plank: pbr('brown_planks_04', 2.2, vc), plankDark: pbr('brown_planks_04', 2.2, { ...vc, color: '#6a5a4a' }), trim: pbr('brown_planks_04', 2.2, { ...vc, color: '#e4e0d4' }),
    steel: pbr('metal_plate', 2, { ...vc, color: '#8a9090', metalness: 0.6 }), rust: pbr('rusty_metal_02', 2.5, { ...vc, metalness: 0.5 }),
    tin: pbr('rusty_corrugated_iron', 2.5, { ...vc, metalness: 0.45 }), roof: pbr('rusty_corrugated_iron', 3, { ...vc, metalness: 0.45, side: THREE.DoubleSide }),
    iron: new THREE.MeshStandardMaterial({ ...vc, color: '#2a2c2e', metalness: 0.7, roughness: 0.5 }),
    brass: new THREE.MeshStandardMaterial({ ...vc, color: '#a08040', metalness: 0.85, roughness: 0.35 }),
    void: new THREE.MeshStandardMaterial({ color: '#08090a', roughness: 0.6 }), rubber: new THREE.MeshStandardMaterial({ ...vc, color: '#161616', roughness: 0.9 }),
    glass: new THREE.MeshStandardMaterial({ color: '#20343a', roughness: 0.05, metalness: 0.3, transparent: true, opacity: 0.3, depthWrite: false, side: THREE.DoubleSide }),
    lens: W.lampMat, lamp: W.lampMat,
    sand: pbr('damp_beach_sand', 5, { ...vc, color: '#c8bca8' }), rock: pbr('coast_land_rocks_01', 4, vc),
    wetRock: pbr('coast_land_rocks_01', 3, { ...vc, color: '#8a9090', roughness: 0.45 }), moss: pbr('mossy_rock', 2.5, vc),
    kelp: new THREE.MeshStandardMaterial({ ...vc, color: '#2a3a1c', roughness: 0.45 }),
  };
  sandShader(HM.sand); sandShader(W.groundMat); W.groundMat.needsUpdate = true;
  const hero = (n, x, z, ry = 0, shadow = true) => {
    const s = propClone(n); if (!s) return null;
    s.position.set(x, 0, z); s.rotation.y = ry; s.userData.hero = n;
    s.traverse((o) => { if (!o.isMesh) return; const m = HM[o.material.name]; if (m) o.material = m; o.castShadow = shadow; o.receiveShadow = true; });
    W.root.add(s); return s;
  };
  // a round footprint from four boxes whose corners sit on the circle (axis-aligned colliders only)
  const roundCol = (x, z, R, y0, y1) => { for (const a of [0.196, 0.589, 0.982, 1.374]) W.addCollider(x, (y0 + y1) / 2, z, 2 * R * Math.cos(a), y1 - y0, 2 * R * Math.sin(a), 'concrete'); };
  const boulder = (x, z, s, mat = M.rock) => {
    if (hasProp('rock_moss_set_01')) placeProp(W, 'rock_moss_set_01', x, -0.1, z, { size: s * 1.9, ry: r() * 6, collide: false }); // scanned rocks (3k tris); the box collider below stays
    else b.add(UNIT_BOX, mat, mtx(x, s * 0.35, z, r(), r() * 3, r(), s * 1.6, s, s * 1.4));
    W.addCollider(x, s * 0.35, z, s * 1.4, s, s * 1.3, 'concrete');
  };

  // ---- island edge: sea cliffs west/east/north; the south opens onto the surf ----
  if (hasProp('coastal_cliff_01')) { // scanned cliff faces, two per side, sunk a little so the tops break unevenly
    for (const [x, z, ry] of [[-38, -70, 0], [40, -71, Math.PI], [-70, -36, Math.PI / 2], [-71, 38, Math.PI / 2], [70, -38, -Math.PI / 2], [71, 36, -Math.PI / 2]]) placeProp(W, 'coastal_cliff_01', x, -1.5 - r() * 2, z, { ry, s: 1.05 + r() * 0.2, collide: false });
  } else for (const [axis, c] of [['z', -63.5], ['x', -63.5], ['x', 63.5]]) {
    for (let t = -62; t <= 62; t += 6) { const h = 7 + r() * 8, w = 7 + r() * 3; const [x, z] = axis === 'z' ? [t, c - r() * 1.5] : [c + (c < 0 ? -1 : 1) * r() * 1.5, t]; b.add(UNIT_BOX, M.rock, mtx(x, h / 2 - 1, z, r() * 0.3, r(), r() * 0.3, axis === 'z' ? w : 5, h, axis === 'z' ? 5 : w)); }
  }
  placeProp(W, 'coast_rocks_01', -46, -1.2, 84, { s: 0.6, ry: 0.4, collide: false }); placeProp(W, 'coast_rocks_02', 44, -1.2, 88, { s: 0.6, ry: 2.2, collide: false }); // rock shelves out in the surf
  placeProp(W, 'ocean_buoy', 18, -0.6, 76, { size: 1.1, rz: 0.2, collide: false }); placeProp(W, 'ocean_buoy', -26, -0.6, 92, { size: 1.1, rx: -0.15, collide: false });
  placeProp(W, 'modular_wooden_pier', 8, -6.4, 70, { ry: 0.05, collide: false }); // an old jetty running out to sea
  W.addCollider(0, 6, -63, 128, 12, 2, 'concrete'); W.addCollider(-63, 6, 0, 2, 12, 128, 'concrete'); W.addCollider(63, 6, 0, 2, 12, 128, 'concrete');
  W.addCollider(0, 3, 63, 128, 6, 2, 'concrete'); // the surf line: nobody walks out to sea
  const shore = hero('sm_shore', 0, 0, 0, false); // dunes, rocky shelves, the surf reef and the beach running down under the sea
  if (!shore) for (let x = -60; x <= 60; x += 4.5) b.add(UNIT_BOX, M.wetRock, mtx(x, 0.3, 61.5 + r(), r() * 0.4, r() * 3, r() * 0.4, 3 + r() * 2, 0.6 + r(), 2 + r()));
  if (shore) {
    // the flat ground stops at the surf line (z 62.5) so the modelled beach can slope under the water; UVs keep their world mapping
    const gnd = W.root.children.find((o) => o.isMesh && o.material === W.groundMat), zc = (62.5 - 160) / 2, geo = new THREE.PlaneGeometry(320, 222.5), uv = geo.attributes.uv, p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = zc - p.getY(i); uv.setXY(i, (x + 160) / 320, (160 - z) / 320); }
    if (gnd) { gnd.geometry.dispose(); gnd.geometry = geo; gnd.position.z = zc; }
    const time = { value: 0 }, seaMat = new THREE.MeshStandardMaterial({ color: '#1a3a44', roughness: 0.08, metalness: 0.35, envMapIntensity: 1 });
    seaShader(seaMat, time, true); seaMat.uniforms = { time }; W.waterMat = seaMat; // World.update advances waterMat.uniforms.time
    const sea = new THREE.Mesh(new THREE.PlaneGeometry(420, 190), seaMat); sea.rotation.x = -Math.PI / 2; sea.position.set(0, -0.12, 62 + 95); sea.receiveShadow = true; W.root.add(sea);
  } else {
    const sea = new THREE.Mesh(new THREE.PlaneGeometry(400, 160), new THREE.MeshStandardMaterial({ color: '#16303a', roughness: 0.12, metalness: 0.4, envMapIntensity: 1 }));
    sea.rotation.x = -Math.PI / 2; sea.position.set(0, 0.04, 64 + 80); W.root.add(sea); // just above the ground plane, from the surf line out
  }
  yield 'Sea cliffs';

  // ---- Wreck Beach: a trawler broken on the sand, driftwood, kelp ----
  const wx = -34, wz = 36, wr = 0.35;
  if (hero('sm_wreck', wx, wz, wr + Math.PI / 2)) { // the pinnace heeled, sunk and dismasted (model space: hull along z, leaning to +x)
    const c = Math.cos(wr + Math.PI / 2), s = Math.sin(wr + Math.PI / 2), at = (lx, lz) => [wx + lx * c + lz * s, wz - lx * s + lz * c];
    for (const lz of [-6.6, -2.2, 2.2, 6.6]) { const [x, z] = at(0, lz); W.addCollider(x, 1.8, z, 5.6, 3.6, 5.6, 'wood'); } // the slanted 17.5 m hull as four boxes
    for (let lz = -6; lz <= 0; lz += 2) { const [x, z] = at(4.1, lz); W.addCollider(x, 0.17, z, 2.2, 0.34, 1.1, 'wood'); } // the fallen mast on the sand: a low, walkable log
  } else {
    W.addCollider(wx, 1.6, wz, 13.5, 3.4, 8, 'wood');
    if (hasProp('ship_pinnace')) placeProp(W, 'ship_pinnace', wx, -1.2, wz, { size: 15, ry: wr + Math.PI / 2, rz: 0.42, collide: false }); // a wooden ship heeled over on the sand
    else {
      b.add(UNIT_BOX, M.hull, mtx(wx, 1.6, wz, 0, wr, 0.22, 14, 3.4, 5));
      b.add(UNIT_BOX, M.rust, mtx(wx - 1, 3.6, wz - 0.3, 0, wr, 0.22, 5, 2.2, 3.6)); // wheelhouse
      b.add(UNIT_CYL, M.iron, mtx(wx + 2, 6, wz, 0.25, 0, 0.3, 0.3, 7, 0.3)); // snapped mast
    }
  }
  for (const [x, z, ry] of [[-22, 31, 0.3], [-20.8, 31.6, 1.1], [16, 44, 0], [-7, 11.5, 0.7], [-10, -14, 2]]) placeProp(W, 'wooden_crate_01', x, 0, z, { size: 1.3, ry, cmat: 'wood' });
  placeProp(W, 'wooden_barrels_01', 17, 0, 47, { size: 3.6, ry: 0.5, cmat: 'wood' }); placeProp(W, 'wooden_barrels_01', 8, 0, -13, { size: 3.6, ry: 2.4, cmat: 'wood' });
  for (const [x, z, ry] of [[-10, 38, 0.4], [14, 30, -0.7], [40, 48, 1.2], [-52, 52, 0.2], [6, 52, 2.1]]) { b.add(UNIT_CYL, M.plank, mtx(x, 0.3, z, 0, ry, Math.PI / 2, 0.55, 5, 0.55)); W.addCollider(x, 0.3, z, Math.abs(Math.cos(ry)) * 5 + 0.5, 0.6, Math.abs(Math.sin(ry)) * 5 + 0.5, 'wood'); }
  if (!shore) for (let i = 0; i < 40; i++) b.add(UNIT_BOX, M.kelp, mtx(-58 + r() * 116, 0.02, 44 + r() * 16, 0, r() * 3, 0, 0.3 + r() * 1.4, 0.03, 0.15 + r() * 0.4));
  boulder(48, 30, 2.2); boulder(-6, 28, 1.3); boulder(30, 52, 1.6, M.wetRock);
  yield 'Wreck Beach';

  // ---- Cannery: open shed, conveyor line, hanging hooks, brine tanks ----
  if (hero('sm_cannery', 0, 0)) { // steel portal shed: columns, girders, trusses, conveyor, hook rail, brine tanks
    for (const x of [-15, -5, 5, 15]) for (const z of [-17, 17]) W.addCollider(x, 2.55, z, 0.5, 5.1, 0.5, 'metal');
    W.addCollider(-1, 0.55, -2, 22, 1.1, 1.3, 'metal'); W.addCollider(-11.4, 1.7, -2, 1.7, 0.9, 1.3, 'metal'); // conveyor + hopper
    for (const [x, z] of [[-12, 12], [12, 16]]) { W.addCollider(x, 1.5, z, 2.5, 3.0, 2.5, 'metal'); W.addCollider(x + (x > 0 ? -1.4 : 1.4), 0.5, z, 0.4, 1.0, 0.3, 'metal'); } // tanks + valves
  } else {
    for (const x of [-15, -5, 5, 15]) for (const z of [-17, 17]) { b.add(UNIT_BOX, M.iron, mtx(x, 3, z, 0, 0, 0, 0.35, 6, 0.35)); W.addCollider(x, 3, z, 0.45, 6, 0.45, 'metal'); }
    b.add(UNIT_BOX, M.roof, mtx(0, 6.1, 0, 0, 0, 0, 33, 0.15, 36));
    solid(-1, 0.55, -2, 22, 1.1, 1.3, M.tin); b.add(UNIT_BOX, M.plankDark, mtx(-1, 1.12, -2, 0, 0, 0, 21.6, 0.05, 1.0)); // conveyor
    for (let x = -11; x <= 9; x += 2.5) { b.add(UNIT_CYL, M.iron, mtx(x, 3.6, -2, 0, 0, 0, 0.03, 5, 0.03)); b.add(UNIT_BOX, M.iron, mtx(x, 1.2 + r() * 0.6, -2, 0, 0, 0.6, 0.05, 0.3, 0.05)); } // meat hooks
    for (const [x, z] of [[-12, 12], [12, -14 + 30]]) { b.add(UNIT_CYL, M.tin, mtx(x, 1.4, z, 0, 0, 0, 2.4, 2.8, 2.4)); W.addCollider(x, 1.4, z, 2.4, 2.8, 2.4, 'metal'); }
  }
  for (const [x, z] of [[-9, 14], [10, -6]]) solid(x, 0.45, z, 1.2, 0.9, 1.2, M.plank, 'wood'); // fish crates
  yield 'Cannery';

  // ---- Ice House: the freezer block and stacked ice ----
  if (hero('sm_icehouse', -40, -12)) { // insulated block, parapet roof with vents and condenser, heavy freezer door
    W.addCollider(-40, 2.2, -12, 10.3, 4.4, 6.3, 'concrete'); W.addCollider(-40, 1.75, -8.8, 3.0, 3.5, 0.45, 'metal'); W.addCollider(-34.75, 2.2, -11.8, 0.4, 4.4, 1.6, 'metal'); // walls, door, pipes
  } else {
    solid(-40, 2.2, -12, 10, 4.4, 6, M.white, 'concrete'); b.add(UNIT_BOX, M.roof, mtx(-40, 4.5, -12, 0, 0, 0, 10.6, 0.2, 6.6));
    b.add(UNIT_BOX, M.iron, mtx(-40, 1.6, -8.98, 0, 0, 0, 2.2, 3.0, 0.05)); // freezer door
  }
  for (const [x, z] of [[-50, 12], [-26, -14], [-48, -2 - 8]]) for (let k = 0; k < 4; k++) { b.add(UNIT_BOX, M.ice, mtx(x + (k % 2) * 1.1, 0.4 + Math.floor(k / 2) * 0.8, z, 0, r() * 0.2, 0, 1, 0.8, 1)); if (k === 0) W.addCollider(x + 0.55, 0.8, z, 2.2, 1.6, 1.1, 'concrete'); }
  yield 'Ice House';

  // ---- Keeper's Cottage: stone cottage with a pitched roof, a rain barrel, a low fence ----
  if (hero('sm_cottage', 42, -12)) { // whitewashed stone, slate roof, chimney, porch facing the beach
    W.addCollider(42, 1.8, -12, 9.2, 3.6, 7.2, 'concrete'); W.addCollider(42, 0.1, -7.7, 3.2, 0.2, 1.6, 'wood'); // walls, porch deck (a step)
    for (const x of [40.55, 43.45]) W.addCollider(x, 1.4, -7.05, 0.25, 2.8, 0.25, 'wood');
  } else {
    solid(42, 1.8, -12, 9, 3.6, 7, M.white, 'concrete');
    for (const s of [-1, 1]) b.add(UNIT_BOX, M.roof, mtx(42, 4.4, -12 + s * 1.9, s * 0.62, 0, 0, 9.8, 0.15, 4.6));
    b.add(UNIT_BOX, M.plankDark, mtx(42, 1.2, -8.48, 0, 0, 0, 1.2, 2.4, 0.04)); for (const x of [39, 45]) b.add(UNIT_BOX, W.lampMat, mtx(x, 2, -8.48, 0, 0, 0, 1.1, 0.9, 0.04));
    b.add(UNIT_CYL, M.iron, mtx(46, 6, -14, 0, 0, 0, 0.4, 2, 0.4)); // chimney
  }
  b.add(UNIT_CYL, M.plank, mtx(36.5, 0.6, -9, 0, 0, 0, 1, 1.2, 1)); W.addCollider(36.5, 0.6, -9, 1, 1.2, 1, 'wood');
  for (let x = 30; x <= 54; x += 2) b.add(UNIT_BOX, M.plank, mtx(x, 0.5, -17, 0, 0, 0, 0.12, 1, 0.12));
  yield "Keeper's Cottage";

  // ---- Tidal Caves: rock pillars and overhangs in the north-west ----
  for (const [x, z, s] of [[-46, -30, 2.4], [-26, -50, 2], [-8, -32, 1.3], [-52, -48, 2.8], [-20, -28, 1.2], [-6, -54, 1.6]]) boulder(x, z, s, r() < 0.5 ? M.wetRock : M.moss);
  for (const [x, z, s] of [[-50, -38, 6], [-4, -48, 4.5], [-26, -24.5, 4]]) placeProp(W, 'rock_moss_set_01', x, 0, z, { size: s, ry: r() * 6 });
  for (const [x, z] of [[-30, -32], [-44, -52], [-16, -46]]) {
    if (shore) { W.addCollider(x, 3.5, z, 2.6, 7, 2.6, 'concrete'); continue; } // the sea stacks are modelled in sm_shore
    b.add(UNIT_BOX, M.moss, mtx(x, 3.5, z, r() * 0.2, r(), r() * 0.2, 2.2, 7, 2.2)); W.addCollider(x, 3.5, z, 2.2, 7, 2.2, 'concrete'); b.add(UNIT_BOX, M.moss, mtx(x + 2, 7.3, z, 0.2, r(), 0.15, 7, 1.2, 4));
  }
  yield 'Tidal Caves';

  // ---- Lighthouse: white and red tower, gallery ring, lamp room ----
  const L = SALTMARROW.lamp;
  if (hero('sm_lighthouse', L.x, L.z)) { // modelled for h 24: gallery at 24, lens centre at L.h + 1.5 where the beam pivots
    for (const [w, d] of [[8.1, 3.4], [3.4, 8.1], [5.7, 5.7]]) W.addCollider(L.x, 0.175, L.z, w, 0.35, d, 'concrete'); // octagonal apron: a walkable step
    roundCol(L.x, L.z, 3.82, 0, 3.3); roundCol(L.x, L.z, 3.56, 3.3, L.h);
    W.addCollider(L.x, 1.7, L.z + 3.9, 2.3, 3.4, 0.6, 'concrete'); W.addCollider(L.x, 0.09, L.z + 4.4, 2.2, 0.18, 0.7, 'concrete'); // doorcase, door step
  } else {
    for (let i = 0; i < 6; i++) b.add(UNIT_CYL, i % 2 ? M.red : M.white, mtx(L.x, 2 + i * 4, L.z, 0, 0, 0, L.r * 2 - i * 0.25, 4, L.r * 2 - i * 0.25));
    W.addCollider(L.x, L.h / 2, L.z, L.r * 1.6, L.h, L.r * 1.6, 'concrete');
    b.add(UNIT_CYL, M.iron, mtx(L.x, L.h + 0.1, L.z, 0, 0, 0, L.r * 1.6 + 1.2, 0.25, L.r * 1.6 + 1.2)); // gallery
    b.add(UNIT_CYL, M.glass, mtx(L.x, L.h + 1.5, L.z, 0, 0, 0, 3, 2.6, 3)); b.add(UNIT_CYL, M.red, mtx(L.x, L.h + 3.1, L.z, 0, 0, 0, 3.4, 0.6, 3.4));
    b.add(UNIT_BOX, M.plankDark, mtx(L.x, 1.3, L.z + L.r * 0.78 + 0.02, 0, 0, 0, 1.4, 2.6, 0.06)); // door
  }
  solid(L.panel[0] - 0.4, 0.7, L.panel[1], 0.5, 1.4, 1.0, M.iron); // lamp control console
  yield 'Lighthouse';

  // ---- storm lanterns on posts (light up with the power) ----
  for (const [x, z] of [[-12, 26], [12, 26], [-30, 0], [30, -2], [-20, -36], [20, -30], [0, 56]]) {
    b.add(UNIT_CYL, M.iron, mtx(x, 2.5, z, 0, 0, 0, 0.16, 5, 0.16)); W.addCollider(x, 2.5, z, 0.3, 5, 0.3, 'metal');
    b.add(UNIT_BOX, W.lampMat, mtx(x, 5.1, z, 0, 0, 0, 0.22, 0.3, 0.22)); // the glowing core inside the lantern
    placeProp(W, 'wooden_lantern_01', x, 4.85, z, { size: 0.55, collide: false });
  }
  placeProp(W, 'lifebuoy', 40.8, 1.4, -8.42, { size: 0.8, collide: false }); // hung on the cottage wall
  b.build(W.root);
  boxUVAll(W.root);
  islandYard(W);
  for (const [x, y, z, c, i, d] of [[0, 5, 30, '#ffc070', 14, 24], [0, 4.4, 2, '#ffd0a0', 26, 30], [-40, 4, -6, '#a0d8ff', 10, 18], [42, 3, -6, '#ffb060', 12, 18], [30, 6, -40, '#ffe0a0', 14, 24]]) { const pl = new THREE.PointLight(c, i, d, 1.8); pl.position.set(x, y, z); W.scene.add(pl); }
  yield 'Storm lanterns';
}

// ---------------------------------------------------------------------------
// The tide and the lamp. Called by ZombieMap on this map; returns { update(dt) }.
// ---------------------------------------------------------------------------
export function saltmarrowExtras(zm) {
  const g = zm.g, W = zm.W, L = zm.L, T = L.tide, LP = L.lamp;
  // tide: water slabs over the low ground rise and fall on a cycle; standing in it slows everyone
  const waterMat = new THREE.MeshStandardMaterial({ color: '#2e5a68', emissive: '#0c2228', roughness: 0.06, metalness: 0.35, transparent: true, opacity: 0.85, envMapIntensity: 1.4 }); // a touch of glow so the flood reads against dark sand
  if (W.waterMat && W.waterMat.uniforms) seaShader(waterMat, W.waterMat.uniforms.time, false); // the same moving ripples as the sea
  const slabs = T.regions.map(([x0, x1, z0, z1]) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, z1 - z0), waterMat); m.rotation.x = -Math.PI / 2; m.position.set((x0 + x1) / 2, -0.3, (z0 + z1) / 2); m.receiveShadow = true; W.root.add(m); return m; });
  const tide = { t: 0, level: 0, high: false }; // starts at low tide: the first flood comes ~85 s into the run
  const inRegion = (x, z) => T.regions.some(([x0, x1, z0, z1]) => x > x0 && x < x1 && z > z0 && z < z1);
  W.slowAt = (x, z) => (tide.level > 0.12 && inRegion(x, z) ? T.slow : 1);
  const tideLevel = (t) => { const p = (t % T.period) / T.period; return p < 0.5 ? 0 : p < 0.6 ? (p - 0.5) / 0.1 : p < 0.88 ? 1 : 1 - (p - 0.88) / 0.12; }; // low half the time, then rise, hold, ebb

  // the lamp: always sweeping once the power is on; buy a burn to turn the beam into a weapon
  const beamMat = new THREE.MeshBasicMaterial({ color: '#fff0c0', transparent: true, opacity: 0.08, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
  const beamGeo = new THREE.ConeGeometry(4.5, LP.reach, 16, 1, true); beamGeo.translate(0, -LP.reach / 2, 0); beamGeo.rotateX(-Math.PI / 2 + 0.5); // apex at the lamp, opening outward along +z, tipped down so it sweeps the ground
  const pivot = new THREE.Group(); pivot.position.set(LP.x, LP.h + 1.5, LP.z); W.root.add(pivot);
  const beam = new THREE.Mesh(beamGeo, beamMat); pivot.add(beam); pivot.visible = false;
  const lamp = { state: 'idle', t: 0, cd: 0, hit: new Map() };
  zm.interact.push({ pos: new THREE.Vector3(LP.panel[0], 1, LP.panel[1]), r: 2.2, needPower: true,
    prompt: () => (lamp.state === 'active' ? null : lamp.cd > 0 ? null : 'burn the lighthouse lamp'), cost: () => (lamp.state === 'idle' && lamp.cd <= 0 ? LP.cost : 0),
    use: () => { if (lamp.state !== 'idle' || lamp.cd > 0) return; lamp.state = 'active'; lamp.t = 0; g.audio.play('boss_roar', { pos: pivot.position, vol: 0.6, ref: 30, rate: 0.6 }); g.hud.message('THE LAMP BURNS', 'Its beam sears every Drowned it sweeps', 2.2); } });
  const _v = new THREE.Vector3();

  return {
    update(dt) {
      // ---- tide ----
      if (g.mode && g.mode.round > 0) tide.t += dt;
      const target = tideLevel(tide.t); tide.level += (target - tide.level) * Math.min(1, dt * 2);
      for (const s of slabs) s.position.y = -0.3 + tide.level * (T.high + 0.3);
      const high = tide.level > 0.5;
      if (high !== tide.high) { tide.high = high; g.hud.message(high ? 'HIGH TIDE' : 'THE TIDE GOES OUT', high ? 'The beach and the caves are flooding' : 'The water drains back to the sea', 2.2); }
      // ---- lamp ----
      pivot.visible = zm.power; if (!zm.power) return;
      lamp.cd -= dt; const active = lamp.state === 'active';
      pivot.rotation.y += dt * (active ? 1.4 : 0.35); beamMat.opacity = active ? 0.2 + Math.sin(lamp.t * 20) * 0.03 : 0.07;
      if (!active) return;
      lamp.t += dt; if (lamp.t > LP.dur) { lamp.state = 'idle'; lamp.cd = LP.cd; g.hud.message('THE LAMP DIMS', `It can burn again in ${LP.cd}s`, 1.6); return; }
      const ang = pivot.rotation.y, fx = Math.sin(ang), fz = Math.cos(ang);
      for (const z of g.bots) {
        if (!z.alive || z.type !== 'zombie') continue; const dx = z.pos.x - LP.x, dz = z.pos.z - LP.z, d = Math.hypot(dx, dz); if (d > LP.reach || d < 2) continue;
        if ((dx * fx + dz * fz) / d < 0.985) continue; // outside the beam's ~10° cone
        const last = lamp.hit.get(z) || 0; if (lamp.t - last < 0.8) continue; lamp.hit.set(z, lamp.t);
        z.lampHit = true; z.applyCharge('ember', 120 + g.mode.round * 25); z.slowT = Math.max(z.slowT || 0, 1.2); // lampHit: progression credits its burn kills to the lamp
        g.damage(z, 40 + g.mode.round * 10, { source: g.player, kind: 'burn', part: 'body' }); g.fx.flash(z.center(_v), 3, 4, 0.06, '#fff0c0');
      }
    },
  };
}
