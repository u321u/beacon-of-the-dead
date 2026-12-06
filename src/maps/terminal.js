import * as THREE from 'three';
import { Batch, mtx, UNIT_BOX, rng } from '../world.js';
import { hasProp, propClone, placeProp } from './props.js';
import { pbr, pbrTex, boxUV, boxUVAll } from './pbr.js';
import { hazardTexture } from '../textures.js';

// ---------------------------------------------------------------------------
// THE TERMINAL (map id 'harbor'): hero pieces from tools/blender/build_terminal.py (public/models/props/hb_*.glb).
// World._containers/_crane/_stackers/_props/_harbor keep their colliders and call in here for the visuals; each
// helper returns null/false when its GLB is missing so World falls back to the old box version.
// Material names in the GLBs pick entries of HM (shared Poly Haven sets); baked AO + rust wear ride in vertex colours.
// ---------------------------------------------------------------------------
// mirrors of the spots modelled in build_terminal.py (colliders live here, geometry in the GLBs)
const BOLLARDS = [-58, -46, -22, -10, 14, 38, 50];
const REACTOR_COLS = [[-2.7, -94.6], [-2.7, -89.4], [2.7, -94.6], [2.7, -89.4]], REACTOR_CABS = [[-4.3, -92.5], [4.3, -92.5]];
export const GATEHOUSE = { x: -14, z: 41, ry: 0 };

const P2 = Math.PI / 2;
const NOISE = 'float tmH(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }\n'
  + 'float tmN(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(tmH(i), tmH(i + vec2(1, 0)), f.x), mix(tmH(i + vec2(0, 1)), tmH(i + vec2(1, 1)), f.x), f.y); }\n';
const worldPos = (s, v) => { s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>\nvarying vec3 ${v};`).replace('#include <worldpos_vertex>', `#include <worldpos_vertex>\n${v} = (modelMatrix * vec4(transformed, 1.0)).xyz;`); };

let HM = null;
// Container markings and rust, painted by the shader so they follow the corrugation and cost no extra draws: eight
// liveries (made-up shipping lines) in one mask texture, red = paint, green = rust. Each box picks one from its position.
const LINES = ['HOLLOW TIDE', 'GRIMSHAW', 'BLACK GULL', 'DREDGE & SONS', '', 'SALLOW BAY LINE', 'KELPIE', ''];
let LIV;
function liveryTex() {
  if (LIV) return LIV; const c = document.createElement('canvas'); c.width = c.height = 2048; const x = c.getContext('2d'), r = rng(808), H = 256;
  x.fillStyle = '#000'; x.fillRect(0, 0, 2048, 2048); x.globalCompositeOperation = 'lighter';
  LINES.forEach((name, i) => {
    const y = i * H; x.save(); x.beginPath(); x.rect(0, y, 2048, H); x.clip(); x.fillStyle = '#f00';
    if (name) { x.font = `900 ${i % 2 ? 120 : 96}px "Arial Black", Arial, sans-serif`; x.textBaseline = 'middle'; x.textAlign = 'center'; x.fillText(name, 1024, y + 130, 1150);
      if (i % 3 === 0) { x.fillRect(250, y + 60, 130, 130); x.globalCompositeOperation = 'source-over'; x.fillStyle = '#000'; x.beginPath(); x.arc(315, y + 125, 42, 0, 7); x.fill(); x.globalCompositeOperation = 'lighter'; x.fillStyle = '#f00'; } else if (i % 3 === 1) x.fillRect(120, y + 205, 1800, 10); }
    x.font = '700 30px Arial, sans-serif'; x.textAlign = 'right'; x.textBaseline = 'middle'; const num = 100000 + Math.floor(r() * 899999);
    x.fillText(`${(name || 'YARD').replace(/[^A-Z]/g, '').slice(0, 3)}U ${num} ${i}`, 1990, y + 42); x.fillText('45G1', 1990, y + 76);
    x.font = '600 17px Arial, sans-serif'; x.fillText('MAX GROSS  30 480 KG', 1990, y + 108); x.fillText('TARE  3 870 KG', 1990, y + 130);
    for (let k = 0; k < 70; k++) { const sx = r() * 2048, l = 25 + r() * r() * 210, w = 2 + r() * 9, g = x.createLinearGradient(0, y, 0, y + l); g.addColorStop(0, `rgba(0,${150 + r() * 100 | 0},0,.8)`); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(sx, y, w, l); }
    for (let k = 0; k < 46; k++) { const sx = r() * 2048, sy = y + (r() < 0.6 ? H - r() * 45 : r() * H), q = 5 + r() * 24, g = x.createRadialGradient(sx, sy, 0, sx, sy, q); g.addColorStop(0, 'rgba(0,230,0,.9)'); g.addColorStop(0.6, 'rgba(0,120,0,.5)'); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(sx - q, sy - q, q * 2, q * 2); }
    x.restore();
  });
  LIV = new THREE.CanvasTexture(c); LIV.flipY = false; LIV.anisotropy = 4; return LIV;
}
function livery(m, len = 12.19) {
  m.onBeforeCompile = (s) => {
    s.uniforms.livT = { value: liveryTex() };
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec4 vLiv;').replace('#include <begin_vertex>', `#include <begin_vertex>
      vLiv = vec4( 0.0, 0.0, 0.0, - 1.0 );
      #ifdef USE_INSTANCING
        vLiv = vec4( position, floor( fract( dot( floor( instanceMatrix[3].xyz * 4.0 + 0.5 ), vec3( 0.1373, 0.3719, 0.2391 ) ) ) * 8.0 ) );
      #endif`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec4 vLiv; uniform sampler2D livT;').replace('#include <color_fragment>', `#include <color_fragment>
      if ( vLiv.w > - 0.5 ) { // instanced boxes only
        vec2 lu = vec2( 0.5 + sign( vLiv.z ) * vLiv.x / ${len.toFixed(2)}, clamp( 1.0 - vLiv.y / 2.59, 0.01, 0.99 ) );
        vec2 lv = texture2D( livT, vec2( lu.x, ( floor( vLiv.w + 0.5 ) + lu.y ) / 8.0 ) ).rg; lv.r *= step( 1.1, abs( vLiv.z ) ) * step( abs( vLiv.x ), ${(len / 2 - 0.09).toFixed(2)} );
        float lum = dot( diffuseColor.rgb, vec3( 0.3, 0.6, 0.1 ) );
        diffuseColor.rgb = mix( diffuseColor.rgb, lum > 0.16 ? diffuseColor.rgb * 0.22 : vec3( 0.5, 0.47, 0.42 ) * ( 0.5 + 2.0 * lum ), lv.r * 0.8 * ( 1.0 - lv.g * 0.7 ) );
        diffuseColor.rgb = mix( diffuseColor.rgb, vec3( 0.13, 0.05, 0.022 ), lv.g * 0.75 );
      }`);
  };
  m.customProgramCacheKey = () => 'tmLivery' + len; return m;
}
function mats(W) {
  if (HM) return HM;
  const vc = { vertexColors: true };
  if (!W.lampMat) W.lampMat = new THREE.MeshStandardMaterial({ color: '#3a2a10', emissive: '#ffb060', emissiveIntensity: 0.15 });
  const grey = pbrTex('container_side', 'grey'); grey.colorSpace = THREE.SRGBColorSpace; // desaturated copy: instance colours paint it
  const paint = (o) => pbr('container_side', 5, { ...vc, map: grey, metalness: 0.3, envMapIntensity: 0.5, ...o });
  const haz = hazardTexture(); haz.wrapS = haz.wrapT = THREE.RepeatWrapping;
  // painted / galvanised sheet: smooth, faint mottling only. metal_plate is diamond tread: floors and steps, never walls.
  const sheet = (tile, o) => new THREE.MeshStandardMaterial({ map: pbrTex('painted_plaster_wall', 'col'), roughness: 0.55, ...vc, ...o });
  HM = {
    paint: livery(paint()), paint20: livery(paint(), 6.06), steel: sheet(1.5, { ...vc, color: '#6a6560', metalness: 0.6 }), rust: pbr('rusty_metal_02', 2.5, { ...vc, metalness: 0.5 }),
    yellow: sheet(2.5, { ...vc, color: '#f0aa2a', metalness: 0.5, envMapIntensity: 0.35 }),
    concrete: pbr('concrete_wall_001', 3, { ...vc, color: '#b4aea8' }), white: pbr('painted_plaster_wall', 3, { ...vc, color: '#dcd8d0' }),
    plank: pbr('brown_planks_04', 2.2, { ...vc, color: '#b8a898' }), plankDark: pbr('brown_planks_04', 2.2, { ...vc, color: '#5a4a3e' }),
    tin: pbr('rusty_corrugated_iron', 2.5, { ...vc, metalness: 0.45 }), red: sheet(3, { ...vc, color: '#c04a30', metalness: 0.4 }),
    hull: pbr('rusty_metal_02', 6, { ...vc, color: '#4a4048', metalness: 0.4 }), hullRed: pbr('rusty_metal_02', 6, { ...vc, color: '#8a3028', metalness: 0.3 }),
    deck: pbr('metal_plate', 4, { ...vc, color: '#5a6a58', metalness: 0.4 }), grate: pbr('metal_plate', 0.6, { ...vc, color: '#4a4744', metalness: 0.7 }),
    drum: sheet(1.2, { ...vc, color: '#2f4f6a', metalness: 0.5 }),
    rubber: new THREE.MeshStandardMaterial({ ...vc, color: '#161514', roughness: 0.9 }), void: new THREE.MeshStandardMaterial({ color: '#0a0a0a', roughness: 0.8 }),
    algae: new THREE.MeshStandardMaterial({ ...vc, color: '#2e3a22', roughness: 0.35 }), hazard: new THREE.MeshStandardMaterial({ ...vc, map: haz, roughness: 0.6 }),
    glass: new THREE.MeshStandardMaterial({ color: '#20343a', roughness: 0.05, metalness: 0.3, transparent: true, opacity: 0.35, depthWrite: false, side: THREE.DoubleSide }),
    lamp: W.lampMat, win: new THREE.MeshStandardMaterial({ color: '#3a2a18', emissive: '#ffc080', emissiveIntensity: 0.35 }),
  };
  // flat-coloured kit materials (build_terminal_kit.py); kitParts folds these and the metals into one draw each
  for (const [k, c, o] of [['sand', '#6a6248'], ['olive', '#4a5436'], ['navy', '#2c3c54'], ['paper', '#cfc6b2'], ['orange', '#c8501a'], ['tarp', '#2f5064'], ['brass', '#b08838'], ['coal', '#121110'], ['mahog', '#4a2a18'], ['wine', '#5a1418'], ['bone', '#d0c4a8'], ['umber', '#8a5a34'], ['sea', '#2a5560'], ['green', '#1e3a2c']]) HM[k] = new THREE.MeshStandardMaterial({ ...vc, color: c, roughness: 0.7, ...o });
  HM.galv = sheet(1.5, { ...vc, color: '#9a9c9a', metalness: 0.6 }); HM.amber = new THREE.MeshStandardMaterial({ color: '#2a1804', emissive: '#ffb03a', emissiveIntensity: 1.2 });
  HM.work = new THREE.MeshStandardMaterial({ color: '#3a3020', emissive: '#ffdcae', emissiveIntensity: 2.2 }); // battery and generator lamps: lit before the power is back
  HM.iron = sheet(1.5, { ...vc, color: '#3a3735', metalness: 0.6 }); HM.brick = pbr('brick_wall_02', 3, vc); if (hasProp('hb_mk_bay0')) HM.marble = pbr('marble_01', 2, { ...vc, color: '#c8c0b0' });
  HM.kitMetal = sheet(1.5, { ...vc, color: '#ffffff', metalness: 0.5, envMapIntensity: 0.5 }); HM.kitPlain = new THREE.MeshStandardMaterial({ ...vc, roughness: 0.75 });
  ['#a4482a', '#2f6f74', '#6d7275', '#2e4560', '#6e2a2a', '#b07a2e'].forEach((c, i) => { HM['c' + 'ABCDEF'[i]] = paint({ color: c }); });
  if (hasProp('hb_sk_bay0')) { // Saltmarrow: the same rock as its walls, sawn ice, still water
    HM.stone = pbr('coast_land_rocks_01', 3, vc); HM.iceb = new THREE.MeshStandardMaterial({ ...vc, color: '#a8d0e0', roughness: 0.12, emissive: '#16303c' }); HM.pool = new THREE.MeshStandardMaterial({ color: '#12343c', roughness: 0.05, metalness: 0.2 });
  }
  return HM;
}
// everything of ours goes in one group so boxUVAll (which re-projects World.root's direct children) leaves it alone
const group = (W) => W.tRoot || (W.tRoot = W.root.add(new THREE.Group()).children.at(-1));

export function hero(W, n, x, y, z, ry = 0, { shadow = true, s = 1, parent } = {}) {
  const o = propClone(n); if (!o) return null; mats(W);
  o.position.set(x, y, z); o.rotation.y = ry; o.scale.setScalar(s); o.userData.hero = n;
  o.traverse((m) => { if (!m.isMesh) return; const k = HM[m.material.name]; if (k) m.material = k; m.castShadow = shadow; m.receiveShadow = true; });
  (parent || group(W)).add(o); return o;
}
// a hero's meshes flattened to (geometry in model space, mapped material) for instancing / batching
const PARTS = {};
function parts(W, n) {
  if (n in PARTS) return PARTS[n];
  const s = propClone(n); if (!s) return (PARTS[n] = null); mats(W); s.updateMatrixWorld(true); const out = [];
  s.traverse((o) => { if (o.isMesh) out.push({ geo: o.geometry.clone().applyMatrix4(o.matrixWorld), mat: o.material.name === 'paint' && (n === 'hb_container20' || n === 'hb_container_open') ? HM.paint20 : HM[o.material.name] || o.material, name: o.material.name }); });
  return (PARTS[n] = out);
}
// list: [{ n: model, m: Matrix4, c: Color }]. One InstancedMesh per (model, material, 64 m map cell): an InstancedMesh
// is culled as a whole, so cells let the off-screen stacks drop out. Instance colour tints the 'paint' part only.
function instance(W, list, { cast = true, cell = 64 } = {}) {
  const groups = new Map(), p = new THREE.Vector3();
  for (const it of list) { p.setFromMatrixPosition(it.m); const k = `${it.n}|${Math.floor(p.x / cell)}|${Math.floor(p.z / cell)}`; (groups.get(k) || groups.set(k, []).get(k)).push(it); }
  for (const items of groups.values()) {
    for (const { geo, mat, name } of parts(W, items[0].n) || []) {
      const im = new THREE.InstancedMesh(geo, mat, items.length); im.castShadow = cast; im.receiveShadow = true;
      items.forEach((it, i) => { im.setMatrixAt(i, it.m); if (name === 'paint' && it.c) im.setColorAt(i, it.c); });
      im.computeBoundingSphere(); im.computeBoundingBox(); group(W).add(im);
    }
  }
}

// ---- containers: placements come from World._containers (centre y, rotY, len); colliders stay there ----
export function terminalContainers(W, placements, palette) {
  if (!hasProp('hb_container') || !hasProp('hb_container_lite')) return false;
  const r = rng(4242), H = 2.59, list = [], near = [];
  for (const p of placements) {
    const tier = Math.round((p.y - H / 2) / H), short = p.len < 7;
    const outer = Math.abs(p.x) > 60 || p.z > 58; // perimeter wall: seen at a distance or edge-on, so the light model up close
    let n = short ? 'hb_container20' : tier === 0 && !outer ? (r() < 0.25 ? 'hb_container_dent' : 'hb_container') : 'hb_container_lite';
    if (short && Math.abs(p.x + 11) < 0.1 && Math.abs(p.z + 30) < 0.1 && hasProp('hb_container_open')) {
      n = 'hb_container_open'; // its doors swing out past the box collider
      for (const s of [-1, 1]) W.addCollider(p.x + 3.6, 1.3, p.z + s * 1.22, 1.2, 2.6, 0.2, 'metal');
    }
    if (!hasProp(n)) n = short ? 'hb_container' : 'hb_container_lite';
    const flip = n === 'hb_container_open' ? 0 : (r() < 0.5 ? Math.PI : 0);
    const m = mtx(p.x, p.y - H / 2, p.z, 0, p.rotY + flip + (r() - 0.5) * 0.006, 0, short && n === 'hb_container' ? p.len / 12.19 : 1, 1, 1);
    const c = palette[Math.floor(r() * palette.length)].clone().multiplyScalar(0.8 + r() * 0.35);
    if (n === 'hb_container_open') { list.push({ n, m, c }); continue; }
    // near/far pair: short boxes fall back to the light 40 ft model squashed to length
    const far = short || n !== 'hb_container_lite' ? 'hb_container_lite' : hasProp('hb_container_far') ? 'hb_container_far' : n;
    near.push({ n, far, m, lm: short ? mtx(p.x, p.y - H / 2, p.z, 0, p.rotY + flip, 0, p.len / 12.19, 1, 1) : m, c, x: p.x, z: p.z });
  }
  instance(W, list); lodContainers(W, near); return true;
}
// every yard container swaps model with camera distance: within LOD_R the near model (full for the ground tier, light
// above it and on the perimeter), beyond it the far one. Instances are re-sorted into one InstancedMesh per model
// whenever the camera has moved a few metres (World.update -> W.tLod); cheap next to drawing the full models everywhere.
const LOD_R = 45;
function lodContainers(W, items) {
  const sets = {};
  for (const n of new Set(items.flatMap((it) => [it.n, it.far]))) {
    sets[n] = { k: 0, ims: (parts(W, n) || []).map(({ geo, mat, name }) => {
      const im = new THREE.InstancedMesh(geo, mat, items.length); im.frustumCulled = false; im.castShadow = im.receiveShadow = true; im.userData.paint = name === 'paint';
      if (im.userData.paint) im.setColorAt(0, new THREE.Color()); im.count = 0; group(W).add(im); return im;
    }) };
  }
  const last = new THREE.Vector3(1e9, 0, 0), R2 = LOD_R * LOD_R;
  W.tLod = (cam) => {
    if (cam.distanceToSquared(last) < 9) return; last.copy(cam);
    for (const s of Object.values(sets)) s.k = 0;
    for (const it of items) {
      const nearBy = (it.x - cam.x) ** 2 + (it.z - cam.z) ** 2 < R2, s = sets[nearBy ? it.n : it.far], m = nearBy ? it.m : it.lm;
      for (const im of s.ims) { im.setMatrixAt(s.k, m); if (im.userData.paint) im.setColorAt(s.k, it.c); }
      s.k++;
    }
    for (const s of Object.values(sets)) for (const im of s.ims) { im.count = s.k; im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true; }
  };
}
// the crane trap's swinging container (World.craneBox): a Group centred on the box, spreader riding on its roof
export function hangingContainer(W) {
  const P = parts(W, 'hb_container'); if (!P) return null;
  const g = new THREE.Group(), paint = HM.paint.clone(); paint.color.set('#2f6f74');
  for (const { geo, mat, name } of P) { const m = new THREE.Mesh(geo, name === 'paint' ? paint : mat); m.position.y = -1.295; m.castShadow = m.receiveShadow = true; g.add(m); }
  hero(W, 'hb_spreader', 0, 1.5, 0, 0, { parent: g });
  return g;
}

// ---- second-pass kit (tools/blender/build_terminal_kit.py): fences, gates, windows, racks, yard dressing ----
// Colours go into the vertex colours, so every metal part shares one material and every flat-coloured part another.
const K_METAL = new Set(['steel', 'iron', 'galv', 'yellow', 'red']), K_PLAIN = new Set(['sand', 'olive', 'navy', 'paper', 'orange', 'tarp', 'brass', 'rubber', 'void', 'coal', 'mahog', 'wine', 'bone', 'umber', 'sea', 'green']), K_LIT = new Set(['hb_lighttower', 'hb_rack', 'hb_checkpoint', 'hb_gatehouse']), KIT = {};
function kitParts(W, n) {
  if (n in KIT) return KIT[n]; const P = parts(W, n); if (!P) return (KIT[n] = null);
  return (KIT[n] = P.map(({ geo, mat, name }) => {
    const g = geo.clone(), N = g.attributes.position.count, old = g.attributes.color, a = new Float32Array(N * 3), dark = name === 'plankDark';
    const c = K_METAL.has(name) || K_PLAIN.has(name) ? mat.color : dark ? new THREE.Color(0.35, 0.33, 0.3) : new THREE.Color(1, 1, 1);
    for (let i = 0; i < N; i++) { a[i * 3] = (old ? old.getX(i) : 1) * c.r; a[i * 3 + 1] = (old ? old.getY(i) : 1) * c.g; a[i * 3 + 2] = (old ? old.getZ(i) : 1) * c.b; }
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(k)) g.deleteAttribute(k); g.setAttribute('color', new THREE.BufferAttribute(a, 3));
    return { geo: g, mat: K_METAL.has(name) ? HM.kitMetal : K_PLAIN.has(name) ? HM.kitPlain : dark ? HM.plank : name === 'lamp' && K_LIT.has(n) ? HM.work : mat };
  }));
}
export const kitAdd = (W, n, x, y, z, ry = 0, sx = 1) => { if (!kitParts(W, n)) return false; (W.kitQ || (W.kitQ = [])).push([n, mtx(x, y, z, 0, ry, 0, sx, 1, 1), z]); return true; };
const flipped = (geo) => { const g = geo.clone(), a = g.index.array; for (let i = 0; i < a.length; i += 3) { const t = a[i]; a[i] = a[i + 1]; a[i + 1] = t; } return g; }; // mirrored placement: keep faces outward
// everything queued since the last flush becomes one mesh per material and map band (lot, yard, docks + pier)
// lantern halos and the pools of light under them at [x, z]: two draws for all of them, no real lights
export function lampGlow(W, lit) {
  const c = document.createElement('canvas'); c.width = c.height = 128; const k = c.getContext('2d'), gr = k.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.25, 'rgba(255,255,255,.35)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); k.fillStyle = gr; k.fillRect(0, 0, 128, 128);
  const o = { map: new THREE.CanvasTexture(c), color: '#ff9a3c', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }, pg = new THREE.BufferGeometry();
  pg.setAttribute('position', new THREE.Float32BufferAttribute(lit.flatMap(([x, z]) => [x, 1.63, z]), 3)); W.root.add(new THREE.Points(pg, new THREE.PointsMaterial({ ...o, size: 1.5, opacity: 0.8 })));
  const pb = new Batch(), pm = new THREE.MeshBasicMaterial({ ...o, opacity: 0.16, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), disc = new THREE.PlaneGeometry(7, 7).rotateX(-Math.PI / 2); for (const [x, z] of lit) pb.add(disc, pm, mtx(x, 0.05, z)); pb.build(W.root, { cast: false, receive: false });
}
export function kitFlush(W, parent) {
  // bands: three along z (nine areas on Saltmarrow, which is open enough for culling to pay). +10: casts no shadow, +20: also small, hidden past 45 m
  const salt = W.mapId === 'saltmarrow', side = (v) => (v < -20 ? 0 : v > 20 ? 2 : 1), bands = new Map();
  for (const [n, m, z] of W.kitQ || []) {
    const area = salt ? (3 + side(z) * 3 + side(m.elements[12])) * 100 : z > 33 ? 0 : z > -29 ? 100 : 200;
    const k = area + (/^hb_sk_(pots|fishbox|tins|gut|pool|chest|oil|lens|spikes|drift)/.test(n) ? 20 : /^hb_([dms]k_bay|sk_(tuft|walk|pier|rail|slip|lantern|outcrop)|mk_(rug|runner|medal|pendant|flag))/.test(n) ? 10 : 0), b = bands.get(k) || bands.set(k, new Batch()).get(k);
    for (const { geo, mat } of kitParts(W, n)) b.add(m.determinant() < 0 ? flipped(geo) : geo, mat, m);
  }
  W.kitQ = []; const far = [];
  for (const [k, b] of bands) {
    const g = new THREE.Group(); g.userData.hero = 'kit'; b.build(g, { cast: k % 100 < 10 }); (parent || group(W)).add(g);
    if (k % 100 === 20) far.push([g, new THREE.Box3().setFromObject(g)]);
  }
  if (far.length) { const base = W.tLod; W.tLod = (cam) => { if (base) base(cam); for (const [g, box] of far) g.visible = box.distanceToPoint(cam) < 45; }; }
}
// a kit piece that moves (gate leaf): its own group, parts merged per material
export function kitGroup(W, n) { const P = kitParts(W, n); if (!P) return null; const g = new THREE.Group(), b = new Batch(); g.userData.hero = n; for (const { geo, mat } of P) b.add(geo, mat, mtx(0, 0, 0)); b.build(g); return g; }
export function kitBoard(W, k) { const P = kitParts(W, 'hb_board' + k); if (!P) return null; const m = new THREE.Mesh(P.find((p) => p.mat === HM.plank).geo, HM.plank); m.castShadow = m.receiveShadow = true; return m; }

// yard dressing: [model, x, z, ry], collider footprints below (w, h, d). Anything that would overlap something solid is skipped.
const YARD = {
  lighttower: [[15.4, 56.6, -1.0], [-7.6, 36.4, 2.2], [10.8, 31.8, -0.6], [-17.2, 0, 0.3], [17.2, 9, 2.9], [7.4, -32.6, -1.2]],
  pallets: [[2.6, 57.7, 0], [-45, 57.6, 0.1], [12.6, 7.4, P2], [-59.7, -12, P2], [59.7, 3, P2], [-8, -55.8, 0.1]],
  tarp: [[-4.2, 57.6, 0], [42, 57.6, 0.04], [-27.2, 32.4, 0], [27.2, 32.4, 0], [-54, -32.1, 0]],
  dumpster: [[-14.6, 57.9, 0], [50, 57.9, 0], [-59.9, 28, P2], [59.9, 16, -P2], [-59.9, -40, P2]],
  gascage: [[-36, 57.9, Math.PI], [60.1, 26, -P2], [-60.1, 14, P2], [20, -55.9, 0]],
  hydrant: [[8.6, 58.1, Math.PI], [-60.1, 2, P2], [60.1, -8, -P2], [-30, -55.9, 0]],
  lashbin: [[28, 58, 0], [-59.9, -25, P2], [59.9, -26, P2], [8.5, -55.8, 0]],
  reel: [[34, 57.7, 0.15], [-13.35, 9.4, P2], [-52, 32.6, 0.2], [52, 32.6, 0], [54, -31.9, 0]],
  tyres: [[-26.6, 57.6, 0.3], [-12.9, -9.6, 1.2], [-15.6, -27.6, 0.5], [15.7, -27.4, 2], [59.5, -45, 1]],
};
const YARD_BOX = { gascage: [1.36, 1.3, 0.72], hydrant: [1.0, 0.8, 0.5], lighttower: [2.0, 1.2, 1.1], pallets: [1.7, 1.0, 1.1], tarp: [2.4, 1.55, 1.5], dumpster: [2.2, 1.3, 1.3], lashbin: [1.8, 0.95, 0.9], reel: [1.4, 1.4, 0.9], tyres: [2.1, 0.9, 1.3] };
const LOT_LIGHTS = [[14.4, 55.0], [-6.8, 37.6]];
const CONES = [[-3.9, 36.6], [-9.6, 37.6], [1.4, 47.6], [-3.4, 47.2], [18.6, 47.4], [3.9, 32.4], [-4.2, 12.4], [2.2, 16.6], [-43.6, 35.4], [-36.2, 35.8], [43.4, -31.6], [-4.6, -22.4], [4.8, -53.6], [-12.6, 54.4]];
const DRAINS = [[0, 44.2, 0], [-30, 46.6, 0], [30, 50.4, 0], [0, 24, 0], [0, -10.6, 0], [-28, 4, P2], [28, 4, P2], [-12, -47.6, 0], [12, -51, 0]];
export function terminalYard(W) {
  W.climbCap = 1.4;
  for (const n in YARD) for (const [x, z, ry] of YARD[n]) {
    if (!hasProp('hb_' + n)) continue; const [w, h, d] = YARD_BOX[n], c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)), X = w * c + d * s, Z = w * s + d * c;
    const hit = W.colliders.find((q) => q.minY < h && q.minX < x + X / 2 - 0.05 && q.maxX > x - X / 2 + 0.05 && q.minZ < z + Z / 2 - 0.05 && q.maxZ > z - Z / 2 + 0.05);
    if (hit) { (W.yardSkipped || (W.yardSkipped = [])).push([n, x, z]); continue; }
    kitAdd(W, 'hb_' + n, x, 0, z, ry); W.addCollider(x, h / 2, z, X, h, Z, n === 'pallets' || n === 'reel' ? 'wood' : 'metal');
  }
  // the two towers in the spawn lot really light it (more lights would cost every lit pixel on the map)
  if (hasProp('hb_lighttower')) for (const [x, z] of LOT_LIGHTS) { const l = new THREE.PointLight('#ffdcae', 70, 26, 1.7); l.position.set(x, 5.2, z); W.scene.add(l); }
  for (const [x, z] of CONES) kitAdd(W, 'hb_cone', x, 0, z, x); for (const [x, z, ry] of DRAINS) kitAdd(W, 'hb_drain', x, 0, z, ry);
}

// repeated heroes (masts, stackers) queue here and merge into one mesh per material in terminalDressing
export const batchLater = (W, n, x, z, ry) => { if (!hasProp(n)) return false; mats(W); ((W.heroQ || (W.heroQ = {}))[n] || (W.heroQ[n] = [])).push([x, 0, z, ry]); return true; };
// batch a hero's parts at many spots into merged meshes (jersey barriers, drums)
export function batchHero(W, n, spots, matOverride, opt) {
  if (n === 'hb_jersey') return spots.every(([x, y, z, ry]) => kitAdd(W, n, x, y, z, ry));
  const P = parts(W, n); if (!P) return false; const b = new Batch();
  for (const [x, y, z, ry, k] of spots) for (const { geo, mat, name } of P) b.add(geo, (matOverride && matOverride(name, k)) || mat, mtx(x, y, z, 0, ry));
  b.build(group(W), opt); return true;
}
export const drumMats = (W) => { mats(W); const red = HM.drum.clone(); red.color.set('#7a2a20'); return (name, k) => (name === 'drum' && k ? red : null); };

// ---- harbour edge: quay, Pier 9 + reactor housing, colliders for what the models add inside the play space ----
export function terminalQuay(W) {
  if (!hero(W, 'hb_quay', 0, 0, 0)) return false;
  for (const x of BOLLARDS) W.addCollider(x, 0.35, -58.75, 0.7, 0.7, 0.7, 'metal');
  return true;
}
// Dock props (tools/props: Forma models, Poly Haven CC0 textures, baked): mooring bollards on clear stretches of the
// Pier 9 railing (away from its lamps and the two zombie barriers at z -72 and -86), the rope trailing along the deck;
// crates waiting at the pier head and against the quay wall. Each is one mesh and one material, loaded once and cloned.
// A bollard's collider covers its post only (its bounding box includes the rope).
const DOCK_BOLLARDS = [[-5.0, -67.8, Math.PI / 2], [-5.0, -76.5, -Math.PI / 2], [5.0, -65.5, -Math.PI / 2], [5.0, -82.0, Math.PI / 2]];
const DOCK_CRATES = [[3.4, -63.5, 0, 0.2], [4.3, -64.6, 0, -0.35], [3.8, -64.0, 0.916, 0.6],
  [-52, -55.7, 0, 0.3], [-50.9, -56.2, 0, -0.4], [-51.5, -55.9, 0.916, 1.1], [51.5, -55.6, 0, 0.9]];
export function terminalDockProps(W) {
  if (hasProp('dock_bollard')) for (const [x, z, ry] of DOCK_BOLLARDS) {
    const o = placeProp(W, 'dock_bollard', x, -0.02, z, { s: 1, ry, collide: false }); o.updateMatrixWorld(true);
    const post = new THREE.Box3(), v = new THREE.Vector3(); let top = 0;
    o.traverse((m) => { if (m.isMesh) m.geometry.computeBoundingBox(); });
    o.traverse((m) => { if (m.isMesh) top = Math.max(top, m.geometry.boundingBox.max.clone().applyMatrix4(m.matrixWorld).y); });
    o.traverse((m) => { if (!m.isMesh) return; const p = m.geometry.attributes.position; for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld); if (v.y > top * 0.6) post.expandByPoint(v); } });
    const c = post.getCenter(v); W.addCollider(c.x, top / 2, c.z, 0.75, top, 0.75, 'metal');
  }
  if (hasProp('dock_crate')) for (const [x, z, y, ry] of DOCK_CRATES) placeProp(W, 'dock_crate', x, y - (z < -59 ? 0.02 : 0), z, { s: 1, ry, cmat: 'wood' });
}
export function terminalPier(W) {
  if (!hero(W, 'hb_pier', 0, 0, 0)) return false;
  for (const [x, z] of REACTOR_COLS) W.addCollider(x, 2.25, z, 0.4, 4.5, 0.4, 'metal');
  for (const [x, z] of REACTOR_CABS) W.addCollider(x, 1.0, z, 1.3, 2.1, 1.9, 'metal');
  return true;
}

// ---- water: lit standard material (reflects the sunset env) with travelling-wave normals and foam where it
// slaps the quay wall (z -60.05) and the Pier 9 piles; World.update advances waterMat.uniforms.time ----
export function terminalWater() {
  const time = { value: 0 }, m = new THREE.MeshStandardMaterial({ color: '#221a22', roughness: 0.07, metalness: 0.35, envMapIntensity: 1.1 });
  m.customProgramCacheKey = () => 'tmWater';
  m.onBeforeCompile = (s) => {
    s.uniforms.time = time; worldPos(s, 'vWaW');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform float time;\nvarying vec3 vWaW;\n${NOISE}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec2 sp = vWaW.xz; float t = time;
        float dq = (-60.05 - sp.y) - 0.35 * sin(sp.x * 0.31 + t * 0.6) - 0.3 * tmN(sp * 0.5);
        if (abs(sp.x) < 6.6 && sp.y < -59.0) dq = 99.0;
        float px = min(min(abs(sp.x + 6.1), abs(sp.x + 2.0)), min(abs(sp.x - 2.0), abs(sp.x - 6.1)));
        float dp = (sp.y < -59.0 && sp.y > -97.0) ? length(vec2(px, abs(mod(sp.y + 63.0, 4.0) - 2.0))) - 0.25 : 99.0;
        float d = min(dq, dp);
        float wash = 0.5 + 0.5 * sin(d * 3.0 - t * 1.6 + tmN(sp * 0.4) * 3.0);
        float fm = (1.0 - smoothstep(0.0, 1.6, d)) * (0.35 + 0.65 * wash) * smoothstep(0.25, 0.6, tmN(sp * 1.3 + vec2(t * 0.25, 0.0)) + 0.3);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.7, 0.62, 0.58), fm * 0.8);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = mix(roughnessFactor, 0.8, fm);')
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
        vec2 sg = vec2(0.0);
        sg += 0.05 * cos(dot(sp, vec2(0.13, 0.42)) - t * 1.1) * vec2(0.13, 0.42);
        sg += 0.04 * cos(dot(sp, vec2(-0.37, 0.21)) - t * 1.4) * vec2(-0.37, 0.21);
        sg += 0.025 * cos(dot(sp, vec2(0.71, 0.9)) - t * 2.1) * vec2(0.71, 0.9);
        sg += 0.012 * cos(dot(sp, vec2(-1.6, 1.3)) - t * 3.0) * vec2(-1.6, 1.3);
        sg += 0.006 * cos(dot(sp, vec2(2.9, -2.3)) - t * 4.2) * vec2(2.9, -2.3);
        normal = normalize((viewMatrix * vec4(normalize(vec3(-sg.x, 1.0, -sg.y)), 0.0)).xyz);`);
  };
  m.uniforms = { time }; return m;
}

// ---- wet concrete: 6 m slab joints, broad damp patches that go glossy, oil stains; tonal drift breaks the tile ----
export function terminalGround(W) {
  const G = W.groundMat;
  G.onBeforeCompile = (s) => {
    worldPos(s, 'vGrW');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vGrW;\n${NOISE}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec2 gp = vGrW.xz; vec2 jl = abs(fract(gp / 6.0 + 0.5) - 0.5) * 6.0;
        float joint = 1.0 - smoothstep(0.012, 0.045, min(jl.x, jl.y));
        float wet = smoothstep(0.42, 0.68, tmN(gp * 0.06) * 0.7 + tmN(gp * 0.23) * 0.3);
        float oil = smoothstep(0.6, 0.78, tmN(gp * 0.19 + 7.3)) * smoothstep(0.45, 0.62, tmN(gp * 0.045 + 3.1));
        diffuseColor.rgb *= (1.0 - 0.5 * joint) * mix(1.0, 0.7, wet) * mix(1.0, 0.42, oil) * (0.86 + 0.26 * tmN(gp * 0.03));`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = mix(roughnessFactor, 0.2, max(wet * 0.8, oil * 0.9));');
  };
  G.customProgramCacheKey = () => 'tmGround'; G.needsUpdate = true;
}

// ---- set dressing outside the fences and the far harbour: stacks, ship-to-shore cranes, ships, skyline ----
export function terminalDressing(W) {
  mats(W); const r = rng(5150), g = group(W);
  // gatehouse at the lot entrance (collider: booth + barrier post)
  const GH = GATEHOUSE;
  if (kitAdd(W, 'hb_gatehouse', GH.x, 0, GH.z, GH.ry)) { W.addCollider(GH.x, 1.45, GH.z, 3.5, 2.9, 2.7, 'metal'); W.addCollider(GH.x + 3.4, 0.6, GH.z - 1.2, 0.5, 1.2, 0.5, 'metal'); }
  kitAdd(W, 'hb_cranefit', 0, 0, 0); terminalYard(W); kitFlush(W); for (const n in W.heroQ || {}) batchHero(W, n, W.heroQ[n]);
  // out-of-bounds stacks: plain textured boxes (12 tris each), instanced in cells; tall enough to show over the walls
  const geo = new THREE.BoxGeometry(12.19, 2.59, 2.44); geo.translate(0, 1.295, 0); boxUV(geo, 5);
  const pal = ['#a4482a', '#2f6f74', '#6d7275', '#2e4560', '#6e2a2a', '#3f5c3a', '#b8a47a', '#b07a2e', '#8a3a24', '#3b5f6a'].map((c) => new THREE.Color(c));
  const mat = livery(HM.paint.clone()); mat.vertexColors = false; const spots = [];
  const stack = (x, z, ry) => { const h = 2 + Math.floor(r() * 4); for (let k = 0; k < h; k++) spots.push([x, k * 2.59, z, ry]); };
  for (const sx of [-1, 1]) for (const ox of [70, 72.6, 84, 86.6, 99, 101.6]) for (let z = -50; z <= 60; z += 12.3) if (r() > 0.12) stack(sx * ox, z, Math.PI / 2);
  for (const oz of [67, 69.6, 81, 83.6, 96, 98.6]) for (let x = -100; x <= 100; x += 12.4) if (r() > 0.12) stack(x, oz, 0);
  const cells = new Map();
  for (const s of spots) { const k = `${Math.floor(s[0] / 48)}|${Math.floor(s[2] / 48)}`; (cells.get(k) || cells.set(k, []).get(k)).push(s); }
  for (const list of cells.values()) {
    const im = new THREE.InstancedMesh(geo, mat, list.length); im.receiveShadow = true;
    list.forEach(([x, y, z, ry], i) => { im.setMatrixAt(i, mtx(x, y, z, 0, ry)); im.setColorAt(i, pal[Math.floor(r() * pal.length)].clone().multiplyScalar(0.75 + r() * 0.35)); });
    im.computeBoundingSphere(); g.add(im);
  }
  // high-mast lights out in the neighbouring yards
  batchHero(W, 'hb_mast', [[-78, 20], [78, -10], [-40, 90], [40, 90], [-78, -40], [78, 50]].map(([x, z]) => [x, 0, z, r() * 3]), null, { cast: false });
  // far harbour: ship-to-shore cranes on their own quay blocks, ships
  const qb = new Batch(), sts = [];
  for (const [x, z, ry] of [[-120, -110, 0], [-60, -112, 0], [60, -118, 0], [120, -116, 0], [250, -190, -0.12], [-300, -260, 0.2], [-160, -112, 0], [175, -120, 0]]) {
    if (hasProp('hb_sts') && sts.push([x, 0.4, z, ry])) qb.add(UNIT_BOX, HM.concrete, mtx(x, -0.8, z + 4, 0, ry, 0, 46, 2.4, 30));
  }
  batchHero(W, 'hb_sts', sts, null, { cast: false });
  const qg = g.add(new THREE.Group()).children.at(-1); qb.build(qg, { cast: false }); boxUVAll(qg); // world-metre UVs on the stretched boxes
  // skyline: a band of dark industrial blocks and stacks north and east, lost in the fog
  const sky = new Batch(), dark = new THREE.MeshStandardMaterial({ color: '#2a2026', roughness: 1 });
  for (let i = 0; i < 40; i++) {
    const a = -1.2 + r() * 3.2, d = 330 + r() * 220, x = Math.sin(a) * d * 1.4, z = Math.cos(a) * d * 0.9 + 60, h = 14 + r() * 50;
    if (z < -40) continue;
    sky.add(UNIT_BOX, dark, mtx(x, h / 2, z, 0, r(), 0, 20 + r() * 50, h, 20 + r() * 40));
    if (r() < 0.25) sky.add(UNIT_BOX, dark, mtx(x + 8, h + 15, z, 0, 0, 0, 3, 30, 3));
  }
  sky.build(g, { cast: false, receive: false });
  return true;
}
export function terminalShips(W) {
  if (!hasProp('hb_ship')) return false;
  for (const [x, z, len, ry, far] of [[-40, -150, 230, 0.05], [170, -230, 260, -0.12, 1], [-220, -320, 280, 0.2, 1]]) hero(W, far && hasProp('hb_ship_far') ? 'hb_ship_far' : 'hb_ship', x, -1.6, z, ry, { shadow: false, s: len / 200 });
  placeProp(W, 'ocean_buoy', 22, -2.2, -75, { size: 2.2, collide: false }); placeProp(W, 'ocean_buoy', -30, -2.2, -95, { size: 2.2, ry: 0.5, collide: false });
  return true;
}

// ---- fine detail: small clutter with no colliders, drawn only near the camera and casting no shadows, plus ground decals ----
const FINE = [['luggage', -9.4, 51.6, 0.4], ['luggage', 9.2, 44.2, 2.1], ['luggage', -2.2, 34.6, 1.2], ['luggage', 47.8, -22.6, 0.3], ['shroud', 49.2, -18.2, 0.2], ['shroud', 43.4, -16.4, 1.7], ['shroud', 3.6, 55.6, 1.5], ['shroud', -38.6, 11.8, 0.4],
  ['handtruck', 14.2, 5.2, 2.4], ['handtruck', -44.4, 55.8, 0.4], ['handtruck', -9.6, -53.4, 1.2], ['rope', -52, -56.6, 0], ['rope', -16, -56.8, 2], ['rope', 18, -56.6, 1], ['rope', 44, -56.8, 3], ['rope', -3.9, -70, 1], ['rope', 3.8, -78, 2],
  ['lifering', -42, -57.6, 0], ['lifering', -13, -57.6, 0], ['lifering', 26, -57.6, 0], ['lifering', 53, -57.6, 0], ['signpost', -8.6, 34.5, 0], ['signpost', 8.8, 34.5, 0], ['signpost', -16.6, -17, P2], ['signpost', 16.6, 15, -P2], ['signpost', 22, -55.4, 0]];
const FINE_R = 34;
// D: another map's set { list, mix: [[share, model]...], minZ }; without it, the Terminal's, with ground decals
export function terminalFine(W, Z, D) {
  if (!D && !hasProp('hb_weeds')) return; const r = rng(9191), q = [], B = W.bounds;
  const clear = (x, z, p) => !W.colliders.some((c) => !c.floor && c.minY < 0.5 && x > c.minX - p && x < c.maxX + p && z > c.minZ - p && z < c.maxZ + p);
  const inside = (x, z) => x > B.minX + 0.5 && x < B.maxX - 0.5 && z > (D ? B.minZ + 3 : -56.5) && z < B.maxZ - 0.5;
  const mix = D ? D.mix : [[0.52, 'weeds'], [0.64, 'litter0'], [0.75, 'litter1'], [0.87, 'litter2'], [1, 'locks']];
  for (const [n, x, z, ry] of D ? D.list : FINE) if (clear(x, z, 0.25)) q.push([n, x, z, ry]);
  // litter, weeds and loose lashing gear gather along the foot of containers and fences
  for (const c of W.colliders) {
    const w = c.maxX - c.minX, d = c.maxZ - c.minZ, L = Math.max(w, d); if (c.off || c.floor || c.minY > 0.3 || c.maxY < 2 || L < 3 || (c.minX + c.maxX) / 2 > 64) continue;
    for (let s = -1; s <= 1; s += 2) for (let t = 2 + r() * 4; t < L - 1; t += 4 + r() * 7) {
      const k = r(), n = mix.find((q) => k < q[0])[1], o = n === 'weeds' ? 0.1 : 0.7;
      const x = w > d ? c.minX + t : s < 0 ? c.minX - o : c.maxX + o, z = w > d ? (s < 0 ? c.minZ - o : c.maxZ + o) : c.minZ + t;
      if (inside(x, z) && clear(x, z, o - 0.05)) q.push([n, x, z, (w > d ? 0 : P2) + (n === 'weeds' ? 0 : r() * 0.8) + (s < 0 ? Math.PI : 0)]);
    }
  }
  const cells = new Map(); for (const [n, x, z, ry] of q) { const P = kitParts(W, 'hb_' + n); if (!P) continue; const k = `${Math.floor(x / 20)}|${Math.floor(z / 20)}`, b = cells.get(k) || cells.set(k, new Batch()).get(k); for (const { geo, mat } of P) b.add(geo, mat, mtx(x, 0, z, 0, ry)); }
  const list = []; for (const [k, b] of cells) { const g = new THREE.Group(), [i, j] = k.split('|').map(Number); g.userData.hero = 'fine'; b.build(g, { cast: false }); group(W).add(g); list.push({ g, x: i * 20 + 10, z: j * 20 + 10 }); }
  const base = W.tLod, last = new THREE.Vector3(1e9, 0, 0), ks = (Z && Z.kiosks.map((k) => ({ p: k.grp.getWorldPosition(new THREE.Vector3()), m: [] }))) || [];
  if (Z) Z.kiosks.forEach((k, i) => k.grp.traverse((o) => { if (o.isMesh && o.castShadow) ks[i].m.push(o); }));
  W.tLod = (cam) => {
    if (base) base(cam); if (cam.distanceToSquared(last) < 4) return; last.copy(cam);
    for (const c of list) c.g.visible = Math.max(0, Math.abs(c.x - cam.x) - 10) ** 2 + Math.max(0, Math.abs(c.z - cam.z) - 10) ** 2 < FINE_R * FINE_R;
    for (const k of ks) { const on = (k.p.x - cam.x) ** 2 + (k.p.z - cam.z) ** 2 < 900; for (const m of k.m) m.castShadow = on; }   // the dense perk machines only cast shadows within 30 m
  };
  W.fineCount = q.length; if (!D) groundDecals(W, r, inside);
}
// worn paint, skid marks, cracks, patches and drag stains: one atlas, one draw
function groundDecals(W, r, inside) {
  const c = document.createElement('canvas'); c.width = 2048; c.height = 1024; const x = c.getContext('2d'), S = 512;
  const cell = (i, f) => { x.save(); x.beginPath(); x.rect((i % 4) * S, (i >> 2) * S, S, S); x.clip(); x.translate((i % 4) * S, (i >> 2) * S); f(); x.restore(); };
  const worn = (n) => { x.globalCompositeOperation = 'destination-out'; for (let i = 0; i < n; i++) { x.globalAlpha = 0.3 + r() * 0.7; x.beginPath(); x.arc(r() * S, r() * S, 1 + r() * r() * 14, 0, 7); x.fill(); } x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; };
  const text = (a, b) => { x.fillStyle = '#c9c2b0'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = '900 150px "Arial Black", Arial, sans-serif'; x.fillText(a, 256, b ? 170 : 256, 480); if (b) x.fillText(b, 256, 345, 480); worn(650); };
  cell(0, () => text('KEEP', 'CLEAR')); cell(1, () => text('BAY', '47'));
  cell(2, () => { x.fillStyle = '#c9c2b0'; x.beginPath(); for (const [a, b] of [[256, 30], [390, 220], [300, 220], [300, 480], [212, 480], [212, 220], [122, 220]]) x.lineTo(a, b); x.fill(); worn(650); });
  cell(3, () => { for (const o of [150, 330]) for (let k = 0; k < 7; k++) { x.strokeStyle = `rgba(8,7,7,${0.25 + r() * 0.35})`; x.lineWidth = 4 + r() * 5; x.beginPath(); x.moveTo(o + k * 7, 10); x.quadraticCurveTo(o + 60 + k * 7, 250, o - 30 + k * 7, 500); x.stroke(); } worn(160); });
  cell(4, () => { const go = (a, b, t, w, n) => { for (let i = 0; i < n; i++) { const p = a + Math.cos(t) * 16, q = b + Math.sin(t) * 16; x.strokeStyle = 'rgba(6,5,5,.85)'; x.lineWidth = w; x.beginPath(); x.moveTo(a, b); x.lineTo(p, q); x.stroke(); a = p; b = q; t += (r() - 0.5) * 0.9; if (w > 1.5 && r() < 0.18) go(a, b, t + (r() < 0.5 ? -1 : 1), w * 0.6, n - i >> 1); } }; go(30, 60, 0.7, 5, 34); go(250, 250, 2.4, 3.5, 16); });
  cell(5, () => { x.fillStyle = 'rgba(20,18,19,.8)'; x.fillRect(40, 60, 430, 390); x.strokeStyle = 'rgba(4,4,4,.9)'; x.lineWidth = 9; x.strokeRect(40, 60, 430, 390); worn(90); });
  cell(6, () => { for (let k = 0; k < 60; k++) { x.strokeStyle = `rgba(${44 + r() * 20 | 0},6,5,${0.12 + r() * 0.3})`; x.lineWidth = 3 + r() * 18; const a = 190 + r() * 130; x.beginPath(); x.moveTo(a, 20 + r() * 120); x.quadraticCurveTo(a + 40, 250, a + (r() - 0.5) * 60, 330 + r() * 160); x.stroke(); } worn(120); });
  cell(7, () => { for (let k = 0; k < 40; k++) { const a = 256 + (r() - 0.5) * 260, b = 256 + (r() - 0.5) * 260, q = 20 + r() * 90, g = x.createRadialGradient(a, b, 0, a, b, q); g.addColorStop(0, 'rgba(10,8,7,.5)'); g.addColorStop(1, 'rgba(10,8,7,0)'); x.fillStyle = g; x.fillRect(a - q, b - q, q * 2, q * 2); } });
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const mat = new THREE.MeshStandardMaterial({ map: tex, transparent: true, depthWrite: false, roughness: 0.6, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), b = new Batch();
  const put = (i, px, pz, ry, s) => { const g = new THREE.PlaneGeometry(s, s); g.rotateX(-P2); const uv = g.attributes.uv; for (let k = 0; k < 4; k++) uv.setXY(k, ((i % 4) + uv.getX(k)) / 4, (1 - (i >> 2) + uv.getY(k)) / 2); b.add(g, mat, mtx(px, 0.007 + r() * 0.004, pz, 0, ry)); };
  for (const [i, px, pz, ry, s] of [[0, 0, 37.2, 0, 3.6], [2, 5.6, 40, 0, 3], [2, -22, 48, P2, 3], [1, 22, 50.5, 0, 3], [1, -44, 30.5, 0, 3], [0, 0, -24, Math.PI, 3.4], [2, 0, 20.5, 0, 3], [2, 30, -50, -P2, 3], [0, -24, -51, 0, 3.4], [1, 46, 24, P2, 3], [0, 0, 10, 0, 3.2], [6, 4.4, 53, 0.5, 3.2], [6, 46, -15, 1, 3.2], [6, -36, 5, 2, 3], [6, 2, 1, 1.2, 3], [6, -3, -44, 0.2, 3]]) put(i, px, pz, ry, s);
  for (let k = 0; k < 110; k++) { const px = (r() - 0.5) * 120, pz = -54 + r() * 110, i = [3, 4, 4, 5, 7, 3][k % 6]; if (inside(px, pz)) put(i, px, pz, i === 5 ? Math.round(r() * 4) * P2 : r() * 6.3, 2.4 + r() * 2.8); }
  b.build(group(W), { cast: false });
}
