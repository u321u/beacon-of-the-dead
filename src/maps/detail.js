import * as THREE from 'three';
import { stageStories } from './story.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { scorch } from '../textures.js';

// ---------------------------------------------------------------------------
// Set dressing for every map: clustered debris, floor stains, blood under the barricade
// windows, and soft light shafts. All of it is merged per material (a handful of draw
// calls in total), sits below knee height with no collision, and keeps clear of every
// station, gate, barrier and the start point so it never blocks play or prompts.
// ---------------------------------------------------------------------------
const P2 = Math.PI / 2;
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _e = new THREE.Euler(), _p = new THREE.Vector3(), _s = new THREE.Vector3();
const M4 = (x, y, z, rx, ry, rz, sx, sy, sz) => { _e.set(rx, ry, rz); _q.setFromEuler(_e); return _m.compose(_p.set(x, y, z), _q, _s.set(sx, sy, sz)).clone(); };

const G = { box: new THREE.BoxGeometry(1, 1, 1), cyl: new THREE.CylinderGeometry(0.5, 0.5, 1, 8), tor: new THREE.TorusGeometry(0.32, 0.12, 6, 12), lump: new THREE.IcosahedronGeometry(0.5, 0), cone: new THREE.ConeGeometry(0.5, 1, 8) };

// props: each returns parts [geo, matKey, localMatrix]
const KIT = {
  rubble: (r) => Array.from({ length: 3 + Math.floor(r() * 4) }, () => [G.lump, 'stone', M4((r() - 0.5) * 1.2, 0.05, (r() - 0.5) * 1.2, r() * 3, r() * 3, r() * 3, 0.15 + r() * 0.3, 0.1 + r() * 0.15, 0.15 + r() * 0.3)]),
  papers: (r) => Array.from({ length: 3 + Math.floor(r() * 5) }, () => [G.box, r() < 0.7 ? 'paper' : 'paperOld', M4((r() - 0.5) * 1.6, 0.01, (r() - 0.5) * 1.6, 0, r() * 6, (r() - 0.5) * 0.06, 0.21, 0.004, 0.3)]),
  plank: (r) => [[G.box, 'wood', M4(0, 0.04, 0, 0, r() * 6, (r() - 0.5) * 0.1, 0.18, 0.05, 1.6 + r() * 1.4)], ...(r() < 0.5 ? [[G.box, 'wood', M4(0.25, 0.1, 0.2, 0.15, r() * 6, 0, 0.16, 0.05, 1.2)]] : [])],
  pallet: (r) => { const out = []; for (let i = 0; i < 5; i++) out.push([G.box, 'wood', M4(-0.5 + i * 0.25, 0.13, 0, 0, 0, 0, 0.18, 0.025, 1.0)]); for (const s of [-0.42, 0, 0.42]) out.push([G.box, 'woodDark', M4(0, 0.06, s, 0, 0, 0, 1.2, 0.09, 0.1)]); return out; },
  tire: (r) => [[G.tor, 'rubber', M4(0, 0.12, 0, P2, 0, 0, 1, 1, 1)], ...(r() < 0.4 ? [[G.tor, 'rubber', M4(0.05, 0.36, 0.03, P2 + 0.1, 0, 0, 1, 1, 1)]] : [])],
  cone: (r) => r() < 0.5 ? [[G.cone, 'orange', M4(0, 0.28, 0, 0, 0, 0, 0.32, 0.5, 0.32)], [G.box, 'orange', M4(0, 0.02, 0, 0, 0.3, 0, 0.42, 0.04, 0.42)]] : [[G.cone, 'orange', M4(0, 0.16, 0, P2, r() * 6, 0, 0.32, 0.5, 0.32)]],
  bottles: (r) => Array.from({ length: 2 + Math.floor(r() * 3) }, () => { const up = r() < 0.4; return [G.cyl, r() < 0.5 ? 'glassG' : 'glassB', up ? M4((r() - 0.5) * 0.6, 0.12, (r() - 0.5) * 0.6, 0, 0, 0, 0.07, 0.24, 0.07) : M4((r() - 0.5) * 0.7, 0.035, (r() - 0.5) * 0.7, P2, r() * 6, 0, 0.07, 0.24, 0.07)]; }),
  rope: (r) => [[G.tor, 'rope', M4(0, 0.05, 0, P2, 0, 0, 1.3, 1.3, 0.5)], [G.tor, 'rope', M4(0.05, 0.12, 0, P2, 0, 0, 1.1, 1.1, 0.5)]],
  coal: (r) => Array.from({ length: 5 + Math.floor(r() * 6) }, () => [G.lump, 'coal', M4((r() - 0.5) * 1.4, 0.06, (r() - 0.5) * 1.4, r() * 3, r() * 3, r() * 3, 0.12 + r() * 0.18, 0.1 + r() * 0.12, 0.12 + r() * 0.18)]),
  ash: (r) => [[G.lump, 'ash', M4(0, 0.02, 0, 0, r() * 6, 0, 1.4 + r() * 1.6, 0.18 + r() * 0.12, 1.0 + r() * 1.2)]],
  books: (r) => Array.from({ length: 3 + Math.floor(r() * 5) }, (_, i) => { const flat = r() < 0.6; return [G.box, ['velvet', 'green', 'wood', 'paperOld'][Math.floor(r() * 4)], flat ? M4((r() - 0.5) * 0.9, 0.025 + (i % 3) * 0.05, (r() - 0.5) * 0.9, 0, r() * 6, 0, 0.18, 0.045, 0.26) : M4((r() - 0.5) * 1.1, 0.09, (r() - 0.5) * 1.1, 0, r() * 6, 0.25 + r() * 0.3, 0.045, 0.26, 0.18)]; }),
  glass: (r) => Array.from({ length: 6 + Math.floor(r() * 8) }, () => [G.box, 'shard', M4((r() - 0.5) * 1.4, 0.006, (r() - 0.5) * 1.4, (r() - 0.5) * 0.2, r() * 6, (r() - 0.5) * 0.2, 0.05 + r() * 0.16, 0.006, 0.04 + r() * 0.14)]),
  stanchion: (r) => [[G.cyl, 'brass', M4(0, 0.06, 0, 0, 0, 0, 0.32, 0.06, 0.32)], [G.cyl, 'brass', M4(0.48, 0.07, 0.1, 0, 0.2, P2, 0.05, 0.95, 0.05)], [G.box, 'velvet', M4(1.05, 0.03, 0.55, 0, 0.9, 0, 0.05, 0.05, 1.3)]],
  chair: (r) => [[G.box, 'wood', M4(0, 0.06, 0, 0, r() * 6, 0, 0.45, 0.05, 0.45)], [G.box, 'wood', M4(0, 0.22, -0.22, -1.35, 0, 0, 0.45, 0.5, 0.05)], [G.box, 'woodDark', M4(0.2, 0.08, 0.25, P2, 0, 0, 0.04, 0.4, 0.04)], [G.box, 'woodDark', M4(-0.2, 0.08, 0.25, P2, 0, 0, 0.04, 0.4, 0.04)]],
  sheet: (r) => [[G.box, 'cloth', M4(0, 0.03, 0, 0, r() * 6, 0, 1.6 + r(), 0.04, 1.2 + r() * 0.6)], [G.lump, 'cloth', M4(0.3, 0.12, 0.1, 0, r() * 6, 0, 0.9, 0.22, 0.6)]],
  crate: (r) => [[G.box, 'wood', M4(0, 0.17, 0, 0.0, r() * 6, 0.35, 0.6, 0.34, 0.5)], [G.box, 'woodDark', M4(0.4, 0.03, 0.3, 0, r() * 6, 0, 0.5, 0.05, 0.12)]],
};
const MATS = {
  stone: ['#77706a', 0.95], paper: ['#d8d0bc', 0.9], paperOld: ['#a8987a', 0.9], wood: ['#6a5034', 0.85], woodDark: ['#3a2a1c', 0.9], rubber: ['#1a1a1a', 0.85], orange: ['#d0581c', 0.6],
  glassG: ['#3a6a40', 0.15, 0.2], glassB: ['#4a3a20', 0.15, 0.2], rope: ['#8a7450', 0.95], coal: ['#16130f', 0.75], ash: ['#7c7670', 1], velvet: ['#5a1418', 0.9], green: ['#1e3a2c', 0.8],
  shard: ['#c8dce8', 0.05, 0.3], brass: ['#9a7a3a', 0.35, 0.85], cloth: ['#b8b0a0', 0.95],
};
// per map: which props, how many clusters, stains and light shafts
const DRESS = {
  harbor: { props: { rubble: 30, papers: 18, plank: 16, pallet: 14, tire: 14, cone: 16, bottles: 14, rope: 10, crate: 10 }, stains: { oil: 46, grime: 30 },
    shafts: [[-26, 15.6, -30, 7], [26, 15.6, -30, 7], [-26, 15.6, 30, 7], [26, 15.6, 30, 7], [0, 15.6, -52, 7], [-40, 15.6, 14, 7], [40, 15.6, 14, 7]], shaftCol: '#ffb070' },
  depot: { props: { rubble: 26, papers: 10, plank: 22, coal: 22, ash: 30, bottles: 10, crate: 12, rope: 6 }, stains: { oil: 20, grime: 46 },
    shafts: [[-11, 6.8, 26, 4.5], [13, 6.8, 26, 4.5], [-29, 6.8, 0, 4.5], [31, 6.8, -2, 4.5], [-19, 6.8, -36, 4.5], [21, 6.8, -36, 4.5], [1, 6.8, 56, 4.5]], shaftCol: '#8a5420' },
  museum: { props: { papers: 34, books: 30, glass: 16, stanchion: 14, chair: 12, sheet: 6, rubble: 14 }, stains: { oil: 0, grime: 36 },
    shafts: [[0, 7.2, 0, 7.5, 5.5], [0, 6.2, 28, 5], [-32, 6.2, 5, 5], [32, 6.2, 2, 5]], shaftCol: '#c8d4ff' },
};

export function dressMap(W, L) {
  const D = DRESS[L.id]; if (!D) return; const r = rng(L.id.length * 7919 + 13);
  // keep-out spots: every station, gate, barrier, the crate spots, the start
  const avoid = [[...L.start, 4]];
  for (const g of L.gates) avoid.push([g.x, g.z, g.w / 2 + 2]);
  for (const b of L.barriers) avoid.push([b[0], b[1], 3.5]);
  for (const k of [...L.racks, ...L.kiosks]) avoid.push([k[1], k[2], 2.6]);
  for (const c of L.crateSpots) avoid.push([c[0], c[1], 3]);
  for (const c of L.ammo) avoid.push([c[0], c[1], 2.2]);
  for (const b of L.beacons) avoid.push([b[0], b[1], 2.5]);
  for (const s of L.song.spots) avoid.push([s[0], s[1], 2]);
  avoid.push([L.press[0], L.press[1], 3.5], [L.power[0], L.power[1], 2.5], [L.reactor.x, L.reactor.z, 4], [L.elec.panel[0], L.elec.panel[1], 2]);
  const clear = (x, z, pad = 0) => avoid.every(([ax, az, rr]) => (x - ax) ** 2 + (z - az) ** 2 > (rr + pad) ** 2);
  // staged story scenes first (they reserve their space in `avoid`), then re-grid so zombies path around them
  if (stageStories(W, L, clear, avoid)) W.rebuildNav();
  const n = W.nav, cells = W.openCells.filter((c) => clear(c.x, c.z) && !(n.raised && n.raised[Math.floor(c.z - n.oz) * n.w + Math.floor(c.x - n.ox)]));
  const pick = () => cells[Math.floor(r() * cells.length)];

  // props, merged per material
  const byMat = new Map(); const add = (mat, geo, mtx) => { const gg = geo.index ? geo.toNonIndexed() : geo.clone(); gg.applyMatrix4(mtx); for (const k of Object.keys(gg.attributes)) if (!['position', 'normal', 'uv'].includes(k)) gg.deleteAttribute(k); (byMat.get(mat) || byMat.set(mat, []).get(mat)).push(gg); };
  for (const [kind, count] of Object.entries(D.props)) for (let i = 0; i < count && cells.length; i++) {
    const c = pick(); const base = M4(c.x + (r() - 0.5) * 0.8, 0, c.z + (r() - 0.5) * 0.8, 0, r() * 6, 0, 1, 1, 1);
    for (const [geo, mat, local] of KIT[kind](r)) add(mat, geo, base.clone().multiply(local));
  }
  for (const [key, geos] of byMat) {
    const [col, rough, metal = 0] = MATS[key]; const mat = new THREE.MeshStandardMaterial({ color: col, roughness: rough, metalness: metal, ...(key === 'shard' ? { transparent: true, opacity: 0.55 } : {}) });
    const mesh = new THREE.Mesh(mergeGeometries(geos, false), mat); mesh.castShadow = key !== 'paper' && key !== 'paperOld' && key !== 'shard'; mesh.receiveShadow = true; W.root.add(mesh);
  }

  // floor stains: oil / grime patches, and blood under each barricade window
  const st = scorch(); const stainGeo = (list) => mergeGeometries(list.map(([x, z, s, a]) => { const g = new THREE.PlaneGeometry(s, s * (0.6 + r() * 0.6)); g.rotateX(-P2); g.rotateY(a); g.translate(x, 0.02 + r() * 0.004, z); return g; }));
  const stainMat = (color, opacity) => new THREE.MeshBasicMaterial({ map: st, color, transparent: true, opacity, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, fog: true });
  const sets = { oil: ['#000000', 0.55], grime: ['#2a2018', 0.45] };
  for (const [k, cnt] of Object.entries(D.stains)) { if (!cnt) continue; const list = []; for (let i = 0; i < cnt; i++) { const c = pick(); list.push([c.x + (r() - 0.5) * 2, c.z + (r() - 0.5) * 2, 1.2 + r() * 3.2, r() * 6]); } const m = new THREE.Mesh(stainGeo(list), stainMat(...sets[k])); m.renderOrder = 1; W.root.add(m); }
  const blood = L.barriers.flatMap(([x, z, nx, nz]) => [[x + nx * 1.4 + (r() - 0.5), z + nz * 1.4 + (r() - 0.5), 1.4 + r(), r() * 6], [x + nx * 2.6 + (r() - 0.5) * 1.5, z + nz * 2.6 + (r() - 0.5) * 1.5, 0.7 + r() * 0.6, r() * 6]]);
  const bm = new THREE.Mesh(stainGeo(blood), stainMat('#5a0808', 0.6)); bm.renderOrder = 1; W.root.add(bm);

  // light shafts: soft additive cones fading toward the floor (one merged mesh)
  if (D.shafts.length) {
    const c = document.createElement('canvas'); c.width = 4; c.height = 64; const x = c.getContext('2d'); const gr = x.createLinearGradient(0, 0, 0, 64); gr.addColorStop(0, 'rgba(255,255,255,0.0)'); gr.addColorStop(0.15, 'rgba(255,255,255,0.9)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = gr; x.fillRect(0, 0, 4, 64);
    const alpha = new THREE.CanvasTexture(c);
    const geos = D.shafts.map(([sx, sy, sz, len, rad = 2.4]) => { const g = new THREE.CylinderGeometry(rad * 0.18, rad, len, 20, 1, true); g.translate(sx, sy - len / 2, sz); return g; });
    const mat = new THREE.MeshBasicMaterial({ color: D.shaftCol, alphaMap: alpha, transparent: true, opacity: 0.045, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, fog: false });
    // fade toward the cone's outline, so the beam has no hard edge
    mat.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying float vEdge;').replace('#include <project_vertex>', '#include <project_vertex>\n vec3 en = normalize( normalMatrix * normal ); vEdge = abs( dot( en.xz, normalize( mvPosition.xz ) ) );');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vEdge;').replace('#include <alphamap_fragment>', '#include <alphamap_fragment>\n diffuseColor.a *= vEdge * vEdge;');
    };
    const shafts = new THREE.Mesh(mergeGeometries(geos), mat); shafts.renderOrder = 2; W.root.add(shafts); W.shaftMat = mat;
  }
}
