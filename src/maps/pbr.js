import * as THREE from 'three';

// ---------------------------------------------------------------------------
// Poly Haven CC0 PBR texture sets, shared by every map: public/textures/pbr/<id>/{col,nrm,rgh}.jpg.
// pbr(id, tile) makes a material; tile = metres per texture repeat. Scenery is batched from stretched unit
// boxes, so after Batch.build call boxUVAll(root) to re-project UVs in world metres (no smeared textures).
// ---------------------------------------------------------------------------
const TL = new THREE.TextureLoader(), TEX = {};
export function pbrTex(id, kind, repeat = 1) {
  const k = `${id}/${kind}/${repeat}`; if (TEX[k]) return TEX[k];
  const t = TL.load(`/textures/pbr/${id}/${kind}.jpg`); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.repeat.set(repeat, repeat);
  if (kind === 'col') t.colorSpace = THREE.SRGBColorSpace;
  return (TEX[k] = t);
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
