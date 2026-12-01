import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

// One place to make loaders. Shipped builds compress assets after `vite build` (tools/compress_assets.mjs):
// KTX2 / Basis textures (transcoded in workers, uploaded GPU-compressed) and meshopt geometry. Both loaders also read
// the plain files, so the dev server (no compressed.json) works unchanged.
let R = null, KTX = null, MANIFEST;
export function setLoaderRenderer(renderer) { R = renderer; }
export function ktx2Loader() {
  if (!KTX && R) KTX = new KTX2Loader().setTranscoderPath('/basis/').detectSupport(R);
  return KTX;
}
export function gltfLoader() {
  const L = new GLTFLoader(); L.setMeshoptDecoder(MeshoptDecoder);
  const k = ktx2Loader(); if (k) L.setKTX2Loader(k);
  return L;
}
// what the build compressed: { meshopt, ktx2, pbr: ['brick_wall_02/col.ktx2', ...] } or null (dev server)
export async function loadManifest() {
  if (MANIFEST !== undefined) return MANIFEST;
  try { const r = await fetch('/compressed.json', { cache: 'no-cache' }); MANIFEST = r.ok ? await r.json() : null; } catch { MANIFEST = null; }
  return MANIFEST;
}
export const manifest = () => MANIFEST || null;
