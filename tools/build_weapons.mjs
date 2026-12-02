// Hard-surface first-person guns -> tools/assets_src/weapons_raw/<id>.glb (original models, built from code). Then
// tools/blender/upgrade_guns.py cleans + bakes each one into public/models/weapons/<id>.glb (+ <id>_maps.png).
// Run: node tools/build_weapons.mjs [ids...]   (ids: ar dmr pistol smg sg lmg revolver coach; default all)
// The gloved arms (arms.glb) are posed onto these guns by tools/blender/make_arms.py: re-run it after changing a gun.
// Everything is authored in the game's viewmodel frame (metres, +Y up, -Z toward the muzzle, origin = the procedural
// gun's origin in src/weapons.js) so the existing sight / muzzle / eject anchors, grip poses and ADS maths still line up.
// Mesh material names are vmMats() keys: the game swaps in its own materials by name (and the upgrade camo with them),
// so the files carry geometry + box-projected UVs only. 'bore' has no game material and keeps the GLB one.
// Groups named 'mag' / 'pump' are the animated parts; their origin is the procedural part's pivot.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries, mergeVertices, toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import fs from 'node:fs'; import path from 'node:path'; import { fileURLToPath } from 'node:url';

// GLTFExporter reads its Blobs through FileReader, which Node lacks
globalThis.FileReader ??= class { readAsArrayBuffer(b) { b.arrayBuffer().then((r) => { this.result = r; this.onloadend?.(); }); } };
const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), 'assets_src/weapons_raw');
const { PI, sin, cos, atan2, hypot, min } = Math;
const B = 0.0012; // edge bevel: catches a highlight on every hard edge, the main tell of a "real" gun vs boxes

// colour / metalness / roughness: only 'bore' is used in game, the rest are replaced by vmMats()
const MATS = { gun: ['#2a2b2d', 0.8, 0.4], gunDark: ['#141516', 0.65, 0.45], polymer: ['#3b3529', 0.05, 0.7], fde: ['#8a7656', 0.1, 0.6], brass: ['#b8893a', 0.9, 0.3],
  shell: ['#8a1e18', 0, 0.5], bore: ['#050505', 0.2, 0.85], tritium: ['#7cff5a', 0, 0.5] };
const matCache = {};
const material = (k) => (matCache[k] ||= new THREE.MeshStandardMaterial({ name: k, color: MATS[k][0], metalness: MATS[k][1], roughness: MATS[k][2] }));

class Part { constructor(name, origin = [0, 0, 0], crease = 30) { this.name = name; this.origin = new THREE.Vector3(...origin); this.crease = crease; this.geos = {}; } }
function put(P, mat, geo, pos = [0, 0, 0], rot = [0, 0, 0]) {
  let g = geo.index ? geo.toNonIndexed() : geo;
  for (const k of Object.keys(g.attributes)) if (k !== 'position') g.deleteAttribute(k);
  g.clearGroups();
  const q = rot.isQuaternion ? rot : new THREE.Quaternion().setFromEuler(new THREE.Euler(...rot));
  g.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(...pos).sub(P.origin), q, new THREE.Vector3(1, 1, 1)));
  (P.geos[mat] ||= []).push(g);
}

// ---- primitives (centred; cylinders run along z with r at the -z/front end, r2 at the back) ----
// v2 (sharper in first person): edges are rounded in two steps instead of one flat chamfer, so each one catches a soft
// highlight, and round parts get ~1.75x the sides. Pass a negative side count to keep a deliberately faceted part.
const box = (w, h, d, bev = true) => bev ? new RoundedBoxGeometry(w, h, d, 2, min(B, w / 2 - 1e-4, h / 2 - 1e-4, d / 2 - 1e-4)) : new THREE.BoxGeometry(w, h, d);
const V2 = (x, y) => new THREE.Vector2(x, y);
const sides = (n) => (n < 0 ? -n : Math.round(n * 1.75));
function lathe(pts, n) { const g = new THREE.LatheGeometry(pts.map(([r, y]) => V2(r, y)), sides(n)); g.rotateX(PI / 2); return g; } // lathe y -> game z
// a rounded corner in the lathe profile: quarter circle of radius c from (r - c, y0) around to (r, y0 + c * dir)
const rc = (r, y0, c, dir) => [0.38, 0.92].map((a) => [r - c + c * sin(a * PI / 2), y0 + dir * (c - c * cos(a * PI / 2))]);
function cyl(r, L, n = 16, r2 = r, bev = true) {
  const c = bev ? min(B, r * 0.3, L * 0.3) : 0, h = L / 2;
  return lathe(c ? [[0, -h], [r - c, -h], ...rc(r, -h, c, 1), [r, -h + c], [r2, h - c], ...rc(r2, h, c, -1).reverse(), [r2 - c, h], [0, h]] : [[0, -h], [r, -h], [r2, h], [0, h]], n);
}
function tube(ro, ri, L, n = 24, ro2 = ro, ri2 = ri) {
  const c = min(B * 0.8, (ro - ri) * 0.3), h = L / 2;
  return lathe([[ri + c, -h], [ro - c, -h], ...rc(ro, -h, c, 1), [ro, -h + c], [ro2, h - c], ...rc(ro2, h, c, -1).reverse(), [ro2 - c, h], [ri2 + c, h], [ri2, h - c], [ri, -h + c], [ri + c, -h]], n);
}
function prof(pts, w) { // side profile [[z, y]...] extruded across x, bevelled inside its outline
  const g = new THREE.ExtrudeGeometry(new THREE.Shape(pts.map(([z, y]) => V2(z, y))), { depth: w - 2 * B, steps: 1, bevelEnabled: true, bevelThickness: B, bevelSize: B, bevelOffset: -B, bevelSegments: 2 });
  g.rotateY(-PI / 2); g.translate((w - 2 * B) / 2, 0, 0); return g;
}
function bars(P, mat, pts, w, t) { // polyline of flat bars in the side plane (trigger guards)
  for (let i = 0; i < pts.length - 1; i++) {
    const [z0, y0] = pts[i], [z1, y1] = pts[i + 1];
    put(P, mat, box(w, t, hypot(z1 - z0, y1 - y0) + t), [0, (y0 + y1) / 2, (z0 + z1) / 2], [atan2(-(y1 - y0), z1 - z0), 0, 0]);
  }
}
function rail(P, z0, z1, y, w = 0.021) { // picatinny: base + plain teeth
  put(P, 'gunDark', box(w, 0.006, z0 - z1), [0, y + 0.003, (z0 + z1) / 2]);
  // teeth: chamfered tops like a real picatinny, so each one throws its own highlight
  for (let z = z0 - 0.006; z > z1 + 0.004; z -= 0.01) put(P, 'gunDark', prof([[z + 0.0028, y + 0.0058], [z - 0.0028, y + 0.0058], [z - 0.0018, y + 0.0095], [z + 0.0018, y + 0.0095]], w));
}
// cross pin through a receiver of width w (shows on both sides), and a slotted screw head on a side face at x
const pin = (P, mat, y, z, w, r = 0.0032) => put(P, mat, cyl(r, w + 0.002, 12), [0, y, z], [0, PI / 2, 0]);
function screw(P, x, y, z, r = 0.0035) {
  const s = Math.sign(x) || 1; put(P, 'gun', cyl(r, 0.0018, 14), [x, y, z], [0, PI / 2, 0]);
  put(P, 'bore', box(0.0008, r * 1.5, 0.0008, false), [x + s * 0.0009, y, z], [0.6, 0, 0]);
}
function grip(P, mat, z, y, w = 0.031) { // pistol grip with finger groove, top-front corner at (z, y)
  put(P, mat, prof([[z, y], [z + 0.035, y], [z + 0.039, y - 0.01], [z + 0.07, y - 0.11], [z + 0.063, y - 0.122], [z + 0.025, y - 0.122],
    [z + 0.017, y - 0.11], [z + 0.001, y - 0.05], [z + 0.007, y - 0.035], [z - 0.005, y - 0.015]], w));
}
const trigger = (P, z, y) => put(P, 'gunDark', prof([[z - 0.004, y], [z + 0.003, y], [z + 0.006, y - 0.01], [z + 0.007, y - 0.021], [z + 0.003, y - 0.021], [z - 0.002, y - 0.01]], 0.006));
function redDot(P, z, SH, ro, ri, L, my) { // open tube on the sight axis; lens + reticle stay procedural (transparent)
  put(P, 'gunDark', box(0.026, SH - ro - my + 0.004, 0.05), [0, (SH - ro + my) / 2 + 0.002, z]);
  put(P, 'gunDark', tube(ro, ri, L, 22), [0, SH, z]);
  for (const zz of [z - L / 2 + 0.004, z + L / 2 - 0.004]) put(P, 'gunDark', tube(ro + 0.0028, ri, 0.008, 22), [0, SH, zz]);
  put(P, 'gunDark', cyl(0.0065, 0.012, 12), [0, SH + ro + 0.005, z], [PI / 2, 0, 0]);
  put(P, 'gunDark', cyl(0.0065, 0.012, 12), [ro + 0.005, SH, z], [0, PI / 2, 0]);
}
const muzzleBore = (P, z, y, r) => put(P, 'bore', cyl(r, 0.003, 12, r, false), [0, y, z]);

// ---- guns (numbers mirror the procedural builders' anchors: SH = sight height, muzzle, mag pivot) ----
function gAR(P, M, dmr = false) {
  const hg = dmr ? 'fde' : 'gunDark', stock = dmr ? 'fde' : 'polymer';
  put(P, 'gun', prof([[0.065, 0.032], [-0.19, 0.032], [-0.19, -0.028], [-0.12, -0.028], [-0.12, -0.024], [0.065, -0.024]], 0.044)); // upper
  put(P, 'gun', prof([[0.06, -0.024], [-0.125, -0.024], [-0.13, -0.098], [-0.04, -0.098], [-0.036, -0.056], [0.04, -0.056], [0.064, -0.04]], 0.04)); // lower + magwell
  put(P, 'gun', cyl(0.008, 0.03, 12), [0.026, 0.012, 0.035]);                       // forward assist
  put(P, 'gunDark', box(0.002, 0.018, 0.05), [0.0225, 0.008, -0.03]);               // ejection port door
  put(P, 'gun', box(0.034, 0.006, 0.012), [0, 0.026, 0.07]); put(P, 'gun', box(0.008, 0.008, 0.02), [0, 0.028, 0.06]); // charging handle
  put(P, 'gun', box(0.004, 0.012, 0.016), [-0.022, -0.035, -0.135]);                // mag release
  for (const [y, z] of [[-0.033, 0.046], [-0.036, -0.112]]) pin(P, 'gun', y, z, 0.04); // takedown + pivot pins
  put(P, 'gunDark', prof([[0.03, -0.03], [0.013, -0.031], [0.009, -0.037], [0.03, -0.039]], 0.003), [-0.0215, 0, 0]); // safety selector (left)
  put(P, 'gun', box(0.003, 0.016, 0.01), [-0.0215, -0.017, 0.024]);                 // bolt catch paddle
  put(P, 'gun', box(0.008, 0.012, 0.012), [0.024, 0.014, 0.012]);                   // brass deflector
  put(P, 'gunDark', cyl(0.0012, 0.05, 8), [0.0235, -0.003, -0.03]);                 // dust cover hinge rod
  put(P, 'gunDark', cyl(0.019, 0.008, 16), [0, -0.006, 0.072]); put(P, 'gunDark', box(0.044, 0.032, 0.003), [0, -0.008, 0.066]); // castle nut + end plate
  put(P, 'gun', cyl(0.0058, 0.004, 14), [-0.023, -0.024, 0.285], [0, PI / 2, 0]);   // QD sling cup
  for (const s of [-1, 1]) for (const y of dmr ? [-0.1, -0.14] : [-0.12, -0.165]) // mag ribs (AR mag curves forward, DMR mag is straight)
    put(M, 'polymer', box(0.0022, 0.004, dmr ? 0.05 : 0.046), [s * (dmr ? 0.0165 : 0.0135), y, dmr ? -0.083 : -0.09 - (y + 0.12) * 0.25], [dmr ? 0 : 0.25, 0, 0]);
  bars(P, 'gunDark', [[-0.038, -0.056], [-0.034, -0.08], [0.028, -0.08], [0.036, -0.06]], 0.012, 0.005); trigger(P, -0.003, -0.054);
  grip(P, 'polymer', 0.035, -0.05);
  put(P, 'gunDark', cyl(0.015, 0.2, 16), [0, -0.006, 0.16]);                         // buffer tube
  put(P, stock, prof([[0.15, 0.012], [0.3, 0.014], [0.33, 0.02], [0.345, 0.02], [0.345, -0.09], [0.33, -0.095], [0.3, -0.06], [0.22, -0.03], [0.15, -0.03]], 0.044));
  put(P, 'gunDark', box(0.046, 0.112, 0.015), [0, -0.035, 0.352]);                    // butt pad
  if (dmr) put(P, 'polymer', box(0.03, 0.022, 0.1), [0, 0.03, 0.23]);                // cheek riser
  const L = dmr ? 0.33 : 0.31, zc = -0.19 - L / 2;
  put(P, hg, cyl(0.03, L, -8), [0, 0.003, zc], [0, 0, PI / 8]);                       // octagonal free-float handguard
  for (let i = 0; i < (dmr ? 7 : 6); i++) for (const s of [-1, 1]) put(P, 'bore', box(0.002, 0.008, 0.028, false), [s * 0.0277, 0.003, -0.225 - i * 0.044]); // M-LOK slots (dark recesses)
  put(P, 'gunDark', cyl(0.026, 0.012, 16), [0, 0.003, -0.19 - L]);
  rail(P, 0.06, -0.19 - L, 0.032);
  if (dmr) {
    put(P, 'gunDark', cyl(0.0095, 0.3, 14), [0, 0.005, -0.66]); put(P, 'gun', cyl(0.013, 0.06, 14), [0, 0.005, -0.83]);
    for (let i = 0; i < 6; i++) { const a = i * PI / 3; put(P, 'bore', box(0.0016, 0.0026, 0.25, false), [cos(a) * 0.0093, 0.005 + sin(a) * 0.0093, -0.66], [0, 0, a]); } // fluted barrel
    for (let i = 0; i < 3; i++) put(P, 'bore', box(0.028, 0.004, 0.009, false), [0, 0.016, -0.81 - i * 0.016]); // brake ports
    muzzleBore(P, -0.86, 0.005, 0.005);
    put(M, 'polymer', prof([[0.028, 0.02], [-0.028, 0.02], [-0.032, -0.09], [0.024, -0.09]], 0.032), [0, -0.08, -0.08]);
    put(M, 'polymer', box(0.036, 0.01, 0.062), [0, -0.175, -0.084]);
    const SH = 0.1, z = -0.1; // scope on the sight axis; lens at z -0.18 stays procedural
    put(P, 'gunDark', tube(0.0195, 0.0175, 0.13, 22), [0, SH, z]);
    put(P, 'gunDark', tube(0.027, 0.0235, 0.016, 22, 0.0195, 0.0175), [0, SH, -0.173]);
    put(P, 'gunDark', tube(0.027, 0.0235, 0.045, 22), [0, SH, -0.2]);
    put(P, 'gunDark', tube(0.022, 0.019, 0.04, 22), [0, SH, 0.0]);
    for (const zz of [-0.05, -0.15]) { put(P, 'gun', tube(0.023, 0.0195, 0.012, 24), [0, SH, zz]); put(P, 'gun', box(0.02, 0.038, 0.016), [0, 0.059, zz]); }
    put(P, 'gun', cyl(0.008, 0.016, 12), [0, SH + 0.025, z], [PI / 2, 0, 0]); put(P, 'gun', cyl(0.008, 0.016, 12), [0.0255, SH, z], [0, PI / 2, 0]);
  } else {
    put(P, 'gunDark', cyl(0.0095, 0.18, 14), [0, 0.005, -0.57]);
    put(P, 'gun', cyl(0.012, 0.06, 12), [0, 0.005, -0.68]);
    put(P, 'bore', box(0.026, 0.003, 0.03, false), [0, 0.005, -0.695]); put(P, 'bore', box(0.003, 0.026, 0.03, false), [0, 0.005, -0.695]); // flash hider slots
    muzzleBore(P, -0.71, 0.005, 0.0055);
    put(P, 'polymer', prof([[-0.31, -0.028], [-0.36, -0.028], [-0.355, -0.04], [-0.345, -0.088], [-0.318, -0.088], [-0.312, -0.04]], 0.028)); // angled foregrip
    put(M, 'polymer', prof([[0.03, 0.02], [-0.032, 0.02], [-0.036, -0.04], [-0.048, -0.1], [-0.062, -0.14], [-0.004, -0.15], [0.008, -0.1], [0.022, -0.04]], 0.026), [0, -0.08, -0.08]);
    put(M, 'polymer', box(0.03, 0.012, 0.066), [0, -0.226, -0.111], [0.2, 0, 0]);
    redDot(P, -0.1, 0.088, 0.026, 0.0225, 0.07, 0.038);
  }
}
function gPistol(P) {
  const SH = 0.03;
  put(P, 'gun', prof([[0.016, 0.017], [-0.17, 0.017], [-0.178, 0.012], [-0.178, -0.014], [0.016, -0.014], [0.02, 0.0], [0.018, 0.012]], 0.03)); // slide
  for (let i = 0; i < 7; i++) for (const s of [-1, 1]) put(P, 'gunDark', box(0.002, 0.022, 0.0025, false), [s * 0.015, 0.002, 0.008 - i * 0.0055]); // rear serrations
  put(P, 'gunDark', box(0.012, 0.003, 0.042), [0.006, 0.0172, -0.06]);              // ejection port
  put(P, 'gunDark', cyl(0.0068, 0.006, 14), [0, 0.0, -0.179]); muzzleBore(P, -0.1825, 0.0, 0.0045);
  put(P, 'polymer', prof([[0.015, -0.014], [-0.172, -0.014], [-0.172, -0.03], [-0.07, -0.032], [-0.055, -0.03], [0.0, -0.03], [0.02, -0.025]], 0.028)); // frame
  for (let i = 0; i < 3; i++) put(P, 'bore', box(0.026, 0.002, 0.006, false), [0, -0.031, -0.1 - i * 0.016]); // rail slots
  bars(P, 'polymer', [[-0.06, -0.03], [-0.058, -0.052], [-0.045, -0.06], [-0.008, -0.06], [0.0, -0.045]], 0.012, 0.005);
  trigger(P, -0.024, -0.03);
  put(P, 'polymer', prof([[0.0, -0.028], [0.024, -0.024], [0.032, -0.018], [0.04, -0.038], [0.054, -0.128], [0.048, -0.138], [0.008, -0.138], [0.004, -0.115], [-0.006, -0.062], [-0.004, -0.034]], 0.03)); // grip
  put(P, 'gunDark', box(0.032, 0.012, 0.048), [0, -0.142, 0.028], [-0.15, 0, 0]);    // mag baseplate
  for (const s of [-1, 1]) for (let i = 0; i < 4; i++) put(P, 'gunDark', box(0.002, 0.012, 0.028, false), [s * 0.0152, -0.06 - i * 0.018, 0.016 + i * 0.004], [-0.2, 0, 0]); // stippling
  put(P, 'gun', box(0.004, 0.006, 0.02), [-0.0155, -0.008, -0.03]);                 // slide stop
  for (let i = 0; i < 5; i++) for (const s of [-1, 1]) put(P, 'gunDark', box(0.002, 0.016, 0.0025, false), [s * 0.015, 0.004, -0.136 - i * 0.0055]); // front serrations
  put(P, 'gun', box(0.0025, 0.004, 0.024), [0.0152, 0.009, -0.047]);                // extractor
  put(P, 'gunDark', cyl(0.0034, 0.006, 14), [0, -0.0085, -0.176]);                  // guide rod
  put(P, 'gun', box(0.003, 0.005, 0.012), [-0.0148, -0.019, -0.072]);               // takedown lever
  screw(P, 0.0152, -0.122, 0.03, 0.0028); screw(P, -0.0152, -0.122, 0.03, 0.0028);  // grip panel screws (below the stippling)
  put(P, 'gunDark', box(0.01, 0.014, 0.008), [0, 0.012, 0.02], [0.5, 0, 0]);        // hammer
  for (const s of [-1, 1]) put(P, 'gunDark', box(0.007, 0.013, 0.008), [s * 0.0075, SH - 0.0065, 0.004]); // rear notch, tops on SH
  put(P, 'gunDark', box(0.004, 0.013, 0.006), [0, SH - 0.0065, -0.168]);            // front post
  put(P, 'tritium', cyl(0.0016, 0.002, 8, 0.0016, false), [0, SH - 0.0025, -0.1715]);
  for (const s of [-1, 1]) put(P, 'tritium', cyl(0.0014, 0.002, 8, 0.0014, false), [s * 0.0075, SH - 0.004, -0.0005]);
}
function gSMG(P, M) {
  const SH = 0.055;
  put(P, 'gun', prof([[0.065, 0.032], [-0.205, 0.032], [-0.205, -0.03], [-0.16, -0.032], [0.04, -0.032], [0.065, -0.012]], 0.044));
  put(P, 'gunDark', prof([[-0.2, 0.026], [-0.34, 0.026], [-0.345, 0.018], [-0.345, -0.024], [-0.2, -0.03]], 0.046));
  for (let i = 0; i < 3; i++) for (const s of [-1, 1]) put(P, 'bore', box(0.002, 0.012, 0.022, false), [s * 0.0232, 0.0, -0.24 - i * 0.032]);
  put(P, 'gunDark', cyl(0.009, 0.06, 14), [0, 0.005, -0.37]); put(P, 'gunDark', cyl(0.016, 0.08, 18), [0, 0.005, -0.44]);
  for (const zz of [-0.415, -0.455]) put(P, 'gun', cyl(0.0166, 0.004, 18, 0.0166, false), [0, 0.005, zz]);
  muzzleBore(P, -0.4805, 0.005, 0.005);
  put(P, 'gunDark', prof([[-0.1, -0.03], [-0.16, -0.03], [-0.162, -0.078], [-0.098, -0.078]], 0.03)); // magwell
  put(M, 'gunDark', prof([[0.018, 0.03], [-0.018, 0.03], [-0.026, -0.14], [0.008, -0.14]], 0.024), [0, -0.07, -0.13]);
  put(M, 'polymer', box(0.028, 0.01, 0.04), [0, -0.215, -0.139]);
  grip(P, 'polymer', 0.025, -0.03, 0.03);
  bars(P, 'gunDark', [[-0.03, -0.032], [-0.026, -0.06], [0.026, -0.06], [0.03, -0.04]], 0.012, 0.005); trigger(P, -0.004, -0.032);
  put(P, 'gunDark', box(0.002, 0.016, 0.05), [0.0225, 0.01, -0.05]);                // ejection port
  put(P, 'gun', cyl(0.005, 0.03, 10), [-0.03, 0.018, -0.17], [0, PI / 2, 0]);       // side charging handle
  put(P, 'gun', cyl(0.0072, 0.008, 14), [-0.047, 0.018, -0.17], [0, PI / 2, 0]);    // its knob
  put(P, 'gunDark', prof([[0.034, -0.012], [0.018, -0.013], [0.014, -0.02], [0.034, -0.021]], 0.003), [-0.0235, 0, 0]); // selector (left)
  for (const [y, z] of [[-0.02, 0.03], [-0.022, -0.13]]) pin(P, 'gun', y, z, 0.044);
  for (const s of [-1, 1]) for (const y of [-0.1, -0.15]) put(M, 'gunDark', box(0.002, 0.004, 0.03), [s * 0.0125, y, -0.131 + (y + 0.1) * 0.05]); // mag ribs
  for (const s of [-1, 1]) put(P, 'gunDark', cyl(0.0075, 0.008, 14), [s * 0.018, -0.012, 0.262]); // stock rod end caps
  put(P, 'gunDark', box(0.046, 0.03, 0.02), [0, -0.012, 0.07]);                     // stock hinge
  for (const s of [-1, 1]) put(P, 'gunDark', cyl(0.006, 0.2, 10), [s * 0.018, -0.012, 0.165]); // folding stock rods
  put(P, 'polymer', prof([[0.255, 0.02], [0.275, 0.02], [0.275, -0.09], [0.255, -0.08]], 0.05));
  rail(P, 0.05, -0.3, 0.032);
  put(P, 'gunDark', box(0.024, 0.012, 0.01), [0, 0.045, 0.02]); put(P, 'gunDark', tube(0.0095, 0.0052, 0.005, 20), [0, SH, 0.02]); // rear aperture
  put(P, 'gunDark', box(0.014, 0.016, 0.014), [0, 0.032, -0.33]); put(P, 'gunDark', box(0.003, 0.014, 0.004), [0, SH - 0.008, -0.33]);
  for (const s of [-1, 1]) put(P, 'gunDark', box(0.003, 0.022, 0.012), [s * 0.009, 0.047, -0.33]); // front hood ears
  put(P, 'tritium', cyl(0.0016, 0.002, 8, 0.0016, false), [0, SH - 0.0015, -0.3275]);
  put(P, 'polymer', prof([[-0.27, -0.028], [-0.31, -0.028], [-0.315, -0.07], [-0.285, -0.075], [-0.275, -0.04]], 0.026)); // stubby foregrip
}
function gSG(P, M) {
  const SH = 0.062;
  put(P, 'gun', prof([[0.085, 0.03], [-0.17, 0.034], [-0.17, -0.036], [-0.04, -0.042], [0.06, -0.042], [0.085, -0.025]], 0.05));
  put(P, 'gunDark', box(0.002, 0.02, 0.06), [0.0255, 0.012, -0.07]); put(P, 'bore', box(0.022, 0.002, 0.07, false), [0, -0.0415, -0.08]);
  put(P, 'gunDark', cyl(0.012, 0.5, 18), [0, 0.018, -0.42]); put(P, 'gun', cyl(0.013, 0.012, 18), [0, 0.018, -0.664]); muzzleBore(P, -0.6705, 0.018, 0.009);
  put(P, 'gun', cyl(0.012, 0.44, 14), [0, -0.022, -0.39]); put(P, 'gunDark', cyl(0.014, 0.025, 14), [0, -0.022, -0.6]);
  put(P, 'gunDark', box(0.014, 0.05, 0.012), [0, -0.002, -0.58]);                   // barrel clamp
  put(P, 'gun', box(0.006, 0.003, 0.45), [0, 0.034, -0.395]);                         // vent rib along the barrel top
  for (let i = 0; i < 11; i++) put(P, 'gunDark', box(0.004, 0.0028, 0.004), [0, 0.031, -0.18 - i * 0.043]); // its posts
  for (const zz of [-0.592, -0.608]) put(P, 'bore', cyl(0.0142, 0.0016, 18, 0.0142, false), [0, -0.022, zz]); // mag-tube cap grip rings
  for (const [y, z] of [[-0.028, 0.03], [-0.03, -0.12]]) pin(P, 'gun', y, z, 0.05);  // receiver pins
  put(P, 'gun', cyl(0.0042, 0.054, 12), [0, -0.037, 0.05], [0, PI / 2, 0]);         // cross-bolt safety
  put(M, 'polymer', prof([[0.08, 0.016], [-0.08, 0.016], [-0.086, 0.006], [-0.086, -0.024], [-0.08, -0.03], [0.08, -0.03], [0.086, -0.024], [0.086, 0.006]], 0.052), [0, -0.022, -0.32]);
  for (let i = 0; i < 6; i++) put(M, 'gunDark', box(0.0535, 0.005, 0.006, false), [0, -0.032, -0.38 + i * 0.024]);
  grip(P, 'polymer', 0.045, -0.04, 0.032);
  put(P, 'polymer', prof([[0.085, 0.026], [0.37, 0.01], [0.38, 0.008], [0.38, -0.11], [0.37, -0.112], [0.2, -0.06], [0.12, -0.05], [0.085, -0.04]], 0.044));
  put(P, 'gunDark', box(0.046, 0.122, 0.016), [0, -0.051, 0.388]);
  bars(P, 'gunDark', [[0.0, -0.042], [0.004, -0.066], [0.05, -0.066], [0.055, -0.05]], 0.012, 0.005); trigger(P, 0.022, -0.042);
  put(P, 'gunDark', box(0.004, 0.03, 0.11), [0.0255, 0.0, -0.024]);                 // side saddle
  for (let i = 0; i < 4; i++) {
    const z = -0.06 + i * 0.024;
    put(P, 'shell', cyl(0.0095, 0.05, 12), [0.034, 0.004, z], [PI / 2, 0, 0]); put(P, 'brass', cyl(0.0099, 0.012, 12), [0.034, -0.026, z], [PI / 2, 0, 0]);
  }
  put(P, 'gunDark', box(0.04, 0.012, 0.022), [0, 0.04, 0.06]);                      // ghost ring
  for (const s of [-1, 1]) put(P, 'gunDark', box(0.006, 0.028, 0.014), [s * 0.016, 0.058, 0.06]);
  put(P, 'gunDark', tube(0.0115, 0.0058, 0.006, 20), [0, SH, 0.06]); put(P, 'gunDark', box(0.006, 0.006, 0.006), [0, 0.048, 0.06]);
  put(P, 'gunDark', box(0.016, 0.016, 0.022), [0, 0.032, -0.64]); put(P, 'gunDark', box(0.004, 0.024, 0.008), [0, 0.049, -0.64]);
  put(P, 'tritium', cyl(0.0022, 0.003, 8, 0.0022, false), [0, SH - 0.001, -0.6355]);
}
function gLMG(P, M) {
  const SH = 0.11;
  put(P, 'gun', prof([[0.12, 0.046], [-0.21, 0.046], [-0.21, -0.044], [-0.13, -0.05], [0.04, -0.05], [0.12, -0.03]], 0.06));
  put(P, 'gunDark', prof([[0.1, 0.046], [-0.15, 0.046], [-0.15, 0.062], [-0.12, 0.068], [0.08, 0.068], [0.1, 0.06]], 0.062)); // feed cover
  put(P, 'gun', cyl(0.004, 0.066, 8), [0, 0.064, 0.1], [0, PI / 2, 0]);
  rail(P, 0.06, -0.12, 0.068);
  redDot(P, -0.06, SH, 0.024, 0.0205, 0.06, 0.072);
  put(P, 'gunDark', cyl(0.03, 0.3, -12), [0, 0.0, -0.36], [0, 0, PI / 12]);          // heat shield
  for (let i = 0; i < 8; i++) for (const s of [-1, 1]) put(P, 'bore', cyl(0.0065, 0.003, 10, 0.0065, false), [s * 0.0293, 0.0, -0.245 - i * 0.03], [0, PI / 2, 0]);
  put(P, 'gunDark', cyl(0.013, 0.33, 14), [0, 0.005, -0.66]); put(P, 'gun', cyl(0.02, 0.07, 14, 0.016), [0, 0.005, -0.805]); muzzleBore(P, -0.8405, 0.005, 0.009);
  put(P, 'gunDark', cyl(0.007, 0.25, 10), [0, -0.034, -0.6]);                       // gas tube
  put(P, 'gun', box(0.02, 0.012, 0.16), [0, 0.075, -0.32]);                         // carry handle
  for (const zz of [-0.25, -0.39]) put(P, 'gun', box(0.012, 0.042, 0.012), [0, 0.05, zz]);
  for (let i = 0; i < 6; i++) put(P, 'gunDark', box(0.022, 0.0025, 0.005), [0, 0.0815, -0.385 + i * 0.026]); // carry handle grip ribs
  put(P, 'gun', box(0.016, 0.01, 0.014), [0.036, 0.012, -0.1]);                      // cocking handle (right)
  for (const [y, z] of [[-0.03, 0.08], [-0.034, -0.18]]) pin(P, 'gun', y, z, 0.06);   // receiver pins
  for (const s of [-1, 1]) { put(P, 'gunDark', cyl(0.006, 0.22, 10), [s * 0.016, -0.045, -0.57]); put(P, 'polymer', box(0.016, 0.008, 0.024), [s * 0.016, -0.045, -0.69]); } // folded bipod
  grip(P, 'polymer', 0.035, -0.05, 0.032);
  bars(P, 'gunDark', [[-0.04, -0.05], [-0.036, -0.078], [0.03, -0.078], [0.036, -0.056]], 0.012, 0.005); trigger(P, -0.004, -0.05);
  put(P, 'polymer', prof([[0.12, 0.04], [0.33, 0.025], [0.335, 0.02], [0.335, -0.09], [0.31, -0.1], [0.22, -0.05], [0.12, -0.035]], 0.046));
  put(P, 'gunDark', box(0.05, 0.12, 0.016), [0, -0.033, 0.343]);
  put(M, 'polymer', box(0.1, 0.1, 0.11), [-0.03, -0.11, -0.08]); put(M, 'gunDark', box(0.104, 0.008, 0.114), [-0.03, -0.062, -0.08]); // ammo box + lid
  put(M, 'gun', box(0.012, 0.02, 0.006), [-0.03, -0.075, -0.137]);
  for (const s of [-1, 1]) put(M, 'polymer', box(0.102, 0.06, 0.006), [-0.03, -0.12, -0.08 + s * 0.03]);
  for (let i = 0; i < 5; i++) put(M, 'brass', cyl(0.005, 0.04, 8), [-0.045, -0.054, -0.12 + i * 0.02], [0, PI / 2, 0]); // belt into the feed
  for (let i = 0; i < 4; i++) put(M, 'gunDark', box(0.034, 0.007, 0.004), [-0.045, -0.054, -0.11 + i * 0.02]); // belt links between rounds
  put(M, 'gunDark', box(0.004, 0.012, 0.05), [-0.082, -0.1, -0.08]);                 // ammo box carry handle (left)
  put(M, 'gun', box(0.004, 0.016, 0.01), [0.022, -0.075, -0.08]);                    // ammo box latch (right)
}
function gRevolver(P) {
  const SH = 0.036;
  put(P, 'gun', prof([[0.022, 0.03], [-0.025, 0.03], [-0.025, -0.024], [-0.005, -0.03], [0.012, -0.03], [0.028, 0.0], [0.03, 0.02]], 0.03));
  put(P, 'gun', box(0.022, 0.008, 0.065), [0, 0.03, -0.055]); put(P, 'gun', box(0.02, 0.01, 0.06), [0, -0.024, -0.055]); // top / bottom strap
  put(P, 'gun', box(0.03, 0.056, 0.012), [0, 0.004, -0.084]);
  put(P, 'gun', cyl(0.025, 0.05, 18), [0, 0.004, -0.055]);
  for (let i = 0; i < 6; i++) { const a = PI / 6 + i * PI / 3; put(P, 'gunDark', cyl(0.0045, 0.036, 8, 0.0045, false), [cos(a) * 0.0245, 0.004 + sin(a) * 0.0245, -0.055]); } // flutes
  put(P, 'gunDark', cyl(0.009, 0.165, 14), [0, 0.012, -0.168]); put(P, 'gun', box(0.012, 0.01, 0.165), [0, 0.023, -0.168]);
  put(P, 'gun', prof([[-0.09, 0.004], [-0.25, 0.004], [-0.25, -0.012], [-0.24, -0.016], [-0.09, -0.016]], 0.016)); // full lug
  put(P, 'gun', cyl(0.0095, 0.006, 14), [0, 0.012, -0.248]); muzzleBore(P, -0.2515, 0.012, 0.0055);
  put(P, 'gunDark', prof([[-0.215, 0.027], [-0.243, 0.027], [-0.243, SH], [-0.236, SH]], 0.004)); // ramp front blade
  for (const s of [-1, 1]) put(P, 'gunDark', box(0.006, 0.006, 0.01), [s * 0.005, SH - 0.003, 0.006]);
  put(P, 'gunDark', prof([[0.018, 0.02], [0.026, 0.04], [0.038, 0.046], [0.04, 0.04], [0.03, 0.026], [0.026, 0.015]], 0.008)); // hammer
  put(P, 'gunDark', prof([[-0.014, -0.028], [-0.008, -0.028], [-0.006, -0.04], [-0.01, -0.048], [-0.014, -0.04]], 0.006)); // trigger
  bars(P, 'gun', [[-0.03, -0.028], [-0.026, -0.048], [-0.01, -0.054], [0.006, -0.05], [0.012, -0.032]], 0.01, 0.004);
  put(P, 'fde', prof([[0.008, -0.026], [0.03, -0.022], [0.044, -0.04], [0.064, -0.11], [0.06, -0.125], [0.026, -0.125], [0.018, -0.11], [0.006, -0.06], [0.0, -0.035]], 0.032)); // wood grip
  put(P, 'brass', cyl(0.004, 0.034, 10), [0, -0.07, 0.032], [0, PI / 2, 0]);
  put(P, 'gun', box(0.004, 0.006, 0.012), [-0.016, 0.012, -0.02]);                  // cylinder latch
  for (const s of [-1, 1]) { screw(P, s * 0.0153, 0.016, 0.006, 0.0026); screw(P, s * 0.0153, -0.016, 0.014, 0.0026); } // side-plate screws
  for (let i = 0; i < 6; i++) { const a = i * PI / 3; put(P, 'bore', box(0.0012, 0.003, 0.006, false), [cos(a) * 0.0249, 0.004 + sin(a) * 0.0249, -0.04], [0, 0, a]); } // cylinder stop notches
  for (const s of [-1, 1]) put(P, 'gun', cyl(0.0062, 0.002, 18), [s * 0.0163, -0.096, 0.043], [0, PI / 2, 0]); // grip medallions
}
function gCoach(P) {
  const SH = 0.03;
  put(P, 'gun', prof([[0.0, 0.026], [-0.11, 0.026], [-0.11, -0.024], [-0.03, -0.03], [0.0, -0.03], [0.012, 0.0]], 0.05));
  for (const s of [-1, 1]) {
    put(P, 'gunDark', cyl(0.012, 0.5, 18), [s * 0.0125, 0.012, -0.36]); put(P, 'gun', cyl(0.0128, 0.016, 18), [s * 0.0125, 0.012, -0.602]);
    put(P, 'bore', cyl(0.0085, 0.003, 12, 0.0085, false), [s * 0.0125, 0.012, -0.6105]);
  }
  put(P, 'gun', box(0.008, 0.006, 0.5), [0, 0.026, -0.36]); put(P, 'brass', cyl(0.0028, 0.006, 10, 0.0028, false), [0, SH, -0.6]); // rib + bead
  put(P, 'fde', prof([[-0.13, 0.0], [-0.34, 0.0], [-0.35, -0.01], [-0.34, -0.03], [-0.13, -0.034]], 0.046));
  put(P, 'fde', prof([[0.0, 0.024], [0.05, 0.02], [0.32, 0.0], [0.33, -0.005], [0.33, -0.115], [0.31, -0.12], [0.14, -0.06], [0.1, -0.1], [0.07, -0.1], [0.05, -0.05], [0.012, -0.035]], 0.042));
  put(P, 'gunDark', box(0.044, 0.118, 0.016), [0, -0.06, 0.338]);
  put(P, 'gun', cyl(0.007, 0.052, 12), [0, -0.012, -0.11], [0, PI / 2, 0]); put(P, 'gun', box(0.008, 0.006, 0.03), [0.006, 0.03, 0.0], [0, 0.3, 0]);
  bars(P, 'gunDark', [[-0.05, -0.03], [-0.046, -0.052], [-0.005, -0.056], [0.03, -0.045]], 0.012, 0.004);
  for (const zz of [-0.03, -0.012]) trigger(P, zz, -0.03);
  for (const s of [-1, 1]) { screw(P, s * 0.0252, 0.004, -0.07); screw(P, s * 0.0252, -0.014, -0.03); } // receiver screws
  put(P, 'gun', box(0.012, 0.004, 0.02), [0, -0.035, -0.322]);                      // forend latch
}

function finish(P) {
  const grp = new THREE.Group(); grp.name = P.name; grp.position.copy(P.origin); let tris = 0;
  for (const [k, list] of Object.entries(P.geos)) {
    let g = toCreasedNormals(mergeGeometries(list), P.crease * PI / 180); g.normalizeNormals();
    const p = g.attributes.position, uv = new Float32Array(p.count * 2), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    for (let t = 0; t < p.count; t += 3) { // box projection: the game's tiled metal / fabric textures just need a sane scale
      a.fromBufferAttribute(p, t); b.fromBufferAttribute(p, t + 1); c.fromBufferAttribute(p, t + 2);
      const n = b.clone().sub(a).cross(c.clone().sub(a)); const ax = [Math.abs(n.x), Math.abs(n.y), Math.abs(n.z)]; const m = ax.indexOf(Math.max(...ax));
      const [u, w] = [[1, 2], [0, 2], [0, 1]][m];
      for (let q = 0; q < 3; q++) { uv[(t + q) * 2] = (p.getComponent(t + q, u) + P.origin.getComponent(u)) * 8; uv[(t + q) * 2 + 1] = (p.getComponent(t + q, w) + P.origin.getComponent(w)) * 8; }
    }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); tris += p.count / 3; g = mergeVertices(g, 1e-5);
    const mesh = new THREE.Mesh(g, material(k)); mesh.name = `${P.name}_${k}`; grp.add(mesh);
  }
  return { grp, tris };
}

// ---- v3 detail pass: the small things the eye lands on in first person (seams, index marks, texture, fasteners) ----
const mark = (P, x, y, z, w, h, d, rot = [0, 0, 0]) => put(P, 'bore', box(w, h, d, false), [x, y, z], rot);
function stipple(P, mat, x, y0, z0, n, slope, w = 0.0018) { // stippled / grooved panel on a grip side
  for (const s of [-1, 1]) for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) put(P, mat, box(w, 0.0035, 0.0035, false), [s * x, y0 - i * 0.011, z0 + i * 0.011 * slope + (k - 1) * 0.0065], [0.78, 0, 0]);
}
function grooves(P, y0, y1, z, w, n) { for (let i = 0; i < n; i++) mark(P, 0, y0 + (y1 - y0) * (i + 0.5) / n, z, w, 0.0014, 0.0014); } // butt pad ribs
function rivetRow(P, x, y, z0, z1, n) { for (let i = 0; i < n; i++) for (const s of [-1, 1]) put(P, 'gun', cyl(0.0024, 0.0016, 10), [s * x, y, z0 + (z1 - z0) * i / (n - 1)], [0, PI / 2, 0]); }
function checker(P, x, yc, zc, sz, n) { // wood checkering: two sets of crossing fine grooves on both grip sides
  for (const s of [-1, 1]) for (const a of [0.62, -0.62]) for (let i = 0; i < n; i++) { const o = (i / (n - 1) - 0.5) * sz; mark(P, s * x, yc + o * cos(a), zc + o * sin(a), 0.0008, 0.0007, sz * 0.9, [a, 0, 0]); }
}
const DETAIL = {
  ar(P, M, dmr = false) {
    for (const s of [-1, 1]) mark(P, s * 0.0222, -0.0242, -0.06, 0.0006, 0.0008, 0.24);          // upper / lower receiver seam
    for (let z = 0.054; z > -0.5; z -= 0.02) mark(P, 0.0107, 0.0345, z, 0.0005, 0.0018, 0.0012);   // rail slot index marks
    mark(P, -0.0203, -0.026, 0.037, 0.0006, 0.0018, 0.0018); mark(P, -0.0203, -0.041, 0.022, 0.0006, 0.0018, 0.0018); // selector SAFE / FIRE dots
    stipple(P, 'gunDark', 0.0158, -0.066, 0.05, 4, 0.35);
    for (const s of [-1, 1]) { screw(P, s * 0.0285, 0.003, -0.205, 0.003); screw(P, s * 0.0285, 0.003, -0.19 - (dmr ? 0.31 : 0.29), 0.003); } // handguard screws
    grooves(P, -0.088, 0.012, 0.3598, 0.04, 7);
    put(P, 'gun', box(0.0024, 0.004, 0.006), [0.0236, 0.002, -0.05]);                           // dust cover lock lug
    for (const z of [0.006, 0.02]) pin(P, 'gun', -0.046, z, 0.04, 0.0022);                       // trigger / hammer pins
    if (!dmr) { put(M, 'polymer', box(0.03, 0.004, 0.02), [0, -0.233, -0.122], [0.2, 0, 0]); put(P, 'gun', box(0.004, 0.006, 0.03), [0.0135, 0.05, -0.1]); } // mag floorplate tab, red-dot mount lever
    else for (let i = 0; i < 12; i++) { const a = i * PI / 6; put(P, 'gunDark', box(0.0012, 0.013, 0.0015), [cos(a) * 0.0084, 0.1 + 0.025, -0.1 + sin(a) * 0.0084]); } // turret knurl
  },
  dmr(P, M) { DETAIL.ar(P, M, true); },
  pistol(P) {
    put(P, 'gunDark', box(0.018, 0.016, 0.0012), [0, 0.0025, 0.0166]); put(P, 'bore', cyl(0.0018, 0.0015, 10, 0.0018, false), [0, 0.0005, 0.0175]); // slide plate + firing pin hole
    put(P, 'gun', box(0.004, 0.0015, 0.008), [0, 0.0176, -0.036]);                              // loaded-chamber indicator
    mark(P, 0, -0.0142, -0.078, 0.0304, 0.0006, 0.19);                                          // slide / frame seam
    put(P, 'gun', box(0.004, 0.009, 0.008), [-0.0148, -0.036, -0.004]);                         // mag release
    put(P, 'gunDark', box(0.0015, 0.011, 0.002), [0, -0.041, -0.0262]);                         // trigger safety blade
    for (let i = 0; i < 6; i++) { const y = -0.05 - i * 0.013; mark(P, 0, y, 0.04 + (-0.038 - y) / 0.09 * 0.014 + 0.0004, 0.026, 0.0012, 0.0012); } // backstrap grooves
  },
  smg(P) {
    for (const s of [-1, 1]) mark(P, s * 0.0222, -0.012, -0.07, 0.0006, 0.0008, 0.25);
    for (let z = 0.044; z > -0.3; z -= 0.02) mark(P, 0.0107, 0.0345, z, 0.0005, 0.0018, 0.0012);
    mark(P, -0.0237, -0.009, 0.036, 0.0006, 0.0018, 0.0018); mark(P, -0.0237, -0.022, 0.025, 0.0006, 0.0018, 0.0018);
    stipple(P, 'gunDark', 0.0153, -0.046, 0.04, 4, 0.35);
    for (const s of [-1, 1]) screw(P, s * 0.0235, 0.0, -0.215, 0.0028);
    grooves(P, -0.082, 0.012, 0.2755, 0.046, 7);
    for (const z of [0.002, 0.016]) pin(P, 'gun', -0.026, z, 0.044, 0.0022);
  },
  sg(P) {
    for (const s of [-1, 1]) { screw(P, s * 0.0252, 0.01, 0.02, 0.003); screw(P, s * 0.0252, 0.01, -0.12, 0.003); mark(P, s * 0.0252, -0.034, -0.04, 0.0006, 0.0008, 0.2); }
    stipple(P, 'gunDark', 0.0163, -0.056, 0.06, 4, 0.35);
    grooves(P, -0.105, 0.0, 0.3965, 0.042, 8);
    put(P, 'gun', cyl(0.003, 0.012, 10), [0, -0.04, -0.6], [PI / 2, 0, 0]);                      // sling stud on the mag-tube cap
    put(P, 'gunDark', cyl(0.0022, 0.003, 10), [0.009, 0.052, 0.06], [0, PI / 2, 0]);             // ghost ring windage screw
  },
  lmg(P) {
    rivetRow(P, 0.0302, 0.034, -0.19, 0.1, 9); rivetRow(P, 0.0302, -0.03, -0.12, 0.03, 5);
    stipple(P, 'gunDark', 0.0163, -0.066, 0.05, 4, 0.35);
    grooves(P, -0.088, 0.022, 0.3515, 0.046, 7);
    for (const s of [-1, 1]) screw(P, s * 0.0102, 0.075, -0.25, 0.0024);                         // carry handle screws
    put(P, 'gun', box(0.012, 0.006, 0.012), [0, 0.07, 0.085]);                                  // feed cover latch
  },
  revolver(P) {
    for (let z = -0.1; z > -0.245; z -= 0.02) mark(P, 0, 0.0282, z, 0.008, 0.0012, 0.006);       // vent-rib cuts
    checker(P, 0.0162, -0.075, 0.03, 0.03, 7);
    for (let i = 0; i < 4; i++) mark(P, 0, 0.044 - i * 0.0018, 0.035 - i * 0.002, 0.0084, 0.0006, 0.0012); // hammer spur checkering
  },
  coach(P) {
    checker(P, 0.0232, -0.05, 0.07, 0.04, 8);                                                    // wrist
    for (const s of [-1, 1]) for (let i = 0; i < 12; i++) { const a = i / 11 * PI * 1.6; mark(P, s * 0.0252, 0.001 + sin(a) * 0.011, -0.065 + cos(a) * 0.016, 0.0006, 0.0008, 0.005, [a, 0, 0]); } // engraved scroll
    for (let i = 0; i < 10; i++) for (const s of [-1, 1]) mark(P, s * 0.0232, -0.017, -0.16 - i * 0.017, 0.0007, 0.0012, 0.012, [0.5 * s, 0, 0]); // forend checkering
  },
};
const GUNS = { ar: (P, M) => gAR(P, M),dmr: (P, M) => gAR(P, M, true), pistol: gPistol, smg: gSMG, sg: gSG, lmg: gLMG, revolver: gRevolver, coach: gCoach };
const PIVOT = { ar: [0, -0.08, -0.08], dmr: [0, -0.08, -0.08], smg: [0, -0.07, -0.13], lmg: [0, -0.08, -0.08], sg: [0, -0.022, -0.32] };
fs.mkdirSync(OUT, { recursive: true });
for (const id of process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(GUNS)) {
  let parts;
  { const P = new Part('body'), M = new Part(id === 'sg' ? 'pump' : 'mag', PIVOT[id] || [0, 0, 0]); GUNS[id](P, M); if (DETAIL[id] && !process.env.NO_DETAIL) DETAIL[id](P, M); parts = [P, M].filter((q) => Object.keys(q.geos).length); }
  const scene = new THREE.Scene(); let tris = 0;
  for (const q of parts) { const r = finish(q); scene.add(r.grp); tris += r.tris; }
  const glb = await new GLTFExporter().parseAsync(scene, { binary: true });
  const dst = path.join(OUT, `${id}.glb`); fs.writeFileSync(dst, Buffer.from(glb));
  console.log(`${id}: ${tris} tris, ${(fs.statSync(dst).size / 1024).toFixed(0)} KB, nodes ${parts.map((q) => q.name).join(',')}`);
}
