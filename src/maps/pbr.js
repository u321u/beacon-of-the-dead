import * as THREE from 'three';
import { manifest, ktx2Loader } from '../gltf.js';

// ---------------------------------------------------------------------------
// Poly Haven CC0 PBR texture sets, shared by every map: public/textures/pbr/<id>/{col,nrm,rgh}.jpg.
// pbr(id, tile) makes a material; tile = metres per texture repeat. Scenery is batched from stretched unit
// boxes, so after Batch.build call boxUVAll(root) to re-project UVs in world metres (no smeared textures).
// ---------------------------------------------------------------------------
const TEX = {};
// decoded off the main thread (createImageBitmap) instead of on first upload; flipped at decode time like TextureLoader's
const IBL = typeof createImageBitmap === 'function' ? new THREE.ImageBitmapLoader().setOptions({ imageOrientation: 'flipY', premultiplyAlpha: 'none' }) : null;
const TL = new THREE.TextureLoader();
function loadTex(url) {
  if (!IBL) return TL.load(url);
  const t = new THREE.Texture(); t.flipY = false; IBL.load(url, (bmp) => { t.image = bmp; t.needsUpdate = true; }); return t;
}
// Shipped builds also carry a KTX2 copy of each set (tools/compress_assets.mjs, listed in compressed.json): GPU-compressed,
// transcoded in workers, far less upload time and memory. Materials get a placeholder at once (so the world builds
// synchronously as before); pbrReady(root) waits for the KTX2 files and swaps them into every material slot.
const KTXBASE = {}, PENDING = new Map();
export function pbrTex(id, kind, repeat = 1) {
  const k = `${id}/${kind}/${repeat}`; if (TEX[k]) return TEX[k];
  const ktx = manifest() && manifest().pbr && manifest().pbr.includes(`${id}/${kind}.ktx2`) && ktx2Loader();
  const t = ktx ? new THREE.Texture() : loadTex(`/textures/pbr/${id}/${kind}.jpg`);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.repeat.set(repeat, repeat);
  if (kind === 'col' || kind === 'grey') t.colorSpace = THREE.SRGBColorSpace;
  if (ktx) {
    const base = KTXBASE[`${id}/${kind}`] || (KTXBASE[`${id}/${kind}`] = ktx.loadAsync(`/textures/pbr/${id}/${kind}.ktx2`));
    PENDING.set(t, base.then((c) => { const r = c.clone(); r.wrapS = r.wrapT = THREE.RepeatWrapping; r.anisotropy = t.anisotropy; r.repeat.copy(t.repeat); r.colorSpace = t.colorSpace; r.needsUpdate = true; return r; })
      .catch((e) => { console.warn('ktx2 texture failed, using jpg', id, kind, e); const j = loadTex(`/textures/pbr/${id}/${kind}.jpg`); j.wrapS = j.wrapT = THREE.RepeatWrapping; j.anisotropy = t.anisotropy; j.repeat.copy(t.repeat); j.colorSpace = t.colorSpace; return j; }));
  }
  return (TEX[k] = t);
}
const SLOTS = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'alphaMap', 'bumpMap'];
export async function pbrReady(root) {
  if (!PENDING.size) return;
  const pairs = await Promise.all([...PENDING].map(async ([ph, p]) => [ph, await p]));
  const swap = new Map(pairs); PENDING.clear();
  for (const [ph, real] of swap) for (const k in TEX) if (TEX[k] === ph) TEX[k] = real;
  root.traverse((o) => { if (!o.material) return; for (const m of [].concat(o.material)) for (const s of SLOTS) { const r = m[s] && swap.get(m[s]); if (r) m[s] = r; } });
}
export function pbr(id, tile, o = {}) {
  const m = new THREE.MeshStandardMaterial({ map: pbrTex(id, 'col'), normalMap: pbrTex(id, 'nrm'), roughnessMap: pbrTex(id, 'rgh'), roughness: 1, metalness: 0, ...o });
  m.userData.tile = tile; return m;
}
// planar projection along each vertex's dominant normal axis, in world metres / tile
export function boxUV(geo, tile) {
  const p = geo.attributes.position, n = geo.attributes.normal, uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i)), az = Math.abs(n.getZ(i)), x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const [u, v] = ay >= ax && ay >= az ? [x, z] : ax >= az ? [z, y] : [x, y]; uv[i * 2] = u / tile; uv[i * 2 + 1] = v / tile;
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
}
// batched meshes carry world-space vertices: re-project every mesh whose material has a tile size
export function boxUVAll(root) { for (const m of root.children) if (m.isMesh && m.material.userData && m.material.userData.tile && !m.userData.uvDone) { boxUV(m.geometry, m.material.userData.tile); m.userData.uvDone = true; } }
// swap the shared ground plane (World._ground, 320 m) to a PBR set tiling every `tile` metres
export function pbrGround(W, id, tile, color = '#ffffff', span = 320) {
  const rep = span / tile; const G = W.groundMat;
  G.map = pbrTex(id, 'col', rep); G.normalMap = pbrTex(id, 'nrm', rep); G.roughnessMap = pbrTex(id, 'rgh', rep);
  G.color.set(color); G.normalScale.set(1, 1); G.roughness = 1; G.needsUpdate = true;
}
