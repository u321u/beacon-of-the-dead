import * as THREE from 'three';
import { LAYOUT } from './layouts.js';
import { standardizeScene } from '../matnorm.js';

// ---------------------------------------------------------------------------
// Scanned CC0 props (Poly Haven, decimated by tools/blender/prep_props.py -> public/models/props/<name>.glb).
// preloadProps() runs once before the world builds (the build is synchronous), then any map can placeProp().
// Missing files are skipped, so a map still builds with its primitive stand-ins.
// ---------------------------------------------------------------------------
const CACHE = {};
export async function preloadProps(names = [...(LAYOUT.props || []), 'crate_body', 'crate_lid', 'press_body', 'press_head', 'perk_kiosk', ...(LAYOUT.kiosks || []).map(([id]) => 'perk_' + id)]) { // + the Salvage Crate, Reforge Press and perk machines (each perk's own, the shared v2 as fallback), on every map
  if (!names.length) return;
  const L = (await import('../gltf.js')).gltfLoader();   // KTX2 + meshopt aware
  await Promise.all(names.map(async (n) => {
    try {
      const g = await L.loadAsync(`/models/props/${n}.glb`); const s = g.scene;
      standardizeScene(s);   // physical -> standard where nothing physical is used (far cheaper shaders)
      s.traverse((o) => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; o.material.envMapIntensity = 0.6; } });
      s.updateMatrixWorld(true); CACHE[n] = { scene: s, box: new THREE.Box3().setFromObject(s) };
    } catch (e) { console.warn(`prop ${n} unavailable`, e); }
  }));
}
export const hasProp = (n) => !!CACHE[n];
// a copy of a prop exactly as modelled (no re-centring): for pieces built at their map position (sm_* heroes)
export const propClone = (n) => (CACHE[n] ? CACHE[n].scene.clone() : null);
// place a prop with its base on y; size: target longest horizontal extent in metres (or s: plain scale).
// collide: add an axis-aligned collider around it (W.addCollider); pass false for scenery out of reach.
export function placeProp(W, n, x, y, z, { ry = 0, rx = 0, rz = 0, s, size, collide = true, cmat = 'concrete', parent } = {}) {
  const P = CACHE[n]; if (!P) return null;
  const o = P.scene.clone(); const sz = P.box.getSize(new THREE.Vector3());
  const k = s ?? (size ? size / Math.max(sz.x, sz.z) : 1);
  o.scale.setScalar(k); o.position.set(-(P.box.min.x + sz.x / 2) * k, -P.box.min.y * k, -(P.box.min.z + sz.z / 2) * k); // centred on the pivot, base at its origin
  const pivot = new THREE.Group(); pivot.position.set(x, y, z); pivot.rotation.set(rx, ry, rz); pivot.add(o);
  (parent || W.root).add(pivot);
  if (collide) { pivot.updateMatrixWorld(true); const b = new THREE.Box3().setFromObject(pivot); const c = b.getCenter(new THREE.Vector3()), d = b.getSize(new THREE.Vector3()); W.addCollider(c.x, c.y, c.z, d.x * 0.85, d.y, d.z * 0.85, cmat); }
  return pivot;
}
