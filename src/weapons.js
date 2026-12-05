import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { fabricTexture, metalTexture, redDotReticle, gunDetailNormals } from './textures.js';
import { camoFor } from './progression.js';
import { swing, smooth, clamp01 } from './net/revive.js';
// knife swing timing and key poses for the free hand (position, rotation in the view-model's space)
export const MELEE_T = 0.42, MELEE_HIT = 0.11;   // whole swing; when the blade connects (mid-slash)
const MELEE_POSE = {
  hidden: { p: [-0.2, -0.4, -0.24], r: [-0.6, 0.6, 0.4] },      // below the view, where the hand comes from and returns to
  wind: { p: [-0.36, -0.03, -0.25], r: [-0.45, 0.6, 0.95] },    // cocked back, up and to the side (yaw kept low: at 1.25 the forearm swept across the lens and covered half the screen)
  follow: { p: [0.17, -0.18, -0.36], r: [0.05, -1.2, -0.5] },   // across the body after the cut
};
// co-op slap revive: the free hand opens out wide to the left, then whips flat across the frame and drops away
const SLAP_POSE = {
  hidden: { p: [-0.24, -0.42, -0.26], r: [-0.5, 0.5, 0.3] },
  wind: { p: [-0.42, -0.06, -0.3], r: [-0.15, 0.95, 1.35] },     // palm open, cocked out to the side
  hit: { p: [0.16, -0.1, -0.42], r: [0.05, -0.55, 1.2] },       // the flat of the hand through the middle
};
// pick-up-and-slap revive (net/revive.js timeline): reach down for the collar, haul up, then the three slaps
const REVIVE_POSE = {
  grab: { p: [-0.1, -0.31, -0.36], r: [0.55, 0.6, 0.25] },      // reaching forward and down, fingers hooked
  pull: { p: [-0.08, -0.2, -0.37], r: [0.25, 0.55, 0.3] },      // fist in their collar, hauled up to chest height (roll kept low: the forearm stays out of the lens)
};
const _pose = { p: [0, 0, 0], r: [0, 0, 0] };
function poseLerp(a, b, e, o) { for (let i = 0; i < 3; i++) { o.p[i] = a.p[i] + (b.p[i] - a.p[i]) * e; o.r[i] = a.r[i] + (b.r[i] - a.r[i]) * e; } return o; }
const lerp = (a, b, t) => a + (b - a) * t;
const easeOutCubic = (t) => 1 - (1 - t) ** 3;
const easeInOutCubic = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const easeInOutQuint = (t) => (t < 0.5 ? 16 * t ** 5 : 1 - (-2 * t + 2) ** 5 / 2);
// weapon finish from progression (CAMOS): the part's own material, tinted toward the finish colour
function finishMat(b, f) {
  const m = b.clone(); m.color.lerp(new THREE.Color(f.tint), f.mix);
  if (m.roughness !== undefined) m.roughness = THREE.MathUtils.lerp(b.roughness, f.rough, 0.7); if (m.metalness !== undefined) m.metalness = THREE.MathUtils.lerp(b.metalness, f.metal, 0.7);
  if (f.glow && m.emissive) { m.emissive.set(f.glow); m.emissiveIntensity = f.glowI; }
  return m;
}

export const WEAPONS = {
  ar: { id: 'ar', name: 'ASSAULT RIFLE', mag: 30, reserve: 210, maxReserve: 300, interval: 0.085, dmg: 22, head: 2.0, pellets: 1, hip: 0.016, ads: 0.0015, recoil: 0.011, yaw: 0.004, reload: 1.85, auto: true, kick: 0.035, sound: 'ar_shot', adsFov: 0.68 },
  sg: { id: 'sg', name: 'COMBAT SHOTGUN', mag: 8, reserve: 40, maxReserve: 64, interval: 0.24, dmg: 12, head: 1.5, pellets: 10, hip: 0.055, ads: 0.04, recoil: 0.045, yaw: 0.01, reload: 0.36, shellReload: true, auto: true, kick: 0.09, sound: 'sg_shot', adsFov: 0.82 },
  rl: { id: 'rl', name: 'ROCKET LAUNCHER', mag: 3, reserve: 9, maxReserve: 15, interval: 0.72, dmg: 110, splash: 150, radius: 6.5, head: 1, pellets: 1, hip: 0.004, ads: 0.001, recoil: 0.06, yaw: 0.01, reload: 2.3, auto: false, kick: 0.16, sound: 'rl_shot', projectile: true, adsFov: 0.8 },
};
// Zombies-mode arsenal (all original names). Upgrades come from the Reforge Press.
Object.assign(WEAPONS, {
  pistol: { id: 'pistol', name: 'SIDEARM', mag: 8, reserve: 80, maxReserve: 80, interval: 0.13, dmg: 40, head: 2.5, pellets: 1, hip: 0.012, ads: 0.002, recoil: 0.018, yaw: 0.005, reload: 1.3, auto: false, kick: 0.05, sound: 'pistol_shot', adsFov: 0.85, cost: 0 },
  smg: { id: 'smg', name: 'SMG-9', mag: 32, reserve: 192, maxReserve: 192, interval: 0.062, dmg: 24, head: 2.0, pellets: 1, hip: 0.02, ads: 0.004, recoil: 0.008, yaw: 0.005, reload: 1.6, auto: true, kick: 0.025, sound: 'smg_shot', adsFov: 0.8, cost: 1000 },
  lmg: { id: 'lmg', name: 'LMG-80', mag: 75, reserve: 375, maxReserve: 375, interval: 0.075, dmg: 38, head: 2.0, pellets: 1, hip: 0.03, ads: 0.004, recoil: 0.012, yaw: 0.006, reload: 3.4, auto: true, kick: 0.04, sound: 'lmg_shot', adsFov: 0.7, cost: 1750 },
  tide: { id: 'tide', name: 'TIDECALLER', mag: 6, reserve: 36, maxReserve: 36, interval: 0.5, dmg: 1200, head: 1, pellets: 1, hip: 0.002, ads: 0.001, recoil: 0.03, yaw: 0.01, reload: 2.6, auto: false, kick: 0.09, sound: 'zap', adsFov: 0.85, chain: 5, wonder: true },
  // Spudbuster: a junkyard pipe cannon that lobs potatoes which burst on impact. Upgraded, each spud splits into a cluster.
  // Siren Can: tactical, not a gun. Comes three to a crate pull; thrown with T / D-pad down.
  // Hornet: a full-auto machine pistol (original design and name): extended magazine, ported compensator, a buzzing rate of fire.
  hornet: { id: 'hornet', name: 'HORNET', mag: 24, reserve: 168, maxReserve: 168, interval: 0.055, dmg: 27, head: 2.2, pellets: 1, hip: 0.024, ads: 0.005, recoil: 0.0105, yaw: 0.008, reload: 1.5, auto: true, kick: 0.03, sound: 'pistol_shot', rate: 1.15, adsFov: 0.85, cost: 1100 },
  // Soggy Steve: the crate's joke pull. A fish. Takes a weapon slot, never runs out, and does nothing at all.
  fish: { id: 'fish', name: 'SOGGY STEVE', joke: true, mag: 1, reserve: 0, maxReserve: 0, interval: 0.55, dmg: 0, head: 1, pellets: 0, hip: 0, ads: 0, recoil: 0, yaw: 0, reload: 1, auto: false, kick: 0, adsFov: 1 },
  siren: { id: 'siren', name: 'SIREN CANS ×3', tactical: true, mag: 0, reserve: 0, maxReserve: 0, interval: 1, dmg: 0, head: 1, pellets: 0, hip: 0, ads: 0, recoil: 0, yaw: 0, reload: 1, auto: false, kick: 0, adsFov: 1 },
  spud: { id: 'spud', name: 'SPUDBUSTER', mag: 4, reserve: 32, maxReserve: 32, interval: 0.55, dmg: 600, splash: 900, radius: 5.5, head: 1, pellets: 1, hip: 0.004, ads: 0.002, recoil: 0.05, yaw: 0.012, reload: 2.2, auto: false, kick: 0.14, sound: 'rl_shot', potato: true, projectile: true, adsFov: 0.85, wonder: true },
  revolver: { id: 'revolver', name: 'IRONWOOD .44', mag: 6, reserve: 48, maxReserve: 48, interval: 0.28, dmg: 110, head: 3, pellets: 1, hip: 0.014, ads: 0.002, recoil: 0.05, yaw: 0.01, reload: 2.0, auto: false, kick: 0.09, sound: 'revolver_shot', rate: 0.7, adsFov: 0.8, cost: 0 },
  dmr: { id: 'dmr', name: 'LONGSHOT DMR', mag: 15, reserve: 90, maxReserve: 90, interval: 0.2, dmg: 120, head: 2.5, pellets: 1, hip: 0.02, ads: 0.0008, recoil: 0.03, yaw: 0.006, reload: 2.2, auto: false, kick: 0.06, sound: 'dmr_shot', rate: 0.78, adsFov: 0.5, pierce: 2, cost: 0 },
  coach: { id: 'coach', name: 'COACH GUN', mag: 2, reserve: 40, maxReserve: 40, interval: 0.18, dmg: 24, head: 1.5, pellets: 12, hip: 0.07, ads: 0.05, recoil: 0.08, yaw: 0.015, reload: 2.0, auto: false, kick: 0.14, sound: 'sg_shot', rate: 0.85, adsFov: 0.85, cost: 0 },
  // Hailstorm: a .50 anti-materiel rifle with a bolted-on auto switch: full-auto, and every round punches through a line of Drowned
  // Nova-9: a sleek energy pistol. Fast plasma bolts that burst in a small green blast (pink once reforged).
  ray: { id: 'ray', name: 'NOVA-9 ARC CASTER', mag: 20, reserve: 160, maxReserve: 160, interval: 0.22, dmg: 1000, splash: 320, radius: 2.8, head: 1, pellets: 1, hip: 0.006, ads: 0.002, recoil: 0.02, yaw: 0.006, reload: 2.4, auto: false, kick: 0.06, sound: 'zap', rate: 1.35, projectile: true, ray: true, energy: '#4ab8ff', adsFov: 0.85, wonder: true },
  fifty: { id: 'fifty', name: 'HAILSTORM .50', mag: 10, reserve: 80, maxReserve: 80, interval: 0.14, dmg: 700, head: 2, pellets: 1, hip: 0.02, ads: 0.003, recoil: 0.03, yaw: 0.02, reload: 2.8, auto: true, kick: 0.12, sound: 'sg_shot', rate: 0.6, adsFov: 0.45, pierce: 4, wonder: true },
});
WEAPONS.ar.cost = 1200; WEAPONS.sg.cost = 1500; WEAPONS.rl.cost = 0;
export const UPGRADES = {
  hornet: { name: 'MURDER HORNET', dmg: 2.2, mag: 1.5, reserve: 1.6 },
  pistol: { name: 'GRAVEKEEPER', dmg: 3, mag: 2, reserve: 2, auto: true },
  smg: { name: 'BILGE RAT', dmg: 2.5, mag: 1.5, reserve: 1.5 },
  ar: { name: 'STORMFRONT', dmg: 2.5, mag: 1.67, reserve: 1.6 },
  sg: { name: 'HULL RIPPER', dmg: 2.5, mag: 1.5, reserve: 1.5 },
  lmg: { name: 'DEADWEIGHT', dmg: 2.4, mag: 1.33, reserve: 1.4 },
  rl: { name: 'DEPTH CHARGE', dmg: 2.5, mag: 2, reserve: 2 },
  tide: { name: 'MAELSTROM', dmg: 2, mag: 1.5, reserve: 1.5, chain: 10 },
  spud: { name: 'MASH MORTAR', dmg: 2, mag: 1.5, reserve: 1.5, cluster: 3 },
  revolver: { name: "DEAD MAN'S HAND", dmg: 2.5, mag: 1.34, reserve: 1.5 },
  dmr: { name: 'LIGHTHOUSE', dmg: 2.5, mag: 1.34, reserve: 1.5, pierce: 4 },
  coach: { name: 'TWIN TIDES', dmg: 2.5, mag: 2, reserve: 1.5 },
  fifty: { name: 'WHITEOUT', dmg: 2, mag: 2, reserve: 1.5, pierce: 8 },
  ray: { name: 'SUPERNOVA-X', dmg: 2, mag: 2, reserve: 1.5, radius: 1.3, energy: '#ffb43a' },
};
// Tide Charges: a reforged gun's elemental mod; each hit has a chance to trigger it (handled in Zombie.applyCharge)
export const CHARGES = {
  shock: { name: 'SHOCK', color: '#6fe0ff', chance: 0.2, desc: 'Hits arc lightning into nearby Drowned' },
  ember: { name: 'EMBER', color: '#ff7a1a', chance: 0.25, desc: 'Hits set the Drowned burning' },
  undertow: { name: 'UNDERTOW', color: '#3a8ef0', chance: 0.3, desc: 'Hits drag the Drowned down to a crawl' },
};
export function rollCharge(not) { const k = Object.keys(CHARGES).filter((c) => c !== not); return k[Math.floor(Math.random() * k.length)]; }
export function weaponStats(id, up) {
  const w = WEAPONS[id]; if (!up) return w; const u = UPGRADES[id];
  return { ...w, name: u.name, dmg: w.dmg * u.dmg, splash: w.splash ? w.splash * u.dmg : undefined, mag: Math.round(w.mag * u.mag), maxReserve: Math.round(w.maxReserve * u.reserve), reserve: Math.round(w.reserve * u.reserve), auto: u.auto ?? w.auto, chain: u.chain ?? w.chain, cluster: u.cluster ?? w.cluster, pierce: u.pierce ?? w.pierce, energy: u.energy ?? w.energy, radius: w.radius && w.radius * (u.radius || 1), up: true, interval: w.interval * 0.9 };
}
export const ORDER = ['ar', 'sg', 'rl'];
export const CRATE_POOL = ['smg', 'ar', 'sg', 'lmg', 'rl', 'tide', 'spud', 'fifty', 'ray', 'siren', 'revolver', 'dmr', 'coach', 'revolver', 'dmr', 'coach', 'smg', 'lmg', 'ar', 'sg', 'siren', 'fish', 'hornet', 'hornet'];

const gc = new Map();
const rb = (w, h, d, r = 0.004) => { const k = `${w},${h},${d},${r}`; if (!gc.has(k)) gc.set(k, new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2 - 1e-4, h / 2 - 1e-4, d / 2 - 1e-4))); return gc.get(k); };
const cy = (a, b, h, s = 16, open = false) => new THREE.CylinderGeometry(a, b, h, s, 1, open);
function P(parent, geo, mat, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0) { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.set(rx, ry, rz); parent.add(m); return m; }

let VM;
const weave = (seed) => { const t = fabricTexture(seed, [255, 255, 255]); t.repeat.set(1, 1); return t; }; // arms.glb UVs carry the tiling
function vmMats() {
  if (VM) return VM;
  VM = {
    // coated finishes: a clear lacquer layer gives crisp edge highlights over the brushed base (viewmodel is tiny, cost is negligible)
    gun: new THREE.MeshPhysicalMaterial({ color: '#2a2b2d', map: metalTexture(51, [210, 210, 210]), roughness: 0.38, metalness: 0.8, envMapIntensity: 0.75, clearcoat: 0.6, clearcoatRoughness: 0.22 }),
    gunDark: new THREE.MeshPhysicalMaterial({ color: '#141516', roughness: 0.45, metalness: 0.65, envMapIntensity: 0.7, clearcoat: 0.4, clearcoatRoughness: 0.3 }),
    polymer: new THREE.MeshPhysicalMaterial({ color: '#3b3529', roughness: 0.68, metalness: 0.05, clearcoat: 0.15, clearcoatRoughness: 0.5 }),
    fde: new THREE.MeshPhysicalMaterial({ color: '#8a7656', roughness: 0.62, metalness: 0.1, clearcoat: 0.15, clearcoatRoughness: 0.5 }),
    sleeve: new THREE.MeshStandardMaterial({ map: fabricTexture(4, [120, 124, 96]), roughness: 0.95 }),
    glove: new THREE.MeshStandardMaterial({ color: '#c9b08a', roughness: 0.8, map: fabricTexture(11, [200, 180, 150]) }),
    knuckle: new THREE.MeshStandardMaterial({ color: '#3a3128', roughness: 0.6 }),
    watch: new THREE.MeshStandardMaterial({ color: '#0e0e0e', roughness: 0.3, metalness: 0.4 }),
    // modelled arms (arms.glb): region colours are baked into vertex colours, the white weave only adds texture
    armGlove: new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.78, map: weave(23) }),
    armSleeve: new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, map: weave(4) }),
    lens: new THREE.MeshStandardMaterial({ color: '#8fb0a8', transparent: true, opacity: 0.16, roughness: 0.02, metalness: 0.9, envMapIntensity: 0.5, depthWrite: false }),
    dot: new THREE.MeshBasicMaterial({ map: redDotReticle(), transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, toneMapped: false }),
    tritium: new THREE.MeshStandardMaterial({ color: '#203010', emissive: '#7cff5a', emissiveIntensity: 0.5 }),
    orange: new THREE.MeshStandardMaterial({ color: '#c95a1a', roughness: 0.6 }),
    rocketTube: new THREE.MeshStandardMaterial({ color: '#4a5038', roughness: 0.7, map: metalTexture(61, [200, 200, 190]) }),
    warhead: new THREE.MeshStandardMaterial({ color: '#4c4a3e', roughness: 0.5, metalness: 0.5 }),
    blade: new THREE.MeshStandardMaterial({ color: '#9a9a9a', roughness: 0.25, metalness: 0.95, envMapIntensity: 0.6 }),
    brass: new THREE.MeshStandardMaterial({ color: '#b8893a', roughness: 0.3, metalness: 0.9 }),
    shell: new THREE.MeshStandardMaterial({ color: '#8a1e18', roughness: 0.5 }),
    // the Blender-modelled weapons (tools/blender/model_weapons.py): moulded rubber and stencil paint
    rubber: new THREE.MeshStandardMaterial({ color: '#1b1a19', roughness: 0.86, metalness: 0 }),
    decalY: new THREE.MeshStandardMaterial({ color: '#c9a227', roughness: 0.6, metalness: 0 }),
    decalW: new THREE.MeshStandardMaterial({ color: '#d6d0be', roughness: 0.62, metalness: 0 }),
  };
  // painted finishes chip to bare metal where the baked map's alpha says so (gunMat)
  VM.rocketTube.userData.bare = '#5f5e59'; VM.warhead.userData.bare = '#64625c'; VM.orange.userData.bare = '#6a6864';
  // fine surface detail (tiling normal maps on the box-projected UVs): brushed metal, polymer stippling, grain
  const dn = gunDetailNormals();
  VM.gun.normalMap = dn.brushed; VM.gun.normalScale.set(0.35, 0.35);
  VM.gunDark.normalMap = dn.brushed; VM.gunDark.normalScale.set(0.22, 0.22);
  VM.polymer.normalMap = dn.stipple; VM.polymer.normalScale.set(0.38, 0.38);
  VM.fde.normalMap = dn.grain; VM.fde.normalScale.set(0.35, 0.35);
  for (const k in VM) VM[k].userData.key = k;   // per-gun copies (baked maps) keep the key, so camo / finish swaps find them
  return VM;
}

// gloved hand with articulated finger segments (grip pose)
function hand(m, left) {
  const g = new THREE.Group(); const s = left ? -1 : 1;
  P(g, rb(0.075, 0.03, 0.09, 0.012), m.glove, 0, 0, 0);
  P(g, rb(0.07, 0.008, 0.05, 0.003), m.knuckle, 0, 0.018, 0.0);
  for (let i = 0; i < 4; i++) {
    const f = new THREE.Group(); f.position.set(-0.026 + i * 0.017, -0.004, -0.045); g.add(f);
    P(f, rb(0.016, 0.017, 0.035, 0.006), m.glove, 0, 0, -0.016);
    const f2 = new THREE.Group(); f2.position.set(0, 0, -0.032); f2.rotation.x = -1.2; f.add(f2);
    P(f2, rb(0.015, 0.016, 0.03, 0.006), m.glove, 0, 0, -0.013);
    f.rotation.x = -0.5;
  }
  const th = new THREE.Group(); th.position.set(s * -0.04, -0.005, -0.01); th.rotation.set(-0.3, s * 0.6, 0); g.add(th);
  P(th, rb(0.018, 0.018, 0.05, 0.007), m.glove, 0, 0, -0.022);
  return g;
}
const POSE_OF = { rl: 'ar', tide: 'ar', fifty: 'lmg', spud: 'ar', ray: 'pistol', fish: 'pistol', hornet: 'pistol' }; // procedural guns borrow a modelled gun's hands
function showPose(a, key) { const p = a.userData.poses; if (p) for (const k in p) p[k].visible = k === key; }
function arm(m, left) {
  const g = new THREE.Group(); const side = left ? 'l' : 'r';
  const sleeve = GLB.arms?.getObjectByName('sleeve_' + side);
  if (sleeve) { // arms.glb: shared sleeve + one hand mesh posed onto each gun (hand_<side>_<pose>), shown by showPose()
    g.add(useMats(sleeve.clone(), m)); g.userData.poses = {};
    GLB.arms.traverse((o) => { if (o.isMesh && o.name.startsWith(`hand_${side}_`)) { const h = useMats(o.clone(), m); h.visible = false; g.add(h); g.userData.poses[o.name.slice(7)] = h; } });
    return g;
  }
  P(g, cy(0.034, 0.042, 0.3, 14), m.sleeve, 0, 0, 0.15, Math.PI / 2); // forearm sleeve (extends back toward camera)
  P(g, cy(0.043, 0.043, 0.05, 14), m.sleeve, 0, 0, 0.29, Math.PI / 2); // cuff bunching
  P(g, cy(0.031, 0.031, 0.05, 14), m.glove, 0, 0, 0.02, Math.PI / 2); // glove cuff
  if (left) P(g, rb(0.036, 0.014, 0.04, 0.004), m.watch, 0, 0.033, 0.07);
  const h = hand(m, left); h.position.set(0, 0, -0.04); g.add(h); g.userData.hand = h;
  return g;
}

function buildAR(m) {
  const g = new THREE.Group();
  P(g, rb(0.045, 0.07, 0.24, 0.006), m.gun, 0, 0.0, -0.06);                 // upper receiver
  P(g, rb(0.043, 0.05, 0.2, 0.006), m.gun, 0, -0.05, -0.04);                // lower receiver
  P(g, rb(0.052, 0.058, 0.3, 0.008), m.gunDark, 0, 0.005, -0.33);            // handguard
  for (let i = 0; i < 6; i++) for (const s of [-1, 1]) P(g, rb(0.002, 0.012, 0.03, 0.001), m.gun, s * 0.0265, 0.0, -0.22 - i * 0.042); // M-LOK slots
  P(g, cy(0.009, 0.009, 0.2, 10), m.gunDark, 0, 0.005, -0.56, Math.PI / 2);   // barrel
  P(g, cy(0.014, 0.014, 0.055, 10), m.gun, 0, 0.005, -0.67, Math.PI / 2);   // muzzle brake
  P(g, rb(0.016, 0.01, 0.4, 0.002), m.gunDark, 0, 0.038, -0.18);            // top rail
  for (let i = 0; i < 16; i++) P(g, rb(0.018, 0.004, 0.012, 0.001), m.gun, 0, 0.044, -0.0 - i * 0.024);
  const mag = new THREE.Group(); mag.position.set(0, -0.08, -0.08); g.add(mag);
  P(mag, rb(0.03, 0.15, 0.065, 0.005), m.polymer, 0, -0.05, 0, 0.18);
  P(mag, rb(0.032, 0.014, 0.07, 0.004), m.polymer, 0, -0.128, -0.014, 0.18);
  P(g, rb(0.03, 0.1, 0.045, 0.008), m.polymer, 0, -0.1, 0.06, -0.3);         // pistol grip
  P(g, rb(0.01, 0.012, 0.04, 0.003), m.gunDark, 0, -0.06, 0.0);               // trigger guard
  P(g, rb(0.035, 0.04, 0.05, 0.006), m.gunDark, 0, -0.01, 0.1);               // buffer tube start
  P(g, cy(0.016, 0.016, 0.14, 10), m.gunDark, 0, -0.01, 0.18, Math.PI / 2);
  P(g, rb(0.04, 0.085, 0.16, 0.01), m.polymer, 0, -0.03, 0.26);              // stock
  P(g, rb(0.03, 0.03, 0.06, 0.006), m.polymer, 0, -0.06, -0.33);              // angled foregrip
  P(g, rb(0.012, 0.03, 0.008, 0.002), m.gun, 0, 0.03, 0.05);                  // charging handle
  // Red-dot optic: real tube housing, lens and reticle on the sight axis
  const optic = new THREE.Group(); optic.position.set(0, 0.0, -0.1); g.add(optic);
  const SH = 0.088; // optical axis height above origin
  P(optic, rb(0.03, 0.02, 0.06, 0.004), m.gunDark, 0, 0.055, 0);              // mount
  const tube = P(optic, cy(0.024, 0.024, 0.075, 24, true), m.gunDark, 0, SH, 0, Math.PI / 2); tube.material = m.gunDark.clone(); tube.material.side = THREE.DoubleSide;
  P(optic, new THREE.TorusGeometry(0.024, 0.004, 8, 24), m.gunDark, 0, SH, -0.038);
  P(optic, new THREE.TorusGeometry(0.024, 0.004, 8, 24), m.gunDark, 0, SH, 0.038);
  P(optic, rb(0.014, 0.012, 0.02, 0.003), m.gunDark, 0.026, SH, 0.0);          // brightness turret
  P(optic, rb(0.012, 0.014, 0.02, 0.003), m.gunDark, 0, SH + 0.027, 0.0);      // windage turret
  P(optic, new THREE.CircleGeometry(0.022, 24), m.lens, 0, SH, -0.03);
  const dot = P(optic, new THREE.PlaneGeometry(0.045, 0.045), m.dot, 0, SH, -0.031); dot.renderOrder = 10;
  g.userData = { mag, sight: new THREE.Vector3(0, SH, -0.1), muzzle: new THREE.Vector3(0, 0.005, -0.71), eject: new THREE.Vector3(0.03, 0.02, -0.05), dot, adsZ: -0.2 };
  return g;
}
function buildSG(m) {
  const g = new THREE.Group();
  P(g, rb(0.05, 0.075, 0.26, 0.008), m.gun, 0, 0, -0.04);                    // receiver
  P(g, cy(0.013, 0.013, 0.48, 12), m.gunDark, 0, 0.018, -0.42, Math.PI / 2);  // barrel
  P(g, cy(0.014, 0.014, 0.42, 12), m.gun, 0, -0.022, -0.38, Math.PI / 2);    // mag tube
  const pump = new THREE.Group(); pump.position.set(0, -0.022, -0.32); g.add(pump);
  P(pump, rb(0.052, 0.05, 0.16, 0.012), m.polymer, 0, 0, 0);
  for (let i = 0; i < 5; i++) P(pump, rb(0.054, 0.004, 0.006, 0.001), m.gunDark, 0, -0.012 + 0.006 * (i % 2), -0.06 + i * 0.03);
  P(g, rb(0.032, 0.11, 0.05, 0.01), m.polymer, 0, -0.09, 0.07, -0.35);
  P(g, rb(0.045, 0.09, 0.22, 0.012), m.polymer, 0, -0.04, 0.24, 0.08);
  P(g, rb(0.01, 0.012, 0.045, 0.003), m.gunDark, 0, -0.055, 0.02);
  // shell side-saddle
  for (let i = 0; i < 4; i++) P(g, cy(0.01, 0.01, 0.06, 8), m.shell, 0.03, -0.0, -0.06 + i * 0.024);
  // Iron sights: ghost-ring rear aperture + front post with tritium bead, on one axis
  const SH = 0.062;
  const rear = new THREE.Group(); rear.position.set(0, 0, 0.06); g.add(rear);
  P(rear, rb(0.04, 0.012, 0.02, 0.003), m.gunDark, 0, 0.042, 0);
  for (const s of [-1, 1]) P(rear, rb(0.006, 0.03, 0.012, 0.002), m.gunDark, s * 0.016, SH - 0.004, 0);
  P(rear, new THREE.TorusGeometry(0.0085, 0.0028, 8, 20), m.gunDark, 0, SH, 0);
  const front = new THREE.Group(); front.position.set(0, 0, -0.64); g.add(front);
  P(front, rb(0.016, 0.022, 0.025, 0.003), m.gunDark, 0, 0.034, 0);
  P(front, rb(0.004, 0.024, 0.006, 0.001), m.gunDark, 0, SH - 0.01, 0);
  P(front, new THREE.SphereGeometry(0.0028, 8, 6), m.tritium, 0, SH + 0.002, 0.001);
  g.userData = { pump, sight: new THREE.Vector3(0, SH, 0.06), muzzle: new THREE.Vector3(0, 0.018, -0.67), eject: new THREE.Vector3(0.03, 0.02, -0.05), adsZ: -0.26 };
  return g;
}
function buildRL(m) {
  const g = new THREE.Group();
  P(g, cy(0.055, 0.055, 0.95, 20), m.rocketTube, 0, 0.04, -0.2, Math.PI / 2);
  P(g, cy(0.062, 0.062, 0.06, 20), m.gunDark, 0, 0.04, -0.66, Math.PI / 2);
  P(g, cy(0.068, 0.058, 0.1, 20), m.gunDark, 0, 0.04, 0.3, Math.PI / 2);
  P(g, rb(0.035, 0.1, 0.05, 0.01), m.polymer, 0, -0.06, 0.02, -0.3);
  P(g, rb(0.035, 0.09, 0.045, 0.01), m.polymer, 0, -0.06, -0.3, 0.1);
  const sight = new THREE.Group(); sight.position.set(-0.075, 0.07, -0.18); g.add(sight);
  P(sight, rb(0.04, 0.05, 0.11, 0.006), m.gunDark);
  P(sight, new THREE.CircleGeometry(0.014, 16), m.lens, 0, 0.0, -0.056);
  const war = new THREE.Group(); war.position.set(0, 0.04, -0.7); g.add(war);
  P(war, new THREE.ConeGeometry(0.045, 0.16, 16), m.warhead, 0, 0, -0.07, -Math.PI / 2);
  P(war, cy(0.006, 0.006, 0.04, 6), m.orange, 0, 0, -0.16, Math.PI / 2);
  g.userData = { warhead: war, sight: new THREE.Vector3(-0.075, 0.07, -0.18), muzzle: new THREE.Vector3(0, 0.04, -0.72), adsZ: -0.24 };
  return g;
}
function buildKnife(m) {
  const g = new THREE.Group();
  P(g, rb(0.022, 0.03, 0.11, 0.008), m.polymer, 0, 0, 0.0);
  P(g, rb(0.05, 0.012, 0.01, 0.002), m.gunDark, 0, 0, -0.06);
  const blade = new THREE.Shape(); blade.moveTo(0, 0); blade.lineTo(0.17, 0.004); blade.quadraticCurveTo(0.2, 0.0, 0.17, -0.02); blade.lineTo(0, -0.026); blade.lineTo(0, 0);
  const bg = new THREE.ExtrudeGeometry(blade, { depth: 0.003, bevelEnabled: true, bevelSize: 0.002, bevelThickness: 0.001, bevelSegments: 1 });
  const b = P(g, bg, m.blade, 0, 0.012, -0.06, 0, Math.PI / 2, -Math.PI / 2); return g;
}
function buildGrenade(m) {
  const g = new THREE.Group(); P(g, new THREE.SphereGeometry(0.035, 14, 10), m.rocketTube, 0, 0, 0); P(g, cy(0.012, 0.014, 0.03, 8), m.gunDark, 0, 0.04, 0); P(g, rb(0.01, 0.05, 0.012, 0.002), m.gunDark, 0.014, 0.03, 0, 0, 0, -0.2);
  P(g, new THREE.TorusGeometry(0.01, 0.002, 6, 12), m.gun, -0.016, 0.052, 0); return g;
}
export function grenadeMesh() { const g = GLB.nade ? useMats(GLB.nade.clone(), vmMats(), 'nade') : buildGrenade(vmMats()); g.traverse((o) => { if (o.isMesh) o.castShadow = true; }); return g; }
// one thrown Siren Can (the modelled can, scaled to the throw size), or null when the model is missing
export function sirenMesh() {
  if (!GLB.siren) return null; const m = vmMats(); if (!m.tin) buildSirenCans(m);
  const g = useMats(GLB.siren.clone(), m, 'siren'); g.scale.setScalar(1.55);
  const lamp = g.getObjectByName('lamp'); let mesh = null; lamp?.traverse((o) => { if (!mesh && o.isMesh) mesh = o; });
  if (mesh) { mesh.material = mesh.material.clone(); g.userData.lamp = mesh; }   // its own material: each can blinks on its own
  g.traverse((o) => { if (o.isMesh) o.castShadow = true; }); return g;
}
export function rocketMesh() {
  const m = vmMats(); const g = new THREE.Group();
  const w = GLB.rl?.getObjectByName('warhead');
  if (w) { // the launcher's modelled warhead on a motor tube with flip-out fins
    const h = useMats(w.clone(), m, 'rl'); h.position.set(0, 0, -0.26); g.add(h);   // the warhead's base (0.08 behind its pivot) seats on the motor's front end
    P(g, cy(0.04, 0.04, 0.42, 16), m.warhead, 0, 0, 0.0, Math.PI / 2); P(g, cy(0.03, 0.036, 0.06, 16), m.gunDark, 0, 0, 0.24, Math.PI / 2);
    for (let i = 0; i < 4; i++) P(g, rb(0.003, 0.07, 0.11, 0.001), m.gunDark, Math.cos(i * Math.PI / 2 + Math.PI / 4) * 0.06, Math.sin(i * Math.PI / 2 + Math.PI / 4) * 0.06, 0.2, 0, 0, i * Math.PI / 2 + Math.PI / 4 + Math.PI / 2);
    g.traverse((o) => { if (o.isMesh) o.castShadow = true; }); return g;
  }
  P(g, cy(0.045, 0.045, 0.5, 12), m.warhead, 0, 0, 0, Math.PI / 2); P(g, new THREE.ConeGeometry(0.045, 0.18, 12), m.warhead, 0, 0, -0.34, -Math.PI / 2);
  for (let i = 0; i < 4; i++) P(g, rb(0.003, 0.08, 0.1, 0.001), m.gunDark, 0, 0, 0.22, 0, 0, i * Math.PI / 2).position.set(Math.cos(i * Math.PI / 2) * 0.05, Math.sin(i * Math.PI / 2) * 0.05, 0.22);
  return g;
}

function buildPistol(m) {
  const g = new THREE.Group();
  P(g, rb(0.032, 0.035, 0.19, 0.006), m.gun, 0, 0.0, -0.08);
  for (let i = 0; i < 6; i++) P(g, rb(0.033, 0.02, 0.003, 0.001), m.gunDark, 0, 0.004, -0.04 + i * 0.006);
  P(g, rb(0.03, 0.025, 0.17, 0.005), m.polymer, 0, -0.03, -0.075);
  P(g, rb(0.03, 0.1, 0.045, 0.01), m.polymer, 0, -0.085, 0.0, -0.22);
  P(g, cy(0.007, 0.007, 0.02, 8), m.gunDark, 0, 0.0, -0.18, Math.PI / 2);
  const SH = 0.03;
  for (const s2 of [-1, 1]) P(g, rb(0.006, 0.01, 0.008, 0.001), m.gunDark, s2 * 0.008, SH - 0.005, 0.0);
  P(g, rb(0.004, 0.012, 0.006, 0.001), m.gunDark, 0, SH - 0.005, -0.17);
  P(g, new THREE.SphereGeometry(0.002, 6, 4), m.tritium, 0, SH, -0.17);
  P(g, new THREE.TorusGeometry(0.018, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.045, -0.035, 0, Math.PI / 2, Math.PI); // trigger guard
  P(g, rb(0.005, 0.016, 0.006, 0.002), m.gunDark, 0, -0.05, -0.03, 0.3);           // trigger
  P(g, rb(0.012, 0.012, 0.04, 0.002), m.gunDark, 0.017, 0.006, -0.06);             // ejection port
  P(g, rb(0.012, 0.016, 0.01, 0.002), m.gunDark, 0, 0.02, 0.018, 0.5);             // hammer
  P(g, rb(0.026, 0.008, 0.07, 0.002), m.gunDark, 0, -0.045, -0.12);                // accessory rail
  P(g, rb(0.034, 0.012, 0.05, 0.004), m.gunDark, 0, -0.13, 0.024, -0.22);          // mag baseplate
  for (const s2 of [-1, 1]) for (let i = 0; i < 4; i++) P(g, rb(0.002, 0.008, 0.03, 0.001), m.gunDark, s2 * 0.016, -0.06 - i * 0.016, 0.004 + i * 0.004, -0.22); // grip stippling
  P(g, cy(0.003, 0.003, 0.034, 6), m.gun, 0.016, -0.02, -0.02, 0, 0, Math.PI / 2); // slide stop
  g.userData = { sight: new THREE.Vector3(0, SH, 0.0), muzzle: new THREE.Vector3(0, 0.0, -0.2), eject: new THREE.Vector3(0.02, 0.01, -0.06), adsZ: -0.28 };
  return g;
}
function buildSMG(m) {
  const g = new THREE.Group();
  P(g, rb(0.045, 0.065, 0.26, 0.008), m.gun, 0, 0, -0.08);
  P(g, rb(0.046, 0.045, 0.14, 0.008), m.gunDark, 0, 0, -0.27);
  P(g, cy(0.01, 0.01, 0.1, 10), m.gunDark, 0, 0.005, -0.38, Math.PI / 2);
  P(g, cy(0.018, 0.018, 0.08, 12), m.gunDark, 0, 0.005, -0.44, Math.PI / 2);
  const mag = new THREE.Group(); mag.position.set(0, -0.07, -0.13); g.add(mag); P(mag, rb(0.025, 0.17, 0.04, 0.004), m.gunDark, 0, -0.06, 0, 0.1);
  P(g, rb(0.03, 0.09, 0.04, 0.008), m.polymer, 0, -0.08, 0.04, -0.3);
  for (const s2 of [-1, 1]) P(g, rb(0.006, 0.05, 0.2, 0.002), m.gunDark, s2 * 0.02, -0.02, 0.15);
  P(g, rb(0.045, 0.07, 0.02, 0.004), m.polymer, 0, -0.03, 0.26);
  const SH = 0.055;
  P(g, rb(0.03, 0.02, 0.02, 0.003), m.gunDark, 0, 0.042, 0.02); P(g, new THREE.TorusGeometry(0.008, 0.0025, 8, 16), m.gunDark, 0, SH, 0.02);
  P(g, rb(0.004, 0.022, 0.006, 0.001), m.gunDark, 0, SH - 0.008, -0.33); P(g, new THREE.SphereGeometry(0.0025, 6, 4), m.tritium, 0, SH + 0.003, -0.33);
  P(g, new THREE.TorusGeometry(0.022, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.05, 0.0, 0, Math.PI / 2, Math.PI); // trigger guard
  P(g, rb(0.005, 0.018, 0.006, 0.002), m.gunDark, 0, -0.05, 0.005, 0.3);              // trigger
  P(g, rb(0.03, 0.03, 0.06, 0.004), m.gunDark, 0, -0.048, -0.13);                      // magwell
  P(g, rb(0.014, 0.018, 0.06, 0.002), m.gunDark, 0.023, 0.012, -0.05);                 // ejection port
  P(g, cy(0.005, 0.005, 0.03, 8), m.gun, -0.03, 0.02, -0.2, 0, 0, Math.PI / 2);         // side charging handle
  P(g, rb(0.016, 0.008, 0.3, 0.002), m.gunDark, 0, 0.037, -0.12);                      // top rail
  for (let i = 0; i < 11; i++) P(g, rb(0.018, 0.004, 0.01, 0.001), m.gun, 0, 0.043, 0.02 - i * 0.026);
  for (const s2 of [-1, 1]) for (let i = 0; i < 3; i++) P(g, rb(0.002, 0.014, 0.02, 0.001), m.gun, s2 * 0.0235, -0.005, -0.24 - i * 0.03); // vent slots
  P(g, rb(0.025, 0.05, 0.03, 0.006), m.polymer, 0, -0.05, -0.29, 0.25);                 // stubby foregrip
  P(g, rb(0.047, 0.012, 0.02, 0.003), m.gunDark, 0, -0.07, 0.26);                       // buttpad
  g.userData = { mag, sight: new THREE.Vector3(0, SH, 0.02), muzzle: new THREE.Vector3(0, 0.005, -0.48), eject: new THREE.Vector3(0.025, 0.02, -0.05), adsZ: -0.24 };
  return g;
}
function buildLMG(m) {
  const g = new THREE.Group();
  P(g, rb(0.06, 0.09, 0.34, 0.01), m.gun, 0, 0, -0.06);
  P(g, rb(0.062, 0.03, 0.22, 0.006), m.gunDark, 0, 0.055, -0.03);
  P(g, rb(0.06, 0.06, 0.26, 0.01), m.gunDark, 0, 0.0, -0.36);
  P(g, cy(0.013, 0.013, 0.32, 10), m.gunDark, 0, 0.005, -0.62, Math.PI / 2);
  P(g, cy(0.02, 0.016, 0.07, 10), m.gun, 0, 0.005, -0.8, Math.PI / 2);
  const mag = new THREE.Group(); mag.position.set(0.0, -0.08, -0.08); g.add(mag); P(mag, rb(0.1, 0.1, 0.11, 0.01), m.polymer, -0.03, -0.03, 0);
  P(g, rb(0.032, 0.1, 0.045, 0.008), m.polymer, 0, -0.1, 0.06, -0.3);
  P(g, rb(0.045, 0.09, 0.22, 0.012), m.polymer, 0, -0.03, 0.22);
  for (const s2 of [-1, 1]) P(g, cy(0.006, 0.006, 0.2, 6), m.gunDark, s2 * 0.02, -0.08, -0.5, 0.2, 0, s2 * 0.15);
  const optic = new THREE.Group(); optic.position.set(0, 0, -0.06); g.add(optic); const SH = 0.11;
  P(optic, rb(0.03, 0.03, 0.05, 0.004), m.gunDark, 0, 0.08, 0);
  const tube = P(optic, cy(0.022, 0.022, 0.06, 24, true), m.gunDark, 0, SH, 0, Math.PI / 2); tube.material = m.gunDark.clone(); tube.material.side = THREE.DoubleSide;
  P(optic, new THREE.CircleGeometry(0.02, 24), m.lens, 0, SH, -0.025);
  const dot = P(optic, new THREE.PlaneGeometry(0.04, 0.04), m.dot, 0, SH, -0.026); dot.renderOrder = 10;
  for (let i = 0; i < 8; i++) for (const s2 of [-1, 1]) P(g, cy(0.007, 0.007, 0.004, 8), m.gunDark, s2 * 0.031, 0.0, -0.27 - i * 0.025, 0, 0, Math.PI / 2); // heat-shield holes
  P(g, rb(0.02, 0.012, 0.16, 0.003), m.gun, 0, 0.075, -0.32);                          // carry handle
  for (const z2 of [-0.25, -0.39]) P(g, rb(0.012, 0.03, 0.012, 0.002), m.gun, 0, 0.06, z2);
  for (const z2 of [0.02, -0.08]) P(g, cy(0.004, 0.004, 0.066, 8), m.gun, 0, 0.068, z2, 0, 0, Math.PI / 2); // cover hinges
  P(g, new THREE.TorusGeometry(0.024, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.065, 0.02, 0, Math.PI / 2, Math.PI); // trigger guard
  for (const s2 of [-1, 1]) P(g, rb(0.016, 0.006, 0.02, 0.002), m.polymer, s2 * 0.02, -0.18, -0.6);  // bipod feet
  for (let i = 0; i < 6; i++) P(g, cy(0.005, 0.005, 0.03, 6), m.brass, -0.075, -0.02 - i * 0.012, -0.08 + (i % 2) * 0.004, 0, 0, Math.PI / 2 + 0.2); // belt hanging out of the box
  P(g, rb(0.05, 0.02, 0.03, 0.004), m.gunDark, 0, -0.06, 0.34);                        // buttpad
  g.userData = { mag, sight: new THREE.Vector3(0, SH, -0.06), muzzle: new THREE.Vector3(0, 0.005, -0.84), eject: new THREE.Vector3(0.035, 0.02, -0.03), adsZ: -0.2 };
  return g;
}
function buildTide(m) {
  const g = new THREE.Group();
  const copper = m.copper || (m.copper = new THREE.MeshStandardMaterial({ color: '#b06a3a', metalness: 0.9, roughness: 0.35 }));
  const glow = m.tideGlow || (m.tideGlow = new THREE.MeshStandardMaterial({ color: '#0a2a30', emissive: '#4ff0ff', emissiveIntensity: 1.2, transparent: true, opacity: 0.85 }));
  P(g, rb(0.07, 0.09, 0.3, 0.02), m.gunDark, 0, -0.01, -0.02);
  const core = P(g, cy(0.026, 0.026, 0.28, 16), glow, 0, 0.012, -0.3, Math.PI / 2); g.userData.core = core;
  for (let i = 0; i < 6; i++) P(g, new THREE.TorusGeometry(0.036, 0.007, 8, 18), copper, 0, 0.012, -0.19 - i * 0.045);
  for (const a of [0, 2.1, 4.2]) P(g, rb(0.012, 0.012, 0.22, 0.003), m.gun, Math.cos(a) * 0.045, 0.012 + Math.sin(a) * 0.045, -0.5);
  P(g, rb(0.03, 0.1, 0.045, 0.008), m.polymer, 0, -0.1, 0.06, -0.3);
  P(g, rb(0.05, 0.08, 0.2, 0.015), m.polymer, 0, -0.02, 0.22);
  const SH = 0.07; P(g, rb(0.03, 0.025, 0.02, 0.004), m.gunDark, 0, 0.05, 0.05); for (const s2 of [-1, 1]) P(g, rb(0.006, 0.02, 0.008, 0.001), m.gunDark, s2 * 0.01, SH - 0.004, 0.05);
  P(g, new THREE.SphereGeometry(0.004, 8, 6), glow, 0, SH, -0.58);
  g.userData = Object.assign(g.userData, { sight: new THREE.Vector3(0, SH, 0.05), muzzle: new THREE.Vector3(0, 0.012, -0.62), adsZ: -0.24 });
  return g;
}
// Nova-9 arc caster: white ceramic shell over a dark frame, a glass plasma cell on top, a ringed emitter with three prongs
function buildRay(m) {
  const g = new THREE.Group();
  const ceramic = m.ceramic || (m.ceramic = new THREE.MeshStandardMaterial({ color: '#dfe3e0', roughness: 0.28, metalness: 0.15, envMapIntensity: 0.8 }));
  ceramic.userData.bare = '#55585b';   // knocks in the modelled shell show the dark composite under the glaze
  const chrome = m.chromeV || (m.chromeV = new THREE.MeshStandardMaterial({ color: '#d0d4d8', roughness: 0.12, metalness: 1, envMapIntensity: 0.9 }));
  const energy = m.rayGlow || (m.rayGlow = new THREE.MeshStandardMaterial({ color: '#0a1a2c', emissive: '#4ab8ff', emissiveIntensity: 1.6 }));
  const cell = m.rayCell || (m.rayCell = new THREE.MeshStandardMaterial({ color: '#2a5a8a', emissive: '#4ab8ff', emissiveIntensity: 0.9, transparent: true, opacity: 0.7, roughness: 0.05 }));
  // chassis: ceramic upper shell, dark lower frame, chamfered rear cap
  P(g, rb(0.044, 0.046, 0.2, 0.014), ceramic, 0, 0.004, -0.07);
  P(g, rb(0.036, 0.026, 0.19, 0.006), m.gunDark, 0, -0.026, -0.065);
  P(g, rb(0.046, 0.04, 0.03, 0.012), m.gunDark, 0, 0.004, 0.035);
  for (const s2 of [-1, 1]) { // glowing side vents and seam lines
    for (let i = 0; i < 4; i++) P(g, rb(0.002, 0.018, 0.008, 0.001), energy, s2 * 0.0225, 0.006, -0.02 - i * 0.014);
    P(g, rb(0.0015, 0.003, 0.15, 0.001), m.gunDark, s2 * 0.0222, -0.012, -0.08);
  }
  // plasma cell on top: glass tube with chrome caps and a bright filament
  P(g, cy(0.013, 0.013, 0.1, 16), cell, 0, 0.04, -0.05, Math.PI / 2);
  g.userData.core = P(g, cy(0.004, 0.004, 0.1, 8), energy, 0, 0.04, -0.05, Math.PI / 2); // pulses in the viewmodel
  for (const z of [-0.1, 0.0]) P(g, cy(0.016, 0.016, 0.012, 16), chrome, 0, 0.04, z, Math.PI / 2);
  P(g, rb(0.012, 0.012, 0.09, 0.003), m.gunDark, 0, 0.026, -0.05);
  // emitter: barrel core, three stacked rings, three prongs around a glowing tip
  P(g, cy(0.014, 0.018, 0.09, 16), m.gunDark, 0, 0.0, -0.2, Math.PI / 2);
  for (let i = 0; i < 3; i++) P(g, new THREE.TorusGeometry(0.024 - i * 0.002, 0.0045, 10, 24), i === 1 ? energy : chrome, 0, 0, -0.175 - i * 0.022);
  for (const a of [Math.PI / 2, Math.PI / 2 + 2.094, Math.PI / 2 + 4.189]) P(g, rb(0.006, 0.006, 0.045, 0.002), chrome, Math.cos(a) * 0.02, Math.sin(a) * 0.02, -0.255, Math.sin(a) * 0.25, -Math.cos(a) * 0.25, 0);
  P(g, new THREE.SphereGeometry(0.009, 14, 10), energy, 0, 0, -0.25);
  const bloom = m.rayBloom || (m.rayBloom = new THREE.MeshBasicMaterial({ color: '#4ab8ff', transparent: true, opacity: 0.25, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  P(g, new THREE.SphereGeometry(0.02, 14, 10), bloom, 0, 0, -0.25); // soft halo around the emitter tip
  // small swept fins near the emitter (rear fins filled the first-person view) and a chrome spine
  for (const s2 of [-1, 1]) P(g, rb(0.003, 0.022, 0.03, 0.001), ceramic, s2 * 0.022, 0.012, -0.15, 0.4, 0, s2 * 0.3);
  P(g, rb(0.008, 0.006, 0.17, 0.002), chrome, 0, 0.028, -0.075);  // grip, trigger guard, trigger, glowing grip inlay
  P(g, rb(0.032, 0.1, 0.045, 0.012), m.polymer, 0, -0.085, 0.004, -0.25);
  P(g, rb(0.0025, 0.07, 0.004, 0.001), energy, 0, -0.08, 0.028, -0.25);
  P(g, new THREE.TorusGeometry(0.018, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.045, -0.04, 0, Math.PI / 2, Math.PI);
  P(g, rb(0.005, 0.016, 0.006, 0.002), chrome, 0, -0.05, -0.035, 0.3);
  // holo sight: a thin glowing ring on a chrome post
  const SH = 0.074;
  P(g, rb(0.006, 0.016, 0.006, 0.002), chrome, 0, SH - 0.015, -0.005);
  P(g, new THREE.TorusGeometry(0.008, 0.0012, 6, 20), energy, 0, SH, -0.005);
  g.userData = Object.assign(g.userData, { sight: new THREE.Vector3(0, SH, -0.005), muzzle: new THREE.Vector3(0, 0, -0.27), adsZ: -0.26 });
  return g;
}
// A lumpy potato: shared by the cannon's loaded round and the projectile in flight.
let POTATO_GEO;
export function potatoGeo() {
  if (POTATO_GEO) return POTATO_GEO;
  const g = new THREE.SphereGeometry(0.075, 14, 10); const p = g.attributes.position; const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const n = 1 + 0.12 * Math.sin(v.x * 60 + 1) * Math.cos(v.y * 50) + 0.08 * Math.sin(v.z * 80 + v.y * 30); p.setXYZ(i, v.x * 1.35 * n, v.y * 0.95 * n, v.z * n); }
  g.computeVertexNormals(); POTATO_GEO = g; return g;
}
export function potatoMat() { const m = vmMats(); return m.potato || (m.potato = new THREE.MeshStandardMaterial({ color: '#a8804a', roughness: 0.9, metalness: 0 })); }
function buildSpud(m) { // a giant spud hollowed into a cannon: the gun IS the potato
  const g = new THREE.Group();
  const pvc = m.pvc || (m.pvc = new THREE.MeshStandardMaterial({ color: '#d8d4c8', roughness: 0.55, metalness: 0.05 }));
  const tape = m.tape || (m.tape = new THREE.MeshStandardMaterial({ color: '#5a6a72', roughness: 0.8, metalness: 0.2 }));
  const spark = m.sparkGlow || (m.sparkGlow = new THREE.MeshStandardMaterial({ color: '#2a1a08', emissive: '#ffb04a', emissiveIntensity: 1.4 }));
  const skin = m.spudSkin || (m.spudSkin = new THREE.MeshStandardMaterial({ color: '#6e5232', roughness: 0.95, metalness: 0 }));
  const flesh = m.spudFlesh || (m.spudFlesh = new THREE.MeshStandardMaterial({ color: '#efe0a0', roughness: 0.7 }));
  const eye = m.spudEye || (m.spudEye = new THREE.MeshStandardMaterial({ color: '#4a3018', roughness: 1 }));
  const sprout = m.spudSprout || (m.spudSprout = new THREE.MeshStandardMaterial({ color: '#d8e0b0', roughness: 0.6 }));
  const body = P(g, potatoGeo(), skin, 0, 0.015, -0.25, 0, Math.PI / 2, 0.08); body.scale.set(2.7, 1.35, 1.55);  // the giant potato
  P(g, potatoGeo(), skin, 0.015, -0.03, -0.05, 0.3, Math.PI / 2, -0.2).scale.set(1.2, 1.1, 1.3);                   // knobbly second lobe
  // eyes (dark dimples) and pale sprouts growing out of them
  const eyes = [[0.11, 0.04, -0.2], [-0.11, 0.0, -0.32], [0.08, 0.08, -0.4], [-0.07, 0.09, -0.12], [0.1, -0.06, -0.1], [-0.1, -0.06, -0.42], [0.02, 0.105, -0.28]];
  for (const [x, y, z] of eyes) P(g, new THREE.SphereGeometry(0.012, 8, 6), eye, x, y, z).scale.set(1, 1, 0.5);
  for (const [x, y, z, a] of [[-0.07, 0.1, -0.12, -0.5], [0.02, 0.115, -0.28, 0.2], [0.11, 0.05, -0.2, 1.1]]) P(g, cy(0.003, 0.005, 0.05, 6), sprout, x, y + 0.02, z, 0.3, 0, a);
  for (let k = 0; k < 14; k++) { const a = k * 2.39, zz = -0.5 + (k / 14) * 0.48; P(g, rb(0.01, 0.004, 0.008, 0.002), eye, Math.cos(a) * 0.12, Math.sin(a) * 0.09 + 0.015, zz, 0, a, 0); } // skin scuffs
  // peeled ring at the muzzle, a stubby PVC bore poking out, duct tape holding the breech
  P(g, cy(0.068, 0.072, 0.02, 18), flesh, 0, 0.02, -0.53, Math.PI / 2);
  P(g, cy(0.042, 0.042, 0.12, 18), pvc, 0, 0.02, -0.58, Math.PI / 2);
  P(g, cy(0.045, 0.045, 0.03, 16), tape, 0, 0.02, -0.6, Math.PI / 2);
  P(g, cy(0.03, 0.03, 0.05, 14), pvc, 0, -0.02, 0.02, Math.PI / 2);                // breech plug
  P(g, rb(0.035, 0.11, 0.05, 0.01), m.polymer, 0, -0.12, 0.06, -0.3);              // grip
  P(g, rb(0.03, 0.04, 0.03, 0.006), m.gunDark, 0, -0.08, 0.0);                     // igniter box
  P(g, rb(0.018, 0.018, 0.012, 0.004), m.gunDark, 0, -0.05, -0.035);               // igniter button
  const glow = P(g, new THREE.SphereGeometry(0.008, 8, 6), spark, 0.03, -0.075, 0.0);
  const spudInBarrel = new THREE.Mesh(potatoGeo(), potatoMat()); spudInBarrel.scale.setScalar(0.5); spudInBarrel.position.set(0, 0.02, -0.64); g.add(spudInBarrel);
  const SH = 0.15; P(g, cy(0.004, 0.006, 0.05, 6), sprout, 0, 0.125, -0.46); P(g, rb(0.03, 0.02, 0.01, 0.003), m.gunDark, 0, SH - 0.012, 0.06); P(g, rb(0.01, 0.05, 0.01, 0.003), m.gunDark, 0, 0.1, 0.06);
  g.userData = { glow, spud: spudInBarrel, sight: new THREE.Vector3(0, SH, 0.06), muzzle: new THREE.Vector3(0, 0.02, -0.66), adsZ: -0.22 };
  return g;
}
function buildSirenCans(m) { // display model for the crate: three tin cans with horns
  const g = new THREE.Group(); const tin = m.tin || (m.tin = new THREE.MeshStandardMaterial({ color: '#9aa0a4', metalness: 0.8, roughness: 0.35 })); const horn = m.hornM || (m.hornM = new THREE.MeshStandardMaterial({ color: '#c8a020', metalness: 0.6, roughness: 0.4, side: THREE.DoubleSide }));
  for (const [x, z] of [[-0.09, 0], [0.09, 0], [0, 0.1]]) { P(g, cy(0.045, 0.045, 0.11, 12), tin, x, 0, z); P(g, new THREE.ConeGeometry(0.04, 0.07, 10, 1, true), horn, x, 0.09, z); }
  g.userData = { sight: new THREE.Vector3(), muzzle: new THREE.Vector3() }; return g;
}

// scope: open tube on the sight axis, lens, reticle (shared by the DMR and the Hailstorm)
function scope(g, m, z, SH, r, len) {
  const o = new THREE.Group(); o.position.set(0, 0, z); g.add(o);
  const tube = P(o, cy(r, r, len, 24, true), m.gunDark, 0, SH, 0, Math.PI / 2); tube.material = m.gunDark.clone(); tube.material.side = THREE.DoubleSide;
  P(o, cy(r * 1.45, r, len * 0.22, 24, true), tube.material, 0, SH, -len * 0.58, Math.PI / 2);      // objective bell
  P(o, cy(r * 1.15, r * 1.15, len * 0.14, 24, true), tube.material, 0, SH, len * 0.52, Math.PI / 2); // eyepiece
  for (const zz of [-len * 0.25, len * 0.25]) { P(o, new THREE.TorusGeometry(r + 0.004, 0.005, 8, 20), m.gun, 0, SH, zz); P(o, rb(0.02, SH - r - 0.03, 0.016, 0.003), m.gun, 0, (SH - r) / 2 + 0.015, zz); }
  P(o, cy(0.008, 0.008, 0.016, 12), m.gun, 0, SH + r + 0.008, 0); P(o, cy(0.008, 0.008, 0.016, 12), m.gun, r + 0.008, SH, 0, 0, 0, Math.PI / 2); // turrets
  P(o, new THREE.CircleGeometry(r * 0.95, 24), m.lens, 0, SH, -len * 0.4);
  const dot = P(o, new THREE.PlaneGeometry(r * 1.8, r * 1.8), m.dot, 0, SH, -len * 0.41); dot.renderOrder = 10;
  return o;
}
function buildRevolver(m) {
  const g = new THREE.Group(); const SH = 0.036;
  P(g, rb(0.03, 0.05, 0.08, 0.006), m.gun, 0, 0, -0.03);                            // frame
  P(g, cy(0.026, 0.026, 0.05, 12), m.gun, 0, 0.004, -0.05, Math.PI / 2);             // cylinder
  for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2; P(g, cy(0.004, 0.004, 0.052, 6), m.gunDark, Math.cos(a) * 0.025, 0.004 + Math.sin(a) * 0.025, -0.05, Math.PI / 2); } // flutes
  P(g, cy(0.009, 0.009, 0.17, 12), m.gunDark, 0, 0.012, -0.16, Math.PI / 2);         // barrel
  P(g, rb(0.012, 0.012, 0.17, 0.003), m.gun, 0, 0.024, -0.16);                      // top rib
  P(g, cy(0.004, 0.004, 0.1, 6), m.gun, 0, -0.006, -0.13, Math.PI / 2);              // ejector rod
  P(g, rb(0.03, 0.1, 0.042, 0.012), m.fde, 0, -0.07, 0.03, -0.3);                    // wood grip
  P(g, cy(0.004, 0.004, 0.034, 6), m.brass, 0, -0.06, 0.03, 0, 0, Math.PI / 2);       // grip screw
  P(g, rb(0.008, 0.02, 0.015, 0.002), m.gunDark, 0, 0.03, 0.015, 0.4);               // hammer
  P(g, new THREE.TorusGeometry(0.017, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.03, -0.02, 0, Math.PI / 2, Math.PI);
  P(g, rb(0.005, 0.016, 0.006, 0.002), m.gunDark, 0, -0.034, -0.016, 0.3);
  P(g, rb(0.004, 0.012, 0.01, 0.001), m.gunDark, 0, SH - 0.006, -0.235);              // front blade
  for (const s2 of [-1, 1]) P(g, rb(0.005, 0.008, 0.006, 0.001), m.gunDark, s2 * 0.006, SH - 0.004, 0.0);
  g.userData = { sight: new THREE.Vector3(0, SH, 0.0), muzzle: new THREE.Vector3(0, 0.012, -0.25), eject: new THREE.Vector3(0.02, 0.01, -0.05), adsZ: -0.28 };
  return g;
}
function buildDMR(m) {
  const g = new THREE.Group(); const SH = 0.1;
  P(g, rb(0.045, 0.07, 0.28, 0.006), m.gun, 0, 0, -0.06);
  P(g, rb(0.043, 0.05, 0.2, 0.006), m.gun, 0, -0.05, -0.04);
  P(g, rb(0.05, 0.055, 0.32, 0.008), m.fde, 0, 0.004, -0.36);
  for (let i = 0; i < 6; i++) for (const s2 of [-1, 1]) P(g, rb(0.002, 0.012, 0.03, 0.001), m.gunDark, s2 * 0.0255, 0, -0.25 - i * 0.042);
  P(g, cy(0.009, 0.009, 0.28, 10), m.gunDark, 0, 0.005, -0.66, Math.PI / 2);
  P(g, cy(0.013, 0.013, 0.06, 10), m.gun, 0, 0.005, -0.82, Math.PI / 2);
  for (let i = 0; i < 3; i++) P(g, rb(0.028, 0.004, 0.01, 0.001), m.gunDark, 0, 0.018, -0.8 - i * 0.016); // brake ports
  const mag = new THREE.Group(); mag.position.set(0, -0.08, -0.08); g.add(mag); P(mag, rb(0.032, 0.11, 0.06, 0.005), m.polymer, 0, -0.03, 0, 0.1);
  P(g, rb(0.03, 0.1, 0.045, 0.008), m.polymer, 0, -0.1, 0.06, -0.3);
  P(g, new THREE.TorusGeometry(0.022, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.06, 0.0, 0, Math.PI / 2, Math.PI);
  P(g, rb(0.042, 0.09, 0.2, 0.01), m.fde, 0, -0.03, 0.24); P(g, rb(0.03, 0.025, 0.1, 0.006), m.polymer, 0, 0.03, 0.22); // stock + cheek riser
  P(g, rb(0.044, 0.095, 0.02, 0.004), m.gunDark, 0, -0.03, 0.345);
  P(g, rb(0.016, 0.01, 0.42, 0.002), m.gunDark, 0, 0.038, -0.2);
  P(g, rb(0.012, 0.03, 0.008, 0.002), m.gun, 0, 0.03, 0.06);
  scope(g, m, -0.1, SH, 0.018, 0.2);
  g.userData = { mag, sight: new THREE.Vector3(0, SH, -0.1), muzzle: new THREE.Vector3(0, 0.005, -0.86), eject: new THREE.Vector3(0.03, 0.02, -0.05), adsZ: -0.16 };
  return g;
}
function buildCoach(m) {
  const g = new THREE.Group(); const SH = 0.03;
  P(g, rb(0.05, 0.05, 0.1, 0.008), m.gun, 0, 0, -0.06);                              // receiver
  for (const s2 of [-1, 1]) { P(g, cy(0.012, 0.012, 0.5, 12), m.gunDark, s2 * 0.013, 0.012, -0.36, Math.PI / 2); P(g, cy(0.0125, 0.0125, 0.02, 12), m.gun, s2 * 0.013, 0.012, -0.6, Math.PI / 2); }
  P(g, rb(0.008, 0.006, 0.5, 0.002), m.gun, 0, 0.026, -0.36);                         // rib
  P(g, new THREE.SphereGeometry(0.003, 6, 4), m.brass, 0, SH, -0.6);                  // bead
  P(g, rb(0.045, 0.035, 0.2, 0.01), m.fde, 0, -0.016, -0.24);                         // fore-end
  P(g, rb(0.04, 0.08, 0.28, 0.012), m.fde, 0, -0.04, 0.16, 0.08);                     // stock
  P(g, rb(0.042, 0.085, 0.02, 0.004), m.gunDark, 0, -0.05, 0.3, 0.08);
  P(g, cy(0.006, 0.006, 0.054, 8), m.gun, 0, -0.01, -0.11, 0, 0, Math.PI / 2);        // hinge pin
  P(g, rb(0.008, 0.006, 0.03, 0.002), m.gun, 0, 0.03, -0.02, 0, 0.3);                 // top lever
  P(g, new THREE.TorusGeometry(0.02, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.03, -0.02, 0, Math.PI / 2, Math.PI);
  for (const z2 of [-0.03, -0.012]) P(g, rb(0.005, 0.016, 0.005, 0.002), m.gunDark, 0, -0.035, z2, 0.3);
  g.userData = { sight: new THREE.Vector3(0, SH, 0.02), muzzle: new THREE.Vector3(0, 0.012, -0.62), eject: new THREE.Vector3(0.03, 0.02, -0.05), adsZ: -0.24 };
  return g;
}
function buildFifty(m) {
  const g = new THREE.Group(); const SH = 0.125;
  P(g, rb(0.06, 0.08, 0.34, 0.008), m.gun, 0, 0, -0.05);                              // receiver
  P(g, rb(0.058, 0.04, 0.2, 0.006), m.gunDark, 0, -0.055, -0.02);
  P(g, cy(0.016, 0.016, 0.55, 14), m.gunDark, 0, 0.008, -0.5, Math.PI / 2);           // heavy barrel
  for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2; P(g, rb(0.004, 0.004, 0.4, 0.001), m.gun, Math.cos(a) * 0.016, 0.008 + Math.sin(a) * 0.016, -0.48); } // flutes
  P(g, rb(0.05, 0.035, 0.09, 0.006), m.gun, 0, 0.008, -0.82);                         // muzzle brake
  for (const s2 of [-1, 1]) for (let i = 0; i < 3; i++) P(g, rb(0.004, 0.022, 0.014, 0.001), m.gunDark, s2 * 0.025, 0.008, -0.79 - i * 0.025); // brake ports
  const mag = new THREE.Group(); mag.position.set(0, -0.09, -0.1); g.add(mag); P(mag, rb(0.05, 0.1, 0.09, 0.006), m.polymer, 0, -0.03, 0); P(mag, cy(0.006, 0.006, 0.03, 6), m.brass, 0, 0.022, 0, Math.PI / 2);
  P(g, rb(0.034, 0.11, 0.05, 0.008), m.polymer, 0, -0.12, 0.08, -0.3);                // grip
  P(g, new THREE.TorusGeometry(0.024, 0.003, 6, 14, Math.PI), m.gunDark, 0, -0.075, 0.02, 0, Math.PI / 2, Math.PI);
  P(g, rb(0.05, 0.11, 0.26, 0.012), m.polymer, 0, -0.03, 0.26);                       // stock
  P(g, rb(0.036, 0.03, 0.12, 0.008), m.gunDark, 0, 0.04, 0.24);                        // cheek rest
  P(g, rb(0.054, 0.12, 0.03, 0.006), m.gunDark, 0, -0.03, 0.405);                      // recoil pad
  P(g, cy(0.008, 0.008, 0.08, 8), m.gunDark, 0, -0.11, 0.33);                          // monopod
  for (const s2 of [-1, 1]) P(g, cy(0.006, 0.006, 0.26, 8), m.gunDark, s2 * 0.022, -0.02, -0.42, Math.PI / 2); // folded bipod
  P(g, rb(0.02, 0.012, 0.5, 0.002), m.gunDark, 0, 0.046, -0.15);                       // rail
  P(g, rb(0.012, 0.035, 0.008, 0.002), m.gun, 0.035, 0.02, 0.08, 0, 0, -0.5);           // bolt handle
  P(g, new THREE.SphereGeometry(0.01, 10, 8), m.gun, 0.048, 0.006, 0.08);
  // the switch: a bolted-on auto-sear block with a bright selector lever
  P(g, rb(0.016, 0.026, 0.04, 0.004), m.orange, -0.036, -0.01, 0.05);
  P(g, rb(0.004, 0.026, 0.008, 0.001), m.brass, -0.046, -0.002, 0.05, 0, 0, 0.6);
  for (const z2 of [0.036, 0.064]) P(g, cy(0.003, 0.003, 0.006, 6), m.brass, -0.045, -0.02, z2, 0, 0, Math.PI / 2);
  scope(g, m, -0.08, SH, 0.022, 0.26);
  g.userData = { mag, sight: new THREE.Vector3(0, SH, -0.08), muzzle: new THREE.Vector3(0, 0.008, -0.88), eject: new THREE.Vector3(0.04, 0.02, -0.04), adsZ: -0.14 };
  return g;
}
// merge a gun's loose parts per material: dozens of tiny meshes become a handful of draws (moving parts live in sub-groups and stay separate)
function bakeGun(g) {
  const by = new Map();
  const keep = new Set(Object.values(g.userData)); // animated parts (glow, loaded spud, dot) stay their own meshes
  for (const o of g.children) if (o.isMesh && !keep.has(o) && !o.renderOrder && !o.material.transparent) { if (!by.has(o.material)) by.set(o.material, []); by.get(o.material).push(o); }
  for (const [mat, list] of by) {
    if (list.length < 2) continue;
    const geos = list.map((o) => { o.updateMatrix(); const q = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(); return q.applyMatrix4(o.matrix); });
    const mesh = new THREE.Mesh(mergeGeometries(geos, false), mat); geos.forEach((q) => q.dispose());
    for (const o of list) g.remove(o); g.add(mesh);
  }
  return g;
}
// stand-in fish if fish.glb is missing (tools/blender/make_fish.py builds the real one): tail at the hand, head forward
function buildFish() {
  const g = new THREE.Group(); const skin = new THREE.MeshStandardMaterial({ color: '#e07020', roughness: 0.35 }), lip = new THREE.MeshStandardMaterial({ color: '#f05080', roughness: 0.25 });
  const b = new THREE.Mesh(new THREE.SphereGeometry(0.1, 16, 12), skin); b.scale.set(0.72, 1, 2); b.position.z = -0.26; g.add(b);
  const l = new THREE.Mesh(new THREE.TorusGeometry(0.04, 0.03, 8, 16), lip); l.position.z = -0.47; g.add(l);
  g.userData = { sight: new THREE.Vector3(0, 0.12, 0), muzzle: new THREE.Vector3(0, 0, -0.5), eject: new THREE.Vector3(0, 0, -0.2), adsZ: -0.32 }; return g;
}
const BUILDERS = { hornet: buildPistol, fish: buildFish, revolver: buildRevolver, dmr: buildDMR, coach: buildCoach, fifty: buildFifty, ar: buildAR, sg: buildSG, rl: buildRL, pistol: buildPistol, smg: buildSMG, lmg: buildLMG, tide: buildTide, spud: buildSpud, siren: buildSirenCans, ray: buildRay };
// ---------------------------------------------------------------------------
// Modelled guns + gloved arms (node tools/build_weapons.mjs -> public/models/weapons/<id>.glb), authored in the
// procedural builders' frame so their sight / muzzle / eject anchors still apply. Material names are vmMats() keys
// and get swapped for the shared materials (so the upgrade camo swap keeps working). Missing files -> procedural gun.
// ---------------------------------------------------------------------------
const GLB = {};
const MODELLED = ['pistol', 'smg', 'ar', 'sg', 'lmg', 'revolver', 'dmr', 'coach', 'arms', 'fish', 'rl', 'fifty', 'tide', 'ray', 'hornet', 'spud', 'siren', 'knife', 'nade'];
export async function preloadWeapons(vm, quality = 'high') {
  const L = (await import('./gltf.js')).gltfLoader();   // meshopt + KTX2 aware
  const T = new THREE.TextureLoader();
  await Promise.all(MODELLED.map(async (n) => {
    try { GLB[n] = (await L.loadAsync(`/models/weapons/${n}.glb`)).scene; } catch (e) { console.warn(`weapon model ${n} unavailable`, e); }
    // per-gun baked map (tools/blender/upgrade_guns.py): R ambient occlusion, G roughness, B metalness, on the 2nd UV set
    // (pro models, tools/blender/fit_pro_weapons.py: their own PBR textures, no baked map: scene extra `pro`)
    if (n !== 'arms' && n !== 'fish' && GLB[n] && !GLB[n].userData.pro) try { const t = await T.loadAsync(`/models/weapons/${n}_maps.webp`); t.flipY = false; t.channel = 1; t.anisotropy = 4; GUNMAPS[n] = t; } catch { /* no map: shared materials */ }
    // its detail normal map (machining, scratches, pitting, stippling), same UV set. High quality only: eight 2K maps are
    // ~180 MB of video memory; medium and low keep the shared tiling detail normals
    if (GUNMAPS[n] && quality === 'high') try { const t = await T.loadAsync(`/models/weapons/${n}_nrm.webp`); t.flipY = false; t.channel = 1; t.anisotropy = 8; t.colorSpace = THREE.NoColorSpace; GUNNRM[n] = t; } catch { /* tiling detail normals stay */ }
  }));
  vm?.buildGuns(); // the viewmodel was built before boot: rebuild it with the models
}
const GUNMAPS = {}, GUNMATS = {}, GUNNRM = {};
// the shared material, or (when the gun has a baked map and the mesh carries its UVs) that gun's copy of it with the map
function gunMat(id, base, mesh) {
  const map = GUNMAPS[id]; if (!map || !mesh.geometry.attributes.uv1 || base.transparent) return base;
  const k = id + ':' + (base.userData.key || base.uuid); if (GUNMATS[k]) return GUNMATS[k];   // builder-made materials (copper, ceramic...) carry no key
  const c = base.clone(); c.aoMap = map; c.aoMapIntensity = 1; c.roughnessMap = map; c.metalnessMap = map;
  c.roughness = Math.min(1, base.roughness / 0.85);   // the map's G averages ~0.85: keep the overall finish where it was
  if (GUNNRM[id]) { c.normalMap = GUNNRM[id]; c.normalScale.set(1.8, -1.8); }   // x1.8: reads at arm's length; y flipped: glTF-style UVs with derivative tangents (as GLTFLoader does)
  if (base.userData.bare) paintChips(c, base.userData.bare);
  return (GUNMATS[k] = c);
}
// painted parts: where the map's alpha drops (worn edges, stray knocks; baked by upgrade_guns.py) the paint is gone and
// the bare metal shows: its colour, metallic and a little glossier
function paintChips(c, bare) {
  const u = { value: new THREE.Color(bare) };
  c.onBeforeCompile = (sh) => {
    sh.uniforms.uBare = u;
    sh.fragmentShader = 'uniform vec3 uBare;\n' + sh.fragmentShader.replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>
      #ifdef USE_METALNESSMAP
        float paintChip = 1.0 - texelMetalness.a;
        diffuseColor.rgb = mix( diffuseColor.rgb, uBare, paintChip );
        metalnessFactor = mix( metalnessFactor, 0.9, paintChip );
        roughnessFactor = mix( roughnessFactor, 0.34, paintChip );
      #endif`);
  };
  c.customProgramCacheKey = () => 'paintChip1';
}
function useMats(o, m, id) { o.traverse((c) => { if (c.isMesh && m[c.material.name]) c.material = gunMat(id, m[c.material.name], c); }); return o; }
// Hornet: the modelled sidearm turned machine pistol: a long magazine with a yellow band, a ported compensator past the
// muzzle (the slide's bore shows through it) and a fire-selector switch at the back of the slide
function hornetModel(m) {
  const g = GLB.pistol ? useMats(GLB.pistol.clone(), m, 'pistol') : bakeGun(buildPistol(m)); const ref = buildPistol(m);
  const band = m.hornetBand || (m.hornetBand = new THREE.MeshStandardMaterial({ color: '#e8b818', roughness: 0.45, metalness: 0.2 }));
  if (GLB.hornet) { // modelled add-ons (tools/blender/model_weapons.py): extended mag, ported compensator, selector
    g.add(useMats(GLB.hornet.clone(), m, 'hornet'));
    g.userData = { ...ref.userData, muzzle: new THREE.Vector3(0, 0.002, -0.235) }; g.traverse((o) => { if (o.isMesh) o.frustumCulled = false; }); return g;
  }
  const mag = new THREE.Group(); mag.position.set(0, -0.118, 0.032); mag.rotation.x = 0.26; g.add(mag);
  P(mag, rb(0.025, 0.07, 0.03, 0.003), m.polymer || m.gunDark, 0, -0.03, 0); P(mag, rb(0.0255, 0.012, 0.031, 0.002), band, 0, -0.02, 0); P(mag, rb(0.03, 0.009, 0.036, 0.003), m.gunDark, 0, -0.068, 0.001);
  const comp = new THREE.Group(); comp.position.set(0, 0.002, -0.214); g.add(comp);
  P(comp, rb(0.03, 0.028, 0.034, 0.004), m.gunDark, 0, 0, 0); P(comp, rb(0.0305, 0.006, 0.026, 0.001), band, 0, -0.01, 0.002);
  for (const z of [-0.008, 0.004]) P(comp, rb(0.012, 0.004, 0.006, 0.001), m.bore || m.gunDark, 0, 0.0142, z);   // ports on top
  P(g, rb(0.004, 0.006, 0.014, 0.001), band, 0.0155, 0.012, 0.012);                                                 // selector switch
  g.userData = { ...ref.userData, muzzle: new THREE.Vector3(0, 0.002, -0.235) }; g.traverse((o) => { if (o.isMesh) o.frustumCulled = false; }); return g;
}
function gunModel(id, m) {
  if (id === 'hornet' && !GLB.hornet?.userData.pro) return hornetModel(m);   // a pro Hornet is a whole gun, not add-ons on the sidearm
  if (id === 'siren' && GLB.siren) { // the crate shows three modelled cans
    const g = buildSirenCans(m); g.clear();
    for (const [x, z, r] of [[-0.09, 0, 0.4], [0.09, 0, -0.7], [0, 0.1, 2.2]]) { const c = useMats(GLB.siren.clone(), m, 'siren'); c.position.set(x, 0, z); c.rotation.y = r; g.add(c); }
    return g;
  }
  const g = BUILDERS[id](m); if (!GLB[id]) return bakeGun(g);
  const out = useMats(GLB[id].clone(), m, id); g.updateMatrixWorld(true);
  // the see-through optic glass and reticle stay procedural (transparent, on the exact sight axis)
  const keep = []; g.traverse((o) => { if (o.isMesh && (o.material === m.lens || o.material === m.dot)) keep.push(o); });
  for (const o of keep) { o.matrixWorld.decompose(o.position, o.quaternion, o.scale); out.add(o); }
  out.userData = { ...g.userData, mag: out.getObjectByName('mag') ?? undefined, pump: out.getObjectByName('pump') ?? undefined };
  // modelled moving / glowing parts take over from the procedural ones (the glows: their first mesh, whose material pulses)
  for (const k of ['warhead', 'core', 'glow', 'spud']) {
    const n = out.getObjectByName(k); if (!n) continue;
    let mesh = null; if (k === 'core' || k === 'glow') n.traverse((c) => { if (!mesh && c.isMesh) mesh = c; });
    out.userData[k] = mesh || n;
  }
  // pro models (CREDITS.md) carry their own muzzle / sight / ejection points (empties) and aim distance (scene extra)
  out.updateMatrixWorld(true);
  for (const k of ['muzzle', 'sight', 'eject']) { const n = out.getObjectByName(k + '_pt'); if (n) out.userData[k] = n.getWorldPosition(new THREE.Vector3()); }
  if (GLB[id].userData.adsZ !== undefined) out.userData.adsZ = GLB[id].userData.adsZ;
  return out;
}
export function worldWeaponModel(id) { const g = gunModel(id, vmMats()); g.scale.setScalar(1.5); g.traverse((o) => { if (o.isMesh) o.castShadow = true; }); return g; }
let CAMO;
// Upgraded ("reforged") guns: dark metal with a glowing hex circuit that breathes, a rim glow on the silhouette and
// an energy wave that runs stock -> muzzle. One shared material (one shader); emissive peaks pass the bloom threshold
// on high quality. No lights are added (a new light recompiles every lit material: that was the power-up freeze).
const CAMO_KEYS = new Set(['gun', 'polymer', 'rocketTube', 'fde']);
const CAMO_U = { uTime: { value: 0 }, uGlow: { value: new THREE.Color('#3fe8e0') } };
function camoMat() {
  if (CAMO) return CAMO;
  // seamless hex lattice: period 6 columns x 4 rows, every cell drawn with its wrapped copies; ~60% of edges lit
  const r = 12, W = Math.round(6 * r * 1.75), H = Math.round(4 * r * 1.5);
  const c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d'); x.fillStyle = '#000'; x.fillRect(0, 0, W, H);
  x.strokeStyle = '#fff'; x.lineWidth = 2; x.shadowColor = '#fff'; x.shadowBlur = 3; let s = 9;
  const rnd = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  for (let row = 0; row < 4; row++) for (let col = 0; col < 6; col++) {
    const cx = col * r * 1.75 + (row % 2) * r * 0.87, cy = row * r * 1.5;
    for (let k = 0; k < 6; k++) { if (rnd() > 0.6) continue; const a0 = k / 6 * Math.PI * 2 + Math.PI / 6, a1 = a0 + Math.PI / 3;
      for (const ox of [-W, 0, W]) for (const oy of [-H, 0, H]) { x.beginPath(); x.moveTo(cx + ox + Math.cos(a0) * r, cy + oy + Math.sin(a0) * r); x.lineTo(cx + ox + Math.cos(a1) * r, cy + oy + Math.sin(a1) * r); x.stroke(); } }
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(3, 3 * W / H); t.colorSpace = THREE.SRGBColorSpace;
  CAMO = new THREE.MeshStandardMaterial({ color: '#141c22', metalness: 0.75, roughness: 0.28, emissive: '#ffffff', emissiveMap: t, emissiveIntensity: 1, envMapIntensity: 0.7 });
  CAMO.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, CAMO_U);
    sh.vertexShader = 'varying vec3 vCamoPos;\n' + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvCamoPos = position;');
    sh.fragmentShader = 'varying vec3 vCamoPos;\nuniform float uTime;\nuniform vec3 uGlow;\n' + sh.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      float camoPulse = 0.72 + 0.28 * sin( uTime * 3.6 );
      float camoRim = pow( 1.0 - clamp( abs( dot( normal, normalize( vViewPosition ) ) ), 0.0, 1.0 ), 2.4 );
      float camoHead = fract( uTime * 0.55 ) * 1.4 - 0.45;                                  // the wave, stock (+z) -> muzzle (-z)
      float camoWave = exp( -pow( ( -vCamoPos.z - camoHead ) * 11.0, 2.0 ) );
      float camoFlick = 0.88 + 0.12 * sin( uTime * 21.0 + vCamoPos.z * 37.0 );
      totalEmissiveRadiance *= uGlow * ( 1.1 + 0.9 * camoPulse ) * ( 1.0 + camoWave * 1.5 );   // circuit lines breathe, flare as the wave passes
      totalEmissiveRadiance += uGlow * ( camoRim * 1.3 * camoPulse + camoWave * 0.9 ) * camoFlick;`);
  };
  CAMO.customProgramCacheKey = () => 'camoGlow2';
  return CAMO;
}

// ---------- First-person viewmodel ----------
export class Viewmodel {
  constructor() {
    const m = vmMats();
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(64, 1, 0.01, 10);
    this.root = new THREE.Group(); this.scene.add(this.root);
    this.hemi = new THREE.HemisphereLight('#c8b0d8', '#5a4034', 1.5); this.scene.add(this.hemi);
    this.key = new THREE.DirectionalLight('#ffc090', 2.4); this.key.position.set(-0.6, 1, 0.4); this.scene.add(this.key);
    const rim = new THREE.DirectionalLight('#ff9a60', 1.2); rim.position.set(0.3, 0.4, -1); this.scene.add(rim);
    this.knife = buildKnife(m); this.nade = buildGrenade(m);
    this.weaponPivot = new THREE.Group(); this.root.add(this.weaponPivot);
    this.lHandFree = new THREE.Group(); this.root.add(this.lHandFree); // for melee & grenade
    this.knife.visible = false; this.nade.visible = false; this.lHandFree.add(this.knife); this.lHandFree.add(this.nade);
    this.buildGuns();
    this.injector = new THREE.Group(); P(this.injector, cy(0.012, 0.012, 0.12, 10), m.lens, 0, 0, 0, Math.PI / 2);
    this.injMat = new THREE.MeshStandardMaterial({ color: '#300', emissive: '#f40', emissiveIntensity: 1 }); P(this.injector, cy(0.01, 0.01, 0.1, 10), this.injMat, 0, 0, 0, Math.PI / 2);
    P(this.injector, cy(0.002, 0.002, 0.04, 6), m.blade, 0, 0, -0.08, Math.PI / 2); P(this.injector, cy(0.016, 0.016, 0.02, 10), m.gunDark, 0, 0, 0.07, Math.PI / 2);
    this.injector.visible = false; this.lHandFree.add(this.injector);
    // grip poses (arm transforms per weapon, in weapon space)
    this.grips = {
      ar: { r: [0.005, -0.085, 0.07, 0.35, 0.55, 0.15], l: [-0.012, -0.058, -0.34, 0.3, -0.7, -0.45] },
      sg: { r: [0.005, -0.09, 0.08, 0.38, 0.55, 0.15], l: [-0.012, -0.062, -0.32, 0.3, -0.7, -0.5] },
      rl: { r: [0.005, -0.085, 0.05, 0.35, 0.55, 0.15], l: [-0.02, -0.085, -0.3, 0.25, -0.7, -0.3] },
      pistol: { r: [0.0, -0.075, 0.015, 0.35, 0.45, 0.1], l: [-0.03, -0.085, 0.03, 0.4, -0.5, -0.2] },
      smg: { r: [0.005, -0.075, 0.05, 0.35, 0.55, 0.15], l: [-0.012, -0.05, -0.25, 0.3, -0.7, -0.45] },
      lmg: { r: [0.005, -0.09, 0.07, 0.35, 0.55, 0.15], l: [-0.015, -0.06, -0.38, 0.3, -0.7, -0.45] },
      tide: { r: [0.005, -0.09, 0.07, 0.35, 0.55, 0.15], l: [-0.015, -0.06, -0.3, 0.3, -0.7, -0.45] },
      revolver: { r: [0.0, -0.075, 0.015, 0.35, 0.45, 0.1], l: [-0.03, -0.085, 0.03, 0.4, -0.5, -0.2] },
      ray: { r: [0.0, -0.075, 0.015, 0.35, 0.45, 0.1], l: [-0.03, -0.085, 0.03, 0.4, -0.5, -0.2] },
      fish: { r: [0.0, -0.075, 0.015, 0.35, 0.45, 0.1], l: [-0.03, -0.085, 0.03, 0.4, -0.5, -0.2] },
      hornet: { r: [0.0, -0.075, 0.015, 0.35, 0.45, 0.1], l: [-0.03, -0.085, 0.03, 0.4, -0.5, -0.2] },
      dmr: { r: [0.005, -0.085, 0.07, 0.35, 0.55, 0.15], l: [-0.012, -0.058, -0.36, 0.3, -0.7, -0.45] },
      coach: { r: [0.005, -0.09, 0.08, 0.38, 0.55, 0.15], l: [-0.012, -0.06, -0.26, 0.3, -0.7, -0.5] },
      fifty: { r: [0.005, -0.1, 0.09, 0.35, 0.55, 0.15], l: [-0.015, -0.065, -0.4, 0.3, -0.7, -0.45] },
      spud: { r: [0.005, -0.1, 0.06, 0.35, 0.55, 0.15], l: [-0.02, -0.04, -0.32, 0.3, -0.7, -0.4] },
    };
    this.cur = null; this.hip = new THREE.Vector3(0.13, -0.135, -0.3);
    this.state = { inject: 0, ads: 0, kick: 0, kickRot: 0, swap: 0, reload: 0, reloadDur: 1, sprint: 0, bobT: 0, swayX: 0, swayY: 0, melee: 0, throw: 0, pump: 0, slide: 0, land: 0, inspect: 0, slap: 0, rv: -1, rvRole: null, lower: 0 };
    this.root.traverse((o) => { if (o.isMesh) { o.frustumCulled = false; } });
  }
  // (re)build every gun and the arms; preloadWeapons() calls it again once the GLB models have loaded
  buildGuns() {
    const m = vmMats();
    for (const o of [...Object.values(this.models || {}), this.rArm, this.lArm, this.freeArm]) o?.removeFromParent();
    this.models = {}; for (const k in BUILDERS) { this.models[k] = gunModel(k, m); this.models[k].visible = false; this.weaponPivot.add(this.models[k]); }
    // modelled knife and grenade replace the procedural ones in the free hand (melee / throw poses move them as before)
    for (const [k, id] of [['knife', 'knife'], ['nade', 'nade']]) if (GLB[id] && !this[k].userData.modelled) {
      const o = useMats(GLB[id].clone(), m, id); o.userData.modelled = true; o.visible = false; this[k].removeFromParent(); this[k] = o; this.lHandFree.add(o);
    }
    const fish = this.models.fish; if (fish) { fish.rotation.set(0.1, 1.3, 0.22); fish.position.set(0.0, -0.028, -0.02); fish.scale.setScalar(0.55); }   // held by the tail, sideways: Steve looks at you
    this.rArm = arm(m, false); this.lArm = arm(m, true); this.weaponPivot.add(this.rArm, this.lArm);
    this.freeArm = arm(m, true); this.freeArm.visible = false; this.lHandFree.add(this.freeArm); showPose(this.freeArm, 'free');
    const pz = GLB.arms?.getObjectByName('sleeve_r')?.userData.poses; this.armPoses = pz ? JSON.parse(pz) : null; this.gripCache = {};
    this.root.traverse((o) => { if (o.isMesh) o.frustumCulled = false; });
    if (this.cur) this.setWeapon(this.cur, this.curUp);
  }
  // compile every gun's shaders (and the upgrade camo) up front: invisible models are skipped by renderer.compile
  async precompileAsync(game) {
    (await import('./matnorm.js')).unifyScene(this.scene);
    for (const k in this.models) this.models[k].visible = true;
    const c = new THREE.Mesh(new THREE.BoxGeometry(0.01, 0.01, 0.01), camoMat()); this.root.add(c);
    await game.warmShaders(this.scene, this.camera); this.root.remove(c); c.geometry.dispose();
    for (const k in this.models) this.models[k].visible = k === this.cur;
  }
  precompile(renderer) {
    for (const k in this.models) this.models[k].visible = true;
    const c = new THREE.Mesh(new THREE.BoxGeometry(0.01, 0.01, 0.01), camoMat()); this.root.add(c);
    renderer.compile(this.scene, this.camera); this.root.remove(c); c.geometry.dispose();
    for (const k in this.models) this.models[k].visible = k === this.cur;
  }
  setWeapon(id, up = false) {
    for (const k in this.models) this.models[k].visible = k === id; this.cur = id; this.curUp = up;
    const camo = camoMat(); const fin = !up && camoFor(id); // earned finish (progression); reforged guns keep the reforge camo
    this.models[id].traverse((o) => {
      if (!o.isMesh) return; if (o.userData.base === undefined) o.userData.base = o.material; const b = o.userData.base;
      if (up && CAMO_KEYS.has(b.userData.key)) o.material = camo;   // by key: per-gun copies (baked maps) count too
      else if (fin && b.color && !b.transparent && !(b.emissiveIntensity > 1)) o.material = o.userData['fin_' + fin.id] || (o.userData['fin_' + fin.id] = finishMat(b, fin)); // one tinted copy per part per finish, reused on every swap
      else o.material = b;
    });
    const gp = this.gp = this.gripFor(id);
    this.rArm.position.set(gp.r[0], gp.r[1], gp.r[2]); this.rArm.rotation.set(gp.r[3], gp.r[4], gp.r[5]);
    this.lArm.position.set(gp.l[0], gp.l[1], gp.l[2]); this.lArm.rotation.set(gp.l[3], gp.l[4], gp.l[5]);
    showPose(this.rArm, gp.pose); showPose(this.lArm, gp.pose); this.lArm.visible = id !== 'fish';   // one hand is plenty for a fish
  }
  // arm transforms for a gun: the pose baked onto that gun in arms.glb, else (procedural guns) the pose of a similar
  // modelled gun shifted by how far apart the two sit in the hand-tuned table; no arms.glb -> the hand-tuned table
  gripFor(id) {
    const P = this.armPoses; if (!P) return this.grips[id];
    if (this.gripCache[id]) return this.gripCache[id];
    const k = P[id] ? id : POSE_OF[id] || 'ar', g0 = this.grips[id], gk = this.grips[k];
    const tr = (s) => { const v = P[k][s], e = new THREE.Euler().setFromQuaternion(new THREE.Quaternion(v[3], v[4], v[5], v[6])); return [0, 1, 2].map((i) => v[i] + (P[id] ? 0 : g0[s][i] - gk[s][i])).concat([e.x, e.y, e.z]); };
    return (this.gripCache[id] = { r: tr('r'), l: tr('l'), pose: k });
  }
  resize(aspect) { this.camera.aspect = aspect; this.camera.updateProjectionMatrix(); }
  muzzleWorld(camera, out) {
    // convert viewmodel-space muzzle into world-space position near the camera
    const md = this.models[this.cur].userData.muzzle; const p = md.clone();
    this.models[this.cur].localToWorld(p); // viewmodel space (camera-relative)
    p.applyMatrix4(camera.matrixWorld); return out.copy(p);
  }
  ejectWorld(camera, out) { const ud = this.models[this.cur].userData; const p = (ud.eject || ud.muzzle).clone(); this.models[this.cur].localToWorld(p); p.applyMatrix4(camera.matrixWorld); return out.copy(p); }
  update(dt, p) {
    // p: {ads, moving, speed, sprint, lookDX, lookDY, grounded, sliding, fovMul, reloadT, reloadDur, swapT}
    const s = this.state; const id = this.cur; if (!id) return;
    const w = this.models[id]; const ud = w.userData;
    s.ads += ((p.ads ? 1 : 0) - s.ads) * Math.min(1, dt * (p.ads ? 14 : 12));
    s.sprint += ((p.sprint ? 1 : 0) - s.sprint) * Math.min(1, dt * 9);
    s.slide += ((p.sliding ? 1 : 0) - s.slide) * Math.min(1, dt * 10);
    s.kick *= Math.exp(-dt * 16); s.kickRot *= Math.exp(-dt * 13); s.land *= Math.exp(-dt * 8);
    s.swayX += ((-p.lookDX * 0.0009) - s.swayX) * Math.min(1, dt * 10); s.swayY += ((p.lookDY * 0.0009) - s.swayY) * Math.min(1, dt * 10);
    if (p.moving && p.grounded) s.bobT += dt * (p.sprint ? 13 : 9) * Math.max(0.5, p.speed);
    const bobAmt = (1 - s.ads * 0.9) * (p.moving && p.grounded ? 1 : 0);
    const bx = Math.sin(s.bobT) * 0.012 * bobAmt * (1 + s.sprint), by = -Math.abs(Math.cos(s.bobT)) * 0.01 * bobAmt * (1 + s.sprint);
    // ADS target: put sight axis exactly on camera axis
    const sight = ud.sight; const adsPos = new THREE.Vector3(-sight.x, -sight.y, ud.adsZ ?? -0.2);
    const pos = new THREE.Vector3().lerpVectors(this.hip, adsPos, s.ads);
    pos.x += bx + s.swayX * (1 - s.ads * 0.8); pos.y += by + s.swayY * (1 - s.ads * 0.8) - s.land * 0.03;
    pos.z += s.kick * (1 - s.ads * 0.45);
    // reload / swap dips
    const rl = p.reloadT > 0 ? Math.sin(Math.min(1, 1 - p.reloadT / p.reloadDur) * Math.PI) : 0;
    const sw = p.swapT > 0 ? p.swapT / p.swapDur : 0;
    pos.y -= sw * 0.3 + rl * 0.04; pos.y -= s.sprint * 0.04; pos.x -= s.sprint * 0.02;
    this.weaponPivot.position.copy(pos);
    const rx = s.kickRot * (1 - s.ads * 0.5) + s.sprint * -0.45 + sw * -0.6 + rl * 0.25 - s.swayY * 3;
    const ry = s.sprint * 0.6 + s.swayX * 4 * (1 - s.ads);
    const rz = s.sprint * 0.25 + rl * 0.5 + s.slide * 0.35 + Math.sin(s.bobT * 0.5) * 0.01 * bobAmt;
    this.weaponPivot.rotation.set(rx, ry, rz);
    // a revive in progress: the gun drops out of the way (both the reviver and the one being hauled up)
    s.lower += ((s.rv >= 0 ? 1 : 0) - s.lower) * Math.min(1, dt * 7);
    if (s.lower > 0.001) { this.weaponPivot.position.y -= 0.34 * s.lower; this.weaponPivot.position.x += 0.05 * s.lower; this.weaponPivot.rotation.x -= 0.6 * s.lower; }
    if (id === 'fish') { // Steve: a lazy idle wiggle, and on a slap a big limp flop that wobbles out
      s.flop = Math.max(0, (s.flop || 0) - dt * 1.8); const k = s.flop, u = 1 - k, t = performance.now() * 0.001;
      const whack = k > 0 ? Math.sin(Math.min(1, u / 0.25) * Math.PI * 0.5) * (u < 0.25 ? 1 : Math.max(0, 1 - (u - 0.25) / 0.3)) : 0;   // overhand swing down and back
      const wob = k > 0 ? Math.sin(u * Math.PI * 7) * k * 0.5 : 0;                                                                    // the body keeps flapping after
      w.rotation.set(0.1 - whack * 1.3, 1.3 + wob * 0.4, 0.22 + Math.sin(t * 2.3) * 0.06 + wob); w.position.y = -0.028 - whack * 0.05;
    }
    // magazine / pump / shells animation
    if (ud.mag) { const k = p.reloadT > 0 ? 1 - p.reloadT / p.reloadDur : 0; const out = k > 0.15 && k < 0.6 ? Math.min(1, (k - 0.15) / 0.12) : k >= 0.6 && k < 0.78 ? 1 - (k - 0.6) / 0.18 : 0; ud.mag.position.y = -0.08 - out * 0.25; ud.mag.visible = out < 0.95; this.lArm.position.y = this.gp.l[1] - out * 0.15; this.lArm.position.z = this.gp.l[2] + out * 0.22; }
    if (ud.pump) { s.pump = Math.max(0, s.pump - dt * 5.5); const k = s.pump > 0 ? Math.sin((1 - s.pump) * Math.PI) : 0; ud.pump.position.z = -0.32 + k * 0.07; this.lArm.position.z = this.gp.l[2] + k * 0.07 + (p.reloadT > 0 ? 0.1 : 0); }
    if (ud.warhead) ud.warhead.visible = p.loaded;
    if (ud.core) ud.core.material.emissiveIntensity = 0.9 + Math.sin(performance.now() * 0.012) * 0.4;
    if (CAMO) { const t = performance.now() * 0.001; CAMO.emissiveMap.offset.y = (t * 0.08) % 1; CAMO_U.uTime.value = t; CAMO_U.uGlow.value.setHSL(0.5 + 0.06 * Math.sin(t * 0.6), 0.85, 0.55); }   // cyan drifting toward blue and back
    // free-hand actions (melee / grenade)
    const fh = this.lHandFree;
    if (s.rv >= 0 && s.rvRole === 'reviver') {
      const t = s.rv, P = SLAP_POSE, Q = REVIVE_POSE, o = _pose;
      fh.visible = true; this.freeArm.visible = true; this.knife.visible = false; this.nade.visible = false; this.injector.visible = false;
      if (t < 0.3) poseLerp(P.hidden, Q.grab, easeOutCubic(t / 0.3), o);
      else if (t < 0.62) poseLerp(Q.grab, Q.pull, easeInOutCubic((t - 0.3) / 0.32), o);
      else if (t < 0.86) poseLerp(Q.pull, P.wind, easeInOutCubic((t - 0.62) / 0.24), o);
      else {
        poseLerp(P.wind, P.hit, clamp01((swing(t) + 1) / 2.1), o);
        const back = smooth(1.22, 1.3, t) * (1 - smooth(1.45, 1.58, t)); o.r[1] += 0.6 * back; o.r[2] -= 1.1 * back;   // the backhand leads with the knuckles
        if (t > 2.0) poseLerp(o, P.hidden, easeInOutCubic(clamp01((t - 2.0) / 0.45)), o);
      }
      fh.position.set(o.p[0], o.p[1], o.p[2]); fh.rotation.set(o.r[0], o.r[1], o.r[2]);
    } else if (s.melee > 0) {
      // knife: quick wind-up, fast slash in a clear arc, short hold on the follow-through, smooth return (0.42 s)
      s.melee = Math.max(0, s.melee - dt / MELEE_T); const k = 1 - s.melee;
      fh.visible = true; this.knife.visible = true; this.freeArm.visible = true; this.nade.visible = false;
      const P = MELEE_POSE; let a, b, e, arc = 0;
      if (k < 0.18) { a = P.hidden; b = P.wind; e = easeOutCubic(k / 0.18); }                                  // wind-up: pull back and up
      else if (k < 0.34) { const t = (k - 0.18) / 0.16; a = P.wind; b = P.follow; e = easeInOutQuint(t); arc = Math.sin(Math.PI * t); }   // the slash
      else if (k < 0.52) { a = P.follow; b = P.follow; e = 0; }                                                // hold the follow-through
      else { a = P.follow; b = P.hidden; e = easeInOutCubic((k - 0.52) / 0.48); }                             // smooth return out of view
      fh.position.set(lerp(a.p[0], b.p[0], e), lerp(a.p[1], b.p[1], e) - arc * 0.03, lerp(a.p[2], b.p[2], e) - arc * 0.16);   // the arc pushes out through the middle
      fh.rotation.set(lerp(a.r[0], b.r[0], e) + arc * 0.25, lerp(a.r[1], b.r[1], e), lerp(a.r[2], b.r[2], e));
      this.knife.position.set(0, 0, -0.08); this.knife.rotation.set(0, 0, Math.PI / 2);
      const dip = k < 0.52 ? Math.sin(Math.min(1, k / 0.34) * Math.PI * 0.5) : 1 - easeInOutCubic((k - 0.52) / 0.48);   // gun tucks away for the swing
      this.weaponPivot.position.x += 0.1 * dip; this.weaponPivot.position.y -= 0.14 * dip; this.weaponPivot.rotation.z -= 0.25 * dip;
    } else if (s.throw > 0) {
      s.throw = Math.max(0, s.throw - dt * 2.6); const k = 1 - s.throw;
      fh.visible = true; this.nade.visible = k < 0.55; this.knife.visible = false; this.freeArm.visible = true;
      const wind = k < 0.45 ? k / 0.45 : 1 - (k - 0.45) / 0.55;
      fh.position.set(-0.18, -0.12 + wind * 0.12, -0.3 + wind * 0.12 - (k > 0.45 ? (k - 0.45) * 0.6 : 0)); fh.rotation.set(0.4 - wind * 1.2, 0.3, 0.2);
      this.nade.position.set(0, 0.0, -0.09);
      this.weaponPivot.position.y -= 0.08 * Math.sin(k * Math.PI);
    } else if (s.inject > 0) {
      s.inject = Math.max(0, s.inject - dt / 1.6); const k = 1 - s.inject;
      fh.visible = true; this.injector.visible = true; this.knife.visible = false; this.nade.visible = false; this.freeArm.visible = true;
      const stab = k < 0.4 ? k / 0.4 : k < 0.7 ? 1 : 1 - (k - 0.7) / 0.3;
      fh.position.set(-0.12 + stab * 0.14, -0.16 + stab * 0.03, -0.32 + stab * 0.08); fh.rotation.set(0.2, 0.9 - stab * 0.5, 0.3);
      this.injector.position.set(0, 0.02, -0.08); this.weaponPivot.position.y -= 0.25 * Math.sin(Math.min(1, k * 1.3) * Math.PI);
    } else if (s.slap > 0) {
      s.slap = Math.max(0, s.slap - dt / 0.62); const k = 1 - s.slap, P = SLAP_POSE; let a, b, e;
      fh.visible = true; this.freeArm.visible = true; this.knife.visible = false; this.nade.visible = false; this.injector.visible = false;
      if (k < 0.3) { a = P.hidden; b = P.wind; e = easeOutCubic(k / 0.3); }                    // wind out wide
      else if (k < 0.42) { a = P.wind; b = P.hit; e = easeInOutQuint((k - 0.3) / 0.12); }       // the slap: fast and flat
      else if (k < 0.56) { a = P.hit; b = P.hit; e = 0; }                                       // follow-through
      else { a = P.hit; b = P.hidden; e = easeInOutCubic((k - 0.56) / 0.44); }                  // drop away
      fh.position.set(lerp(a.p[0], b.p[0], e), lerp(a.p[1], b.p[1], e), lerp(a.p[2], b.p[2], e)); fh.rotation.set(lerp(a.r[0], b.r[0], e), lerp(a.r[1], b.r[1], e), lerp(a.r[2], b.r[2], e));
      const dip = Math.sin(Math.min(1, k / 0.56) * Math.PI * 0.5) * (k < 0.56 ? 1 : 1 - easeInOutCubic((k - 0.56) / 0.44));   // gun tucks down and right
      this.weaponPivot.position.x += 0.08 * dip; this.weaponPivot.position.y -= 0.16 * dip; this.weaponPivot.rotation.z -= 0.2 * dip;
    } else { fh.visible = false; this.injector.visible = false; }
    this.camera.fov = 64 * (1 - s.ads * 0.15);
    this.camera.updateProjectionMatrix();
  }
  fireKick(weapon) { this.state.kick += weapon.kick; this.state.kickRot += weapon.kick * 1.4; if (weapon.id === 'sg') this.state.pump = 1; }
}
