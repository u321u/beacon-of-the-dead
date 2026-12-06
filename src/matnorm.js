import * as THREE from 'three';

// Shader-variant reduction. three.js compiles one GPU program per distinct material feature set (map / normalMap /
// roughnessMap / metalnessMap present or not, ...). The level had ~110 MeshStandardMaterial variants, and on Direct3D
// (Chrome's default on Windows) each program costs 100-200 ms to compile: most of the cold-start time. Giving every
// standard material the same set of maps, with tiny shared neutral textures where it had none, collapses them onto a
// handful of programs. Neutral = no visual change: white map / roughness / metalness multiply by 1, the flat normal
// map leaves the normal as is.
// NaN guard for tangent-space normal maps. Texture filtering between two opposite baked normals (bake seams) can average to
// exactly zero; normalize(0) is NaN, and on High quality the bloom blur smeared that one NaN pixel over the whole screen
// (the frame went black near the scientist). A zero vector now keeps the surface normal instead. Patched on import, before
// any program compiles; every material shares it.
{
  const C = THREE.ShaderChunk, from = 'normal = normalize( tbn * mapN );';
  if (C.normal_fragment_maps.includes(from)) C.normal_fragment_maps = C.normal_fragment_maps.replace(from, 'vec3 mapW = tbn * mapN; normal = dot( mapW, mapW ) > 1e-10 ? normalize( mapW ) : normal;');
  else console.warn('matnorm: normal map NaN guard not applied (three changed the chunk)');
}
// Point lights that can't reach a pixel (out of range or switched off) skip the full material maths. Same picture, cheaper.
{
  const C = THREE.ShaderChunk, call = 'RE_Direct( directLight, geometryPosition', at = C.lights_fragment_begin.indexOf(call);
  if (at > 0 && at < C.lights_fragment_begin.indexOf('NUM_SPOT_LIGHTS')) C.lights_fragment_begin = C.lights_fragment_begin.slice(0, at) + 'if ( directLight.visible ) ' + C.lights_fragment_begin.slice(at);
  else console.warn('matnorm: light skip not applied (three changed the chunk)');
}
let N;
function neutral() {
  if (N) return N;
  const tex = (r, g, b, srgb) => { const t = new THREE.DataTexture(new Uint8Array([r, g, b, 255]), 1, 1); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true; return t; };
  return (N = { white: tex(255, 255, 255, true), data: tex(255, 255, 255, false), flat: tex(128, 128, 255, false) });
}
// glTF props exported with KHR_materials_ior / _specular load as MeshPhysicalMaterial (a much heavier shader) even when
// they use no physical-only feature: swap those for an equivalent MeshStandardMaterial
const STD_KEYS = ['name', 'color', 'map', 'roughness', 'metalness', 'roughnessMap', 'metalnessMap', 'normalMap', 'normalMapType', 'normalScale', 'aoMap', 'aoMapIntensity',
  'emissive', 'emissiveIntensity', 'emissiveMap', 'envMap', 'envMapIntensity', 'alphaMap', 'lightMap', 'lightMapIntensity', 'bumpMap', 'bumpScale', 'displacementMap', 'displacementScale',
  'displacementBias', 'vertexColors', 'transparent', 'opacity', 'alphaTest', 'side', 'depthWrite', 'depthTest', 'flatShading', 'fog', 'wireframe', 'toneMapped', 'visible', 'blending', 'userData'];
export function toStandard(m) {
  if (!m || !m.isMeshPhysicalMaterial) return m;
  if (m.clearcoat > 0 || m.transmission > 0 || m.sheen > 0 || m.iridescence > 0 || m.anisotropy > 0 || m.dispersion > 0) return m;
  const s = new THREE.MeshStandardMaterial(); for (const k of STD_KEYS) { const v = m[k]; if (v === undefined) continue; if (v && v.isColor) s[k].copy(v); else if (v && v.isVector2) s[k].copy(v); else s[k] = v; }
  return s;
}
export function standardizeScene(root) { root.traverse((o) => { if (o.isMesh) o.material = Array.isArray(o.material) ? o.material.map(toStandard) : toStandard(o.material); }); }
export function unifyMaterial(m) {
  if (!m || m.userData.unified || m.type !== 'MeshStandardMaterial' || m.userData.noUnify) return;
  if (m.onBeforeCompile !== THREE.Material.prototype.onBeforeCompile) return; // custom shaders keep their own program
  const n = neutral(); m.userData.unified = true;
  if (!m.map) m.map = n.white;
  if (!m.normalMap) { m.normalMap = n.flat; m.normalScale.set(1, 1); }
  if (!m.roughnessMap) m.roughnessMap = n.data;
  if (!m.metalnessMap) m.metalnessMap = n.data;
  if (!m.aoMap) m.aoMap = n.data;                 // white AO: no occlusion
  if (!m.emissiveMap) m.emissiveMap = n.white;    // emissive colour x white: unchanged
  m.needsUpdate = true;
}
export function unifyScene(root) {
  let count = 0;
  standardizeScene(root);
  root.traverse((o) => { if (!o.isMesh) return; if (!o.receiveShadow && [].concat(o.material).every((m) => m && m.type === 'MeshStandardMaterial' && !m.transparent)) o.receiveShadow = true; // one program, not two
    for (const m of [].concat(o.material)) { if (m && !m.userData.unified) { unifyMaterial(m); count++; } } });
  return count;
}
