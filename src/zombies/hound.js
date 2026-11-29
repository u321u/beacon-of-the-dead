import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

// Drowned hounds: Blender-baked bodies (tools/blender/make_hounds_hq.py -> public/models/hounds.glb, one textured
// mesh per variant "h<v>__all" with a per-vertex _region tag) wearing a back-mounted salvage turret
// (tools/blender/make_hound_turret.py -> public/models/hound_turret.glb: tur__saddle / tur__yaw / tur__gun).
// The rig exposes the same joints the robot dog had (body, head, turret, gun, muzzle, legs[{hip, knee}]) so
// Bot's hit spheres, aiming and muzzle code work unchanged; animateHound() replaces animateDog().

let VARIANTS = null;   // [{ geo (skinned), mat }]
let TURRET = null;     // { saddle: [Mesh template], yaw: [...], gun: [...] }
let EYE_MAT = null, EYE_GEO = null;
let FOG_TEX = null;    // soft radial puff for the glowing red mist each hound trails

// glowing fog: additive sprites that rise off the hide and pool round the paws, recycled in a loop
const FOG_BODY = 14, FOG_PAWS = 8;
function fogTexture() {
  if (FOG_TEX) return FOG_TEX;
  const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d');
  const g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.35, 'rgba(255,255,255,0.45)'); g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g; x.fillRect(0, 0, 64, 64); FOG_TEX = new THREE.CanvasTexture(c); return FOG_TEX;
}
function spawnPuff(p, paw) {
  p.userData.age = 0; p.userData.life = paw ? 2.2 + Math.random() * 1.6 : 1.4 + Math.random() * 1.2;
  if (paw) p.userData.base = new THREE.Vector3((Math.random() - 0.5) * 0.6, 0.04 + Math.random() * 0.05, -0.5 + Math.random() * 1.1);
  else p.userData.base = new THREE.Vector3((Math.random() - 0.5) * 0.3, 0.55 + Math.random() * 0.3, -0.45 + Math.random() * 1.0);
  p.userData.drift = new THREE.Vector3((Math.random() - 0.5) * 0.08, paw ? 0.01 : 0.12 + Math.random() * 0.08, (Math.random() - 0.5) * 0.08);
  p.userData.size = paw ? 0.35 + Math.random() * 0.25 : 0.18 + Math.random() * 0.16;
}
function buildFog(R) {
  const tex = fogTexture(); const puffs = [];
  for (let i = 0; i < FOG_BODY + FOG_PAWS; i++) {
    const paw = i >= FOG_BODY;
    const m = new THREE.SpriteMaterial({ map: tex, color: paw ? '#ff2a0c' : '#ff3a14', transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending, fog: true });
    const s = new THREE.Sprite(m); s.userData.paw = paw; s.userData.shadow = false; s.castShadow = false; s.renderOrder = 2;
    spawnPuff(s, paw); s.userData.age = Math.random() * s.userData.life; R.add(s); puffs.push(s);
  }
  return puffs;
}
function animateFog(J, dt, fade = 1) {
  for (const s of J.fog) {
    const u = s.userData; u.age += dt;
    if (u.age > u.life) spawnPuff(s, u.paw);
    const t = u.age / u.life; const env = Math.sin(Math.PI * t);                 // fade in, fade out
    s.position.copy(u.base).addScaledVector(u.drift, u.age);
    const sz = u.size * (0.7 + 0.6 * t); s.scale.set(sz, sz * (u.paw ? 0.45 : 1), 1);
    s.material.opacity = env * (u.paw ? 0.22 : 0.3) * fade;
  }
}

// bind pose, game coords (x side, y up, z forward), matches the Blender sculpt with its head dropped
const W = {
  body: [0, 0.62, -0.05], chest: [0, 0.66, 0.25], neck: [0, 0.74, 0.42], head: [0, 0.77, 0.6], jaw: [0, 0.72, 0.69],
  pelvis: [0, 0.66, -0.38], tail: [0, 0.74, -0.52],
  turret: [0, 0.893, 0.02], gun: [0, 0.983, 0.05], muzzle: [0, 0.983, 0.545],   // make_hound_turret.py v2 prints these (DY 0.0334)
};
const PARENT = { body: null, chest: 'body', neck: 'chest', head: 'neck', jaw: 'head', pelvis: 'body', tail: 'pelvis', turret: 'body', gun: 'turret', muzzle: 'gun' };
const TIP = { body: 'chest', chest: 'neck', neck: 'head', head: [0, 0.8, 0.95], jaw: [0, 0.7, 0.92], pelvis: 'body', tail: [0.03, 0.42, -0.82] };
for (const [L, s] of [['l', -1], ['r', 1]]) {
  Object.assign(W, { [L + 'fU']: [s * 0.14, 0.62, 0.3], [L + 'fL']: [s * 0.14, 0.4, 0.23], [L + 'fP']: [s * 0.125, 0.11, 0.28],
                     [L + 'hU']: [s * 0.1, 0.62, -0.38], [L + 'hL']: [s * 0.12, 0.38, -0.27], [L + 'hP']: [s * 0.12, 0.17, -0.49] });
  Object.assign(PARENT, { [L + 'fU']: 'chest', [L + 'fL']: L + 'fU', [L + 'fP']: L + 'fL', [L + 'hU']: 'pelvis', [L + 'hL']: L + 'hU', [L + 'hP']: L + 'hL' });
  Object.assign(TIP, { [L + 'fU']: L + 'fL', [L + 'fL']: L + 'fP', [L + 'fP']: [s * 0.125, 0.03, 0.37], [L + 'hU']: L + 'hL', [L + 'hL']: L + 'hP', [L + 'hP']: [s * 0.12, 0.03, -0.42] });
}
const BONES = ['body', 'chest', 'neck', 'head', 'jaw', 'pelvis', 'tail', 'lfU', 'lfL', 'lfP', 'rfU', 'rfL', 'rfP', 'lhU', 'lhL', 'lhP', 'rhU', 'rhL', 'rhP'];
// _region ids written by the Blender script -> bones allowed to move those vertices
const REGION_BONES = [
  ['body', 'pelvis', 'chest'], ['chest', 'body', 'neck'], ['neck', 'head'], ['jaw', 'head'],
  ['chest', 'lfU', 'lfL', 'lfP'], ['chest', 'rfU', 'rfL', 'rfP'], ['pelvis', 'lhU', 'lhL', 'lhP'], ['pelvis', 'rhU', 'rhL', 'rhP'], ['pelvis', 'tail'],
];
const EYES = [[-0.047, 0.816, 0.786], [0.047, 0.816, 0.786]];

export const houndReady = () => !!VARIANTS;

export async function loadHoundModels(base = '/models/') {
  try {
    const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js');
    const L = new GLTFLoader(), tl = new THREE.TextureLoader();
    const [hg, tg] = await Promise.all([L.loadAsync(base + 'hounds.glb'), L.loadAsync(base + 'hound_turret.glb')]);
    const found = [];
    hg.scene.updateMatrixWorld(true);
    hg.scene.traverse((o) => {
      if (!o.isMesh) return; const m = /^h(\d+)__all/.exec(o.name) || /^h(\d+)__all/.exec(o.parent ? o.parent.name : ''); if (!m) return;
      found[+m[1]] = { geo: o.geometry.clone().applyMatrix4(o.matrixWorld), src: o.material };
    });
    const list = found.filter(Boolean); if (!list.length) throw new Error('hounds.glb has no h<v>__all meshes');
    const V = [];
    for (let v = 0; v < list.length; v++) {
      const { geo, src } = list[v];
      const ao = await tl.loadAsync(`${base}hound${v}_ao.jpg`).catch(() => null);
      if (ao) { ao.flipY = false; ao.colorSpace = THREE.NoColorSpace; }
      const mat = new THREE.MeshStandardMaterial({ map: src.map, normalMap: src.normalMap, aoMap: ao, aoMapIntensity: 1, roughnessMap: src.roughnessMap || null, roughness: src.roughnessMap ? 1 : 0.6, metalness: 0, envMapIntensity: 0.5 });
      if (src.normalScale) mat.normalScale.copy(src.normalScale);
      mat.userData.zskin = true; V.push({ geo: skin(geo), mat });
    }
    // turret: one merged mesh per part and material (metal / leather), painted with vertex colour
    const metal = new THREE.MeshStandardMaterial({ vertexColors: true, metalness: 0.55, roughness: 0.6, envMapIntensity: 0.7 });
    const leather = new THREE.MeshStandardMaterial({ vertexColors: true, metalness: 0, roughness: 0.72 });
    const lamp = new THREE.MeshStandardMaterial({ color: '#3a0602', emissive: '#ff2410', emissiveIntensity: 3, roughness: 0.3 });
    const buckets = { saddle: { metal: [], leather: [], lamp: [] }, yaw: { metal: [], leather: [], lamp: [] }, gun: { metal: [], leather: [], lamp: [] } };
    tg.scene.updateMatrixWorld(true);
    tg.scene.traverse((o) => {
      if (!o.isMesh) return; let p = o; while (p && !/^tur__/.test(p.name)) p = p.parent; if (!p) return;
      const part = p.name.slice(5).replace(/[._]\d+$/, ''); if (!buckets[part]) return;
      const g = o.geometry.clone().applyMatrix4(o.matrixWorld); for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'color'].includes(k)) g.deleteAttribute(k);
      if (!g.attributes.color) g.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(g.attributes.position.count * 4).fill(1), 4));   // merge needs matching attributes
      buckets[part][/lamp/.test(o.material.name) ? 'lamp' : o.material.metalness > 0.2 ? 'metal' : 'leather'].push(g);
    });
    const T = {};
    for (const part in buckets) {
      T[part] = [];
      for (const [k, geos] of Object.entries(buckets[part])) {
        if (!geos.length) continue; const g = geos.length > 1 ? mergeGeometries(geos, false) : geos[0];
        const pv = W[part === 'saddle' ? 'body' : part === 'yaw' ? 'turret' : 'gun']; g.translate(-pv[0], -pv[1], -pv[2]);   // into the joint's local space
        const m = new THREE.Mesh(g, k === 'metal' ? metal : k === 'lamp' ? lamp : leather); m.castShadow = k !== 'lamp'; m.receiveShadow = true; T[part].push(m);
      }
    }
    if (!T.yaw.length || !T.gun.length) throw new Error('hound_turret.glb missing parts');
    EYE_MAT = new THREE.MeshStandardMaterial({ color: '#2a0806', emissive: '#ff3a14', emissiveIntensity: 2.4, roughness: 0.2 });
    EYE_GEO = mergeGeometries(EYES.map(([x, y, z]) => new THREE.SphereGeometry(0.0095, 10, 8).toNonIndexed().translate(x - W.head[0], y - W.head[1], z - W.head[2])), false);
    VARIANTS = V; TURRET = T; return true;
  } catch (e) { console.warn('hound models unavailable, using the robot dogs', e); VARIANTS = null; return false; }
}

// smooth skinning, as the Drowned: inverse-distance weights to the two nearest allowed bone segments
function skin(geo) {
  const seg = {}; const P3 = (a) => new THREE.Vector3(...a);
  for (const b of BONES) seg[b] = [P3(W[b]), P3(typeof TIP[b] === 'string' ? W[TIP[b]] : TIP[b])];
  const _ab = new THREE.Vector3(), _ap = new THREE.Vector3(), _q = new THREE.Vector3();
  const dist2 = (p, [a, b]) => { _ab.subVectors(b, a); _ap.subVectors(p, a); const t = Math.max(0, Math.min(1, _ap.dot(_ab) / _ab.lengthSq())); return _q.copy(a).addScaledVector(_ab, t).distanceToSquared(p); };
  const P = geo.attributes.position, n = P.count, tag = geo.attributes._region;
  const si = new Uint16Array(n * 4), sw = new Float32Array(n * 4), p = new THREE.Vector3();
  for (let i = 0; i < n; i++) {
    p.fromBufferAttribute(P, i);
    const allow = REGION_BONES[tag ? Math.round(tag.getX(i)) : 0] || REGION_BONES[0];
    const w = allow.map((bn) => [BONES.indexOf(bn), 1 / (dist2(p, seg[bn]) + 1e-4) ** 2]).sort((x, y) => y[1] - x[1]).slice(0, 2);
    const t = w.reduce((a, x) => a + x[1], 0); w.forEach(([bi, wi], k) => { si[i * 4 + k] = bi; sw[i * 4 + k] = wi / t; });
  }
  geo.setAttribute('skinIndex', new THREE.BufferAttribute(si, 4)); geo.setAttribute('skinWeight', new THREE.BufferAttribute(sw, 4));
  geo.computeBoundingSphere(); return geo;
}

export function buildFleshHound(variant = 0) {
  const V = VARIANTS[variant % VARIANTS.length]; const R = new THREE.Group(); const body = new THREE.Group(); R.add(body); const J = {};
  for (const name of [...BONES, 'turret', 'gun', 'muzzle']) {
    const o = new THREE.Object3D(); const pw = PARENT[name] ? W[PARENT[name]] : [0, 0, 0]; const w = W[name];
    o.position.set(w[0] - pw[0], w[1] - pw[1], w[2] - pw[2]); o.userData.rest = o.position.clone();
    (PARENT[name] ? J[PARENT[name]] : body).add(o); J[name] = o; o.name = 'hj:' + name;
  }
  R.updateMatrixWorld(true);
  const mesh = new THREE.SkinnedMesh(V.geo, V.mat); mesh.castShadow = mesh.receiveShadow = true; mesh.userData.shadow = true; mesh.frustumCulled = false;
  R.add(mesh); mesh.bind(new THREE.Skeleton(BONES.map((b) => J[b]))); J.mesh = mesh;
  for (const m of TURRET.saddle) J.body.add(m.clone());
  for (const m of TURRET.yaw) J.turret.add(m.clone());
  for (const m of TURRET.gun) J.gun.add(m.clone());
  const eyes = new THREE.Mesh(EYE_GEO, EYE_MAT); eyes.castShadow = false; eyes.userData.shadow = false; J.head.add(eyes); J.eyes = [eyes];
  J.fog = buildFog(R); J.fogT = performance.now();
  const S = 0.95 + Math.random() * 0.12; body.scale.setScalar(S);
  J.legs = [['lfU', 'lfL', true, -1], ['rfU', 'rfL', true, 1], ['lhU', 'lhL', false, -1], ['rhU', 'rhL', false, 1]].map(([h, k, front, side]) => ({ hip: J[h], knee: J[k], front, side }));
  R.userData.joints = J; R.userData.scale = S; R.userData.flesh = true; return R;
}

// a: Bot.anim (phase, speed, recoil, bite 0..1, snarl time); turretYaw/Pitch relative to the body
export function animateHound(rig, a, turretYaw, turretPitch) {
  const J = rig.userData.joints; const sp = Math.min(1, a.speed); const gal = Math.min(1, Math.max(0, sp * 1.4 - 0.2)); const ph = a.phase, b = a.bite || 0;
  const lerp = (x, y, t) => x + (y - x) * t;
  const off = { lf: 0, rf: lerp(Math.PI, 0.45, gal), lh: lerp(Math.PI, Math.PI + 0.2, gal), rh: lerp(0, Math.PI + 0.65, gal) };
  const A = 0.25 + 0.4 * sp;   // stride
  for (const L of ['l', 'r']) {
    let p = ph + off[L + 'f'], s = Math.sin(p), c = Math.max(0, Math.cos(p));
    J[L + 'fU'].rotation.x = -s * A; J[L + 'fL'].rotation.x = c * 1.05 * sp + 0.05; J[L + 'fP'].rotation.x = c * 0.7 * sp - 0.05;
    p = ph + off[L + 'h']; s = Math.sin(p); c = Math.max(0, Math.cos(p));
    J[L + 'hU'].rotation.x = -s * A * 0.9; J[L + 'hL'].rotation.x = c * 0.6 * sp; J[L + 'hP'].rotation.x = -c * 0.75 * sp;
  }
  const r = J.body.userData.rest;
  J.body.position.set(r.x, r.y - 0.03 * sp + Math.abs(Math.sin(ph)) * 0.035 * sp - b * 0.06, r.z + b * 0.22);   // crouch into a run, lunge on the bite
  J.body.rotation.x = Math.sin(ph) * 0.07 * gal + b * 0.12; J.body.rotation.z = Math.sin(ph) * 0.03 * (1 - gal) * sp;
  J.chest.rotation.x = -Math.sin(ph) * 0.06 * gal; J.pelvis.rotation.x = Math.sin(ph + 0.6) * 0.07 * gal;
  const look = Math.max(-0.7, Math.min(0.7, turretYaw));
  J.neck.rotation.set(Math.sin(ph * 2) * 0.04 * sp - b * 0.35 + 0.05, look * 0.45, 0); J.head.rotation.set(-b * 0.2 + Math.sin(ph * 2 + 0.5) * 0.03 * sp, look * 0.35, 0);
  a.snarl = (a.snarl || 0) + 0.016;
  J.jaw.rotation.x = 0.08 + Math.max(0, Math.sin(a.snarl * 7)) * 0.05 + b * 0.55;   // snapping snarl; gape on the bite
  J.tail.rotation.set(0.25 - 0.2 * sp + Math.sin(ph) * 0.15 * sp, Math.sin(ph * 0.5) * 0.25, 0);
  const now = performance.now(); animateFog(J, Math.min(0.1, (now - J.fogT) / 1000)); J.fogT = now;
  J.turret.rotation.y = turretYaw; J.gun.rotation.x = -turretPitch; J.gun.position.z = J.gun.userData.rest.z - (a.recoil || 0) * 0.025;
}

// death: legs give, the body rolls onto its side; returns true when it should be removed
export function animateHoundDeath(rig, t, side, groundY) {
  const J = rig.userData.joints; const e = Math.min(1, t / 0.45); const k = e * e;
  rig.rotation.z = side * k * 1.4; rig.position.y = groundY + k * 0.12 - Math.max(0, t - 3) * 0.4;   // sinks away after 3 s
  for (const L of ['l', 'r']) { J[L + 'fU'].rotation.x = -0.3 * k; J[L + 'fL'].rotation.x = 0.6 * k; J[L + 'hU'].rotation.x = 0.4 * k; J[L + 'hL'].rotation.x = 0.5 * k; }
  J.neck.rotation.x = 0.4 * k; J.jaw.rotation.x = 0.35 * k; J.tail.rotation.x = 0.6 * k;
  if (t > 1.2) for (const m of J.eyes) m.visible = false;
  if (J.fog) { const now = performance.now(); animateFog(J, Math.min(0.1, (now - J.fogT) / 1000), Math.max(0, 1 - t / 1.5)); J.fogT = now; }   // mist dies with the dog
}
