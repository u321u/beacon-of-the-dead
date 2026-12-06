import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { Batch, mtx } from '../world.js';
import { kitAdd, kitFlush } from './terminal.js';

// ---------------------------------------------------------------------------
// Environmental storytelling: one staged "what happened here?" scene per zone.
// One thread runs through all three maps: Evacuation Order 7-14 failed, and a
// survivor, R. Calloway, kept moving and kept writing. Props are batched per
// material (a handful of draws per map); writing is canvas text on boards/floors.
// ---------------------------------------------------------------------------

const C = (h, r = 0.8, m = 0, e) => new THREE.MeshStandardMaterial({ color: h, roughness: r, metalness: m, ...(e ? { emissive: e, emissiveIntensity: 1.6 } : {}) });
let MAT;
function mats() {
  if (MAT) return MAT;
  MAT = {
    sand: C('#4c4a36', 0.97), canvas: C('#4a4a36', 0.9), olive: C('#3e4630', 0.6, 0.4), brass: C('#c09040', 0.35, 0.9), steel: C('#5a5c5e', 0.45, 0.7),
    wood: C('#6a5034', 0.85), woodDark: C('#3a2a1c', 0.9), table: C('#c8c4b8', 0.6, 0.2), paper: C('#e0d8c4', 0.9), black: C('#141414', 0.8), red: C('#7a1a14', 0.7),
    bag: C('#101214', 0.4, 0.1), tag: C('#d8b020', 0.7), hat: C('#d8a018', 0.5), thermos: C('#2a5a8a', 0.35, 0.6), leather: C('#4a2e1c', 0.7), suit: C('#7a3a2a', 0.7),
    shield: C('#2a3036', 0.3, 0.5), coal: C('#161412', 0.95), rust: C('#7a3a22', 0.7, 0.5), cloth: C('#5a4a6a', 0.95), bone: C('#d8d0b8', 0.7), plush: C('#8a6040', 1),
    flame: C('#301000', 0.5, 0, '#ffb050'), flare: C('#400404', 0.5, 0, '#ff3020'), led: C('#022a10', 0.4, 0, '#40ff70'), screen: C('#04141a', 0.3, 0, '#5ad0e0'),
  };
  return MAT;
}
// hand-painted / chalk / stencil writing on a transparent canvas
function writing(lines, { color = '#e8e0d0', font = 'Barlow Condensed', weight = 700, w = 512, h = 256, bg = null, wobble = 0.04, size = 0.3 } = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
  if (bg) { x.fillStyle = bg; x.fillRect(0, 0, w, h); }
  x.fillStyle = color; x.textAlign = 'center'; x.textBaseline = 'middle';
  const lh = h / (lines.length + 0.6);
  lines.forEach((ln, i) => {
    let fs = Math.floor(h * size * (ln.startsWith('!') ? 1.25 : 1)); const t = ln.replace(/^!/, '');
    x.font = `${weight} ${fs}px "${font}", sans-serif`; const tw = x.measureText(t).width; // shrink lines that would run off the board
    if (tw > w * 0.92) { fs = Math.floor(fs * w * 0.92 / tw); x.font = `${weight} ${fs}px "${font}", sans-serif`; } x.save(); x.translate(w / 2, lh * (i + 0.8)); x.rotate((Math.random() - 0.5) * wobble); x.fillText(t, 0, 0); x.restore();
  });
  // drips and scuffs so it reads as painted by hand, not printed
  x.globalAlpha = 0.5; for (let k = 0; k < 14; k++) { const px = Math.random() * w, py = h * (0.3 + Math.random() * 0.5); x.fillRect(px, py, 2, 6 + Math.random() * 30); }
  x.globalCompositeOperation = 'destination-out'; for (let k = 0; k < 160; k++) { x.globalAlpha = Math.random() * 0.5; x.fillRect(Math.random() * w, Math.random() * h, 1 + Math.random() * 6, 1 + Math.random() * 3); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}

// a staged scene in its own local frame (x right, z toward the viewer), emitted into a shared batch
class Scene {
  constructor(W, b, x, z, yaw) { this.W = W; this.b = b; this.o = mtx(x, 0, z, 0, yaw, 0); this.x = x; this.z = z; this.yaw = yaw; this.M = mats(); }
  put(geo, mat, x, y, z, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1) { this.b.add(geo, mat, this.o.clone().multiply(mtx(x, y, z, rx, ry, rz, sx, sy, sz))); return this; }
  box(w, h, d, mat, x, y, z, rx, ry, rz) { return this.put(G.box, mat, x, y, z, rx, ry, rz, w, h, d); }
  cyl(r, h, mat, x, y, z, rx, ry, rz) { return this.put(G.cyl, mat, x, y, z, rx, ry, rz, r, h, r); }
  ball(r, mat, x, y, z, sx = 1, sy = 1, sz = 1) { return this.put(G.ball, mat, x, y, z, 0, 0, 0, r * sx, r * sy, r * sz); }
  // world-space collider for anything taller than ankle height (nav ignores colliders under 0.4 m)
  solid(x, z, w, h, d) { const c = Math.cos(this.yaw), s = Math.sin(this.yaw); const wx = this.x + x * c + z * s, wz = this.z - x * s + z * c; const aw = Math.abs(c) * w + Math.abs(s) * d, ad = Math.abs(s) * w + Math.abs(c) * d; this.W.addCollider(wx, h / 2, wz, aw, h, ad, 'wood'); return this; }
  // writing: on a standing board (y > 0) or painted flat on the floor (floor = true)
  text(lines, opts, x, y, z, w, h, { floor = false, ry = 0, board = null } = {}) {
    const m = new THREE.MeshStandardMaterial({ map: writing(lines, opts), transparent: true, roughness: 0.9, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); mesh.matrixAutoUpdate = false;
    mesh.matrix.copy(this.o.clone().multiply(floor ? mtx(x, 0.02, z, -Math.PI / 2, 0, ry) : mtx(x, y, z, 0, ry, 0))); mesh.receiveShadow = true; this.W.root.add(mesh);
    if (board) this.box(w + 0.1, h + 0.1, 0.04, board, x, y, z - 0.03, 0, ry, 0);
    return this;
  }
  casings(n, spread, cx = 0, cz = 0) { for (let i = 0; i < n; i++) this.cyl(0.006, 0.022, this.M.brass, cx + (Math.random() - 0.5) * spread, 0.006, cz + (Math.random() - 0.5) * spread, Math.PI / 2, Math.random() * 6, 0); return this; }
  sandbags(n, radius, a0, a1, rows = 2) {
    for (let row = 0; row < rows; row++) for (let i = 0; i < n; i++) {
      const a = a0 + (a1 - a0) * ((i + (row % 2) * 0.5) / Math.max(1, n - 1)); const x = Math.sin(a) * radius, z = Math.cos(a) * radius;
      this.put(G.sack, this.M.sand, x, 0.11 + row * 0.2, z, (Math.random() - 0.5) * 0.12, a + Math.PI / 2 + (Math.random() - 0.5) * 0.2, (Math.random() - 0.5) * 0.1, 0.56, 0.2, 0.32);
    }
    const c = Math.cos(this.yaw), s = Math.sin(this.yaw); for (let i = 0; i < n; i += 2) { const a = a0 + (a1 - a0) * (i / Math.max(1, n - 1)); this.solid(Math.sin(a) * radius, Math.cos(a) * radius, 0.6, rows * 0.22, 0.6); }
    return this;
  }
  lantern(x, z, y = 0) { this.cyl(0.06, 0.02, this.M.steel, x, y + 0.01, z).cyl(0.045, 0.14, this.M.flame, x, y + 0.09, z).cyl(0.05, 0.02, this.M.steel, x, y + 0.17, z).put(G.tor, this.M.steel, x, y + 0.2, z, 0, 0, 0, 0.04, 0.04, 0.04); return this; }
  tally(n, x, y, z, ry = 0) { const marks = []; for (let i = 0; i < n; i += 5) marks.push('IIII'.slice(0, Math.min(4, n - i)) + (n - i >= 5 ? '/' : '')); return this.text([marks.join(' ')], { color: '#f0ece0', font: 'Chakra Petch', size: 0.34, wobble: 0.1 }, x, y, z, 1.1, 0.5, { ry }); }
}
const G = { sack: new RoundedBoxGeometry(1, 1, 1, 3, 0.4), box: new THREE.BoxGeometry(1, 1, 1), cyl: new THREE.CylinderGeometry(1, 1, 1, 10), ball: new THREE.SphereGeometry(1, 12, 8), tor: new THREE.TorusGeometry(1, 0.15, 6, 12) };

// ---------------- set pieces ----------------
const PIECES = {
  // a manned evacuation checkpoint, overrun: table knocked flat, papers everywhere, a dropped riot shield, brass on the ground
  checkpoint(S, t) {
    const M = S.M, board = (o) => S.text(t, { color: '#141210', font: 'Chakra Petch', size: 0.15, wobble: 0.01, bg: '#d8c890', w: 768, h: 448 }, 0, 1.75, -2.6, 2.8, 1.6, o);
    if (kitAdd(S.W, 'hb_checkpoint', S.x, 0, S.z, S.yaw)) { // modelled scene (build_terminal_kit.py)
      for (let i = 0; i < 7; i += 2) { const a = -0.9 + 1.8 * i / 6; S.solid(Math.sin(a) * 2.2, Math.cos(a) * 2.2, 0.6, 0.7, 0.6); }
      S.casings(36, 1.6, 0, -0.3).solid(0, -2.6, 3.1, 2.7, 0.2).solid(0.4, -0.6, 1.4, 0.75, 0.4); board(); return;
    }
    S.sandbags(7, 2.2, -0.9, 0.9);
    S.box(1.4, 0.04, 0.7, M.table, 0.4, 0.38, -0.6, 1.35, 0.2, 0).box(0.04, 0.7, 0.04, M.steel, -0.2, 0.36, -0.95).box(0.04, 0.7, 0.04, M.steel, 1.0, 0.18, -0.4, 1.4, 0, 0);
    for (let i = 0; i < 9; i++) S.box(0.21, 0.004, 0.29, M.paper, (Math.random() - 0.5) * 2.4, 0.004, (Math.random() - 0.5) * 2, 0, Math.random() * 6, 0);
    S.box(0.24, 0.015, 0.32, M.black, -0.5, 0.01, 0.3, 0, 0.6, 0).box(0.55, 0.9, 0.04, M.shield, 1.1, 0.03, 0.8, -Math.PI / 2, 0.4, 0);
    S.casings(36, 1.6, 0, -0.3);
    S.text(t, { color: '#141210', font: 'Chakra Petch', size: 0.15, wobble: 0.01, bg: '#d8c890', w: 768, h: 448 }, 0, 1.75, -2.6, 2.8, 1.6, { board: M.woodDark });
    S.box(0.08, 2.4, 0.08, M.steel, -1.3, 1.2, -2.65).box(0.08, 2.4, 0.08, M.steel, 1.3, 1.2, -2.65).solid(0, -2.6, 2.9, 2.6, 0.2);
  },
  // the last stand: a sandbag ring, empty ammo cans, a dying flare, a message on the ground
  laststand(S, t) {
    const M = S.M; S.sandbags(10, 1.8, -2.2, 2.2);
    for (let i = 0; i < 4; i++) { const a = i * 1.4; S.box(0.3, 0.18, 0.15, M.olive, Math.cos(a) * 0.7, 0.09, Math.sin(a) * 0.5, 0, a, i === 2 ? 1.57 : 0); }
    S.casings(70, 2.2).cyl(0.02, 0.24, M.flare, 0.4, 0.02, 0.6, Math.PI / 2, 0.6, 0).cyl(0.022, 0.06, M.red, 0.47, 0.022, 0.71, Math.PI / 2, 0.6, 0);
    S.text(t, { color: '#c81e14', size: 0.3, wobble: 0.08 }, 0, 0, 0.1, 3.0, 1.0, { floor: true }); // painted inside the ring they died holding
  },
  // a shift that never ended: lunch half eaten, hard hat on the chair, the clock board
  shift(S, t) {
    const M = S.M; S.box(0.42, 0.04, 0.42, M.wood, 0, 0.44, 0).box(0.04, 0.44, 0.04, M.steel, -0.18, 0.22, -0.18).box(0.04, 0.44, 0.04, M.steel, 0.18, 0.22, 0.18).box(0.04, 0.44, 0.04, M.steel, 0.18, 0.22, -0.18).box(0.04, 0.44, 0.04, M.steel, -0.18, 0.22, 0.18);
    S.ball(0.16, M.hat, 0, 0.5, 0, 1, 0.6, 1.1).box(0.34, 0.012, 0.36, M.hat, 0, 0.47, 0.02);
    S.box(0.26, 0.12, 0.18, M.thermos, 0.9, 0.06, 0.3, 0, 0.4, 0).box(0.24, 0.05, 0.16, M.paper, 0.86, 0.02, 0.62, 0, 0.9, 0).cyl(0.045, 0.26, M.thermos, 1.2, 0.045, 0.1, Math.PI / 2, 1.1, 0);
    S.text(t, { color: '#141210', font: 'Chakra Petch', size: 0.15, wobble: 0.01, bg: '#c8c4b0' }, -0.6, 1.4, -1.2, 1.4, 0.9, { board: M.steel });
    S.box(0.06, 1.4, 0.06, M.steel, -0.6, 0.7, -1.26).solid(-0.6, -1.2, 1.5, 1.9, 0.2);
  },
  // someone tried to keep order: covered bodies in a row with tags, a count chalked on the floor
  quarantine(S, t) {
    const M = S.M; for (let i = 0; i < 3; i++) { S.put(G.ball, M.bag, -1.1 + i * 1.1, 0.14, 0, 0, 0, 0, 0.32, 0.14, 0.95).box(0.05, 0.002, 0.08, M.tag, -1.1 + i * 1.1 + 0.15, 0.02, 0.95); }
    S.text(['!11', 'HOLDING — DO NOT OPEN'], { color: '#f0ece0', size: 0.3, wobble: 0.06 }, 0, 0, 2.0, 2.4, 1.1, { floor: true });
    S.text(t, { color: '#141210', font: 'Chakra Petch', size: 0.2, wobble: 0.01, bg: '#d8b020' }, 0, 1.2, -1.4, 1.6, 0.6, { board: M.black });
    S.box(0.06, 1.2, 0.06, M.steel, 0, 0.6, -1.46).solid(0, -1.4, 1.7, 1.6, 0.2);
  },
  // R. Calloway's camp: bedroll, lantern still burning, a radio left on, the days counted
  camp(S, t, days = 19) {
    const M = S.M; S.box(0.8, 0.06, 1.9, M.cloth, 0, 0.03, 0).put(G.cyl, M.cloth, 0, 0.1, -0.85, 0, 0, Math.PI / 2, 0.1, 0.8, 0.1);
    S.lantern(0.75, -0.5).box(0.3, 0.18, 0.12, M.black, 0.75, 0.09, 0.3).box(0.02, 0.02, 0.01, M.led, 0.68, 0.14, 0.365).cyl(0.004, 0.3, M.steel, 0.85, 0.3, 0.3);
    for (let i = 0; i < 5; i++) S.cyl(0.035, 0.1, M.steel, -0.7 + (i % 3) * 0.09, 0.05, 0.8 + Math.floor(i / 3) * 0.09, i === 4 ? Math.PI / 2 : 0, 0, 0);
    S.box(1.3, 0.8, 0.05, M.woodDark, 0, 0.6, -1.5).box(0.05, 1.0, 0.05, M.woodDark, -0.5, 0.5, -1.45).solid(0, -1.5, 1.4, 1.1, 0.2);
    S.tally(days, 0, 0.75, -1.47);
    S.text(t, { color: '#f0ece0', size: 0.24, wobble: 0.06 }, 0, 0.42, -1.47, 1.2, 0.36);
  },
  // the message left for whoever came next, painted big enough to read from the far end of the pier
  message(S, t) {
    const M = S.M; S.text(t, { color: '#f0f0e8', size: 0.34, wobble: 0.05 }, 0, 0, 0, 6, 2.2, { floor: true });
    S.put(G.tor, M.red, 2.4, 0.05, 1.4, Math.PI / 2, 0, 0, 0.32, 0.32, 0.5).box(0.12, 0.08, 0.28, M.leather, -2.6, 0.04, 1.2, 0, 0.7, 0).cyl(0.03, 0.2, M.steel, -2.0, 0.03, -1.3, Math.PI / 2, 0.3, 0);
  },
  // a derailed ore cart: on its side, coal spilled in a fan, the timetable that lied
  derail(S, t) {
    const M = S.M; S.box(1.2, 0.7, 0.8, M.rust, 0, 0.42, 0, 0, 0, 1.2).solid(0, 0, 1.3, 0.9, 0.9);
    for (const [x, y] of [[-0.55, 0.15], [0.35, 0.95]]) S.cyl(0.2, 0.08, M.steel, x, y, 0.42, Math.PI / 2, 0, 0).cyl(0.2, 0.08, M.steel, x, y, -0.42, Math.PI / 2, 0, 0);
    for (let i = 0; i < 40; i++) { const a = -0.8 + Math.random() * 1.6, d = 0.6 + Math.random() * 1.6; S.ball(0.05 + Math.random() * 0.07, M.coal, -Math.sin(a) * d - 0.8, 0.04, Math.cos(a) * d * 0.6); }
    S.text(t, { color: '#e8e4d8', font: 'Barlow Condensed', size: 0.2, wobble: 0.03, bg: '#1c2a20' }, 1.6, 1.4, -1.2, 1.5, 1.0, { board: M.woodDark });
    S.box(0.06, 1.4, 0.06, M.woodDark, 1.6, 0.7, -1.26).solid(1.6, -1.2, 1.6, 1.9, 0.2);
  },
  // the platform crowd that never boarded: suitcases piled, one burst open, a child's bear
  luggage(S, t) {
    const M = S.M; const cases = [[0, 0, 0.7, 0.45, 0.22, M.leather], [0.1, 0.22, 0.6, 0.4, 0.2, M.suit], [-0.7, 0, 0.55, 0.38, 0.2, M.olive], [0.75, 0, 0.5, 0.4, 0.2, M.suit], [-0.2, 0.43, 0.45, 0.3, 0.18, M.leather]];
    for (const [x, y, w, h, d, m] of cases) S.box(w, d, h, m, x, y + d / 2, 0, 0, Math.random() * 0.4, 0);
    S.solid(0, 0, 2, 0.7, 0.6);
    for (let i = 0; i < 6; i++) S.box(0.3, 0.02, 0.4, i % 2 ? M.cloth : M.paper, 1.2 + Math.random(), 0.01, 0.6 + Math.random(), 0, Math.random() * 6, 0);
    S.ball(0.1, M.plush, -1.0, 0.1, 0.8).ball(0.075, M.plush, -1.0, 0.24, 0.8).ball(0.03, M.plush, -1.06, 0.31, 0.8).ball(0.03, M.plush, -0.94, 0.31, 0.8);
    S.text(t, { color: '#d02818', size: 0.26, wobble: 0.08 }, 0, 0, 1.8, 3.6, 1.2, { floor: true });
  },
  // a barricade nailed together from what was at hand, axe left in the stump
  barricade(S, t, days = 31) {
    const M = S.M; for (let i = 0; i < 6; i++) S.box(2.4, 0.18, 0.05, i % 2 ? M.wood : M.woodDark, 0, 0.25 + i * 0.22, -1.2, 0, 0, (Math.random() - 0.5) * 0.25);
    S.box(0.12, 1.5, 0.12, M.woodDark, -1.0, 0.75, -1.25).box(0.12, 1.5, 0.12, M.woodDark, 1.0, 0.75, -1.25).solid(0, -1.2, 2.5, 1.6, 0.3);
    S.cyl(0.32, 0.5, M.wood, 0.6, 0.25, 0.4).box(0.04, 0.5, 0.04, M.woodDark, 0.6, 0.62, 0.4, 0.4, 0, 0).box(0.03, 0.12, 0.18, M.steel, 0.6, 0.5, 0.48, 0.4, 0, 0).solid(0.6, 0.4, 0.7, 0.5, 0.7);
    S.tally(days, -0.6, 1.4, -1.17).text(t, { color: '#f0ece0', size: 0.26, wobble: 0.07 }, -0.6, 0.95, -1.17, 1.2, 0.4);
  },
  // the furnace crew's bench: helmets lined up, gloves, a warning written in soot
  furnace(S, t) {
    const M = S.M; S.box(1.8, 0.06, 0.45, M.wood, 0, 0.45, 0).box(0.06, 0.45, 0.4, M.wood, -0.8, 0.22, 0).box(0.06, 0.45, 0.4, M.wood, 0.8, 0.22, 0).solid(0, 0, 1.9, 0.5, 0.5);
    for (let i = 0; i < 4; i++) S.ball(0.15, i === 2 ? M.rust : M.hat, -0.6 + i * 0.4, 0.55, 0, 1, 0.6, 1.1);
    S.box(0.14, 0.04, 0.22, M.leather, 0.3, 0.02, 0.6, 0, 0.5, 0).box(0.14, 0.04, 0.22, M.leather, 0.48, 0.02, 0.7, 0, 1.2, 0).lantern(-1.2, 0.2);
    S.text(t, { color: '#141210', size: 0.24, wobble: 0.05, bg: '#a89880' }, 0, 1.5, -0.6, 2.0, 0.8, { board: M.steel });
    S.box(0.06, 1.5, 0.06, M.steel, -0.9, 0.75, -0.66).box(0.06, 1.5, 0.06, M.steel, 0.9, 0.75, -0.66).solid(0, -0.6, 2.1, 1.9, 0.2);
  },
  // a shrine of candles and photos at the edge of the dark, and a warning on the floor
  shrine(S, t) {
    const M = S.M; S.box(1.2, 0.5, 0.5, M.woodDark, 0, 0.25, -0.6).solid(0, -0.6, 1.3, 0.55, 0.6);
    for (let i = 0; i < 9; i++) { const x = -0.5 + Math.random(), z = -0.75 + Math.random() * 0.3, h = 0.05 + Math.random() * 0.12; S.cyl(0.02, h, M.bone, x, 0.5 + h / 2, z).cyl(0.008, 0.025, M.flame, x, 0.5 + h + 0.012, z); }
    for (let i = 0; i < 4; i++) S.box(0.12, 0.16, 0.005, M.paper, -0.45 + i * 0.3, 0.62, -0.84, -0.1, (Math.random() - 0.5) * 0.3, 0);
    S.text(t, { color: '#e0d8c8', size: 0.3, wobble: 0.08 }, 0, 0, 1.4, 3.6, 1.2, { floor: true });
  },
  // the night guard's desk: monitor still glowing, chair pushed back, the evacuation placard
  desk(S, t) {
    const M = S.M; S.box(1.6, 0.06, 0.7, M.woodDark, 0, 0.75, 0).box(1.6, 0.72, 0.05, M.woodDark, 0, 0.37, 0.33).solid(0, 0, 1.7, 0.8, 0.8);
    S.box(0.45, 0.32, 0.04, M.black, -0.3, 0.98, -0.1, -0.15, 0.3, 0).box(0.4, 0.27, 0.005, M.screen, -0.3, 0.985, -0.075, -0.15, 0.3, 0).box(0.36, 0.02, 0.12, M.black, -0.25, 0.79, 0.1);
    S.cyl(0.04, 0.1, M.thermos, 0.45, 0.83, 0).box(0.21, 0.004, 0.29, M.paper, 0.2, 0.785, 0.05, 0, 0.3, 0).box(0.45, 0.06, 0.45, M.black, 0.3, 0.45, -0.9, 0, 0.6, 1.4);
    S.text(t, { color: '#141210', font: 'Chakra Petch', size: 0.17, wobble: 0.01, bg: '#e0dcd0' }, -1.6, 1.0, 0.2, 0.9, 0.6, { board: M.brass, ry: 0.4 });
  },
  // a toppled exhibit and a visitor map with one route circled in red
  exhibit(S, t) {
    const M = S.M; S.box(0.7, 1.0, 0.7, M.table, 0, 0.35, 0, 0, 0.3, 1.45).solid(0, 0, 1.1, 0.8, 0.9);
    for (let i = 0; i < 5; i++) S.ball(0.08 + Math.random() * 0.06, M.bone, 0.9 + Math.random() * 0.8, 0.05, (Math.random() - 0.5) * 1.2, 1.4, 0.6, 1);
    S.cyl(0.02, 0.9, M.brass, -0.9, 0.04, 0.6, Math.PI / 2, 0.4, 0).cyl(0.12, 0.03, M.brass, -1.3, 0.015, 0.45);
    S.text(t, { color: '#c81e14', size: 0.3, wobble: 0.07 }, 0, 0, 1.8, 3.6, 1.2, { floor: true });
  },
  // a workbench where someone tried to build something: tools, a half-wired radio, schematics
  workbench(S, t) {
    const M = S.M; S.box(2.0, 0.08, 0.7, M.wood, 0, 0.85, 0).box(0.08, 0.85, 0.6, M.steel, -0.9, 0.42, 0).box(0.08, 0.85, 0.6, M.steel, 0.9, 0.42, 0).solid(0, 0, 2.1, 0.9, 0.8);
    S.box(0.4, 0.22, 0.18, M.black, -0.4, 1.0, 0).box(0.02, 0.02, 0.01, M.led, -0.3, 1.06, 0.095).cyl(0.005, 0.4, M.steel, -0.25, 1.2, 0);
    for (let i = 0; i < 4; i++) S.box(0.21, 0.004, 0.29, M.paper, 0.3 + i * 0.12, 0.895, (Math.random() - 0.5) * 0.3, 0, Math.random() * 0.6, 0);
    S.box(0.3, 0.03, 0.04, M.steel, 0.6, 0.905, 0.25, 0, 0.4, 0).box(0.06, 0.05, 0.12, M.red, 0.75, 0.91, 0.25, 0, 0.4, 0).lantern(-0.85, 0.15, 0.89);
    S.text(t, { color: '#141210', size: 0.2, wobble: 0.04, bg: '#d8d0bc' }, 0, 1.75, -0.4, 1.6, 0.8, { board: M.woodDark });
    S.box(0.06, 1.0, 0.06, M.woodDark, 0, 1.3, -0.45);
  },
};

// zone → [piece, text, extra]: one specific event per zone, all part of the same failed evacuation
const STORIES = {
  harbor: {
    gate: ['checkpoint', ['DUSKLINE MARITIME', '!CHECKPOINT 3', 'EVAC ORDER 7-14 — ALL STAFF', 'TO PIER 9 BY 03:00', 'NO BITES PAST THIS LINE']],
    plaza: ['laststand', ['THEY CAME UP', 'OUT OF THE WATER']],
    west: ['shift', ['SHIFT B — STACKS WEST', '!DID NOT CLOCK OUT', 'HARLAN · OKAFOR · VOSS', 'BRENNAN · CALLOWAY']],
    east: ['quarantine', ['HOLDING AREA', 'MEDICAL STAFF ONLY']],
    docks: ['camp', ['STILL WAITING — R.C.'], 19],
    pier: ['message', ['NO BOAT CAME']],
  },
  depot: {
    yard: ['derail', ['ASHFALL DEPOT', 'LAST TRAIN 06:40', '!CANCELLED', 'ORDER 7-14 — WALK TO', 'THE COAST. GOOD LUCK.']],
    station: ['luggage', ['WE WAITED 3 DAYS', '— R.C.']],
    mill: ['barricade', ['NAILS HOLD. MOSTLY.'], 31],
    smelt: ['furnace', ['KEEP THE FURNACES LIT', 'THEY HATE THE HEAT']],
    mine: ['shrine', ["DON'T GO DOWN"]],
  },
  museum: {
    hall: ['desk', ['BLACKWOOD MUSEUM', 'CLOSED UNTIL FURTHER', 'NOTICE — ORDER 7-14']],
    rotunda: ['exhibit', ['THE CURATOR KNEW']],
    fossils: ['barricade', ['DAY 40. STILL HERE. R.C.'], 40],
    machines: ['workbench', ['RADIO — 7-14 BAND', 'IF ANYONE HEARS THIS', 'THE COAST IS GONE']],
    archive: ['camp', ["LAST ENTRY: IT'S IN THE VAULT"], 44],
  },
};

// Pick, per zone, an open spot with clear room around it, near the middle of that zone's walkable area,
// away from every station; stage the piece there and reserve the space so random clutter stays off it.
export function stageStories(W, L, clear, avoid) {
  const S = STORIES[L.id]; if (!S || !W.nav) return 0; const n = W.nav; let placed = 0;
  const open = (x, z) => { const i = Math.floor((x - n.ox) / n.cell), j = Math.floor((z - n.oz) / n.cell); return i >= 0 && j >= 0 && i < n.w && j < n.h && !n.block[j * n.w + i] && !(n.raised && n.raised[j * n.w + i]); };
  const roomy = (x, z, r2 = 10) => { for (let dz = -3; dz <= 3; dz++) for (let dx = -3; dx <= 3; dx++) if (dx * dx + dz * dz <= r2 && !open(x + dx, z + dz)) return false; return true; };
  const b = new Batch();
  for (const zone in S) {
    const cells = W.openCells.filter((c) => L.zoneAt(c.x, c.z) === zone); if (!cells.length) continue;
    const mx = cells.reduce((s, c) => s + c.x, 0) / cells.length, mz = cells.reduce((s, c) => s + c.z, 0) / cells.length;
    let cand = cells.filter((c) => clear(c.x, c.z, 3) && roomy(c.x, c.z));
    if (!cand.length) cand = cells.filter((c) => clear(c.x, c.z, 2) && roomy(c.x, c.z, 5)); // tight rooms (museum archive): accept a smaller footprint
    cand = cand.sort((a, c) => ((a.x - mx) ** 2 + (a.z - mz) ** 2) - ((c.x - mx) ** 2 + (c.z - mz) ** 2));
    const at = cand[Math.min(cand.length - 1, 2)]; if (!at) continue;
    const yaw = Math.atan2(mx - at.x, mz - at.z); // local +z (the readable side) faces the zone's middle, where players walk in from
    const [piece, text, extra] = S[zone]; PIECES[piece](new Scene(W, b, at.x, at.z, yaw), text, extra);
    avoid.push([at.x, at.z, 4.5]); placed++; (W.stories || (W.stories = [])).push({ zone, piece, x: at.x, z: at.z, yaw });
  }
  b.build(W.root); kitFlush(W);
  return placed;
}
