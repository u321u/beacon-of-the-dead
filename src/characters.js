import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { fabricTexture, metalTexture } from './textures.js';

// ---------- shared materials (built lazily per loading stage) ----------
const M = {};
export function mats() {
  if (M.ready) return M;
  M.uniform = new THREE.MeshStandardMaterial({ map: fabricTexture(3, [78, 76, 62]), roughness: 0.92 });
  M.uniformOp = new THREE.MeshStandardMaterial({ map: fabricTexture(4, [92, 96, 74]), roughness: 0.92 });
  M.plate = new THREE.MeshStandardMaterial({ map: fabricTexture(5, [60, 62, 50]), roughness: 0.88 });
  M.plateOp = new THREE.MeshStandardMaterial({ map: fabricTexture(6, [130, 112, 82]), roughness: 0.88 });
  M.pouch = new THREE.MeshStandardMaterial({ map: fabricTexture(7, [52, 54, 44]), roughness: 0.9 });
  M.glove = new THREE.MeshStandardMaterial({ color: '#1d1b19', roughness: 0.75 });
  M.boot = new THREE.MeshStandardMaterial({ color: '#2a221c', roughness: 0.8 });
  M.helmet = new THREE.MeshStandardMaterial({ color: '#5c5a48', roughness: 0.7, metalness: 0.1 });
  M.black = new THREE.MeshStandardMaterial({ color: '#141414', roughness: 0.6, metalness: 0.3 });
  M.gun = new THREE.MeshStandardMaterial({ color: '#1e1e1f', roughness: 0.45, metalness: 0.6, envMapIntensity: 0.5 });
  M.wolf = new THREE.MeshStandardMaterial({ map: fabricTexture(8, [118, 118, 120]), roughness: 0.85 });
  M.wolfDark = new THREE.MeshStandardMaterial({ color: '#3b3a3c', roughness: 0.85 });
  M.boar = new THREE.MeshStandardMaterial({ map: fabricTexture(9, [104, 72, 54]), roughness: 0.85 });
  M.tusk = new THREE.MeshStandardMaterial({ color: '#d8ccb0', roughness: 0.5 });
  M.eye = new THREE.MeshStandardMaterial({ color: '#0a0a0a', roughness: 0.15, metalness: 0.2 });
  M.robot = new THREE.MeshStandardMaterial({ color: '#e9e8e4', roughness: 0.32, metalness: 0.08, envMapIntensity: 0.55 });
  M.robotJoint = new THREE.MeshStandardMaterial({ color: '#232527', roughness: 0.5, metalness: 0.6 });
  M.visor = new THREE.MeshStandardMaterial({ color: '#05080a', roughness: 0.08, metalness: 0.5, emissive: '#3fd0ff', emissiveIntensity: 0.12, envMapIntensity: 0.7 });
  M.core = new THREE.MeshStandardMaterial({ color: '#401008', emissive: '#ff5a2a', emissiveIntensity: 1.1 });
  M.dog = new THREE.MeshStandardMaterial({ color: '#6a6c6e', map: metalTexture(31, [210, 210, 210]), roughness: 0.45, metalness: 0.45, envMapIntensity: 0.6 });
  M.dogLens = new THREE.MeshStandardMaterial({ color: '#100404', emissive: '#ff3a20', emissiveIntensity: 0.9 });
  M.exo = new THREE.MeshStandardMaterial({ color: '#6a6e72', map: metalTexture(41, [220, 220, 220]), roughness: 0.45, metalness: 0.5, envMapIntensity: 0.6 });
  M.exoDark = new THREE.MeshStandardMaterial({ color: '#232527', roughness: 0.55, metalness: 0.7 });
  M.exoAccent = new THREE.MeshStandardMaterial({ color: '#b5651d', roughness: 0.5, metalness: 0.4 });
  M.bossAccent = new THREE.MeshStandardMaterial({ color: '#8e1f1f', roughness: 0.45, metalness: 0.5 });
  M.piston = new THREE.MeshStandardMaterial({ color: '#b8bcc0', roughness: 0.2, metalness: 0.95, envMapIntensity: 0.6 });
  M.cells = new THREE.MeshStandardMaterial({ color: '#2a1400', emissive: '#ffa030', emissiveIntensity: 1.0 });
  M.exoVisor = new THREE.MeshStandardMaterial({ color: '#100604', roughness: 0.1, metalness: 0.5, emissive: '#ff6a20', emissiveIntensity: 0.35 });
  M.shadowOnly = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false });
  M.ready = true; return M;
}

const geoCache = new Map();
function rbox(w, h, d, r = 0.03) { const k = `rb${w},${h},${d},${r}`; if (!geoCache.has(k)) geoCache.set(k, new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2 - 0.001, h / 2 - 0.001, d / 2 - 0.001))); return geoCache.get(k); }
function cap(r, l) { const k = `cp${r},${l}`; if (!geoCache.has(k)) geoCache.set(k, new THREE.CapsuleGeometry(r, l, 4, 10)); return geoCache.get(k); }
function cyl(rt, rb, h, s = 12) { const k = `cy${rt},${rb},${h},${s}`; if (!geoCache.has(k)) geoCache.set(k, new THREE.CylinderGeometry(rt, rb, h, s)); return geoCache.get(k); }
function sph(r, ws = 16, hs = 12) { const k = `sp${r},${ws}`; if (!geoCache.has(k)) geoCache.set(k, new THREE.SphereGeometry(r, ws, hs)); return geoCache.get(k); }
function cone(r, h, s = 10) { const k = `co${r},${h}`; if (!geoCache.has(k)) geoCache.set(k, new THREE.ConeGeometry(r, h, s)); return geoCache.get(k); }

function part(parent, geo, mat, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1) {
  const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.set(rx, ry, rz); m.scale.set(sx, sy, sz); m.castShadow = true; m.receiveShadow = true; parent.add(m); return m;
}
function joint(parent, x, y, z, name) { const g = new THREE.Group(); g.position.set(x, y, z); g.name = name; parent.add(g); return g; }

// ---------- Rifle used by NPC mercs (simplified) ----------
export function npcRifle() {
  const m = mats(); const g = new THREE.Group();
  part(g, rbox(0.07, 0.11, 0.42, 0.01), m.gun, 0, 0, -0.1);
  part(g, cyl(0.014, 0.014, 0.36), m.gun, 0, 0.02, -0.48, Math.PI / 2);
  part(g, rbox(0.06, 0.07, 0.24, 0.01), m.black, 0, -0.01, 0.2);
  part(g, rbox(0.04, 0.14, 0.06, 0.01), m.black, 0, -0.1, -0.05, 0.25);
  part(g, rbox(0.055, 0.06, 0.12, 0.01), m.gun, 0, 0.09, -0.12);
  const muzzle = joint(g, 0, 0.02, -0.68, 'muzzle'); g.userData.muzzle = muzzle; return g;
}

// ---------- Humanoid rig ----------
// kind: 'merc' | 'operator' | 'robot' | 'exo' | 'boss'
export function buildHumanoid(kind, variant = 0) {
  const m = mats(); const R = new THREE.Group(); const J = {};
  const S = kind === 'boss' ? 1.55 : kind === 'exo' ? 1.18 : 1;
  const isRobot = kind === 'robot', isExo = kind === 'exo' || kind === 'boss', isOp = kind === 'operator';
  const cloth = isOp ? m.uniformOp : m.uniform;
  const body = new THREE.Group(); body.scale.setScalar(S); R.add(body);
  J.hips = joint(body, 0, 0.98, 0, 'hips');
  J.spine = joint(J.hips, 0, 0.1, 0, 'spine');
  J.chest = joint(J.spine, 0, 0.26, 0, 'chest');
  J.neck = joint(J.chest, 0, 0.27, 0, 'neck');
  J.head = joint(J.neck, 0, 0.1, 0, 'head');

  // pelvis/torso
  if (isRobot) {
    part(J.hips, rbox(0.3, 0.16, 0.2, 0.06), m.robot, 0, 0, 0);
    part(J.spine, cyl(0.07, 0.08, 0.2), m.robotJoint, 0, 0.1, 0);
    part(J.chest, rbox(0.4, 0.34, 0.24, 0.09), m.robot, 0, 0.1, 0);
    part(J.chest, rbox(0.3, 0.1, 0.2, 0.04), m.robotJoint, 0, -0.08, 0);
    J.core = part(J.chest, sph(0.055), m.core, 0, 0.12, 0.115, 0, 0, 0, 1, 1, 0.5);
    part(J.neck, cyl(0.04, 0.05, 0.1), m.robotJoint, 0, 0.0, 0);
    part(J.head, rbox(0.2, 0.25, 0.22, 0.09), m.robot, 0, 0.1, 0);
    part(J.head, rbox(0.17, 0.09, 0.03, 0.03), m.visor, 0, 0.12, 0.105);
  } else if (isExo) {
    const acc = kind === 'boss' ? m.bossAccent : m.exoAccent;
    part(J.hips, rbox(0.42, 0.2, 0.28, 0.04), m.exo, 0, 0, 0);
    part(J.hips, rbox(0.46, 0.06, 0.3, 0.02), m.exoDark, 0, 0.1, 0);
    part(J.spine, rbox(0.3, 0.22, 0.22, 0.04), cloth, 0, 0.1, 0);
    part(J.chest, rbox(0.62, 0.42, 0.36, 0.07), m.exo, 0, 0.12, 0.02);
    part(J.chest, rbox(0.5, 0.18, 0.06, 0.02), acc, 0, 0.18, 0.21);
    for (const s of [-1, 1]) part(J.chest, rbox(0.24, 0.16, 0.34, 0.05), m.exo, s * 0.36, 0.3, 0); // pauldrons
    // back power pack (weak point)
    part(J.chest, rbox(0.46, 0.5, 0.2, 0.04), m.exoDark, 0, 0.1, -0.27);
    J.core = part(J.chest, rbox(0.3, 0.3, 0.05, 0.02), m.cells, 0, 0.12, -0.38);
    for (const s of [-1, 1]) part(J.chest, cyl(0.035, 0.035, 0.5), m.piston, s * 0.2, 0.0, -0.28);
    if (kind === 'boss') { J.chestCore = part(J.chest, sph(0.09), m.core, 0, 0.1, 0.22, 0, 0, 0, 1, 1, 0.5); J.chestCore.visible = false; }
    part(J.neck, cyl(0.08, 0.1, 0.12), m.exoDark, 0, 0, 0);
    part(J.head, rbox(0.26, 0.28, 0.28, 0.1), m.exo, 0, 0.1, 0);
    part(J.head, rbox(0.22, 0.07, 0.04, 0.02), m.exoVisor, 0, 0.12, 0.135);
    part(J.head, rbox(0.3, 0.12, 0.2, 0.04), m.exoDark, 0, 0.0, 0.04);
  } else {
    // human: pelvis, belt, torso, plate carrier, pouches
    part(J.hips, rbox(0.38, 0.24, 0.24, 0.08), cloth, 0, 0, 0);
    part(J.hips, rbox(0.37, 0.06, 0.25, 0.02), m.pouch, 0, 0.08, 0);
    part(J.spine, rbox(0.36, 0.28, 0.22, 0.09), cloth, 0, 0.1, 0);
    part(J.chest, rbox(0.46, 0.36, 0.26, 0.11), cloth, 0, 0.1, 0);
    const pc = isOp ? m.plateOp : m.plate;
    part(J.chest, rbox(0.4, 0.36, 0.08, 0.025), pc, 0, 0.1, 0.14);
    part(J.chest, rbox(0.4, 0.36, 0.07, 0.025), pc, 0, 0.1, -0.14);
    for (const s of [-1, 1]) part(J.chest, rbox(0.04, 0.05, 0.24, 0.01), pc, s * 0.16, 0.28, 0);
    for (const x of [-0.12, 0, 0.12]) part(J.chest, rbox(0.1, 0.13, 0.06, 0.015), m.pouch, x, 0.0, 0.2);
    part(J.chest, rbox(0.12, 0.08, 0.04, 0.01), m.pouch, 0.1, 0.18, 0.165);
    part(J.chest, rbox(0.22, 0.24, 0.1, 0.03), m.pouch, 0, 0.08, -0.19); // hydration/back panel
    part(J.neck, cyl(0.055, 0.065, 0.1), cloth, 0, 0, 0);
    // head base (balaclava)
    part(J.head, sph(0.105), m.black, 0, 0.1, 0, 0, 0, 0, 1, 1.12, 1.05);
    if (isOp) {
      part(J.head, sph(0.13, 18, 12), m.helmet, 0, 0.15, -0.005, 0, 0, 0, 1, 0.82, 1.05);
      part(J.head, rbox(0.12, 0.04, 0.02, 0.008), m.black, 0, 0.21, 0.125); // NVG mount
      for (const s of [-1, 1]) { part(J.head, cyl(0.055, 0.055, 0.04, 14), m.black, s * 0.125, 0.1, 0, 0, 0, Math.PI / 2); part(J.head, rbox(0.02, 0.1, 0.02, 0.005), m.black, s * 0.13, 0.17, 0); }
    } else if (variant === 0) { // wolf mask
      part(J.head, sph(0.13, 18, 12), m.wolf, 0, 0.12, 0, 0, 0, 0, 1, 1.05, 1.05);
      part(J.head, cyl(0.045, 0.075, 0.17, 10), m.wolf, 0, 0.07, 0.14, Math.PI / 2 + 0.2, 0, 0, 1, 1, 0.85);
      part(J.head, sph(0.03), m.eye, 0, 0.09, 0.225);
      for (const s of [-1, 1]) {
        part(J.head, cone(0.045, 0.12, 4), m.wolf, s * 0.075, 0.27, -0.01, 0, Math.PI / 4, s * -0.2);
        part(J.head, cone(0.03, 0.08, 4), m.wolfDark, s * 0.075, 0.26, 0.005, 0, Math.PI / 4, s * -0.2);
        part(J.head, sph(0.02), m.eye, s * 0.05, 0.16, 0.115);
      }
      part(J.head, rbox(0.2, 0.03, 0.1, 0.01), m.wolfDark, 0, 0.21, 0.04);
    } else { // boar mask
      part(J.head, sph(0.135, 18, 12), m.boar, 0, 0.11, 0.0, 0, 0, 0, 1.05, 1, 1.05);
      part(J.head, cyl(0.065, 0.08, 0.13, 12), m.boar, 0, 0.06, 0.15, Math.PI / 2, 0, 0);
      part(J.head, cyl(0.067, 0.067, 0.01, 12), m.wolfDark, 0, 0.06, 0.218, Math.PI / 2, 0, 0);
      for (const s of [-1, 1]) {
        part(J.head, sph(0.012), m.eye, s * 0.025, 0.06, 0.225);
        part(J.head, cone(0.014, 0.09, 6), m.tusk, s * 0.06, 0.04, 0.16, -0.4, 0, s * 0.5);
        part(J.head, cone(0.04, 0.08, 4), m.boar, s * 0.1, 0.23, -0.02, 0, 0, s * -0.7);
        part(J.head, sph(0.018), m.eye, s * 0.055, 0.15, 0.12);
      }
      part(J.head, rbox(0.04, 0.06, 0.18, 0.01), m.wolfDark, 0, 0.24, -0.02); // bristle ridge
    }
  }

  // limbs
  for (const s of [-1, 1]) {
    const L = s < 0 ? 'l' : 'r';
    const sh = joint(J.chest, s * (isExo ? 0.36 : 0.25), 0.22, 0, L + 'Shoulder');
    const up = joint(sh, 0, 0, 0, L + 'Upper');
    const fo = joint(up, 0, -0.28, 0, L + 'Fore');
    const ha = joint(fo, 0, -0.26, 0, L + 'Hand');
    const th = joint(J.hips, s * 0.1, -0.06, 0, L + 'Thigh');
    const sn = joint(th, 0, -0.44, 0, L + 'Shin');
    const ft = joint(sn, 0, -0.43, 0, L + 'Foot');
    Object.assign(J, { [L + 'Shoulder']: sh, [L + 'Upper']: up, [L + 'Fore']: fo, [L + 'Hand']: ha, [L + 'Thigh']: th, [L + 'Shin']: sn, [L + 'Foot']: ft });
    if (isRobot) {
      part(up, sph(0.06), m.robotJoint); part(up, cap(0.05, 0.16), m.robot, 0, -0.14, 0);
      part(fo, sph(0.045), m.robotJoint); part(fo, cap(0.045, 0.15), m.robot, 0, -0.13, 0);
      part(ha, rbox(0.06, 0.1, 0.08, 0.02), m.robotJoint, 0, -0.04, 0);
      part(th, sph(0.07), m.robotJoint); part(th, cap(0.065, 0.26), m.robot, 0, -0.22, 0);
      part(sn, sph(0.055), m.robotJoint); part(sn, cap(0.055, 0.26), m.robot, 0, -0.21, 0);
      part(ft, rbox(0.09, 0.06, 0.2, 0.02), m.robot, 0, -0.03, 0.04);
    } else if (isExo) {
      const acc = kind === 'boss' ? m.bossAccent : m.exoAccent;
      part(up, rbox(0.17, 0.3, 0.17, 0.04), m.exo, 0, -0.14, 0); part(up, cyl(0.025, 0.025, 0.28), m.piston, s * 0.1, -0.14, -0.05);
      part(fo, rbox(0.19, 0.28, 0.19, 0.04), m.exo, 0, -0.13, 0); part(fo, rbox(0.2, 0.06, 0.2, 0.02), acc, 0, -0.02, 0);
      part(ha, rbox(0.14, 0.13, 0.14, 0.03), m.exoDark, 0, -0.05, 0);
      part(th, rbox(0.22, 0.42, 0.22, 0.05), m.exo, 0, -0.21, 0); part(th, cyl(0.03, 0.03, 0.4), m.piston, s * 0.13, -0.22, 0.05);
      part(sn, rbox(0.2, 0.42, 0.22, 0.05), m.exo, 0, -0.2, 0.01); part(sn, rbox(0.16, 0.14, 0.06, 0.02), acc, 0, -0.06, 0.12);
      part(ft, rbox(0.2, 0.1, 0.34, 0.03), m.exoDark, 0, -0.04, 0.06);
    } else {
      part(up, cap(0.065, 0.22), cloth, 0, -0.13, 0); part(up, sph(0.075), cloth, 0, 0, 0); part(up, rbox(0.12, 0.09, 0.12, 0.03), m.pouch, 0, -0.03, 0); // shoulder pad
      part(fo, cap(0.056, 0.2), cloth, 0, -0.12, 0); part(fo, sph(0.06), cloth, 0, 0, 0);
      part(ha, rbox(0.07, 0.1, 0.09, 0.025), m.glove, 0, -0.04, 0);
      part(th, cap(0.09, 0.32), cloth, 0, -0.21, 0); part(th, rbox(0.08, 0.12, 0.1, 0.02), m.pouch, s * 0.07, -0.16, 0);
      part(sn, cap(0.072, 0.3), cloth, 0, -0.2, 0); part(sn, sph(0.08), cloth, 0, 0, 0); part(sn, rbox(0.11, 0.1, 0.06, 0.03), m.pouch, 0, -0.02, 0.06); // knee pad
      part(ft, rbox(0.12, 0.11, 0.27, 0.035), m.boot, 0, -0.03, 0.05); part(ft, cap(0.068, 0.06), m.boot, 0, 0.04, 0);
    }
  }
  // weapons held
  if (kind === 'merc' || kind === 'operator') {
    const gun = npcRifle(); gun.position.set(0.09, 0.08, 0.3); gun.rotation.set(0, Math.PI, 0); J.chest.add(gun); J.gun = gun; J.muzzle = gun.userData.muzzle;
  } else if (isRobot) {
    // integrated arm emitter
    part(J.rFore, cyl(0.035, 0.05, 0.16), m.robotJoint, 0, -0.22, 0.05, Math.PI / 2);
    J.muzzle = joint(J.rFore, 0, -0.22, 0.16, 'muzzle');
  } else if (isExo) {
    const g = new THREE.Group(); J.rFore.add(g); g.position.set(0, -0.25, 0.1);
    part(g, rbox(0.18, 0.18, 0.36, 0.03), m.exoDark, 0, 0, 0.05);
    for (let k = 0; k < 6; k++) { const a = k / 6 * Math.PI * 2; part(g, cyl(0.016, 0.016, 0.5, 6), m.gun, Math.cos(a) * 0.05, Math.sin(a) * 0.05, 0.42, Math.PI / 2); }
    J.minigun = g; J.muzzle = joint(g, 0, 0, 0.68, 'muzzle');
    // shoulder rocket pod
    const pod = new THREE.Group(); J.chest.add(pod); pod.position.set(-0.32, 0.5, -0.05);
    part(pod, rbox(0.24, 0.2, 0.36, 0.03), kind === 'boss' ? m.bossAccent : m.exo);
    for (const x of [-0.06, 0.06]) for (const y of [-0.05, 0.05]) part(pod, cyl(0.035, 0.035, 0.02, 8), m.black, x, y, 0.18, Math.PI / 2);
    J.pod = joint(pod, 0, 0, 0.25, 'pod');
  }
  R.userData.joints = J; R.userData.scale = S;
  R.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return R;
}

// Aim/locomotion animation for humanoids. st: {phase, speed(0..1), aimPitch, recoil, crouch, kind}
export function animateHumanoid(rig, st, dt) {
  const J = rig.userData.joints; const p = st.phase; const sp = st.speed;
  const swing = Math.sin(p) * 0.65 * sp, swing2 = Math.sin(p + Math.PI) * 0.65 * sp;
  const bob = Math.abs(Math.sin(p)) * 0.04 * sp;
  const crouch = st.crouch || 0;
  J.hips.position.y = 0.98 - bob - crouch * 0.35;
  J.lThigh.rotation.x = -swing - crouch * 0.9; J.rThigh.rotation.x = -swing2 - crouch * 0.9;
  J.lShin.rotation.x = Math.max(0, Math.sin(p - 1.2)) * 1.0 * sp + crouch * 1.6;
  J.rShin.rotation.x = Math.max(0, Math.sin(p + Math.PI - 1.2)) * 1.0 * sp + crouch * 1.6;
  J.lFoot.rotation.x = -crouch * 0.7; J.rFoot.rotation.x = -crouch * 0.7;
  J.spine.rotation.x = 0.08 * sp + crouch * 0.25; J.spine.rotation.y = Math.sin(p) * 0.06 * sp;
  J.chest.rotation.x = -st.aimPitch * 0.5 - crouch * 0.1;
  J.neck.rotation.x = -st.aimPitch * 0.4;
  const breathe = Math.sin(performance.now() * 0.0018) * 0.015;
  J.chest.position.y = 0.26 + breathe;
  const rc = st.recoil || 0;
  if (st.kind === 'robot') {
    // arm extended forward with emitter
    J.rUpper.rotation.set(-1.45 - rc * 0.3, 0, 0.05); J.rFore.rotation.set(-0.1, 0, 0);
    J.lUpper.rotation.set(swing2 * 0.6, 0, -0.12); J.lFore.rotation.set(-0.3, 0, 0);
  } else if (st.kind === 'exo' || st.kind === 'boss') {
    J.rUpper.rotation.set(-0.25 - rc * 0.15, 0, 0.1); J.rFore.rotation.set(-1.25, 0, 0);
    J.lUpper.rotation.set(swing2 * 0.5 + (st.slam || 0) * -2.5, 0, -0.18); J.lFore.rotation.set(-0.4 - (st.slam || 0) * 0.6, 0, 0);
  } else {
    // two-handed rifle hold
    J.rUpper.rotation.set(-0.55 - rc * 0.25, 0.0, 0.32); J.rFore.rotation.set(-1.25, 0, 0);
    J.lUpper.rotation.set(-1.0 - rc * 0.2, 0, -0.35); J.lFore.rotation.set(-0.8, 0, 0.25);
    if (J.gun) J.gun.position.z = 0.3 - rc * 0.05;
  }
}

// ---------- Robot dog ----------
export function buildRobotDog() {
  const m = mats(); const R = new THREE.Group(); const J = {};
  J.body = joint(R, 0, 0.62, 0, 'body');
  part(J.body, rbox(0.38, 0.22, 0.85, 0.07), m.dog);
  part(J.body, rbox(0.3, 0.06, 0.6, 0.02), m.robotJoint, 0, 0.12, 0);
  J.head = joint(J.body, 0, 0.06, 0.48, 'head');
  part(J.head, rbox(0.24, 0.14, 0.18, 0.05), m.dog);
  J.lens = part(J.head, cyl(0.04, 0.04, 0.03, 12), m.dogLens, 0, 0.0, 0.09, Math.PI / 2);
  for (const s of [-1, 1]) part(J.head, cyl(0.025, 0.025, 0.03, 10), m.dogLens, s * 0.08, 0.02, 0.09, Math.PI / 2);
  // turret
  J.turret = joint(J.body, 0, 0.16, -0.05, 'turret');
  part(J.turret, cyl(0.12, 0.14, 0.08, 14), m.robotJoint);
  J.gun = joint(J.turret, 0, 0.1, 0, 'tgun');
  part(J.gun, rbox(0.16, 0.12, 0.3, 0.03), m.dog, 0, 0, 0.05);
  for (const s of [-1, 1]) part(J.gun, cyl(0.018, 0.018, 0.34, 8), m.gun, s * 0.04, 0, 0.32, Math.PI / 2);
  J.muzzle = joint(J.gun, 0, 0, 0.5, 'muzzle');
  J.legs = [];
  for (const [x, z] of [[-0.2, 0.3], [0.2, 0.3], [-0.2, -0.3], [0.2, -0.3]]) {
    const hip = joint(J.body, x, -0.05, z, 'hip'); part(hip, sph(0.065), m.robotJoint);
    part(hip, rbox(0.08, 0.3, 0.1, 0.03), m.dog, 0, -0.14, 0);
    const knee = joint(hip, 0, -0.28, 0, 'knee'); part(knee, sph(0.045), m.robotJoint);
    part(knee, rbox(0.05, 0.3, 0.06, 0.02), m.robotJoint, 0, -0.14, 0);
    part(knee, sph(0.04), m.black, 0, -0.29, 0);
    J.legs.push({ hip, knee, front: z > 0, side: x });
  }
  R.userData.joints = J;
  R.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  return R;
}
export function animateDog(rig, phase, speed, turretYaw, turretPitch) {
  const J = rig.userData.joints;
  J.legs.forEach((l, i) => {
    const off = (i === 0 || i === 3) ? 0 : Math.PI; // trot gait
    const s = Math.sin(phase + off);
    l.hip.rotation.x = (l.front ? 0.55 : -0.55) * 0 + s * 0.5 * speed + (l.front ? 0.35 : 0.5);
    l.knee.rotation.x = (l.front ? -0.8 : -0.9) - Math.max(0, Math.cos(phase + off)) * 0.6 * speed;
  });
  J.body.position.y = 0.6 + Math.abs(Math.sin(phase * 2)) * 0.02 * speed;
  J.body.rotation.z = Math.sin(phase) * 0.03 * speed;
  J.turret.rotation.y = turretYaw; J.gun.rotation.x = -turretPitch;
  J.head.rotation.y = turretYaw * 0.4;
}

// Player body that only renders into the shadow map (moving body shadow)
export function buildShadowBody() {
  const rig = buildHumanoid('operator');
  const m = mats();
  rig.traverse((o) => { if (o.isMesh) { o.material = m.shadowOnly; o.castShadow = true; o.receiveShadow = false; } });
  return rig;
}
