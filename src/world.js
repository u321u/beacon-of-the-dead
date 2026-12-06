import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { concreteTextures, containerTextures, laneMarkingTexture, hazardTexture, metalTexture } from './textures.js';

import { MAP_ID, LAYOUT } from './maps/layouts.js';
import { buildDepot } from './maps/depot.js';
import { buildMuseum } from './maps/museum.js';
import { buildSaltmarrow } from './maps/saltmarrow.js';
import { pbr, pbrGround, boxUVAll } from './maps/pbr.js';
import { dressMap } from './maps/detail.js';
import { terminalContainers, hangingContainer, hero as tHero, kitAdd, batchLater, batchHero, drumMats, terminalQuay, terminalPier, terminalDockProps, terminalWater, terminalGround, terminalDressing, terminalShips } from './maps/terminal.js';
import { hasProp, placeProp } from './maps/props.js';

// Per-map look: the Terminal is a rainy sunset; Ashfall Depot is a moonlit night with falling ash.
const THEMES = {
  harbor: { sunDir: [-0.32, 0.13, -1], top: '#1f1530', mid: '#7a3446', hor: '#f08a48', fog: '#9a5a4c', fogD: 0.0062, glow: [1.0, 0.62, 0.32], disc: [1.0, 0.85, 0.6], cloudLo: [0.32, 0.16, 0.22], cloudHi: [1.0, 0.55, 0.3], below: [0.6, 0.35, 0.3],
    sun: ['#ffb27a', 2.6], hemi: ['#a090b8', '#4a3a32', 1.0], fill: ['#c0a8a0', 0.9], env: 0.45, weather: { color: '#ffd6b4', speed: 16, drift: 1.6, len: 0.55, alpha: 0.12 } },
  depot: { sunDir: [0.4, 0.32, -1], top: '#05070f', mid: '#141a2c', hor: '#3a3448', fog: '#262a3a', fogD: 0.0085, glow: [0.55, 0.62, 0.8], disc: [0.95, 0.97, 1.0], cloudLo: [0.05, 0.06, 0.09], cloudHi: [0.4, 0.42, 0.5], below: [0.12, 0.1, 0.12],
    // brighter moon + fill: the old values left the yard near-black and zombies unreadable
    sun: ['#9fb4e8', 2.6], hemi: ['#6a7aa0', '#3a2c22', 1.9], fill: ['#ff9a50', 0.55], env: 0.3, weather: { color: '#c8c0b8', speed: 1.8, drift: 0.6, len: 0.06, alpha: 0.55 } },
  // museum: moonlight through the skylight, warm lamps inside, dust hanging in the air
  museum: { sunDir: [0.25, 0.55, -1], top: '#06080f', mid: '#161a2a', hor: '#2c2838', fog: '#191714', fogD: 0.007, glow: [0.6, 0.66, 0.85], disc: [0.95, 0.97, 1.0], cloudLo: [0.05, 0.05, 0.08], cloudHi: [0.35, 0.37, 0.45], below: [0.1, 0.09, 0.1],
    sun: ['#b0c4f0', 2.6], hemi: ['#9a8c78', '#3a3026', 2.7], fill: ['#ffb070', 1.0], env: 0.55, weather: { color: '#f0dcb0', speed: 0.22, drift: 0.12, len: 0.012, alpha: 0.28 } },
  // saltmarrow: storm at night over the sea, cold blue-grey, driving rain
  saltmarrow: { sunDir: [-0.3, 0.45, -1], top: '#0a1018', mid: '#1e2c3a', hor: '#40566a', fog: '#34444f', fogD: 0.0065, glow: [0.55, 0.66, 0.78], disc: [0.9, 0.95, 1.0], cloudLo: [0.07, 0.09, 0.12], cloudHi: [0.4, 0.46, 0.54], below: [0.12, 0.14, 0.16],
    sun: ['#b4c8e0', 3.2], hemi: ['#8aa0b8', '#4a4236', 2.6], fill: ['#ffb070', 0.7], env: 0.55, weather: { color: '#c8d8e8', speed: 22, drift: 4, len: 0.7, alpha: 0.18 } },
};
export const THEME = THEMES[MAP_ID] || THEMES.harbor;
export const SUN_DIR = new THREE.Vector3(...THEME.sunDir).normalize();
const LIGHT_DIR = new THREE.Vector3(-0.45, 0.55, -1).normalize();
const SKY_TOP = new THREE.Color(THEME.top), SKY_MID = new THREE.Color(THEME.mid), SKY_HOR = new THREE.Color(THEME.hor);
export const FOG_COLOR = new THREE.Color(THEME.fog);

export function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

// Collects static geometry by material and merges it to keep draw calls low
export class Batch {
  constructor() { this.groups = new Map(); }
  add(geo, mat, matrix) { const g = geo.clone(); g.applyMatrix4(matrix); if (!g.index) { /* all prims indexed */ } (this.groups.get(mat) || this.groups.set(mat, []).get(mat)).push(g); }
  build(parent, { cast = true, receive = true } = {}) {
    for (const [mat, geos] of this.groups) {
      const m = new THREE.Mesh(mergeGeometries(geos, false), mat); m.castShadow = cast; m.receiveShadow = receive; m.matrixAutoUpdate = false; m.updateMatrix(); parent.add(m);
      geos.forEach((g) => g.dispose());
    }
    this.groups.clear();
  }
}
const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _e = new THREE.Euler(), _s = new THREE.Vector3(), _p = new THREE.Vector3();
export function mtx(x, y, z, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1) { _e.set(rx, ry, rz); _q.setFromEuler(_e); _p.set(x, y, z); _s.set(sx, sy, sz); return _m.compose(_p, _q, _s).clone(); }
export const UNIT_BOX = new THREE.BoxGeometry(1, 1, 1);
export const UNIT_CYL = new THREE.CylinderGeometry(0.5, 0.5, 1, 14);

export class World {
  constructor(scene, renderer, quality) {
    this.scene = scene; this.renderer = renderer; this.quality = quality;
    this.colliders = []; this.root = new THREE.Group(); scene.add(this.root);
    this.mapId = MAP_ID;
    this.bounds = { ...LAYOUT.bounds };
    this.time = 0; this.puddles = [];
  }
  addCollider(cx, cy, cz, w, h, d, mat = 'metal') {
    const c = { minX: cx - w / 2, maxX: cx + w / 2, minY: cy - h / 2, maxY: cy + h / 2, minZ: cz - d / 2, maxZ: cz + d / 2, mat };
    this.colliders.push(c); return c;
  }

  // Build is a generator so the loader can slice work across frames
  *build() {
    this._lights(); yield 'Lighting rig';
    this._sky(); yield 'Sunset sky';
    this._env(); yield 'Reflection probe';
    this._ground(); yield 'Wet concrete';
    if (this.mapId === 'depot') { yield* buildDepot(this); this._rain(); yield 'Ashfall'; this._nav(); yield 'Navigation grid'; dressMap(this, LAYOUT); yield 'Set dressing'; return; }
    if (this.mapId === 'saltmarrow') { yield* buildSaltmarrow(this); this._rain(); yield 'Storm'; this._nav(); yield 'Navigation grid'; dressMap(this, LAYOUT); yield 'Set dressing'; return; }
    if (this.mapId === 'museum') { yield* buildMuseum(this); this._rain(); yield 'Dust in the air'; this._nav(); yield 'Navigation grid'; dressMap(this, LAYOUT); yield 'Set dressing'; return; }
    this._containers(); yield 'Container stacks';
    this._crane(); yield 'Gantry crane';
    this._stackers(); yield 'Reach stackers';
    this._props(); yield 'Yard props';
    this._harbor(); yield 'Harbor and ships';
    boxUVAll(this.root); pbrGround(this, 'concrete_floor_worn_001', 4, '#a8a39e', 250); // Poly Haven CC0 surfaces
    terminalGround(this); terminalDressing(this); yield 'Neighbouring yards';
    this._rain(); yield 'Drizzle';
    this._nav(); yield 'Navigation grid';
    dressMap(this, LAYOUT); yield 'Set dressing';
  }

  _lights() {
    const s = this.scene;
    const T = THEME; s.fog = new THREE.FogExp2(FOG_COLOR, T.fogD);
    this.hemi = new THREE.HemisphereLight(T.hemi[0], T.hemi[1], T.hemi[2]); s.add(this.hemi);
    const sun = new THREE.DirectionalLight(T.sun[0], T.sun[1]); this.sun = sun;
    sun.castShadow = this.quality !== 'low';
    const sz = this.quality === 'high' ? 2048 : 1024; sun.shadow.mapSize.set(sz, sz);
    const sc = sun.shadow.camera; sc.left = -55; sc.right = 55; sc.top = 55; sc.bottom = -55; sc.near = 1; sc.far = 260;
    sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.04;
    s.add(sun); s.add(sun.target);
    // cool fill from opposite side keeps shadows readable without glare
    const fill = new THREE.DirectionalLight(T.fill[0], T.fill[1]); fill.position.set(30, 40, 60); s.add(fill);
  }
  followShadow(pos) {
    // snap to texel grid to avoid shimmering
    const step = 110 / this.sun.shadow.mapSize.x * 4;
    const x = Math.round(pos.x / step) * step, z = Math.round(pos.z / step) * step;
    // key light sits a little higher than the visible sun so long shadows stay readable
    this.sun.position.set(x + LIGHT_DIR.x * 120, LIGHT_DIR.y * 120, z + LIGHT_DIR.z * 120);
    this.sun.target.position.set(x, 0, z); this.sun.target.updateMatrixWorld();
  }

  _skyMaterial() {
    return new THREE.ShaderMaterial({
      uniforms: { sunDir: { value: SUN_DIR }, top: { value: SKY_TOP }, mid: { value: SKY_MID }, hor: { value: SKY_HOR }, time: { value: 0 },
        glowC: { value: new THREE.Vector3(...THEME.glow) }, discC: { value: new THREE.Vector3(...THEME.disc) }, cloudLo: { value: new THREE.Vector3(...THEME.cloudLo) }, cloudHi: { value: new THREE.Vector3(...THEME.cloudHi) }, belowC: { value: new THREE.Vector3(...THEME.below) } },
      vertexShader: `varying vec3 vDir; void main(){ vDir = normalize(position); vec4 p = modelViewMatrix*vec4(position,1.0); gl_Position = projectionMatrix*p; gl_Position.z = gl_Position.w; }`,
      fragmentShader: `uniform vec3 sunDir, top, mid, hor, glowC, discC, cloudLo, cloudHi, belowC; uniform float time; varying vec3 vDir;
        float h(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7)))*43758.5453); }
        float n(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x), mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x), f.y); }
        float fbm(vec2 p){ float v=0., a=.5; for(int i=0;i<5;i++){ v+=a*n(p); p*=2.03; a*=.5; } return v; }
        void main(){
          vec3 d = normalize(vDir); float y = d.y;
          vec3 col = y > 0.0 ? mix(hor, mid, smoothstep(0.0, 0.18, y)) : hor*0.7;
          col = y > 0.18 ? mix(mid, top, smoothstep(0.18, 0.6, y)) : col;
          float sd = max(dot(d, sunDir), 0.0);
          col += glowC * pow(sd, 8.0) * 0.55;
          col += discC * smoothstep(0.9985, 0.9995, sd) * 1.6;
          // cloud bands lit from below by the sun
          vec2 cp = d.xz / max(y, 0.04) * 1.4 + vec2(time*0.004, 0.0);
          float c = smoothstep(0.45, 0.85, fbm(cp*vec2(0.6,1.6)));
          vec3 cloudCol = mix(cloudLo, cloudHi, pow(sd,3.0)*0.9 + 0.15);
          col = mix(col, cloudCol, c * smoothstep(0.02, 0.12, y) * 0.85);
          col = mix(col, belowC, smoothstep(0.06, -0.02, y)*0.6);
          gl_FragColor = vec4(col, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
      side: THREE.BackSide, depthWrite: false, fog: false,
    });
  }
  _sky() {
    this.skyMat = this._skyMaterial();
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(900, 48, 24), this.skyMat); this.sky.frustumCulled = false; this.sky.renderOrder = -1;
    this.scene.add(this.sky);
  }
  _env() {
    const pm = new THREE.PMREMGenerator(this.renderer);
    const es = new THREE.Scene(); es.add(new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), this._skyMaterial()));
    this.envMap = pm.fromScene(es, 0.02).texture; this.scene.environment = this.envMap; pm.dispose();
    this.scene.environmentIntensity = THEME.env; // restrained reflections
  }

  _ground() {
    const t = concreteTextures(this.quality);
    for (const k of ['map', 'roughnessMap', 'normalMap']) t[k].repeat.set(36, 36);
    this.groundMat = new THREE.MeshStandardMaterial({ map: t.map, roughnessMap: t.roughnessMap, normalMap: t.normalMap, normalScale: new THREE.Vector2(0.35, 0.35), roughness: 1, metalness: 0, envMapIntensity: 0.6, color: '#8e8a88' });
    const depot = this.mapId !== 'harbor'; if (LAYOUT.ground) this.groundMat.color.set(LAYOUT.ground);
    const g = new THREE.Mesh(new THREE.PlaneGeometry(depot ? 320 : 260, depot ? 320 : 240), this.groundMat); g.rotation.x = -Math.PI / 2; g.position.set(0, 0, depot ? 0 : 61); g.receiveShadow = true; this.root.add(g);
    // lane markings (container port only)
    const lm = laneMarkingTexture(); const lmat = new THREE.MeshStandardMaterial({ map: lm, transparent: true, roughness: 0.55, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, envMapIntensity: 0.3 });
    const lanes = [[-7, 0, 0.25, 110, 0], [7, 0, 0.25, 110, 0], [0, -46, 120, 0.25, 1], [0, 50, 120, 0.25, 1], [-26, 0, 0.2, 100, 0], [26, 0, 0.2, 100, 0]];
    for (const [x, z, w, d, rot] of depot ? [] : lanes) {
      // plane is always authored long along local Y, then rotated for E-W lanes
      const len = rot ? w : d, thick = rot ? d : w;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(thick, len), lmat.clone()); m.material.map = lm.clone(); m.material.map.needsUpdate = true;
      m.material.map.repeat.set(1, len / 6);
      m.rotation.x = -Math.PI / 2; if (rot) m.rotation.z = Math.PI / 2; m.position.set(x, 0.012, z); m.receiveShadow = true; this.root.add(m);
    }
    // puddles: irregular glossy patches, restrained reflection
    const r = rng(42);
    this.puddleMat = new THREE.MeshStandardMaterial({ color: '#2a2224', roughness: 0.04, metalness: 0.0, envMapIntensity: 0.75, transparent: true, opacity: 0.82, polygonOffset: true, polygonOffsetFactor: -3, depthWrite: false });
    const pgeos = [];
    for (let i = 0; i < 46; i++) {
      const x = (r() - 0.5) * 110, z = (r() - 0.5) * 100; const rad = 0.8 + r() * 2.6;
      const shape = new THREE.Shape(); const pts = 14;
      for (let k = 0; k <= pts; k++) { const a = k / pts * Math.PI * 2; const rr = rad * (0.65 + r() * 0.5) * (k % 2 ? 1 : 0.9); const px = Math.cos(a) * rr * 1.4, pz = Math.sin(a) * rr; k ? shape.lineTo(px, pz) : shape.moveTo(px, pz); }
      const geo = new THREE.ShapeGeometry(shape, 2); geo.rotateX(-Math.PI / 2); geo.rotateY(r() * 6.28); geo.translate(x, 0.018, z); pgeos.push(geo);
      this.puddles.push({ x, z, r: rad });
    }
    const pm = new THREE.Mesh(mergeGeometries(pgeos), this.puddleMat); pm.receiveShadow = true; pm.renderOrder = 1; this.root.add(pm);
    // rain ripples on puddles
    const ringGeo = new THREE.RingGeometry(0.85, 1, 24); ringGeo.rotateX(-Math.PI / 2);
    this.rippleMat = new THREE.MeshBasicMaterial({ color: '#ffd2b0', transparent: true, opacity: 0.18, depthWrite: false });
    this.ripples = new THREE.InstancedMesh(ringGeo, this.rippleMat, 90); this.ripples.frustumCulled = false; this.rippleData = [];
    for (let i = 0; i < 90; i++) this.rippleData.push({ t: r(), x: 0, z: 0 });
    this.root.add(this.ripples);
  }

  _containers() {
    const t = containerTextures();
    this.containerMat = new THREE.MeshStandardMaterial({ map: t.map, normalMap: t.normalMap, roughnessMap: t.roughnessMap, normalScale: new THREE.Vector2(0.9, 0.9), metalness: 0.35, roughness: 1, envMapIntensity: 0.4 });
    const palette = ['#a4482a', '#2f6f74', '#6d7275', '#2e4560', '#6e2a2a', '#3f5c3a', '#b8a47a', '#b07a2e', '#8a3a24', '#3b5f6a'].map((c) => new THREE.Color(c));
    const L = 12.19, H = 2.59, W = 2.44;
    const placements = []; const r = rng(1337);
    const add = (x, z, level, rotY, len = L) => { placements.push({ x, y: H / 2 + level * H, z, rotY, len }); };
    const stack = (x, z, h, rotY, len = L) => { for (let i = 0; i < h; i++) add(x, z, i, rotY, len); };
    // Perimeter walls (3-high) on east, west, south; quay on north
    for (let z = -50; z <= 56; z += L + 0.1) { stack(-62, z, 3, Math.PI / 2); stack(62, z, 3, Math.PI / 2); }
    for (let x = -56; x <= 56; x += L + 0.1) stack(x, 60, 3, 0);
    // Yard blocks: rows of stacks along z with alleys
    const cols = [-47, -34, -21, 21, 34, 47];
    const rows = [-38, -22, -6, 10, 26, 42];
    for (const cx of cols) for (const rz of rows) {
      if (r() < 0.16) continue; // open gaps for flanking routes
      const hgt = 1 + Math.floor(r() * 3);
      const double = r() < 0.55;
      stack(cx - (double ? W / 2 + 0.05 : 0), rz, hgt, Math.PI / 2);
      if (double) stack(cx + W / 2 + 0.05, rz, Math.max(1, hgt - (r() < 0.5 ? 1 : 0)), Math.PI / 2);
    }
    // Plaza cover: single and short containers near the crane lane
    const cover = [[-11, -30, 0], [10, -18, Math.PI / 2], [-12, 4, Math.PI / 2], [12, 18, 0], [-9, 32, 0], [4, 40, Math.PI / 2], [-3, -42, 0], [14, -38, Math.PI / 2]];
    for (const [x, z, ry] of cover) stack(x, z, 1, ry, 6.06);
    stack(-12, 22, 2, 0, 6.06);
    this.containerCount = placements.length;
    for (const p of placements) { const rot = Math.abs(Math.sin(p.rotY)) > 0.5; this.addCollider(p.x, p.y, p.z, rot ? W : p.len, H, rot ? p.len : W, 'metal'); }
    if (terminalContainers(this, placements, palette)) return; // modelled containers (build_terminal.py); boxes below are the fallback
    const geo = new THREE.BoxGeometry(1, H, W);
    const inst = new THREE.InstancedMesh(geo, this.containerMat, placements.length); inst.castShadow = true; inst.receiveShadow = true;
    placements.forEach((p, i) => {
      inst.setMatrixAt(i, mtx(p.x, p.y, p.z, 0, p.rotY + (r() - 0.5) * 0.004, 0, p.len, 1, 1));
      inst.setColorAt(i, palette[Math.floor(r() * palette.length)].clone().multiplyScalar(0.85 + r() * 0.3));
    });
    inst.instanceMatrix.needsUpdate = true; inst.instanceColor.needsUpdate = true; this.root.add(inst);
    // door-end detailing: vertical lock bars on the short ends of every container (merged)
    const b = new Batch(); const barMat = new THREE.MeshStandardMaterial({ color: '#3a3330', metalness: 0.7, roughness: 0.5, envMapIntensity: 0.4 });
    for (const p of placements) {
      const rot = Math.abs(Math.sin(p.rotY)) > 0.5;
      for (const s of [-1, 1]) for (const o of [-0.75, -0.3, 0.3, 0.75]) {
        const ex = rot ? p.x + o : p.x + s * (p.len / 2 + 0.03), ez = rot ? p.z + s * (p.len / 2 + 0.03) : p.z + o;
        b.add(UNIT_BOX, barMat, mtx(ex, p.y, ez, 0, 0, 0, 0.05, H * 0.92, 0.05));
      }
    }
    b.build(this.root, { cast: false });
  }

  _crane() {
    // Rubber-tyred gantry crane straddling the central lane
    const b = new Batch();
    const yellow = pbr('metal_plate', 2.5, { color: '#e8a428', metalness: 0.5, envMapIntensity: 0.35 });
    const dark = new THREE.MeshStandardMaterial({ color: '#2a2624', metalness: 0.6, roughness: 0.6, envMapIntensity: 0.3 });
    const rubber = new THREE.MeshStandardMaterial({ color: '#141212', roughness: 0.9 });
    const haz = new THREE.MeshStandardMaterial({ map: hazardTexture(), roughness: 0.6 });
    const cx = 0, cz = 2, span = 11.5, depth = 7, Ht = 19;
    const heroCrane = tHero(this, 'hb_crane', 0, 0, 0); // modelled at its map spot; the box batch below is only built without it
    for (const sx of [-1, 1]) {
      for (const sz of [-1, 1]) {
        const x = cx + sx * span, z = cz + sz * depth;
        b.add(UNIT_BOX, yellow, mtx(x, Ht / 2, z, 0, 0, 0, 1.1, Ht, 1.1));
        this.addCollider(x, Ht / 2, z, 1.3, Ht, 1.3, 'metal');
        for (const w of [-0.9, 0.9]) b.add(UNIT_CYL, rubber, mtx(x, 0.75, z + w, 0, 0, Math.PI / 2, 1.5, 0.8, 1.5));
      }
      // sill beam + diagonal braces
      b.add(UNIT_BOX, yellow, mtx(cx + sx * span, 1.9, cz, 0, 0, 0, 1.2, 1.2, depth * 2 + 1));
      this.addCollider(cx + sx * span, 1.9, cz, 1.4, 1.4, depth * 2 + 1.2, 'metal');
      b.add(UNIT_BOX, haz, mtx(cx + sx * span + sx * 0.62, 1.9, cz, 0, 0, 0, 0.02, 0.6, depth * 2));
      for (const sz of [-1, 1]) b.add(UNIT_BOX, yellow, mtx(cx + sx * span, Ht * 0.55, cz + sz * depth * 0.5, Math.atan2(depth, Ht * 0.7) * sz, 0, 0, 0.5, Ht * 0.85, 0.5));
    }
    // top girders
    for (const sz of [-1, 1]) b.add(UNIT_BOX, yellow, mtx(cx, Ht + 0.8, cz + sz * depth, 0, 0, 0, span * 2 + 2.6, 1.6, 1.4));
    b.add(UNIT_BOX, yellow, mtx(cx - span, Ht + 0.8, cz, 0, 0, 0, 1.6, 1.6, depth * 2));
    b.add(UNIT_BOX, yellow, mtx(cx + span, Ht + 0.8, cz, 0, 0, 0, 1.6, 1.6, depth * 2));
    // machinery house + cab
    b.add(UNIT_BOX, dark, mtx(cx + span - 2, Ht + 2.4, cz, 0, 0, 0, 4, 1.8, depth * 1.4));
    b.add(UNIT_BOX, dark, mtx(cx + 2, Ht - 1.0, cz - depth + 1, 0, 0, 0, 2.2, 2.2, 2));
    // trolley + spreader with hanging container
    b.add(UNIT_BOX, dark, mtx(cx - 3, Ht + 0.2, cz, 0, 0, 0, 3, 1.2, depth * 2 + 1));

    // hanging container on a pivot: doubles as the swinging crane trap
    this.cranePivot = new THREE.Group(); this.cranePivot.position.set(cx - 3, Ht - 0.4, cz); this.root.add(this.cranePivot);
    const heroHang = hangingContainer(this); // carries its spreader, so it rides down with the box when the trap lowers it
    const hang = heroHang || new THREE.Mesh(new THREE.BoxGeometry(12.19, 2.59, 2.44), this.containerMat); hang.position.set(0, -10.4, 0); hang.castShadow = true; this.cranePivot.add(hang); this.craneBox = hang;
    const cableMat = new THREE.MeshStandardMaterial({ color: '#1a1816', metalness: 0.6, roughness: 0.5 });
    this.craneCables = []; for (const o of [-4, 4]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1, 6), cableMat); c.position.set(o, -5, 0); c.scale.y = 10; this.cranePivot.add(c); this.craneCables.push(c); }
    if (!heroHang) { const spreader = new THREE.Mesh(new THREE.BoxGeometry(12.4, 0.45, 2.6), yellow); spreader.position.set(0, -8.9, 0); spreader.castShadow = true; this.cranePivot.add(spreader); }
    // dim warning beacons (restrained emission)
    const beacon = new THREE.MeshStandardMaterial({ color: '#331c08', emissive: '#ff8a1e', emissiveIntensity: 0.6 });
    for (const sx of [-1, 1]) b.add(UNIT_CYL, beacon, mtx(cx + sx * span, Ht + 1.9, cz - depth, 0, 0, 0, 0.35, 0.4, 0.35));
    if (!heroCrane) b.build(this.root);
  }

  _stackers() {
    const yellow = new THREE.MeshStandardMaterial({ color: '#d4a020', metalness: 0.35, roughness: 0.5, map: metalTexture(4, [235, 230, 220]), envMapIntensity: 0.35 });
    const dark = new THREE.MeshStandardMaterial({ color: '#222', metalness: 0.5, roughness: 0.6 });
    const glass = new THREE.MeshStandardMaterial({ color: '#1a2228', metalness: 0.2, roughness: 0.08, envMapIntensity: 0.6 });
    const tire = new THREE.MeshStandardMaterial({ color: '#121111', roughness: 0.92 });
    const haz = new THREE.MeshStandardMaterial({ map: hazardTexture(), roughness: 0.6 });
    const spots = [[-40, 18, 0.1], [40, -14, Math.PI + 0.2], [5, 28, Math.PI / 2 + 0.2], [-30, 52, -Math.PI / 2]];
    for (const [x, z, ry] of spots) {
      if (batchLater(this, 'hb_stacker', x, z, ry)) { kitAdd(this, 'hb_stackfit', x, 0, z, ry); const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)); this.addCollider(x, 1.6, z, (1.8 * c + 3.8 * s) * 1.6, 3.2, (1.8 * s + 3.8 * c) * 1.6, 'metal'); continue; } // same collider as below
      const b = new Batch(); const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = ry;
      b.add(UNIT_BOX, yellow, mtx(0, 1.35, 0, 0, 0, 0, 3.2, 1.5, 7.4)); // chassis
      b.add(UNIT_BOX, haz, mtx(0, 0.75, 3.71, 0, 0, 0, 3.0, 0.3, 0.02));
      b.add(UNIT_BOX, yellow, mtx(0, 2.4, -2.6, 0, 0, 0, 3.0, 1.2, 2.2)); // counterweight/engine
      b.add(UNIT_BOX, dark, mtx(0, 2.4, -3.72, 0, 0, 0, 2.4, 0.9, 0.05)); // grille
      b.add(UNIT_BOX, yellow, mtx(-0.9, 3.0, 0.6, 0, 0, 0, 1.4, 1.9, 1.8)); // cab
      b.add(UNIT_BOX, glass, mtx(-0.9, 3.25, 1.51, 0, 0, 0, 1.2, 1.1, 0.02));
      b.add(UNIT_BOX, glass, mtx(-1.61, 3.25, 0.6, 0, 0, 0, 0.02, 1.1, 1.4));
      b.add(UNIT_BOX, yellow, mtx(0.6, 4.6, 2.2, -0.42, 0, 0, 0.9, 0.9, 9)); // boom
      b.add(UNIT_BOX, dark, mtx(0.6, 2.6, -0.2, -0.9, 0, 0, 0.35, 0.35, 3)); // hydraulic ram
      b.add(UNIT_BOX, yellow, mtx(0.6, 6.4, 6.3, 0, 0, 0, 2.6, 0.5, 0.8)); // spreader head
      b.add(UNIT_BOX, dark, mtx(0.6, 6.1, 6.3, 0, 0, 0, 6.0, 0.25, 0.4));
      for (const sx of [-1, 1]) for (const sz of [2.4, -2.2]) b.add(UNIT_CYL, tire, mtx(sx * 1.55, 0.9, sz, 0, 0, Math.PI / 2, 1.8, 0.8, 1.8));
      b.build(g); this.root.add(g);
      // collider: oriented box approximated by axis-aligned extents of the chassis footprint
      const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)); const hw = 1.8, hd = 3.8;
      const ex = hw * c + hd * s, ez = hw * s + hd * c;
      this.addCollider(x, 1.6, z, ex * 1.6, 3.2, ez * 1.6, 'metal'); // chassis (slightly loose for diagonal ones)
    }
  }

  _props() {
    const b = new Batch();
    const concrete = pbr('concrete_wall_001', 3);
    const pole = new THREE.MeshStandardMaterial({ color: '#3a3836', metalness: 0.6, roughness: 0.5 });
    const lamp = this.lampMat || new THREE.MeshStandardMaterial({ color: '#3a2a10', emissive: '#ffb060', emissiveIntensity: 0.15 }); this.lampMat = lamp; // the crane hero may have made it already
    const crate = pbr('brown_planks_04', 1.5);
    const drum = new THREE.MeshStandardMaterial({ color: '#2f4f6a', metalness: 0.4, roughness: 0.55 });
    const drumR = new THREE.MeshStandardMaterial({ color: '#7a2a20', metalness: 0.4, roughness: 0.55 });
    // jersey barriers
    const jb = [[-6, -13, 0], [4, -26, 0.4], [-18, 30, Math.PI / 2], [20, -45, 0], [-22, -48, 0.2], [24, 46, 0], [0, 14, Math.PI / 2], [-6, 46, 0]];
    const heroJ = batchHero(this, 'hb_jersey', jb.map(([x, z, ry]) => [x, 0, z, ry]));
    for (const [x, z, ry] of jb) {
      if (!heroJ) { b.add(UNIT_BOX, concrete, mtx(x, 0.25, z, 0, ry, 0, 3.6, 0.5, 0.8)); b.add(UNIT_BOX, concrete, mtx(x, 0.75, z, 0, ry, 0, 3.6, 0.6, 0.35)); }
      const c = Math.abs(Math.cos(ry)), s = Math.abs(Math.sin(ry)); this.addCollider(x, 0.5, z, 3.6 * c + 0.8 * s, 1.05, 3.6 * s + 0.8 * c, 'concrete');
    }
    // crates & drums
    const r = rng(77);
    const crates = [[-6, -8], [9, 10], [-20, 18], [18, -35], [-28, -14], [28, 20], [-8, 52], [12, -48], [-38, 2], [28, -2]];
    const crateProp = hasProp('wooden_crate_01'), drums = [];
    for (const [x, z] of crates) {
      const h = 1.1, ry = r() * 0.5;
      if (crateProp) placeProp(this, 'wooden_crate_01', x, 0, z, { size: 1.3, ry, collide: false }); else b.add(UNIT_BOX, crate, mtx(x, h / 2, z, 0, ry, 0, 1.3, h, 1.3));
      this.addCollider(x, h / 2, z, 1.5, h, 1.5, 'wood');
      if (r() < 0.5) { const ry2 = r(); if (crateProp) placeProp(this, 'wooden_crate_01', x + 0.1, h, z, { size: 1.0, ry: ry2, collide: false }); else b.add(UNIT_BOX, crate, mtx(x + 0.1, h + 0.45, z, 0, ry2, 0, 1, 0.9, 1)); this.colliders[this.colliders.length - 1].maxY = h + 0.9; }
      for (let k = 0; k < 2; k++) { const dx = x + 1.3 + k * 0.7, dz = z + (r() - 0.5), red = r() < 0.5; drums.push([dx, 0, dz, dx * 3.1, red]); this.addCollider(dx, 0.45, dz, 0.6, 0.9, 0.6, 'metal'); }
    }
    if (!batchHero(this, 'hb_drum', drums, drumMats(this))) for (const [dx, , dz, , red] of drums) b.add(UNIT_CYL, red ? drumR : drum, mtx(dx, 0.45, dz, 0, 0, 0, 0.6, 0.9, 0.6));
    // light masts
    for (const [x, z] of [[-26, -30], [26, -30], [-26, 30], [26, 30], [0, -52], [-40, 14], [40, 14]]) {
      this.addCollider(x, 8, z, 0.5, 16, 0.5, 'metal');
      if (batchLater(this, 'hb_mast', x, z, x * 0.1)) continue;
      b.add(UNIT_CYL, pole, mtx(x, 8, z, 0, 0, 0, 0.35, 16, 0.35));
      b.add(UNIT_BOX, pole, mtx(x, 16, z, 0, 0, 0, 2.6, 0.2, 0.4));
      for (const o of [-1, 0, 1]) b.add(UNIT_BOX, lamp, mtx(x + o * 0.8, 15.8, z, 0, 0, 0, 0.6, 0.12, 0.3));
    }
    b.build(this.root);
    // two warm practical lights near the plaza (subtle)
    for (const [x, z] of [[-26, 30], [26, -30]]) { const pl = new THREE.PointLight('#ffb060', 18, 28, 1.8); pl.position.set(x, 14.5, z); this.scene.add(pl); }
  }

  _harbor() {
    // Quay edge and bollards
    const b = new Batch();
    const quay = pbr('concrete_wall_001', 3, { color: '#a09890' });
    const bollard = new THREE.MeshStandardMaterial({ color: '#1f1c1a', metalness: 0.6, roughness: 0.5 });
    const fender = new THREE.MeshStandardMaterial({ color: '#111', roughness: 0.95 });
    if (!terminalQuay(this)) {
      b.add(UNIT_BOX, quay, mtx(0, -1.5, -59.5, 0, 0, 0, 260, 3, 3));
      for (let x = -60; x <= 60; x += 10) { b.add(UNIT_CYL, bollard, mtx(x, 0.4, -57.8, 0, 0, 0, 0.5, 0.8, 0.5)); b.add(UNIT_BOX, fender, mtx(x + 5, -1.2, -61.1, 0, 0, 0, 1.6, 1.4, 0.4)); }
    }
    this.addCollider(-36, 2, -59.6, 60, 4, 1.4, 'concrete'); this.addCollider(36, 2, -59.6, 60, 4, 1.4, 'concrete'); // quay edge (gap for the pier)
    this._pier();
    terminalDockProps(this);
    // water: lit, with moving wave normals and foam against the quay wall and pier piles (terminal.js)
    this.waterMat = terminalWater();
    const water = new THREE.Mesh(new THREE.PlaneGeometry(1800, 900, 1, 1), this.waterMat); water.rotation.x = -Math.PI / 2; water.position.set(0, -1.6, -510); this.root.add(water);
    // Cargo ships
    const hullM = new THREE.MeshStandardMaterial({ color: '#2d2226', roughness: 0.7, metalness: 0.3 });
    const hullR = new THREE.MeshStandardMaterial({ color: '#5a2420', roughness: 0.7 });
    const white = new THREE.MeshStandardMaterial({ color: '#b8b0a8', roughness: 0.7 });
    const cpal = ['#a4482a', '#2f6f74', '#6d7275', '#2e4560', '#6e2a2a', '#b07a2e'].map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.7, metalness: 0.3 }));
    const r = rng(9);
    const ship = (x, z, len, ry) => {
      const g = new THREE.Group(); g.position.set(x, -1.6, z); g.rotation.y = ry; const sb = new Batch();
      sb.add(UNIT_BOX, hullM, mtx(0, 6, 0, 0, 0, 0, len, 9, 32)); sb.add(UNIT_BOX, hullR, mtx(0, 1, 0, 0, 0, 0, len + 0.2, 2.5, 32.2));
      sb.add(UNIT_CYL, hullM, mtx(len / 2, 6, 0, 0, 0, 0, 32, 9, 32).multiply(new THREE.Matrix4().makeScale(0.7, 1, 1)));
      sb.add(UNIT_BOX, white, mtx(-len / 2 + 14, 22, 0, 0, 0, 0, 12, 22, 30)); sb.add(UNIT_BOX, hullM, mtx(-len / 2 + 14, 34, 0, 0, 0, 0, 14, 2, 34));
      sb.add(UNIT_BOX, hullM, mtx(-len / 2 + 6, 30, 0, 0, 0, 0, 5, 14, 5));
      for (let bx = -len / 2 + 26; bx < len / 2 - 12; bx += 13.4) for (let row = -12; row <= 12; row += 3) { const h = 3 + Math.floor(r() * 5); sb.add(UNIT_BOX, cpal[Math.floor(r() * cpal.length)], mtx(bx, 10.5 + h * 1.3, row, 0, 0, 0, 12.6, h * 2.6, 2.6)); }
      sb.build(g, { cast: false, receive: false }); this.root.add(g);
    };
    if (!terminalShips(this)) { ship(-40, -150, 230, 0.05); ship(170, -230, 260, -0.12); ship(-220, -320, 280, 0.2); }
    // Ship-to-shore cranes along a distant quay (silhouettes)
    const cb = new Batch(); const sts = new THREE.MeshStandardMaterial({ color: '#4a2e2a', roughness: 0.8, metalness: 0.3 });
    for (const [x, z] of hasProp('hb_sts') ? [] : [[-120, -110], [-60, -112], [60, -118], [120, -116], [250, -190], [-300, -260]]) { // modelled ones: terminalDressing
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) cb.add(UNIT_BOX, sts, mtx(x + sx * 9, 22, z + sz * 8, 0, 0, 0, 1.6, 44, 1.6));
      cb.add(UNIT_BOX, sts, mtx(x, 46, z - 20, 0, 0, 0, 3, 3, 100)); cb.add(UNIT_BOX, sts, mtx(x, 62, z + 6, 0, 0, 0, 2, 32, 2));
      cb.add(UNIT_BOX, sts, mtx(x, 54, z - 22, -0.48, 0, 0, 0.6, 0.6, 70)); cb.add(UNIT_BOX, sts, mtx(x, 44, z + 2, 0, 0, 0, 20, 2, 20));
    }
    cb.build(this.root, { cast: false, receive: false });
    // distant shoreline silhouette
    const shore = new THREE.Mesh(new THREE.BoxGeometry(2000, 18, 40), new THREE.MeshStandardMaterial({ color: '#3a2228', roughness: 1 })); shore.position.set(0, 4, -700); this.root.add(shore);
  }

  _pier() {
    // timber pier jutting into the harbor (zombies' last stand zone + reactor)
    if (terminalPier(this)) { for (const sx of [-1, 1]) this.addCollider(sx * 6.1, 1.5, -77, 0.6, 3, 38, 'wood'); this.addCollider(0, 1.5, -95.6, 13, 3, 0.8, 'wood'); return; } // same rail colliders as below
    const S = 256; const cv = document.createElement('canvas'); cv.width = cv.height = S; const x = cv.getContext('2d');
    for (let i = 0; i < 8; i++) { const v = 70 + Math.random() * 30; x.fillStyle = `rgb(${v + 20},${v},${v - 15})`; x.fillRect(0, i * 32, S, 30); x.fillStyle = 'rgba(0,0,0,0.6)'; x.fillRect(0, i * 32 + 30, S, 2); for (let k = 0; k < 40; k++) { x.fillStyle = `rgba(0,0,0,${Math.random() * 0.15})`; x.fillRect(Math.random() * S, i * 32 + Math.random() * 30, 20 + Math.random() * 60, 1); } }
    const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(3, 9);
    const wood = new THREE.MeshStandardMaterial({ map: t, roughness: 0.55, envMapIntensity: 0.5, color: '#8a7a6a' });
    const deck = new THREE.Mesh(new THREE.BoxGeometry(12, 0.6, 38), wood); deck.position.set(0, -0.3, -77); deck.receiveShadow = true; this.root.add(deck);
    const b = new Batch(); const post = new THREE.MeshStandardMaterial({ color: '#3a2e26', roughness: 0.8 }); const rail = new THREE.MeshStandardMaterial({ color: '#5a4a3a', roughness: 0.7 });
    for (let z = -59; z >= -95; z -= 4) for (const sx of [-1, 1]) { b.add(UNIT_CYL, post, mtx(sx * 6.2, -1.5, z, 0, 0, 0, 0.45, 3.6, 0.45)); b.add(UNIT_BOX, rail, mtx(sx * 5.9, 0.55, z, 0, 0, 0, 0.18, 1.1, 0.18)); }
    for (const sx of [-1, 1]) { b.add(UNIT_BOX, rail, mtx(sx * 5.9, 1.05, -77, 0, 0, 0, 0.12, 0.12, 36)); b.add(UNIT_BOX, rail, mtx(sx * 5.9, 0.6, -77, 0, 0, 0, 0.08, 0.08, 36)); this.addCollider(sx * 6.1, 1.5, -77, 0.6, 3, 38, 'wood'); }
    b.add(UNIT_BOX, rail, mtx(0, 1.05, -95.2, 0, 0, 0, 12, 0.12, 0.12)); this.addCollider(0, 1.5, -95.6, 13, 3, 0.8, 'wood');
    b.build(this.root);
  }

  _rain() {
    const N = this.quality === 'low' ? 1600 : 4200;
    const pos = new Float32Array(N * 2 * 3), end = new Float32Array(N * 2);
    for (let i = 0; i < N; i++) { const x = Math.random() * 60, y = Math.random() * 30, z = Math.random() * 60; for (let k = 0; k < 2; k++) { pos.set([x, y, z], (i * 2 + k) * 3); end[i * 2 + k] = k; } }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('aEnd', new THREE.BufferAttribute(end, 1));
    this.rainMat = new THREE.ShaderMaterial({
      // shared by rain (fast streaks) and ash (slow, short, drifting flakes); parameters come from the map theme
      uniforms: { time: { value: 0 }, cam: { value: new THREE.Vector3() }, color: { value: new THREE.Color(THEME.weather.color) }, speed: { value: THEME.weather.speed }, drift: { value: THEME.weather.drift }, len: { value: THEME.weather.len }, alpha: { value: THEME.weather.alpha } },
      vertexShader: `attribute float aEnd; uniform float time, speed, drift, len; uniform vec3 cam; varying float vA; varying float vD;
        void main(){ vec3 p = position; float sw = sin(time*0.7 + position.x*0.3) * (speed < 4.0 ? 0.8 : 0.0); p.y = mod(p.y - time*speed, 30.0); p.x = mod(p.x - cam.x + time*drift + sw, 60.0) - 30.0 + cam.x; p.z = mod(p.z - cam.z + sw*0.6, 60.0) - 30.0 + cam.z; p.y += cam.y - 8.0;
          p += vec3(-0.1, 1.0, 0.04) * aEnd * len; vA = mix(0.0, 1.0, aEnd); vD = length(p.xz - cam.xz);
          gl_Position = projectionMatrix*viewMatrix*vec4(p,1.0); }`,
      fragmentShader: `uniform vec3 color; uniform float alpha; varying float vA; varying float vD; void main(){ gl_FragColor = vec4(color, (alpha + vA*0.16) * smoothstep(1.5, 4.0, vD)); }`,
      transparent: true, depthWrite: false,
    });
    this.rain = new THREE.LineSegments(g, this.rainMat); this.rain.frustumCulled = false; this.scene.add(this.rain);
  }

  // ---------- navigation ----------
  rebuildNav() { this._nav(); }
  _nav() {
    this.recastDirty = true;   // the Recast nav mesh (navmesh.js) rebuilds from the same colliders on next use
    const C = 1; const b = this.bounds; this.nav = { cell: C, ox: b.minX, oz: b.minZ, w: Math.ceil((b.maxX - b.minX) / C), h: Math.ceil((b.maxZ - b.minZ) / C) };
    const n = this.nav; n.block = new Uint8Array(n.w * n.h); const pad = 0.55;
    for (const c of this.colliders) {
      if (c.off || c.floor || c.noNav || c.maxY < 0.4 || c.minY > 2) continue;
      const x0 = Math.max(0, Math.floor((c.minX - pad - n.ox) / C)), x1 = Math.min(n.w - 1, Math.floor((c.maxX + pad - n.ox) / C));
      const z0 = Math.max(0, Math.floor((c.minZ - pad - n.oz) / C)), z1 = Math.min(n.h - 1, Math.floor((c.maxZ + pad - n.oz) / C));
      for (let z = z0; z <= z1; z++) for (let x = x0; x <= x1; x++) n.block[z * n.w + x] = 1;
    }
    // open water outside the pier is never walkable
    if (this.mapId === 'harbor') for (let z = 0; z < n.h; z++) for (let x = 0; x < n.w; x++) { const wx = n.ox + x + 0.5, wz = n.oz + z + 0.5; if (wz < -59 && Math.abs(wx) > 5.4) n.block[z * n.w + x] = 1; }
    for (let x = 0; x < n.w; x++) { n.block[x] = 1; n.block[(n.h - 1) * n.w + x] = 1; }
    for (let z = 0; z < n.h; z++) { n.block[z * n.w] = 1; n.block[z * n.w + n.w - 1] = 1; }
    // spawn candidates: open cells near the yard edges
    this.spawns = [];
    for (let z = 2; z < n.h - 2; z += 3) for (let x = 2; x < n.w - 2; x += 3) {
      if (n.block[z * n.w + x]) continue; const wx = n.ox + x + 0.5, wz = n.oz + z + 0.5;
      if (this.mapId !== 'harbor' ? (Math.abs(wx) > 36 || Math.abs(wz) > 30) : ((Math.abs(wx) > 38 || wz > 44 || wz < -48) && wz > -58)) this.spawns.push(new THREE.Vector3(wx, 0, wz));
    }
    // raised floors are walkable, but nothing should rise up out of them: keep them out of spawn cells
    n.raised = new Uint8Array(n.w * n.h);
    for (const c of this.colliders) { if (!c.floor || c.off || c.maxY < 0.45) continue; for (let z = Math.max(0, Math.floor(c.minZ - n.oz)); z <= Math.min(n.h - 1, Math.floor(c.maxZ - n.oz)); z++) for (let x = Math.max(0, Math.floor(c.minX - n.ox)); x <= Math.min(n.w - 1, Math.floor(c.maxX - n.ox)); x++) n.raised[z * n.w + x] = 1; }
    this.openCells = [];
    for (let z = 3; z < n.h - 3; z += 2) for (let x = 3; x < n.w - 3; x += 2) if (!n.block[z * n.w + x] && !n.raised[z * n.w + x]) this.openCells.push(new THREE.Vector3(n.ox + x + 0.5, 0, n.oz + z + 0.5));
  }
  cellOf(x, z) { const n = this.nav; return [Math.floor((x - n.ox) / n.cell), Math.floor((z - n.oz) / n.cell)]; }
  isOpen(x, z) { const n = this.nav; const [i, j] = this.cellOf(x, z); return i >= 0 && j >= 0 && i < n.w && j < n.h && !n.block[j * n.w + i]; }
  // Is something an enemy can't walk through (wall, fence, barrier) between a and t? Bullets and sight pass fences; legs
  // don't. What t itself stands on doesn't count: enemies reach up at a player on a ledge.
  walkBlocked(a, t, fencesOnly = false) {
    const dx = t.x - a.x, dz = t.z - a.z;
    for (const c of this.colliders) {
      if (c.off || c.floor || (fencesOnly && !c.fence) || c.maxY < a.y + 0.45 || c.minY > a.y + 1) continue;
      if (c.maxY <= t.y + 0.1 && t.x > c.minX - 0.4 && t.x < c.maxX + 0.4 && t.z > c.minZ - 0.4 && t.z < c.maxZ + 0.4) continue;
      let t0 = 0, t1 = 1;
      if (Math.abs(dx) < 1e-6) { if (a.x < c.minX || a.x > c.maxX) continue; } else { const u = (c.minX - a.x) / dx, v = (c.maxX - a.x) / dx; t0 = Math.max(t0, Math.min(u, v)); t1 = Math.min(t1, Math.max(u, v)); }
      if (Math.abs(dz) < 1e-6) { if (a.z < c.minZ || a.z > c.maxZ) continue; } else { const u = (c.minZ - a.z) / dz, v = (c.maxZ - a.z) / dz; t0 = Math.max(t0, Math.min(u, v)); t1 = Math.min(t1, Math.max(u, v)); }
      if (t0 <= t1) return true;
    }
    return false;
  }
  // Where on the ground to go to get at p when p is up on something or tight against it: the nearest open cell on p's
  // own side of any fence (the plain nearest cell could be across it). null: p's own cell is fine.
  standGoal(p) {
    const n = this.nav, [ti, tj] = this.cellOf(p.x, p.z); if (this.isOpen(p.x, p.z)) return null;
    const q = { x: 0, y: 0, z: 0 };
    for (const fencesOnly of [false, true]) { let best = null, bd = 1e9;   // second try (a pocket behind props): at least the right side of the fence
    for (let dj = -5; dj <= 5; dj++) for (let di = -5; di <= 5; di++) {
      const i = ti + di, j = tj + dj; if (i < 0 || j < 0 || i >= n.w || j >= n.h || n.block[j * n.w + i]) continue;
      q.x = n.ox + i + 0.5; q.z = n.oz + j + 0.5; const d = (q.x - p.x) ** 2 + (q.z - p.z) ** 2;
      if (d < bd && !this.walkBlocked(q, p, fencesOnly)) { bd = d; best = { x: q.x, y: 0, z: q.z }; }
    }
    if (best) return best; }
    return null;
  }
  // BFS distance field toward (x,z)
  flowField(x, z, out) {
    const n = this.nav; const N = n.w * n.h; const dist = out || new Uint16Array(N); dist.fill(65535);
    let [ti, tj] = this.cellOf(x, z); ti = Math.max(0, Math.min(n.w - 1, ti)); tj = Math.max(0, Math.min(n.h - 1, tj));
    if (n.block[tj * n.w + ti]) { // find nearest open cell
      let best = -1, bd = 1e9; for (let r = 1; r < 6 && best < 0; r++) for (let dj = -r; dj <= r; dj++) for (let di = -r; di <= r; di++) { const i = ti + di, j = tj + dj; if (i < 0 || j < 0 || i >= n.w || j >= n.h) continue; if (!n.block[j * n.w + i] && di * di + dj * dj < bd) { bd = di * di + dj * dj; best = j * n.w + i; } }
      if (best < 0) return dist; ti = best % n.w; tj = (best / n.w) | 0;
    }
    const q = this._q || (this._q = new Int32Array(N)); let h = 0, t = 0; const s = tj * n.w + ti; dist[s] = 0; q[t++] = s;
    while (h < t) {
      const c = q[h++]; const ci = c % n.w, cj = (c / n.w) | 0; const d = dist[c] + 1;
      if (ci > 0 && !n.block[c - 1] && dist[c - 1] > d) { dist[c - 1] = d; q[t++] = c - 1; }
      if (ci < n.w - 1 && !n.block[c + 1] && dist[c + 1] > d) { dist[c + 1] = d; q[t++] = c + 1; }
      if (cj > 0 && !n.block[c - n.w] && dist[c - n.w] > d) { dist[c - n.w] = d; q[t++] = c - n.w; }
      if (cj < n.h - 1 && !n.block[c + n.w] && dist[c + n.w] > d) { dist[c + n.w] = d; q[t++] = c + n.w; }
    }
    return dist;
  }
  // steering direction along a flow field (smoothed across 8 neighbours)
  flowDir(dist, x, z, out) {
    const n = this.nav; const [i, j] = this.cellOf(x, z); out.set(0, 0, 0);
    if (i < 1 || j < 1 || i >= n.w - 1 || j >= n.h - 1) return out.set(-Math.sign(x), 0, -Math.sign(z)).normalize();
    const c = j * n.w + i; let here = dist[c]; if (here === 65535) here = 65534;
    let best = here, bx = 0, bz = 0;
    for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
      if (!di && !dj) continue; const k = (j + dj) * n.w + (i + di); let d = dist[k]; if (d === 65535) continue;
      if (di && dj && (n.block[j * n.w + i + di] || n.block[(j + dj) * n.w + i])) continue;
      const dd = d + (di && dj ? 0.41 : 0);
      if (dd < best) { best = dd; bx = di; bz = dj; }
    }
    if (bx || bz) { out.set(n.ox + i + bx + 0.5 - x, 0, n.oz + j + bz + 0.5 - z); const l = out.length(); if (l > 0.001) out.divideScalar(l); }
    return out;
  }

  // ---------- physics queries ----------
  // Ray vs all colliders + ground; returns {t, nx,ny,nz, mat} or null
  raycast(o, d, maxT) {
    let bestT = maxT, hit = null;
    if (d.y < -1e-5) { const t = -o.y / d.y; if (t > 0 && t < bestT) { bestT = t; hit = { t, nx: 0, ny: 1, nz: 0, mat: 'concrete' }; } }
    const ix = 1 / d.x, iy = 1 / d.y, iz = 1 / d.z;
    for (const c of this.colliders) {
      if (c.fence || c.off) continue;
      let t1 = (c.minX - o.x) * ix, t2 = (c.maxX - o.x) * ix; let tmin = Math.min(t1, t2), tmax = Math.max(t1, t2); let ax = 0;
      t1 = (c.minY - o.y) * iy; t2 = (c.maxY - o.y) * iy; let a = Math.min(t1, t2), bb = Math.max(t1, t2); if (a > tmin) { tmin = a; ax = 1; } tmax = Math.min(tmax, bb);
      t1 = (c.minZ - o.z) * iz; t2 = (c.maxZ - o.z) * iz; a = Math.min(t1, t2); bb = Math.max(t1, t2); if (a > tmin) { tmin = a; ax = 2; } tmax = Math.min(tmax, bb);
      if (tmax >= Math.max(0, tmin) && tmin < bestT && tmin > 0) {
        bestT = tmin; hit = { t: tmin, nx: ax === 0 ? -Math.sign(d.x) : 0, ny: ax === 1 ? -Math.sign(d.y) : 0, nz: ax === 2 ? -Math.sign(d.z) : 0, mat: c.mat };
      }
    }
    return hit;
  }
  lineOfSight(a, b) { const d = _p.subVectors(b, a); const L = d.length(); d.divideScalar(L); const h = this.raycast(a, d, L); return !h; }
  // Resolve a vertical cylinder against colliders. Returns ground height under it.
  collide(pos, radius, height, stepUp = 0.45) {
    let ground = 0;
    const cap = this.climbCap || 99;   // tops above this can't be climbed onto (the Terminal: no safe perches out of the horde's reach)
    for (const c of this.colliders) {
      if (c.off) continue;
      if (pos.y + height <= c.minY || (pos.y + stepUp >= c.maxY && (c.maxY <= cap || c.floor || pos.y > c.maxY + 4))) {
        // possible floor
        if (pos.y + stepUp >= c.maxY && pos.x + radius * 0.6 > c.minX && pos.x - radius * 0.6 < c.maxX && pos.z + radius * 0.6 > c.minZ && pos.z - radius * 0.6 < c.maxZ) ground = Math.max(ground, c.maxY);
        continue;
      }
      const cx = Math.max(c.minX, Math.min(pos.x, c.maxX)), cz = Math.max(c.minZ, Math.min(pos.z, c.maxZ));
      let dx = pos.x - cx, dz = pos.z - cz; const d2 = dx * dx + dz * dz;
      if (d2 >= radius * radius) continue;
      if (d2 > 1e-8) { const d = Math.sqrt(d2); const push = radius - d; pos.x += dx / d * push; pos.z += dz / d * push; }
      else { // inside: push out along smallest axis
        const l = pos.x - c.minX, r = c.maxX - pos.x, f = pos.z - c.minZ, bk = c.maxZ - pos.z; const m = Math.min(l, r, f, bk);
        if (m === l) pos.x = c.minX - radius; else if (m === r) pos.x = c.maxX + radius; else if (m === f) pos.z = c.minZ - radius; else pos.z = c.maxZ + radius;
      }
    }
    const b = this.bounds; pos.x = Math.max(b.minX + 1, Math.min(b.maxX - 1, pos.x)); pos.z = Math.max(b.minZ + 1, Math.min(b.maxZ - 1, pos.z));
    return ground;
  }

  update(dt, cam) {
    this.time += dt;
    if (this.skyMat) this.skyMat.uniforms.time.value = this.time;
    if (this.sky) this.sky.position.copy(cam.position);
    if (this.waterMat) this.waterMat.uniforms.time.value = this.time;
    if (this.tLod) this.tLod(cam.position); // Terminal container LOD (maps/terminal.js)
    if (this.orrery) this.orrery.rotation.y += dt * 0.15; if (this.flywheel) this.flywheel.rotation.z += dt * 0.4;
    if (this.swing) for (const [i, c] of this.swing.entries()) c.rotation.z = Math.sin(this.time * 0.6 + i) * 0.03;
    if (this.rainMat) { this.rainMat.uniforms.time.value = this.time; this.rainMat.uniforms.cam.value.copy(cam.position); }
    if (this.ripples) {
      const near = this.puddles; const m = _m;
      for (let i = 0; i < this.rippleData.length; i++) {
        const r = this.rippleData[i]; r.t += dt * 1.6;
        if (r.t >= 1) { r.t = 0; const p = near[Math.floor(Math.random() * near.length)]; const a = Math.random() * 6.28, d = Math.random() * p.r * 0.8; r.x = p.x + Math.cos(a) * d; r.z = p.z + Math.sin(a) * d; }
        const s = 0.05 + r.t * 0.35; m.compose(_p.set(r.x, 0.03, r.z), _q.identity(), _s.set(s, 1, s)); this.ripples.setMatrixAt(i, m);
      }
      this.ripples.instanceMatrix.needsUpdate = true;
    }
  }
}
