import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { mergeGeometries, mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { clone as skelClone } from 'three/examples/jsm/utils/SkeletonUtils.js';

// ---------------------------------------------------------------------------
// "The Drowned": original infected dock crews dragged back up out of the harbor.
// Built per-joint with vertex colours so each zombie is ~17 draw calls.
// ---------------------------------------------------------------------------
let MAT, EYE, EYE_HOT, EYE_HQ;
function grime() {
  const S = 128; const c = document.createElement('canvas'); c.width = c.height = S; const x = c.getContext('2d'); const img = x.createImageData(S, S);
  for (let i = 0; i < S * S; i++) { const v = 200 + Math.random() * 55 - (Math.random() < 0.05 ? 90 : 0); img.data[i * 4] = v; img.data[i * 4 + 1] = v; img.data[i * 4 + 2] = v; img.data[i * 4 + 3] = 255; }
  x.putImageData(img, 0, 0); for (let k = 0; k < 40; k++) { x.fillStyle = `rgba(40,20,15,${Math.random() * 0.35})`; x.beginPath(); x.arc(Math.random() * S, Math.random() * S, 2 + Math.random() * 10, 0, 7); x.fill(); }
  // waterlogged, pitted flesh: sunken pores with a dark core and a pale swollen rim (sculpted-figure look)
  // mottled bruising first, then small irregular sores so it reads as rotting skin, not a pattern
  for (let k = 0; k < 18; k++) { x.fillStyle = `rgba(${60 + Math.random() * 40},${50 + Math.random() * 30},20,${0.12 + Math.random() * 0.12})`; x.beginPath(); x.ellipse(Math.random() * S, Math.random() * S, 6 + Math.random() * 16, 4 + Math.random() * 10, Math.random() * 3, 0, 7); x.fill(); }
  for (let k = 0; k < 10; k++) {
    const px = Math.random() * S, py = Math.random() * S, r = 0.8 + Math.random() * Math.random() * 3.5;
    const gr = x.createRadialGradient(px, py, 0, px, py, r * 1.6);
    gr.addColorStop(0, 'rgba(25,12,8,0.7)'); gr.addColorStop(0.55, 'rgba(70,30,18,0.4)'); gr.addColorStop(0.8, 'rgba(240,230,190,0.18)'); gr.addColorStop(1, 'rgba(240,230,190,0)');
    x.fillStyle = gr; x.beginPath(); x.ellipse(px, py, r * 1.6, r * (0.8 + Math.random() * 0.8), Math.random() * 3, 0, 7); x.fill();
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t;
}
// Surface detail without geometry: a height field of pores, wrinkle creases and raised veins, converted to a tangent-space normal map
function fleshNormals() {
  const S = 256, h = new Float32Array(S * S); const c = document.createElement('canvas'); c.width = c.height = S; const x = c.getContext('2d');
  const at = (i, j) => h[((j + S) % S) * S + ((i + S) % S)];
  for (let k = 0; k < 900; k++) { const cx = Math.random() * S, cy = Math.random() * S, r = 1 + Math.random() * 2.2, d = -(0.4 + Math.random() * 0.6); // pores
    for (let j = -4; j <= 4; j++) for (let i = -4; i <= 4; i++) { const q = Math.hypot(i, j) / r; if (q < 1) h[((Math.floor(cy) + j + S) % S) * S + ((Math.floor(cx) + i + S) % S)] += d * (1 - q * q); } }
  for (let k = 0; k < 70; k++) { let px = Math.random() * S, py = Math.random() * S, a = Math.random() * 6; const sgn = Math.random() < 0.65 ? -1 : 1, L = 20 + Math.random() * 60; // creases (in) and veins (out)
    for (let s = 0; s < L; s++) { a += (Math.random() - 0.5) * 0.35; px += Math.cos(a); py += Math.sin(a); for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) { const q = Math.hypot(i, j) / 2.2; if (q < 1) h[((Math.floor(py) + j + S) % S) * S + ((Math.floor(px) + i + S) % S)] += sgn * 0.5 * (1 - q); } } }
  const img = x.createImageData(S, S);
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
    const dx = (at(i + 1, j) - at(i - 1, j)) * 1.6, dy = (at(i, j + 1) - at(i, j - 1)) * 1.6, l = Math.hypot(dx, dy, 1), o = (j * S + i) * 4;
    img.data[o] = (-dx / l * 0.5 + 0.5) * 255; img.data[o + 1] = (-dy / l * 0.5 + 0.5) * 255; img.data[o + 2] = (1 / l * 0.5 + 0.5) * 255; img.data[o + 3] = 255;
  }
  x.putImageData(img, 0, 0); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(2, 2); return t;
}
export function undeadMats() {
  if (MAT) return MAT;
  // slightly waxy sheen: reads as wet, bloated flesh / painted resin rather than flat clay
  MAT = new THREE.MeshStandardMaterial({ vertexColors: true, map: grime(), normalMap: fleshNormals(), normalScale: new THREE.Vector2(0.8, 0.8), roughness: 0.55, metalness: 0.02, envMapIntensity: 0.6 });
  // big glossy black eyeballs with a faint sick glow so they still read at range
  EYE = new THREE.MeshStandardMaterial({ color: '#07090a', emissive: '#5affc0', emissiveIntensity: 0.45, roughness: 0.05, metalness: 0.3 });
  EYE_HQ = new THREE.MeshStandardMaterial({ color: '#8a8070', emissive: '#ff2a10', emissiveIntensity: 0.55, roughness: 0.1, metalness: 0 }); // milky, red-glowing, for the baked skulls
  EYE_HOT = new THREE.MeshStandardMaterial({ color: '#120604', emissive: '#ff6a2a', emissiveIntensity: 0.9, roughness: 0.05, metalness: 0.3 });
  return MAT;
}
const C = (h) => new THREE.Color(h);
const PAL = {
  // pallid, waterlogged grey-greens and bruised blue-greys (the old mustard tones read as foam, not flesh)
  skin: [C('#8e9a80'), C('#7f8c78'), C('#9c9c84'), C('#728078'), C('#868a7a')], skinDark: C('#2a2418'), rot: C('#4a2a1e'), blood: C('#5a1210'),
  tooth: C('#d8c890'), drool: C('#c8d0c0'), socket: C('#1a140c'),
  hivis: C('#d8a018'), hivisO: C('#d0601a'), reflect: C('#c8c8b8'), slicker: C('#c9a521'), navy: C('#2a344a'), coverall: C('#3c4a40'), denim: C('#33405a'),
  boot: C('#1e1a16'), hat: C('#d8b020'), hatW: C('#c8c4b8'), beanie: C('#4a1e1e'), weed: C('#2f4a26'), barnacle: C('#b8b0a0'), glove: C('#5a4632'),
};
const UB = new Map();
function rb(w, h, d, r) { const k = `${w},${h},${d},${r}`; if (!UB.has(k)) UB.set(k, new RoundedBoxGeometry(w, h, d, 1, Math.min(r, w / 2 - 1e-3, h / 2 - 1e-3, d / 2 - 1e-3)).toNonIndexed()); return UB.get(k); }
function cap(r, l) { const k = `c${r},${l}`; if (!UB.has(k)) UB.set(k, new THREE.CapsuleGeometry(r, l, 4, 12).toNonIndexed()); return UB.get(k); }
// Sculpted flesh: displace a primitive along its normals with layered noise (lumps, sunken cheeks, swollen knots),
// then re-smooth normals so the bumps catch light. Displacement is a function of position, so seams stay closed.
function sculpt(geo, amp, freq = 22, seed = 1) {
  const k = `sc${geo.uuid},${amp},${freq},${seed}`; if (UB.has(k)) return UB.get(k);
  // primitive normals are smooth (equal at coincident seam vertices), so every copy of a point moves the same way: no cracks
  const g = geo.clone(); const P = g.attributes.position, N = g.attributes.normal;
  const n3 = (x, y, z) => Math.sin(x * freq + seed) * Math.sin(y * freq * 1.31 + seed * 2.1) * Math.sin(z * freq * 0.87 + seed * 0.7) + 0.5 * Math.sin(x * freq * 2.3 + seed * 3) * Math.sin(y * freq * 2.1 - seed) * Math.sin(z * freq * 2.7 + seed * 1.3);
  for (let i = 0; i < P.count; i++) { const x = P.getX(i), y = P.getY(i), z = P.getZ(i), d = n3(x, y, z) * amp; P.setXYZ(i, x + N.getX(i) * d, y + N.getY(i) * d, z + N.getZ(i) * d); }
  g.deleteAttribute('normal'); const w = mergeVertices(g); w.computeVertexNormals(); const out = w.toNonIndexed(); UB.set(k, out); return out;
}
function sph(r, n = 12) { const k = `s${r},${n}`; if (!UB.has(k)) UB.set(k, new THREE.SphereGeometry(r, n, Math.ceil(n * 0.75)).toNonIndexed()); return UB.get(k); }
function cyl(a, b, h) { const k = `y${a},${b},${h}`; if (!UB.has(k)) UB.set(k, new THREE.CylinderGeometry(a, b, h, 10).toNonIndexed()); return UB.get(k); }

const _m = new THREE.Matrix4(), _e = new THREE.Euler(), _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _s = new THREE.Vector3();
class JointParts {
  constructor(joint) { this.joint = joint; this.geos = []; }
  add(geo, col, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1) {
    const g = geo.clone(); _e.set(rx, ry, rz); _q.setFromEuler(_e); g.applyMatrix4(_m.compose(_p.set(x, y, z), _q, _s.set(sx, sy, sz)));
    const n = g.attributes.position.count; const ca = new Float32Array(n * 3); const j = 0.92 + Math.random() * 0.12;
    for (let i = 0; i < n; i++) { ca[i * 3] = col.r * j; ca[i * 3 + 1] = col.g * j; ca[i * 3 + 2] = col.b * j; }
    g.setAttribute('color', new THREE.BufferAttribute(ca, 3)); this.geos.push(g); return this;
  }
  // moves the parts into bind-pose rig space, fully weighted to this joint's bone
  bake(bone) {
    return this.geos.map((g) => {
      g.applyMatrix4(this.joint.matrixWorld); const n = g.attributes.position.count;
      const si = new Uint16Array(n * 4), sw = new Float32Array(n * 4); for (let i = 0; i < n; i++) { si[i * 4] = bone; sw[i * 4] = 1; }
      g.setAttribute('skinIndex', new THREE.BufferAttribute(si, 4)); g.setAttribute('skinWeight', new THREE.BufferAttribute(sw, 4)); return g;
    });
  }
}
function joint(parent, x, y, z) { const g = new THREE.Bone(); g.position.set(x, y, z); parent.add(g); return g; }
// skinned parts can't be hidden per joint: collapse the bone too (also hides child meshes like eyes)
export function hidePart(j) { j.visible = false; j.scale.setScalar(1e-4); }

// variant: 0 dockworker (hi-vis + hard hat), 1 deckhand (navy coveralls + beanie), 2 rain-gear (yellow slicker hood), 3 crane op (orange hi-vis + white hat)
// ---------------------------------------------------------------------------
// Blender-built bodies (tools/blender/make_zombies.py → public/models/zombies.glb).
// The file holds meshes only, in this rig's bind pose, named z<variant>__<region>__<piece>.
// We skin them to our own skeleton here so every animation, hit sphere and reaction is unchanged.
// If the file is missing or fails to load, the procedural builder below is used instead.
// ---------------------------------------------------------------------------
let MODEL = null, MODEL_MATS = null, HQ = false;
// HQ file (tools/blender/make_zombies_hq.py): one baked mesh per outfit "z<v>__all", a per-vertex _region tag,
// albedo + normal maps inside the GLB and an AO map beside it (zombie<v>_ao.jpg). Older file: one mesh per region, vertex colours.
const REGION_BY_ID = ['torso', 'head', 'armL', 'armR', 'legL', 'legR'];
// ---------------------------------------------------------------------------
// Mixamo characters (tools/blender/import_mixamo.py -> public/models/mixamo): artist-made rigged zombies played
// with real animation clips. 4 is our own hillbilly (tools/blender/make_hillbilly.py). Used when all 5 load; otherwise the Blender/procedural bodies below.
// ---------------------------------------------------------------------------
let MIX = null; // per outfit: { scene, norm, foot, clips: {name: clip}, speeds: {name: m/s of the clip's own root motion} }
const MIX_CLIPS = ['zombie_walk', 'zombie_idle', 'zombie_attack', 'zombie_run', 'zombie_death', 'zombie_dying', 'zombie_crawl', 'running_crawl', 'zombie_scream', 'zombie_biting_2'];
// game joint -> [Mixamo bone, the bone its tip reaches] (tips place the hit spheres mid-bone)
const MIX_BONES = { hips: ['Hips', 'Spine'], spine: ['Spine', 'Spine2'], chest: ['Spine2', 'Neck'], neck: ['Neck', 'Head'], head: ['Head'],
  lUpper: ['LeftArm', 'LeftForeArm'], lFore: ['LeftForeArm', 'LeftHand'], lHand: ['LeftHand'], rUpper: ['RightArm', 'RightForeArm'], rFore: ['RightForeArm', 'RightHand'], rHand: ['RightHand'],
  lThigh: ['LeftUpLeg', 'LeftLeg'], lShin: ['LeftLeg', 'LeftFoot'], lFoot: ['LeftFoot'], rThigh: ['RightUpLeg', 'RightLeg'], rShin: ['RightLeg', 'RightFoot'], rFoot: ['RightFoot'] };
async function loadMixamo(base) {
  const L = (await import('../gltf.js')).gltfLoader();
  const [chars, clips] = await Promise.all([Promise.all([0, 1, 2, 3, 4].map((v) => L.loadAsync(`${base}zombie${v}.glb`))), Promise.all(MIX_CLIPS.map((n) => L.loadAsync(`${base}clip_${n}.glb`)))]);
  const { standardizeScene } = await import('../matnorm.js'); for (const c of chars) { c.scene.traverse((o) => { if (o.material && /^hair_cards/.test(o.material.name)) Object.assign(o.material, { transparent: false, depthWrite: true, alphaTest: 0.4, side: THREE.DoubleSide }); }); standardizeScene(c.scene); } // beard cards cut out, not blended; cheaper shaders
  return chars.map(({ scene }) => {
    scene.updateMatrixWorld(true); const cRest = scene.getObjectByName('mixamorigHips').position.toArray();
    const box = new THREE.Box3().setFromObject(scene); const norm = 1.8 / (box.max.y - box.min.y);
    const out = { scene, norm, foot: -box.min.y * norm, clips: {}, speeds: {} };
    scene.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; for (const m of [].concat(o.material)) m.userData.zskin = true; } });
    clips.forEach((g, i) => {
      const aRest = g.scene.getObjectByName('mixamorigHips').position.toArray(); const up = [0, 1, 2].reduce((a, k) => (Math.abs(aRest[k]) > Math.abs(aRest[a]) ? k : a), 0);
      const c = g.animations[0].clone(); c.name = MIX_CLIPS[i];
      // rotations only (bone lengths differ per character), plus the hips' height; no scale
      c.tracks = c.tracks.filter((t) => { const [node, prop] = t.name.split('.'); return scene.getObjectByName(node) && (prop === 'quaternion' || (prop === 'position' && node === 'mixamorigHips')); });
      const t = c.tracks.find((t) => t.name === 'mixamorigHips.position');
      if (t) { // measure the clip's root motion, then pin it in place: the game moves the body. Re-base the height on this character's hips.
        const v = t.values, n = v.length; let d = 0; for (let k = 0; k < 3; k++) if (k !== up) d += (v[n - 3 + k] - v[k]) ** 2;
        out.speeds[c.name] = Math.sqrt(d) * 0.01 * norm / c.duration; // armature is in cm
        for (let j = 0; j < n; j += 3) for (let k = 0; k < 3; k++) v[j + k] = k === up ? v[j + k] - aRest[k] + cRest[k] : cRest[k];
      }
      out.clips[c.name] = c;
    });
    return out;
  });
}
// variety: each clone gets one of a few skin tints (multiplied over the texture) and its own build; "hot" ones smoulder
const MIX_TINTS = [null, null, '#e0d8d0', '#bccaa8', '#cdb4bc', '#bcae94', '#a8a8a8'];
const MIX_MATS = {};
function mixTint(m, t) {
  const k = m.uuid + t; if (MIX_MATS[k]) return MIX_MATS[k]; const c = m.clone();
  if (t === 'hot') { c.emissive = new THREE.Color('#ff3a00'); c.emissiveMap = m.map; c.emissiveIntensity = 1.3; } else c.color.set(t);
  return (MIX_MATS[k] = c);
}
function mixRig(v, opts = {}) {
  undeadMats(); // special kinds (diver brass, tints) still borrow these
  const M = MIX[v], R = new THREE.Group(), body = new THREE.Group(), fit = skelClone(M.scene);
  fit.scale.setScalar(M.norm); fit.position.y = M.foot; body.add(fit); R.add(body); body.name = 'zbody';
  const S = opts.scale || (0.92 + Math.random() * 0.18), W = 0.93 + Math.random() * 0.15; body.scale.set(S * W, S, S * W);
  const tint = opts.hot ? 'hot' : MIX_TINTS[Math.floor(Math.random() * MIX_TINTS.length)];
  if (tint) fit.traverse((o) => { if (o.isMesh) o.material = Array.isArray(o.material) ? o.material.map((m) => mixTint(m, tint)) : mixTint(o.material, tint); });
  const J = { eyes: [] };
  for (const k in MIX_BONES) { const [b, tip] = MIX_BONES[k]; J[k] = fit.getObjectByName('mixamorig' + b); J[k].userData.tip = tip ? fit.getObjectByName('mixamorig' + tip) : null; }
  fit.traverse((o) => { if (o.isSkinnedMesh && !J.mesh) J.mesh = o; });
  R.userData = { joints: J, scale: S, unit: 100 / M.norm, mix: { mixer: new THREE.AnimationMixer(fit), clips: M.clips, speeds: M.speeds, cur: null, name: '', lock: 0 } };
  return R;
}
function mixPlay(X, name, { loop = true, ts = 1, fade = 0.25 } = {}) {
  if (X.name !== name) {
    const a = X.mixer.clipAction(X.clips[name]); a.reset(); a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, Infinity); a.clampWhenFinished = !loop;
    if (X.cur) a.crossFadeFrom(X.cur, fade, false); else if (loop) a.time = Math.random() * a.getClip().duration; // a horde spawned together doesn't march in step
    a.play(); X.cur = a; X.name = name;
  }
  X.cur.timeScale = ts;
}
const MIX_DEFAULT_SPEED = { zombie_walk: 0.9, zombie_run: 3.2 };
function mixAnimate(X, st, dt) {
  X.lock -= dt;
  if (st.dead) { if (st.crawl) { if (X.cur) X.cur.timeScale = 0; } else mixPlay(X, X.death || (X.death = Math.random() < 0.5 ? 'zombie_death' : 'zombie_dying'), { loop: false, fade: 0.15 }); }
  else if (st.crawl) mixPlay(X, (st.mps || 0) > 1.4 ? 'running_crawl' : 'zombie_crawl', { ts: 0.7 + st.speed * 0.8 });
  else if (X.lock > 0) { /* let a swipe finish */ }
  else if (st.attack > 0) { const n = Math.random() < 0.7 ? 'zombie_attack' : 'zombie_biting_2'; X.name = ''; X.lock = 1.0; mixPlay(X, n, { loop: false, fade: 0.12, ts: X.clips[n].duration / 1.0 }); }
  else if (st.rise > 0) mixPlay(X, 'zombie_scream');
  else if (st.climb > 0) mixPlay(X, 'zombie_run', { ts: 0.8 });
  else if (st.speed < 0.12) mixPlay(X, 'zombie_idle');
  else { const n = st.gait === 'walk' ? 'zombie_walk' : 'zombie_run', base = X.speeds[n] > 0.2 ? X.speeds[n] : MIX_DEFAULT_SPEED[n]; mixPlay(X, n, { ts: st.mps ? THREE.MathUtils.clamp(st.mps / base, 0.5, 1.8) : 1 }); }
  X.mixer.update(dt);
}

export async function loadZombieModels(url = '/models/zombies.glb') {
  try { MIX = await loadMixamo(url.slice(0, url.lastIndexOf('/') + 1) + 'mixamo/'); return true; }
  catch (e) { MIX = null; console.warn('mixamo zombies unavailable, using the baked ones', e); }
  try {
    const L = (await import('../gltf.js')).gltfLoader(), M = [[], [], [], []], mats = [];
    // one file per outfit (zombies0..3.glb, baked as separate jobs) or a single combined zombies.glb
    const parts = (await Promise.all([0, 1, 2, 3].map((v) => L.loadAsync(url.replace('.glb', `${v}.glb`)).catch(() => null)))).filter(Boolean);
    for (const gl of parts.length ? parts : [await L.loadAsync(url)]) { gl.scene.updateMatrixWorld(true); gl.scene.traverse((o) => {
      if (!o.isMesh) return; const [vv, region] = o.name.split('__'); const v = +vv.slice(1); if (!M[v] || !region) return;
      M[v].push({ region, geo: o.geometry.clone().applyMatrix4(o.matrixWorld) });
      if (region.startsWith('all') && o.material && o.material.map) mats[v] = o.material;
    }); }
    const have = M.findIndex((m) => m.length); // shortcut: a partial bake (e.g. outfit 0 only) fills the other outfits with it; bake all 4 for variety
    if (have >= 0) for (let v = 0; v < 4; v++) if (!M[v].length) { M[v] = M[have]; mats[v] = mats[have]; }
    if (M.every((m) => m.length)) {
      MODEL = M;
      if (mats.filter(Boolean).length === 4) {
        HQ = true; const tl = new THREE.TextureLoader(), base = url.slice(0, url.lastIndexOf('/') + 1);
        MODEL_MATS = await Promise.all(mats.map(async (m, v) => {
          const ao = await tl.loadAsync(`${base}zombie${v}_ao.jpg`).catch(() => null);
          if (ao) { ao.flipY = false; ao.colorSpace = THREE.NoColorSpace; } // glTF UV convention
          const mat = new THREE.MeshStandardMaterial({ map: m.map, normalMap: m.normalMap, aoMap: ao, aoMapIntensity: 1, roughnessMap: m.roughnessMap || null, roughness: m.roughnessMap ? 1 : 0.62, metalness: 0, envMapIntensity: 0.5 });
          if (m.normalScale) mat.normalScale.copy(m.normalScale); // GLTFLoader already set the glTF tangent convention
          mat.userData.zskin = true; return mat;
        }));
      }
    }
  } catch (e) { console.warn('zombie models unavailable, using procedural bodies', e); }
  return !!MODEL;
}
// which bones may move each region (L = the game's 'l' side, x < 0)
const REGION_BONES = { torso: ['hips', 'spine', 'chest', 'neck'], head: ['head'], armL: ['chest', 'lUpper', 'lFore', 'lHand'], armR: ['chest', 'rUpper', 'rFore', 'rHand'], legL: ['hips', 'lThigh', 'lShin', 'lFoot'], legR: ['hips', 'rThigh', 'rShin', 'rFoot'] };
const BONE_TIP = { hips: 'spine', spine: 'chest', chest: 'neck', neck: 'head', lUpper: 'lFore', lFore: 'lHand', rUpper: 'rFore', rFore: 'rHand', lThigh: 'lShin', lShin: 'lFoot', rThigh: 'rShin', rShin: 'rFoot' };
const LEAF_TIP = { head: [0, 0.2, 0], lHand: [0, -0.13, 0.02], rHand: [0, -0.13, 0.02], lFoot: [0, -0.04, 0.16], rFoot: [0, -0.04, 0.16] };
function buildFromModel(variant, opts) {
  undeadMats(); const R = new THREE.Group(); const J = {};
  const S = opts.scale || (0.95 + Math.random() * 0.12); const body = new THREE.Group(); body.scale.setScalar(1); R.add(body);
  J.hips = joint(body, 0, 0.96, 0); J.spine = joint(J.hips, 0, 0.1, 0); J.chest = joint(J.spine, 0, 0.26, 0); J.neck = joint(J.chest, 0, 0.27, 0); J.head = joint(J.neck, 0, 0.1, 0);
  for (const s of [-1, 1]) { const L = s < 0 ? 'l' : 'r'; J[L + 'Upper'] = joint(J.chest, s * 0.25, 0.22, 0); J[L + 'Fore'] = joint(J[L + 'Upper'], 0, -0.28, 0); J[L + 'Hand'] = joint(J[L + 'Fore'], 0, -0.26, 0); J[L + 'Thigh'] = joint(J.hips, s * 0.1, -0.06, 0); J[L + 'Shin'] = joint(J[L + 'Thigh'], 0, -0.44, 0); J[L + 'Foot'] = joint(J[L + 'Shin'], 0, -0.43, 0); }
  R.updateMatrixWorld(true);
  const names = ['hips', 'spine', 'chest', 'neck', 'head', 'lUpper', 'lFore', 'lHand', 'rUpper', 'rFore', 'rHand', 'lThigh', 'lShin', 'lFoot', 'rThigh', 'rShin', 'rFoot'];
  const seg = {}; for (const n of names) { const a = J[n].getWorldPosition(new THREE.Vector3()); const b = BONE_TIP[n] ? J[BONE_TIP[n]].getWorldPosition(new THREE.Vector3()) : a.clone().add(new THREE.Vector3(...LEAF_TIP[n])); seg[n] = [a, b]; }
  const _ab = new THREE.Vector3(), _ap = new THREE.Vector3(), _q = new THREE.Vector3();
  const dist2 = (p, [a, b]) => { _ab.subVectors(b, a); _ap.subVectors(p, a); const t = Math.max(0, Math.min(1, _ap.dot(_ab) / _ab.lengthSq())); return _q.copy(a).addScaledVector(_ab, t).distanceToSquared(p); };
  const geos = MODEL[variant].map(({ region, geo }) => {
    const g = geo.clone(); const P = g.attributes.position, n = P.count; const tag = g.attributes._region;
    const si = new Uint16Array(n * 4), sw = new Float32Array(n * 4), p = new THREE.Vector3();
    for (let i = 0; i < n; i++) {
      p.fromBufferAttribute(P, i);
      const allow = REGION_BONES[tag ? REGION_BY_ID[Math.round(tag.getX(i))] : region] || ['chest'];
      // smooth skinning: inverse-distance weights to the two nearest allowed bone segments (elbows, knees and the waist bend, not hinge)
      const w = allow.map((bn) => [names.indexOf(bn), 1 / (dist2(p, seg[bn]) + 1e-4) ** 2]).sort((x, y) => y[1] - x[1]).slice(0, 2);
      const t = w.reduce((a, x) => a + x[1], 0); w.forEach(([bi, wi], k) => { si[i * 4 + k] = bi; sw[i * 4 + k] = wi / t; });
    }
    g.setAttribute('skinIndex', new THREE.BufferAttribute(si, 4)); g.setAttribute('skinWeight', new THREE.BufferAttribute(sw, 4)); return g;
  });
  const merged = geos.length > 1 ? mergeGeometries(geos, false) : geos[0]; if (geos.length > 1) geos.forEach((g) => g.dispose());
  const mesh = new THREE.SkinnedMesh(merged, HQ ? MODEL_MATS[variant] : MAT);
  mesh.castShadow = mesh.receiveShadow = true; mesh.userData.shadow = true; R.add(mesh); mesh.bind(new THREE.Skeleton(names.map((n) => J[n])));
  mesh.computeBoundingSphere(); mesh.boundingSphere.radius *= 1.6; J.mesh = mesh;
  body.scale.setScalar(S); // size variety after binding, exactly like the procedural rig
  // HQ skulls have deeper, tighter sockets: smaller eyes sit inside them
  const eg = new THREE.SphereGeometry(HQ ? 0.0155 : 0.024, 12, 10).toNonIndexed(); const eyeGeo = mergeGeometries([-1, 1].map((s) => eg.clone().translate(s * 0.042, 0.118, 0.084)), false); eg.dispose();
  const eyes = new THREE.Mesh(eyeGeo, opts.hot ? EYE_HOT : HQ ? EYE_HQ : EYE); eyes.userData.shadow = false; eyes.castShadow = false; J.head.add(eyes); J.eyes = [eyes];
  for (const k in J) if (J[k].isObject3D) J[k].name = 'zj:' + k; eyes.name = 'zj:eye'; body.name = 'zbody';
  R.userData.joints = J; R.userData.scale = S; return R;
}

export function buildZombie(variant = 0, opts = {}) {
  if (MIX) return mixRig(variant, opts);
  if (MODEL) return buildFromModel(variant, opts);
  undeadMats(); const R = new THREE.Group(); const J = {}; const parts = [];
  const skin = PAL.skin[Math.floor(Math.random() * PAL.skin.length)];
  const top = variant === 1 ? PAL.navy : variant === 2 ? PAL.slicker : PAL.coverall;
  const legs = variant === 2 ? PAL.slicker : variant === 1 ? PAL.navy : PAL.denim;
  const S = opts.scale || (0.95 + Math.random() * 0.12); const body = new THREE.Group(); body.scale.setScalar(S); R.add(body);
  J.hips = joint(body, 0, 0.96, 0); J.spine = joint(J.hips, 0, 0.1, 0); J.chest = joint(J.spine, 0, 0.26, 0); J.neck = joint(J.chest, 0, 0.27, 0); J.head = joint(J.neck, 0, 0.1, 0);
  const P = (j) => { const p = new JointParts(j); parts.push(p); return p; };
  const hips = P(J.hips), spine = P(J.spine), chest = P(J.chest), neck = P(J.neck), head = P(J.head);
  hips.add(rb(0.36, 0.22, 0.24, 0.07), legs).add(rb(0.38, 0.05, 0.25, 0.02), PAL.boot, 0, 0.09, 0);
  const sd = 1 + Math.floor(Math.random() * 4); // sculpt seed: four distinct body/skull shapes
  // organic torso: a sculpted barrel chest with sloped shoulders over a sagging belly (cloth folds come from the sculpt)
  spine.add(sculpt(cap(0.15, 0.1), 0.007, 16, sd + 2), top, 0, 0.1, 0, 0, 0, 0, 1.12, 1, 0.72);
  chest.add(sculpt(sph(0.2, 22), 0.008, 14, sd), top, 0, 0.1, 0, 0, 0, 0, 1.12, 0.92, 0.66);
  for (const s of [-1, 1]) chest.add(sculpt(sph(0.08, 14), 0.005, 20, sd + s), top, s * 0.2, 0.2, 0, 0, 0, s * 0.4, 1.1, 0.8, 1);
  if (variant === 0 || variant === 3) { // hi-vis vest with reflective bands, torn
    const v = variant === 3 ? PAL.hivisO : PAL.hivis;
    chest.add(rb(0.46, 0.3, 0.27, 0.09), v, 0, 0.08, 0).add(rb(0.47, 0.035, 0.275, 0.01), PAL.reflect, 0, 0.02, 0).add(rb(0.47, 0.035, 0.275, 0.01), PAL.reflect, 0, 0.12, 0);
    spine.add(rb(0.36, 0.1, 0.23, 0.04), v, 0, 0.2, 0);
  }
  if (variant === 2) chest.add(rb(0.48, 0.38, 0.28, 0.12), PAL.slicker, 0, 0.08, 0);
  // torn-open chest on some: a dark wound with bare ribs; ragged shirt flaps hanging below the ribcage on all
  if (Math.random() < 0.45) {
    const wx = (Math.random() - 0.5) * 0.12;
    chest.add(rb(0.2, 0.18, 0.02, 0.008), PAL.socket, wx, 0.1, 0.13).add(rb(0.22, 0.2, 0.012, 0.006), PAL.blood, wx, 0.1, 0.126);
    for (let i = 0; i < 4; i++) chest.add(cap(0.009, 0.15 - Math.abs(i - 1.5) * 0.02), PAL.tooth, wx, 0.04 + i * 0.04, 0.142, 0, 0, Math.PI / 2 + (i - 1.5) * 0.06);
  }
  for (let i = 0; i < 5; i++) { const fz = (i % 2 ? -1 : 1) * 0.122; chest.add(rb(0.07 + Math.random() * 0.04, 0.1 + Math.random() * 0.1, 0.01, 0.004), top, -0.16 + i * 0.08, -0.1, fz, 0, 0, (Math.random() - 0.5) * 0.4); }
  // rot, wounds, barnacles and seaweed: the drowned look
  chest.add(rb(0.12, 0.09, 0.02, 0.02), PAL.blood, 0.08 - Math.random() * 0.16, 0.05 + Math.random() * 0.1, 0.135);
  for (let i = 0; i < 4; i++) chest.add(sph(0.018 + Math.random() * 0.015), PAL.barnacle, (Math.random() - 0.5) * 0.4, Math.random() * 0.3 - 0.05, (Math.random() < 0.5 ? 1 : -1) * 0.13, 0, 0, 0, 1, 0.6, 1);
  for (let i = 0; i < 3; i++) chest.add(rb(0.03, 0.22 + Math.random() * 0.15, 0.01, 0.005), PAL.weed, (Math.random() - 0.5) * 0.4, -0.05, 0.13 * (Math.random() < 0.6 ? 1 : -1), 0, 0, (Math.random() - 0.5) * 0.4);
  // long enough to reach up under the jaw: the short one left a visible gap when the neck pitches
  neck.add(cyl(0.052, 0.068, 0.2), skin, 0, 0.04, 0);
  // head: gaunt, waterlogged; open jaw; eye sockets (skull gets extra segments: it's what players stare at)
  head.add(sculpt(sph(0.105, 22), 0.009, 28, sd), skin, 0, 0.1, 0, 0, 0, 0, 0.95, 1.12, 1.02);
  // gaunt cheekbones, ears (one often chewed off) and a rotted nose with dark nostrils
  for (const s of [-1, 1]) {
    head.add(sculpt(sph(0.034), 0.004, 40, sd + s), skin, s * 0.058, 0.078, 0.058, 0, 0, 0, 1, 0.6, 0.8);
    if (s < 0 || Math.random() < 0.6) head.add(sculpt(sph(0.032), 0.004, 45, sd), skin, s * 0.1, 0.1, -0.005, 0, s * 0.3, 0, 0.35, 1, 0.7);
  }
  head.add(rb(0.026, 0.038, 0.032, 0.01), PAL.rot, 0, 0.088, 0.1, -0.2);
  for (const s of [-1, 1]) head.add(sph(0.007), PAL.socket, s * 0.008, 0.072, 0.112);
  head.add(rb(0.12, 0.05, 0.09, 0.02), skin, 0, 0.0, 0.04, 0.25).add(rb(0.09, 0.02, 0.05, 0.01), PAL.rot, 0, 0.025, 0.07, 0.2);
  // deep bruised eye sockets under a heavy swollen brow
  head.add(sph(0.036), PAL.socket, -0.042, 0.118, 0.07, 0, 0, 0, 1, 0.9, 0.7).add(sph(0.036), PAL.socket, 0.042, 0.118, 0.07, 0, 0, 0, 1, 0.9, 0.7);
  head.add(rb(0.15, 0.028, 0.05, 0.012), skin, 0, 0.152, 0.07, 0.25);
  head.add(sph(0.04), PAL.rot, 0.06, 0.18, 0.05, 0, 0, 0, 1, 0.6, 1);
  // gaping mouth: dark cavity, rotten crooked teeth, ropes of drool
  head.add(rb(0.085, 0.045, 0.03, 0.012), PAL.socket, 0, 0.042, 0.083, 0.15);
  for (let i = 0; i < 5; i++) { if (Math.random() < 0.22) continue; const tx = -0.032 + i * 0.016; head.add(rb(0.012, 0.018 + Math.random() * 0.014, 0.008, 0.003), Math.random() < 0.3 ? PAL.rot : PAL.tooth, tx, 0.062, 0.096, 0.1, 0, (Math.random() - 0.5) * 0.5); }
  for (let i = 0; i < 4; i++) { if (Math.random() < 0.3) continue; head.add(rb(0.011, 0.016, 0.008, 0.003), PAL.tooth, -0.024 + i * 0.016, 0.026, 0.093, -0.1, 0, (Math.random() - 0.5) * 0.4); }
  for (let i = 0; i < 2; i++) head.add(cyl(0.0022, 0.0012, 0.035 + Math.random() * 0.05), PAL.drool, (Math.random() - 0.5) * 0.05, 0.0, 0.094, 0, 0, (Math.random() - 0.5) * 0.3);
  if (variant === 0 || variant === 3) head.add(sph(0.125), variant === 3 ? PAL.hatW : PAL.hat, 0, 0.17, 0, -0.15, 0, 0.1, 1, 0.65, 1.1).add(rb(0.27, 0.015, 0.29, 0.007), variant === 3 ? PAL.hatW : PAL.hat, 0, 0.13, 0.02, -0.15, 0, 0.1);
  else if (variant === 1) head.add(sph(0.112), PAL.beanie, 0, 0.16, -0.01, 0, 0, 0, 1, 0.75, 1);
  else head.add(sph(0.13), PAL.slicker, 0, 0.13, -0.03, 0, 0, 0, 1.05, 1.05, 1.1);
  for (let i = 0; i < 3; i++) head.add(rb(0.015, 0.14, 0.01, 0.004), PAL.weed, (Math.random() - 0.5) * 0.18, 0.08, -0.06 - Math.random() * 0.05, 0.2, 0, (Math.random() - 0.5));
  // limbs
  for (const s of [-1, 1]) {
    const L = s < 0 ? 'l' : 'r';
    J[L + 'Upper'] = joint(J.chest, s * 0.25, 0.22, 0); J[L + 'Fore'] = joint(J[L + 'Upper'], 0, -0.28, 0); J[L + 'Hand'] = joint(J[L + 'Fore'], 0, -0.26, 0);
    J[L + 'Thigh'] = joint(J.hips, s * 0.1, -0.06, 0); J[L + 'Shin'] = joint(J[L + 'Thigh'], 0, -0.44, 0); J[L + 'Foot'] = joint(J[L + 'Shin'], 0, -0.43, 0);
    const torn = Math.random() < 0.35; // torn sleeve shows rotten forearm
    P(J[L + 'Upper']).add(cap(0.062, 0.2), top, 0, -0.13, 0).add(sph(0.07), top);
    P(J[L + 'Fore']).add(torn ? sculpt(cap(0.05, 0.19), 0.007, 30, s + 3) : cap(0.05, 0.19), torn ? skin : top, 0, -0.12, 0).add(sph(0.055), torn ? PAL.rot : top).add(sph(0.02), PAL.barnacle, 0.04 * s, -0.1, 0.02, 0, 0, 0, 1, 0.6, 1);
    // bony palm with four long hooked fingers and a thumb
    const hand = P(J[L + 'Hand']).add(rb(0.07, 0.08, 0.035, 0.015), skin, 0, -0.04, 0);
    for (let f = 0; f < 4; f++) hand.add(cap(0.009, 0.075 + (f === 1 || f === 2 ? 0.02 : 0)), skin, -0.026 + f * 0.017, -0.12, 0.012, 0.35 + Math.random() * 0.3, 0, (f - 1.5) * 0.08);
    hand.add(cap(0.01, 0.05), skin, -s * 0.042, -0.06, 0.02, 0.3, 0, -s * 0.7);
    if (Math.random() < 0.3) hand.add(rb(0.072, 0.05, 0.04, 0.015), PAL.glove, 0, -0.03, 0); // shredded work-glove cuff
    P(J[L + 'Thigh']).add(cap(0.085, 0.3), legs, 0, -0.21, 0);
    // trousers rotted off mid-shin: ragged hem strips over a skinny bare ankle
    const shin = P(J[L + 'Shin']).add(cap(0.072, 0.12), legs, 0, -0.08, 0).add(sph(0.078), legs).add(sculpt(cap(0.045, 0.2), 0.006, 32, s + 5), skin, 0, -0.26, 0);
    for (let k = 0; k < 5; k++) { const a = k / 5 * Math.PI * 2; shin.add(rb(0.035, 0.06 + Math.random() * 0.06, 0.01, 0.004), legs, Math.sin(a) * 0.07, -0.2, Math.cos(a) * 0.07, 0, a, (Math.random() - 0.5) * 0.3); }
    // big clunky waterlogged work boots
    P(J[L + 'Foot']).add(rb(0.15, 0.12, 0.31, 0.05), PAL.boot, 0, -0.03, 0.06).add(rb(0.16, 0.03, 0.33, 0.012), PAL.skinDark, 0, -0.085, 0.06).add(cap(0.075, 0.06), PAL.boot, 0, 0.05, 0);
  }
  // one skinned mesh per zombie (was 17 meshes): R is still at the origin, so joint world = bind pose
  R.updateMatrixWorld(true); const bones = parts.map((p) => p.joint);
  const src = parts.flatMap((p, i) => p.bake(i)); const geo = mergeGeometries(src, false); src.forEach((g) => g.dispose());
  const mesh = new THREE.SkinnedMesh(geo, MAT); mesh.castShadow = mesh.receiveShadow = true; mesh.userData.shadow = true;
  R.add(mesh); mesh.bind(new THREE.Skeleton(bones));
  mesh.computeBoundingSphere(); mesh.boundingSphere.radius *= 1.6; // bind-pose bounds; pad so crawling/falling poses aren't culled
  J.mesh = mesh;
  // glowing eyes: one emissive mesh, no shadow
  const eg = new THREE.SphereGeometry(0.024, 12, 10).toNonIndexed(); const eyeGeo = mergeGeometries([-1, 1].map((s) => eg.clone().translate(s * 0.042, 0.118, 0.084)), false); eg.dispose();
  const eyes = new THREE.Mesh(eyeGeo, opts.hot ? EYE_HOT : EYE); eyes.userData.shadow = false; eyes.castShadow = false; J.head.add(eyes); J.eyes = [eyes];
  for (const k in J) if (J[k].isObject3D) J[k].name = 'zj:' + k; eyes.name = 'zj:eye'; body.name = 'zbody';
  R.userData.joints = J; R.userData.scale = S; return R;
}

// Spawning used to build a fresh rig (~70 ms CPU + a GPU upload): the main source of mid-round freezes.
// Now a few templates per outfit are built behind the loading bar, and spawns clone one (shared geometry, own bones).
const TEMPLATES = [[], [], [], []]; let PER_OUTFIT = 4;
export function* warmZombies() { if (MIX) return; /* cloning a Mixamo rig is cheap: no templates */ if (MODEL) PER_OUTFIT = 1; /* modelled bodies are identical per outfit: one template, size varies per clone */ for (let v = 0; v < 4; v++) while (TEMPLATES[v].length < PER_OUTFIT) { TEMPLATES[v].push(buildZombie(v, { scale: 1 })); yield `Drowned ${v + 1}/4`; } }
export function zombieRig(variant, opts = {}) {
  if (MIX) return mixRig(variant, opts);
  const T = TEMPLATES[variant % 4]; const src = T.length < PER_OUTFIT ? (T.push(buildZombie(variant % 4, { scale: 1 })), T[T.length - 1]) : T[Math.floor(Math.random() * T.length)];
  const ud = src.userData; src.userData = {}; const R = skelClone(src); src.userData = ud; // clone JSON-copies userData, and joints are Object3Ds
  const J = {}; let body; R.traverse((o) => { if (o.name.startsWith('zj:')) J[o.name.slice(3)] = o; else if (o.name === 'zbody') body = o; });
  J.eyes = [J.eye]; delete J.eye; J.eyes[0].material = opts.hot ? EYE_HOT : HQ ? EYE_HQ : EYE;
  const S = opts.scale || (0.95 + Math.random() * 0.12); body.scale.setScalar(S);
  R.userData.joints = J; R.userData.scale = S; return R;
}

// Locomotion: shamblers reach forward and limp, runners lean and pump their arms.
export function animateZombie(rig, st, dt) {
  if (rig.userData.mix) return mixAnimate(rig.userData.mix, st, dt);
  const J = rig.userData.joints; const p = st.phase, sp = st.speed, run = st.gait === 'sprint' ? 1 : st.gait === 'jog' ? 0.5 : 0;
  const limp = st.limp;
  const swing = Math.sin(p) * (0.45 + run * 0.35) * sp, swing2 = Math.sin(p + Math.PI) * (0.45 + run * 0.35) * sp * (1 - limp * 0.5);
  J.hips.position.y = 0.96 - Math.abs(Math.sin(p)) * 0.05 * sp - limp * 0.03 * Math.max(0, Math.sin(p));
  J.lThigh.rotation.x = -swing; J.rThigh.rotation.x = -swing2;
  J.lShin.rotation.x = Math.max(0, Math.sin(p - 1.2)) * (0.7 + run * 0.6) * sp; J.rShin.rotation.x = Math.max(0, Math.sin(p + Math.PI - 1.2)) * (0.7 + run * 0.6) * sp + limp * 0.25;
  J.lFoot.rotation.x = 0; J.rFoot.rotation.x = limp * -0.2;
  J.spine.rotation.x = 0.18 + run * 0.35; J.spine.rotation.z = Math.sin(p * 0.5) * 0.06 * (1 - run) + limp * 0.08;
  J.chest.rotation.x = 0.05 + run * 0.1; J.chest.rotation.y = Math.sin(p) * 0.12 * sp;
  J.neck.rotation.x = -0.25 - run * 0.2; J.neck.rotation.z = st.tilt; J.head.rotation.y = Math.sin(st.t * 0.7) * 0.2 * (1 - run);
  const atk = st.attack; // 0..1 swipe
  if (run > 0.6) {
    J.lUpper.rotation.set(swing * 1.4 - 0.2, 0, -0.15); J.rUpper.rotation.set(swing2 * 1.4 - 0.2, 0, 0.15); J.lFore.rotation.set(-1.1, 0, 0); J.rFore.rotation.set(-1.1, 0, 0);
  } else {
    const reach = 1.25 + Math.sin(st.t * 2.2) * 0.12;
    J.lUpper.rotation.set(-reach + swing * 0.15, 0.1, -0.12); J.rUpper.rotation.set(-reach * 0.85 + swing2 * 0.15, -0.1, 0.12 + st.tilt * 0.3);
    J.lFore.rotation.set(-0.25 + Math.sin(st.t * 3) * 0.1, 0, 0); J.rFore.rotation.set(-0.35, 0, 0);
  }
  if (atk > 0) { const k = Math.sin(atk * Math.PI); J.rUpper.rotation.set(-2.4 + k * 1.6, 0, 0.5 - k * 0.9); J.rFore.rotation.set(-0.6 + k * 0.4, 0, 0); J.lUpper.rotation.x -= k * 0.4; J.chest.rotation.y = -k * 0.4; }
  if (st.climb > 0) { const k = st.climb; J.lThigh.rotation.x = -1.2 * Math.sin(k * Math.PI); J.lShin.rotation.x = 1.4 * Math.sin(k * Math.PI); J.lUpper.rotation.x = -2.2; J.rUpper.rotation.x = -2.0; }
  if (st.rise > 0) { J.lUpper.rotation.set(-2.8, 0, -0.3); J.rUpper.rotation.set(-2.6 + Math.sin(st.t * 8) * 0.3, 0, 0.3); }
  if (st.crawl) { // hand-over-hand drag: arms alternate reaching past the head and pulling back to the chest
    const a = Math.sin(p * 0.9), b2 = Math.sin(p * 0.9 + Math.PI);
    J.spine.rotation.set(0.05, 0, Math.sin(p * 0.9) * 0.08); J.chest.rotation.set(0, a * 0.12, 0); J.neck.rotation.x = -1.15; J.head.rotation.y = Math.sin(st.t * 0.9) * 0.25;
    J.lUpper.rotation.set(-2.5 - a * 0.55, 0, -0.35); J.rUpper.rotation.set(-2.5 - b2 * 0.55, 0, 0.35);
    J.lFore.rotation.set(-0.3 - Math.max(0, -a) * 0.9, 0, 0); J.rFore.rotation.set(-0.3 - Math.max(0, -b2) * 0.9, 0, 0);
    if (atk > 0) { const k = Math.sin(atk * Math.PI); J.rUpper.rotation.set(-2.9 + k * 0.6, 0, 0.6 - k * 0.5); J.rFore.rotation.set(-0.2, 0, 0); }
  }
}

// ---------------------------------------------------------------------------
// Special Drowned (original designs):
//   bloater - swollen, slow and tough; bursts into a choking bilge-gas cloud when killed
//   runt    - small, starved and fast; dies quickly but closes distance in a blink
//   diver   - wears a rusted brass diving helmet that soaks up headshots until it cracks off
// ---------------------------------------------------------------------------
const KIND_MATS = {};
function kindMat(kind, color, base = MAT) { const k = kind + base.uuid; if (!KIND_MATS[k]) { const m = base.clone(); m.color.set(color); m.userData.zskin = false; KIND_MATS[k] = m; } return KIND_MATS[k]; }
// skin materials a special kind may re-tint: the procedural MAT, or a baked outfit material
const isSkin = (m) => m === MAT || (m && m.userData && m.userData.zskin);
let BRASS, PORT;
function applyKind(z) {
  const J = z.J;
  if (z.kind === 'bloater') {
    z.rig.traverse((o) => { if (o.isMesh && isSkin(o.material)) o.material = kindMat('bloater', '#c8e098', o.material); });
    J.chest.scale.set(1.55, 1.2, 1.7); J.spine.scale.set(1.6, 1.15, 1.75); J.neck.scale.set(1 / 1.55, 1 / 1.2, 1 / 1.7); // keep the head normal size
    for (const s of ['l', 'r']) J[s + 'Upper'].scale.set(1 / 1.55 * 1.3, 1 / 1.2, 1 / 1.7 * 1.3);
    z.maxHp = z.hp = Math.round(z.hp * 1.7); z.speed = Math.min(z.speed, 1.5); z.gait = z.anim.gait = 'walk'; z.radius = 0.5;
  } else if (z.kind === 'runt') {
    z.rig.traverse((o) => { if (o.isMesh && isSkin(o.material)) o.material = kindMat('runt', '#e8dcc8', o.material); });
    for (const s of ['l', 'r']) { J[s + 'Upper'].scale.set(0.7, 1.1, 0.7); J[s + 'Thigh'].scale.set(0.75, 1, 0.75); }
    J.chest.scale.set(0.8, 1, 0.85);
    z.maxHp = z.hp = Math.round(z.hp * 0.55); z.gait = z.anim.gait = 'sprint'; z.speed = 6.0 * (0.95 + Math.random() * 0.1); z.dmg = Math.round(z.dmg * 0.7);
  } else if (z.kind === 'diver') {
    BRASS = BRASS || new THREE.MeshStandardMaterial({ color: '#8a6a30', metalness: 0.85, roughness: 0.45, map: MAT.map });
    PORT = PORT || new THREE.MeshStandardMaterial({ color: '#0a1412', emissive: '#5affc0', emissiveIntensity: 0.35, roughness: 0.05, metalness: 0.4 });
    const h = new THREE.Group(); h.position.set(0, 0.1, 0);
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.2, 16, 12), BRASS); dome.scale.set(1, 1.05, 1); h.add(dome);
    const glass = new THREE.Mesh(new THREE.CircleGeometry(0.085, 16), PORT); glass.position.set(0, 0.0, 0.196); h.add(glass);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.018, 8, 18), BRASS); rim.position.set(0, 0, 0.19); h.add(rim);
    for (const s of [-1, 1]) { const side = new THREE.Mesh(new THREE.TorusGeometry(0.05, 0.014, 6, 12), BRASS); side.position.set(s * 0.19, 0, 0.02); side.rotation.y = Math.PI / 2; h.add(side); }
    const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.24, 0.1, 16), BRASS); collar.position.y = -0.2; h.add(collar);
    h.traverse((o) => { if (o.isMesh) o.castShadow = true; }); const u = z.rig.userData.unit; if (u) { h.scale.setScalar(u); h.position.multiplyScalar(u); } J.head.add(h); // Mixamo head bone is in cm
    J.helmet = h; for (const e of J.eyes) e.visible = false;
    z.helmet = Math.round(z.hp * 0.9); z.maxHp = z.hp = Math.round(z.hp * 1.35); z.dmg = Math.round(z.dmg * 1.25);
    if (z.gait === 'sprint') { z.gait = z.anim.gait = 'jog'; z.speed = 3.3; }
  }
}

const _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _tip = new THREE.Vector3(), _rx = new THREE.Vector3(), _fx = new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0);
const STUMP_GEO = new THREE.SphereGeometry(1, 10, 8), STUMP_MAT = new THREE.MeshStandardMaterial({ color: '#4a0806', roughness: 0.22, metalness: 0.05 });
// rotate a bone by angle a about a world-space axis (its parent's world matrix must be current)
const _pq = new THREE.Quaternion(), _dq = new THREE.Quaternion(), _la = new THREE.Vector3();
function bendW(b, axis, a) { if (!b || !a) return; b.parent.getWorldQuaternion(_pq); _la.copy(axis).applyQuaternion(_pq.invert()); b.quaternion.premultiply(_dq.setFromAxisAngle(_la, a)); }
let NEXT = 1000;
export class Zombie {
  constructor(game, opts) {
    this.game = game; this.id = NEXT++; this.type = 'zombie'; this.team = 'enemy'; this.isPlayer = false; this.kills = 0; this.deaths = 0; this.name = 'Drowned';
    this.hot = !!opts.hot;
    this.kind = opts.kind || 'drowned';
    this.variant = opts.variant ?? Math.floor(Math.random() * (MIX ? MIX.length : 4));   // kept: co-op joiners build the same body
    this.rig = zombieRig(this.variant, { hot: this.hot, scale: this.kind === 'runt' ? 0.84 : undefined }); this.J = this.rig.userData.joints; this.S = this.rig.userData.scale;
    this.cfg = { hp: opts.hp, score: 0, name: 'Drowned' }; this.hp = opts.hp; this.maxHp = opts.hp;
    this.gait = opts.gait; this.speed = (opts.gait === 'sprint' ? 5.3 : opts.gait === 'jog' ? 3.3 : 1.35 + Math.random() * 0.5) * (0.92 + Math.random() * 0.16);
    this.dmg = opts.dmg || 50; this.radius = 0.38; this.height = 1.8; this.crawler = false;
    this.pos = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.yaw = 0; this.alive = false;
    this.anim = { phase: Math.random() * 6, speed: 0, gait: this.gait, limp: Math.random() < 0.4 ? Math.random() : 0, tilt: (Math.random() - 0.5) * 0.5, t: Math.random() * 10, attack: 0, climb: 0, rise: 0 };
    this.state = 'chase'; this.attackT = 0; this.atkCD = 0; this.groanT = 1 + Math.random() * 5; this.flinch = 0; this.flow = new THREE.Vector3();
    this.spheres = []; this.sphereFrame = -1; this.stepT = 0; this.stuckT = 0; this.lastPos = new THREE.Vector3();
    if (this.kind !== 'drowned') applyKind(this);
  }
  spawnRise(p) { this.pos.copy(p); this.pos.y = -1.75; this.state = 'rise'; this.riseT = 0; this._enter(); }
  spawnBarrier(b) { this.barrier = b; this.pos.copy(b.inside); this.state = 'breach'; this.tearT = 0.8 + Math.random() * 0.6; this._enter(); this.yaw = Math.atan2(b.normal.x, b.normal.z); }
  spawnAt(p) { this.pos.copy(p); this.state = 'chase'; this._enter(); }
  _enter() { this.alive = true; this.rig.position.copy(this.pos); this.game.scene.add(this.rig); this.lastPos.copy(this.pos); }
  remove() { this.game.scene.remove(this.rig); this.rig.traverse((o) => { if (o.isSkinnedMesh) o.skeleton.dispose(); }); } // geometry is shared with the template: only the bone texture is ours
  center(out = new THREE.Vector3()) { return out.set(this.pos.x, this.pos.y + 1.1, this.pos.z); }
  headPos(out = new THREE.Vector3()) { this.J.head.getWorldPosition(out); out.y += 0.1; return out; }
  hitSpheres() {
    if (this.sphereFrame === this.game.frame) return this.spheres; this.sphereFrame = this.game.frame; const J = this.J, out = this.spheres; out.length = 0;
    const add = (o, r, part, oy = 0, oz = 0) => {
      if (!o.visible) return; const c = new THREE.Vector3(0, oy, oz);
      if (this.rig.userData.mix) { o.getWorldPosition(c); if (o.userData.tip) c.lerp(o.userData.tip.getWorldPosition(_tip), 0.5); else if (part === 'head') c.y += oy; } // Mixamo bones are in cm with their own axes: place by world position
      else o.localToWorld(c);
      out.push({ c, r, part });
    };
    add(J.head, 0.14, 'head', 0.1); add(J.chest, 0.25, 'body', 0.1); add(J.spine, 0.2, 'body', 0.05); add(J.hips, 0.2, 'body');
    const big = this.kind === 'bloater' ? 1.5 : 1; out[1] && (out[1].r *= big); out[2] && (out[2].r *= big);
    for (const s of ['l', 'r']) { if (!this.crawler) { add(J[s + 'Thigh'], 0.1, 'limb', -0.2); add(J[s + 'Shin'], 0.09, 'limb', -0.2); } add(J[s + 'Upper'], 0.08, 'limb', -0.14); add(J[s + 'Fore'], 0.07, 'limb', -0.12); }
    return out;
  }
  partMultiplier(part) { return part === 'head' ? 2.0 : part === 'limb' ? 0.85 : 1; }
  onHit(dmg, info) {
    const g = this.game;
    if (this.net) { this.flinch = Math.min(1, this.flinch + dmg / Math.max(80, this.maxHp * 0.6)); const k = Math.min(1, Math.max(0.35, dmg / Math.max(60, this.maxHp * 0.35))); const d = info.dir; const side = d ? Math.sign(d.x * Math.cos(this.yaw) - d.z * Math.sin(this.yaw)) || 1 : 1; const dur = this.rig.userData.mix ? 0.45 : 0.3; this.react = { part: info.part || 'body', t: dur, dur, k, side, fb: d ? (d.x * Math.sin(this.yaw) + d.z * Math.cos(this.yaw) < 0 ? -1 : 1) : -1 }; return; }
    // diver helmet: absorbs most of a headshot until it cracks off
    if (this.helmet > 0 && info.part === 'head') {
      this.hp += dmg * 0.8; this.helmet -= dmg;
      g.audio.play('hit_metal', { pos: this.pos, vol: 0.8, max: 4, rate: 0.7 }); g.fx.flash(this.headPos(new THREE.Vector3()), 2, 3, 0.06, '#ffd080');
      if (this.helmet <= 0) { this.J.helmet.visible = false; for (const e of this.J.eyes) e.visible = true; g.audio.play('armor_break', { pos: this.pos, vol: 1, ref: 8 }); g.fx.debris.spawn(this.headPos(new THREE.Vector3()), new THREE.Vector3(0, 3, 0), 1, 0.6); }
    }
    this.flinch = Math.min(1, this.flinch + dmg / Math.max(80, this.maxHp * 0.6));
    // per-part hit reaction: strength from damage vs health; side from which way the shot came in
    const k = Math.min(1, Math.max(0.35, dmg / Math.max(60, this.maxHp * 0.35)));
    const d = info.dir; const side = d ? Math.sign(d.x * Math.cos(this.yaw) - d.z * Math.sin(this.yaw)) || 1 : (Math.random() < 0.5 ? -1 : 1);
    const dur = this.rig.userData.mix ? 0.45 : 0.3, fb = d ? (d.x * Math.sin(this.yaw) + d.z * Math.cos(this.yaw) < 0 ? -1 : 1) : -1; // fb -1: shot from the front, knocked back
    this.react = { part: info.part || 'body', t: dur, dur, k, side, fb };
    if (k > 0.6 && this.alive && !this.crawler && this.state === 'chase') { // heavy hit: shoved back a step and staggered
      if (d) { this.pos.x += d.x * 0.25 * k; this.pos.z += d.z * 0.25 * k; g.world.collide(this.pos, this.radius, this.height); }
      this.atkCD = Math.max(this.atkCD, 0.45);
    }
    // explosions that don't kill can take the legs off: it keeps coming, on its hands
    if (this.hp > 0 && !this.crawler && this.alive && info.kind === 'explosion' && this.kind !== 'bloater' && (this.state === 'chase') && Math.random() < 0.5) this.makeCrawler();
  }
  // layered on top of the walk cycle for 0.3 s after a hit, eased out
  _react(dt) {
    const R = this.react; if (!R || R.t <= 0 || this.crawler) return;
    if (this.rig.userData.mix) return this._reactMix(R, dt);
    R.t -= dt;
    const e = Math.max(0, R.t / 0.3); const w = e * e * R.k, J = this.J, s = R.side;
    if (R.part === 'head') { J.neck.rotation.x -= 0.75 * w; J.head.rotation.z += s * 0.45 * w; J.chest.rotation.x -= 0.15 * w; }
    else if (R.part === 'limb') { const u = J[s > 0 ? 'rUpper' : 'lUpper']; u.rotation.x += 0.9 * w; u.rotation.z += s * 0.6 * w; J.hips.position.y -= 0.09 * w; J.spine.rotation.z += s * 0.15 * w; }
    else { J.chest.rotation.x -= 0.5 * w; J.chest.rotation.y += s * 0.4 * w; J.spine.rotation.x -= 0.2 * w; J.neck.rotation.x += 0.3 * w; }
  }
  // Mixamo bones have their own local axes: bend them about world axes instead (the rig's right / forward / up), on top of the clip
  _reactMix(R, dt) {
    R.t -= dt; const e = Math.max(0, R.t / R.dur), w = (1 - (1 - e) ** 3) * e * 2.2 * R.k, J = this.J, s = R.side, fb = R.fb; // quick snap, slower recovery
    this.rig.updateMatrixWorld(true);
    const right = _rx.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw)), fwd = _fx.set(Math.sin(this.yaw), 0, Math.cos(this.yaw));
    if (R.part === 'head') { bendW(J.neck, right, fb * 0.5 * w); bendW(J.head, right, fb * 0.45 * w); bendW(J.neck, UP, s * 0.5 * w); bendW(J.spine, right, fb * 0.12 * w); }
    else if (R.part === 'limb') { bendW(J[s > 0 ? 'rUpper' : 'lUpper'], fwd, s * 0.9 * w); bendW(J.spine, fwd, s * 0.2 * w); bendW(J.chest, UP, s * 0.35 * w); }
    else { bendW(J.spine, right, fb * 0.35 * w); bendW(J.chest, right, fb * 0.3 * w); bendW(J.chest, UP, s * 0.45 * w); bendW(J.neck, right, -fb * 0.25 * w); bendW(J.hips, right, fb * 0.1 * w); }
  }
  // tear a part off: collapse it, cap the wound with a raw stump on the parent bone, and throw blood and meat
  _sever(part, dir, big = 1) {
    const j = this.J[part]; if (!j || !j.visible) return; const p = j.getWorldPosition(new THREE.Vector3());
    hidePart(j);
    const u = this.rig.userData.unit || 1, r = part === 'head' ? 0.06 : part.endsWith('Thigh') ? 0.075 : 0.045;
    if (j.parent) { const st = new THREE.Mesh(STUMP_GEO, STUMP_MAT); st.position.copy(j.position); st.scale.setScalar(r * u); j.parent.add(st); }
    this.game.fx.gore(p, dir || new THREE.Vector3(0, 1, 0), big);
  }
  // Tide Charge effects from a reforged gun (rolled per hit in game.damage)
  applyCharge(kind, amount, src = this.game.player) {
    const g = this.game, c = this.center(new THREE.Vector3());
    if (kind === 'shock') { // lightning jumps to up to 3 Drowned nearby
      let n = 0;
      for (const o of g.bots) {
        if (n >= 3) break; if (o === this || !o.alive || o.type !== 'zombie' || o.pos.distanceToSquared(this.pos) > 36) continue;
        const oc = o.center(new THREE.Vector3()); g.fx.tracer(c, oc, 'b'); g.damage(o, amount * 0.6, { source: src, kind: 'charge', part: 'body', zap: true, point: oc, dir: oc.clone().sub(c).normalize() }); n++;
      }
      g.fx.flash(c, 4, 5, 0.08, '#6fe0ff'); g.audio.play('zap', { pos: c, vol: 0.6, max: 3, rate: 1.3 });
    } else if (kind === 'ember') { this.burnT = 3; this.burnDps = Math.max(this.burnDps || 0, amount * 0.35); this.burnSrc = src; }
    else if (kind === 'undertow') this.slowT = 2.5;
  }
  _charges(dt) { // burn ticks and the undertow's drag; returns false if the burn killed it
    const g = this.game;
    if (this.slowT > 0) { this.slowT -= dt; if (Math.random() < dt * 12) g.fx.smoke.spawn(this.pos.x + (Math.random() - 0.5) * 0.6, 0.1, this.pos.z + (Math.random() - 0.5) * 0.6, 0, 0.4, 0, 0.8, 0.25, 0.2, 0.45, 0.9, 0.5, { grow: 2, drag: 2 }); }
    if (this.burnT > 0) {
      this.burnT -= dt; const c = this.center(_tip);
      if (Math.random() < dt * 30) g.fx.add.spawn(c.x + (Math.random() - 0.5) * 0.5, c.y + (Math.random() - 0.4) * 1.3, c.z + (Math.random() - 0.5) * 0.5, 0, 1.5 + Math.random(), 0, 0.5, 0.09, 1, 0.5, 0.12, 1, { drag: 1 });
      this.burnTick = (this.burnTick || 0) - dt;
      if (this.burnTick <= 0) { this.burnTick = 0.5; if (!this.net) g.damage(this, this.burnDps * 0.5, { source: this.burnSrc || g.player, kind: 'burn', part: 'body' }); if (!this.alive) return false; }
    }
    return true;
  }
  makeCrawler() {
    const J = this.J; this.crawler = true; this.gait = this.anim.gait = 'walk'; this.speed = 0.85 + Math.random() * 0.3; this.dmg = Math.round(this.dmg * 0.6); this.height = 0.7;
    this._sever('lThigh'); this._sever('rThigh'); this.anim.crawl = 1; this.rig.rotation.order = 'YXZ';
    const c = this.center(new THREE.Vector3()); c.y = 0.6; this.game.fx.blood(c, new THREE.Vector3(0, 1, 0), 2.2); this.game.audio.play('zscream', { pos: this.pos, vol: 0.9, ref: 7, rate: 0.75 });
  }
  update(dt) {
    if (this.net) return this._netUpdate(dt);
    const g = this.game, W = g.world; const A = this.anim; A.t += dt;
    if (!this.alive) return this._dead(dt);
    this.tgtT = (this.tgtT || 0) - dt;
    if (!this.tgt || this.tgtT <= 0 || !this.tgt.alive || this.tgt.downed > 0) { this.tgt = g.targetFor ? g.targetFor(this) : g.player; this.tgtT = 0.5; }
    const P = this.tgt;
    this.flinch = Math.max(0, this.flinch - dt * 4); this.atkCD -= dt;
    if (!this._charges(dt)) return;
    // voices: runts shriek high, bloaters gurgle low, divers boom inside the helmet
    const vr = this.kind === 'runt' ? 1.45 : this.kind === 'bloater' ? 0.6 : this.kind === 'diver' ? 0.72 : this.crawler ? 0.8 : 1;
    this.groanT -= dt; if (this.groanT <= 0) { this.groanT = (this.kind === 'runt' ? 1.5 : 3) + Math.random() * 6; g.audio.play(this.gait === 'sprint' && Math.random() < 0.5 ? 'zscream' : 'zgroan' + Math.floor(Math.random() * 4), { pos: this.pos, vol: this.kind === 'bloater' ? 0.9 : 0.7, ref: 6, max: 5, rate: vr * (0.85 + Math.random() * 0.3) }); }
    // a wailing Siren Can within range pulls every Drowned away from the player
    const lure = g.lure && g.lure.pos.distanceTo(this.pos) < 32 ? g.lure : null; const T = lure || P;
    const toP = _v.set(T.pos.x - this.pos.x, 0, T.pos.z - this.pos.z); const dist = toP.length(); toP.divideScalar(dist || 1);
    let want = _v2.set(0, 0, 0); let speed = this.speed * (g.mode.zSpeedMul || 1);
    if (this.state === 'rise') {
      this.riseT += dt; A.rise = 1; this.pos.y = -1.75 + Math.min(1, this.riseT / 1.4) * 1.75;
      if (Math.random() < dt * 20) g.fx.smoke.spawn(this.pos.x + (Math.random() - 0.5), 0.1, this.pos.z + (Math.random() - 0.5), 0, 0.8, 0, 0.9, 0.35, 0.22, 0.2, 0.18, 0.7, { grow: 2, drag: 2 });
      if (this.riseT >= 1.4) { this.state = 'chase'; A.rise = 0; this.pos.y = 0; }
      this.yaw = Math.atan2(toP.x, toP.z); speed = 0;
    } else if (this.state === 'breach') {
      const b = this.barrier; speed = 0; this.yaw = Math.atan2(b.normal.x, b.normal.z);
      // swipe through the window at a player standing at the boards
      const front = Math.hypot(P.pos.x - b.pos.x, P.pos.z - b.pos.z);
      if (front < 1.6 && b.boards > 0 && this.atkCD <= 0) this._swipe(1.9);
      else if (b.boards > 0) { this.tearT -= dt; if (this.tearT <= 0) { this.tearT = 1.0 + Math.random() * 0.5; b.tear(this); A.attack = 0.01; } }
      else { this.state = 'climb'; this.climbT = 0; }
    } else if (this.state === 'climb') {
      const b = this.barrier; this.climbT += dt / 0.9; const k = Math.min(1, this.climbT); A.climb = k;
      this.pos.lerpVectors(b.inside, b.outside, k); this.pos.y = b.inside.y + (b.outside.y - b.inside.y) * k + Math.sin(k * Math.PI) * 0.5;
      if (k >= 1) { this.state = 'chase'; A.climb = 0; this.pos.y = b.outside.y; }
      speed = 0;
    } else {
      // crawlers lie stretched forward, so they strike from further out and stop sooner
      const up = !lure && P.pos.y > this.pos.y + 0.3; // a player up on a ledge: lean in further
      const reach = this.crawler ? 2.1 : up ? 2.0 : 1.3, stop = this.crawler ? 1.8 : 1.0;
      if (lure) { if (dist < 1.6) { speed = 0; if (this.atkCD <= 0 && Math.random() < 0.02) { this.attackT = 0.7; this.atkCD = 1.4; this.hitDone = true; } } }
      else if (dist < reach && P.alive && Math.abs(P.pos.y - this.pos.y) < 1.4) { speed *= 0.2; if (this.atkCD <= 0 && !W.walkBlocked(this.pos, P.pos)) this._swipe(this.crawler ? 2.4 : up ? 2.3 : 1.6); }
      if (dist > stop) {
        const eye = this.crawler ? this.center(new THREE.Vector3()).setY(this.pos.y + 0.5) : this.headPos(new THREE.Vector3());
        // line of sight ignores fences (bullets go through them): with a nav mesh, only charge straight when its route is straight too
        g.steer(this, T, this.flow);
        if (dist < 6 && !g.pathBends(this) && W.lineOfSight(eye, lure ? T.pos.clone().setY(0.6) : P.center(new THREE.Vector3()))) want.copy(toP);
        else want.copy(this.flow);
      }
      for (const o of g.bots) { if (o === this || !o.alive) continue; const dx = this.pos.x - o.pos.x, dz = this.pos.z - o.pos.z; const d2 = dx * dx + dz * dz; if (d2 < 0.75 && d2 > 1e-4) { const d = Math.sqrt(d2); want.x += dx / d * 0.7; want.z += dz / d * 0.7; } }
      if (want.lengthSq() > 1) want.normalize();
      const face = want.lengthSq() > 0.01 ? Math.atan2(want.x, want.z) : Math.atan2(toP.x, toP.z);
      let dy = face - this.yaw; while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2; this.yaw += dy * Math.min(1, dt * 7);
    }
    if (this.attackT > 0) { this.attackT -= dt; A.attack = 1 - this.attackT / 0.7; if (A.attack > 0.5 && !this.hitDone) { this.hitDone = true; this._landHit(); } if (this.attackT <= 0) A.attack = 0; }
    else if (this.state === 'breach' && A.attack > 0) { A.attack = Math.min(1, A.attack + dt * 2); if (A.attack >= 1) A.attack = 0; }
    if (this.state === 'chase' && this.attackT > 0 && this.hitDone && !lure) speed *= 0.12;   // lunges into a swing, then plants its feet: no gliding along with you mid-swing
    speed *= 1 - this.flinch * 0.6; if (this.slowT > 0) speed *= 0.35; if (W.slowAt) speed *= W.slowAt(this.pos.x, this.pos.z); if (g.mode.frozen) speed = 0;
    this.vel.x += (want.x * speed - this.vel.x) * Math.min(1, dt * 8); this.vel.z += (want.z * speed - this.vel.z) * Math.min(1, dt * 8);
    if (this.state === 'chase') {
      this.pos.x += this.vel.x * dt; this.pos.z += this.vel.z * dt; const gy = W.collide(this.pos, this.radius, this.height, 0.4); this.pos.y += (gy - this.pos.y) * Math.min(1, dt * 12);
      // unstick: if barely moving while trying to, nudge sideways
      this.stuckT = this.pos.distanceToSquared(this.lastPos) < 0.0004 && want.lengthSq() > 0.2 ? this.stuckT + dt : 0; this.lastPos.copy(this.pos);
      if (this.stuckT > 1.5) { this.pos.x += (Math.random() - 0.5) * 0.6; this.pos.z += (Math.random() - 0.5) * 0.6; this.stuckT = 0; }
    }
    const sp = Math.hypot(this.vel.x, this.vel.z); A.mps = sp; A.speed += (Math.min(1, sp / Math.max(1.4, this.speed)) - A.speed) * Math.min(1, dt * 8);
    A.phase += dt * (this.gait === 'sprint' ? 11 : this.gait === 'jog' ? 8.5 : 5.2) * Math.max(0.2, A.speed);
    this.rig.position.copy(this.pos);
    if (this.crawler && !this.rig.userData.mix) { this.rig.rotation.set(1.42 - this.flinch * 0.1, this.yaw, 0); this.rig.position.y += 0.22; } // face-down, dragging itself (Mixamo's crawl clip lies down by itself)
    else this.rig.rotation.set(-this.flinch * 0.15, this.yaw, 0);
    animateZombie(this.rig, A, dt); this._react(dt); this.rig.updateMatrixWorld(true);
    if (this.hot && this.rig.userData.mix && Math.random() < dt * 14) { const c = this.center(_tip); g.fx.add.spawn(c.x + (Math.random() - 0.5) * 0.5, c.y + (Math.random() - 0.3) * 1.2, c.z + (Math.random() - 0.5) * 0.5, 0, 1.2 + Math.random(), 0, 0.6 + Math.random() * 0.4, 0.05, 1, 0.45, 0.1, 1, { drag: 1 }); } // smouldering embers mark the hot ones
    if (sp > 0.5) { this.stepT -= dt * sp * 0.5; if (this.stepT <= 0) { this.stepT = 1; g.audio.play(Math.random() < 0.5 ? 'step0' : 'step1', { pos: this.pos, vol: 0.35, ref: 4, max: 6, rate: 0.8 }); } }
  }
  _netUpdate(dt) {
    const g = this.game, A = this.anim; A.t += dt;
    if (!this.alive) return this._dead(dt);
    const f = this.netF || 0, k = 1 - Math.exp(-dt * 12), ox = this.pos.x, oz = this.pos.z;
    this.state = f & 2 ? 'rise' : f & 4 ? 'climb' : f & 8 ? 'breach' : 'chase';
    this.pos.lerp(this.netT, this.state === 'rise' || this.state === 'climb' ? Math.min(1, k * 1.5) : k);
    let dy = this.netYaw - this.yaw; while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2; this.yaw += dy * k;
    if (dt > 0) { this.vel.x += ((this.pos.x - ox) / dt - this.vel.x) * Math.min(1, dt * 10); this.vel.z += ((this.pos.z - oz) / dt - this.vel.z) * Math.min(1, dt * 10); }
    if (f & 1 && !this.crawler) this.makeCrawler();
    if (f & 16 && this.J.helmet && this.J.helmet.visible) { this.helmet = 0; this.J.helmet.visible = false; for (const e of this.J.eyes) e.visible = true; g.audio.play('armor_break', { pos: this.pos, vol: 1, ref: 8 }); }
    this.burnT = f & 32 ? 0.6 : 0; this.slowT = f & 64 ? 0.6 : 0; this._charges(dt);
    this.flinch = Math.max(0, this.flinch - dt * 4);
    A.rise = this.state === 'rise' ? 1 : 0; A.climb = this.state === 'climb' ? this.netA : 0;
    if (this.state !== 'climb') { if (this.netA > A.attack + 0.05 && A.attack < 0.05) g.audio.play('zattack', { pos: this.pos, vol: 0.8, ref: 5, max: 4 }); A.attack = this.netA; }
    A.speed += (this.netSp - A.speed) * Math.min(1, dt * 8); const sp = Math.hypot(this.vel.x, this.vel.z); A.mps = sp;
    A.phase += dt * (this.gait === 'sprint' ? 11 : this.gait === 'jog' ? 8.5 : 5.2) * Math.max(0.2, A.speed);
    const vr = this.kind === 'runt' ? 1.45 : this.kind === 'bloater' ? 0.6 : this.kind === 'diver' ? 0.72 : this.crawler ? 0.8 : 1;
    this.groanT -= dt; if (this.groanT <= 0) { this.groanT = (this.kind === 'runt' ? 1.5 : 3) + Math.random() * 6; g.audio.play(this.gait === 'sprint' && Math.random() < 0.5 ? 'zscream' : 'zgroan' + Math.floor(Math.random() * 4), { pos: this.pos, vol: this.kind === 'bloater' ? 0.9 : 0.7, ref: 6, max: 5, rate: vr * (0.85 + Math.random() * 0.3) }); }
    this.rig.position.copy(this.pos);
    if (this.crawler && !this.rig.userData.mix) { this.rig.rotation.set(1.42 - this.flinch * 0.1, this.yaw, 0); this.rig.position.y += 0.22; }
    else this.rig.rotation.set(-this.flinch * 0.15, this.yaw, 0);
    animateZombie(this.rig, A, dt); this._react(dt); this.rig.updateMatrixWorld(true);
    if (sp > 0.5) { this.stepT -= dt * sp * 0.5; if (this.stepT <= 0) { this.stepT = 1; g.audio.play(Math.random() < 0.5 ? 'step0' : 'step1', { pos: this.pos, vol: 0.35, ref: 4, max: 6, rate: 0.8 }); } }
  }
  _swipe(reach) { this.attackT = 0.7; this.atkCD = 1.15; this.hitDone = false; this.reach = reach; this.game.audio.play('zattack', { pos: this.pos, vol: 0.8, ref: 5, max: 4 }); }
  _landHit() {
    const P = this.tgt || this.game.player; if (!P.alive) return;
    const d = Math.hypot(P.pos.x - this.pos.x, P.pos.z - this.pos.z);
    if (d < (this.reach || 1.6) && Math.abs(P.pos.y - this.pos.y) < 1.5) { this.game.damage(P, this.dmg, { source: this, kind: 'melee', dir: _v.set(P.pos.x - this.pos.x, 0, P.pos.z - this.pos.z).normalize().clone(), knock: 1.5 }); this.game.audio.play('melee_hit', { pos: P.pos, vol: 0.5, max: 3, rate: 0.8 }); }
  }
  die(info) {
    this.alive = false; this.deadT = 0; this.deathDir = info.dir && info.dir.clone ? info.dir.clone() : new THREE.Vector3(0, 0, 1); this.fallSign = Math.random() < 0.5 ? 1 : -1;
    const g = this.game; const c = this.center(new THREE.Vector3()); g.fx.blood(c, this.deathDir, 1.2);
    g.audio.play('zdie', { pos: c, vol: 0.8, ref: 6, max: 5, rate: 0.85 + Math.random() * 0.3 });
    if (this.barrier && this.state !== 'chase') this.barrier.occupant = null;
    // gibs: headshot kills pop the head, explosions take an arm
    if (info.part === 'head' || info.kind === 'explosion' && Math.random() < 0.5) this._sever('head', this.deathDir.clone().setY(0.6), 2);
    else if (info.part === 'limb' && Math.random() < 0.35) this._sever(Math.random() < 0.5 ? 'lFore' : 'rFore', this.deathDir, 1); // a killing shot to a limb can take the arm
    if (info.kind === 'explosion') this._sever(Math.random() < 0.5 ? 'lFore' : 'rFore', this.deathDir, 1);
    if (info.zap) { this.zap = 1; }
    if (this.kind === 'bloater') { // bursts: a wet pop and a lingering cloud of bilge gas
      g.fx.blood(c, new THREE.Vector3(0, 1, 0), 3); g.audio.play('explosion', { pos: c, vol: 0.6, ref: 8, rate: 1.6 }); g.shake(0.15);
      if (g.mode.spawnGas) g.mode.spawnGas(this.pos.clone());
    }
  }
  _dead(dt) {
    this.deadT += dt;
    if (this.rig.userData.mix) { // the death clip does the fall; then sink out of sight
      this.anim.dead = true; this.anim.crawl = this.crawler; animateZombie(this.rig, this.anim, dt);
      this.pos.y = Math.max(0, this.pos.y - dt * 3); this.rig.position.y = this.pos.y - Math.max(0, this.deadT - 3) * 0.5;
      if (this.deadT > 4.2) { this.remove(); this.gone = true; } return;
    }
    const k = Math.min(1, this.deadT / 0.55); const e = k * k;
    const away = Math.atan2(this.deathDir.x, this.deathDir.z) - this.yaw; const fwd = Math.cos(away) >= 0 ? 1 : -1;
    if (this.crawler) { this.rig.rotation.x = 1.42 + e * 0.12; this.rig.rotation.z = this.fallSign * e * 0.3; } // already on the ground
    else { this.rig.rotation.x = fwd * e * Math.PI / 2 * 0.97; this.rig.rotation.z = this.fallSign * e * 0.25; }
    this.pos.y = Math.max(0, this.pos.y - dt * 3);
    if (this.zap && this.deadT < 0.6 && Math.random() < 0.5) this.game.fx.add.spawn(this.pos.x + (Math.random() - 0.5) * 0.6, this.pos.y + Math.random() * 1.6, this.pos.z + (Math.random() - 0.5) * 0.6, 0, 0, 0, 0.15, 0.25, 0.4, 0.9, 1, 1);
    this.rig.position.y = this.pos.y + e * 0.12;
    if (this.deadT > 3) this.rig.position.y -= (this.deadT - 3) * 0.5;
    if (this.deadT > 4.2) { this.remove(); this.gone = true; }
  }
}
