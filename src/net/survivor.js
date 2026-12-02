// Co-op player bodies: the Blender-built survivors (tools/blender/make_hank_mh.py, make_scientist.py, make_survivors.py ->
// public/models/characters/survivor_<n>.glb). Each player wears the one they picked in the lobby, or by default the one for
// their co-op slot (the first four). Each GLB carries its own skin weights for the game's humanoid joints, so the body
// is re-bound onto the joint Groups of buildHumanoid and every animation in characters.js (and the revive) drives it.
// Loaded lazily, only once a co-op session starts; until then a teammate shows the plain operator rig.
import * as THREE from 'three';
import { buildHumanoid } from '../characters.js';

export const SURVIVORS = ['Hank Duarte', 'Mara Quill', 'Old Fenwick', 'Tully Roe', 'Doc Halloran'];
// the survivor a player wears: their lobby pick, else their slot's (pid 0-3 -> the first four)
export const survivorFor = (pid, pick) => (Number.isInteger(pick) && pick >= 0 && pick < SURVIVORS.length ? pick : ((pid % 4) + 4) % 4);
const cache = new Map();   // slot -> Promise<{ geometry, material, names } | null>
let REST = null;           // the operator rig's joints in the rest pose

export function loadSurvivor(slot) {
  slot = ((slot % SURVIVORS.length) + SURVIVORS.length) % SURVIVORS.length;
  if (!cache.has(slot)) cache.set(slot, (async () => {
    try {
      const L = (await import('../gltf.js')).gltfLoader();
      const g = await L.loadAsync(`/models/characters/survivor_${slot}.glb`);
      let sk = null; g.scene.traverse((o) => { if (o.isSkinnedMesh && !sk) sk = o; });
      if (!sk) throw new Error('no skinned mesh');
      const m = sk.material;
      const material = new THREE.MeshStandardMaterial({ map: m.map, normalMap: m.normalMap, roughnessMap: m.roughnessMap, metalnessMap: m.metalnessMap,
        roughness: 1, metalness: m.metalnessMap ? 1 : 0, envMapIntensity: 0.55,
        ...(m.emissiveMap ? { emissiveMap: m.emissiveMap, emissive: 0xffffff, emissiveIntensity: 1.6 } : {}) });   // the scientist's glowing vials
      if (m.normalScale) material.normalScale.copy(m.normalScale);
      return { geometry: sk.geometry, material, names: sk.skeleton.bones.map((b) => b.name) };
    } catch (e) { console.warn(`survivor ${slot} unavailable, keeping the operator body`, e); return null; }
  })());
  return cache.get(slot);
}

// Put survivor `data` on rig R (a buildHumanoid rig, any pose): hide its procedural meshes (the held rifle stays) and bind
// the survivor's skinned mesh to the same joints, measured in the rest pose.
export function dressRig(R, data) {
  const J = R.userData.joints;
  const keep = new Set(); if (J.gun) J.gun.traverse((o) => keep.add(o));
  R.traverse((o) => { if (o.isMesh && !keep.has(o)) o.visible = false; });
  // a fresh rig of the same kind gives the rest pose: bind against its joints' world matrices, rig at the origin
  if (!REST) { const rest = buildHumanoid('operator'); rest.updateMatrixWorld(true); REST = rest.userData.joints; }
  const name = (n) => (J[n] && REST[n] ? n : 'hips');   // a bone the game rig lacks rides on the hips
  const bones = data.names.map((n) => J[name(n)]);
  const inverses = data.names.map((n) => REST[name(n)].matrixWorld.clone().invert());
  const mesh = new THREE.SkinnedMesh(data.geometry, data.material);
  mesh.name = 'survivor'; mesh.frustumCulled = false; mesh.castShadow = true; mesh.receiveShadow = true;
  R.add(mesh);
  mesh.bind(new THREE.Skeleton(bones, inverses), new THREE.Matrix4());
  // the bind matrix is the mesh's world matrix at the rest pose; the mesh rides on R, so 'attached' mode keeps it current
  R.userData.survivor = mesh;
  return mesh;
}
