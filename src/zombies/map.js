import * as THREE from 'three';
import { worldWeaponModel, WEAPONS, CRATE_POOL, weaponStats, CHARGES, rollCharge } from '../weapons.js';
import { LAYOUT } from '../maps/layouts.js';
import { saltmarrowExtras } from '../maps/saltmarrow.js';
import { pbr, boxUV } from '../maps/pbr.js';
import { hasProp, propClone } from '../maps/props.js';
import { achieve } from '../steam.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { kitAdd, kitFlush, kitGroup, kitBoard, terminalFine } from '../maps/terminal.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

// ---------------------------------------------------------------------------
// Zombies map layer: zones, fences, buyable gates, boarded barriers, wall racks,
// Salvage Crate, stim kiosks (perks), Reforge Press, power, traps, beacons, reactor.
// ---------------------------------------------------------------------------
// Zones come from the active map layout (src/maps/layouts.js).
export const ZONE_NAMES = LAYOUT.zoneNames;
export function zoneAt(x, z) { return LAYOUT.zoneAt(x, z); }
// baked machines light their own paint: less in crevices (ORM red = baked AO) and hardly at all on bare metal
const selfLit = (m, color, k) => { m.aoMap = m.metalnessMap; m.aoMapIntensity = 1; m.emissiveMap = m.map; m.emissive.set(color); m.emissiveIntensity = k;
  m.onBeforeCompile = (s) => { s.fragmentShader = s.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
 totalEmissiveRadiance *= texelMetalness.r * (1.0 - 0.8 * metalnessFactor);`); }; return m; };
export const PERKS = {
  ironhide: { name: 'IRONHIDE', cost: 2500, color: '#d8452a', desc: '+100 armor, +50 health' },
  quickhands: { name: 'QUICKHANDS', cost: 3000, color: '#3fbf5a', desc: 'Reload twice as fast' },
  hammerfall: { name: 'HAMMERFALL', cost: 2000, color: '#e8a51e', desc: '+33% fire rate' },
  secondwind: { name: 'SECOND WIND', cost: 500, color: '#3a8ef0', desc: 'Get back up once when downed' },
  deadeye: { name: 'STEADY EYE', cost: 1500, color: '#e8e0c8', desc: 'Tighter aim, +50% headshot damage' },
  longstride: { name: 'LONGSTRIDE', cost: 2000, color: '#ffd23a', desc: '+14% move and sprint speed' },
  blastproof: { name: 'BLASTPROOF', cost: 2000, color: '#a050e8', desc: 'Your own explosions can\'t hurt you' },
  packmule: { name: 'LOADBEARER', cost: 4000, color: '#3fbf9a', desc: 'Carry a third weapon' },
};

function label(text, sub, color = '#f4ece4', bg = 'rgba(20,14,12,0.92)', w = 512, h = 160) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
  x.fillStyle = bg; x.fillRect(0, 0, w, h); x.strokeStyle = color; x.lineWidth = 6; x.strokeRect(6, 6, w - 12, h - 12);
  // shrink a line's font until it fits inside the frame (long perk descriptions used to run off both edges)
  const fit = (s, weight, px, fam) => { let f = px; do { x.font = `${weight} ${f}px ${fam}`; } while (x.measureText(s).width > w - 36 && --f > 8); };
  x.fillStyle = color; fit(text, 'bold', Math.floor(h * 0.36), '"Chakra Petch", monospace'); x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, w / 2, sub ? h * 0.38 : h / 2);
  if (sub) { fit(sub, 600, Math.floor(h * 0.2), '"Barlow Condensed", monospace'); x.fillStyle = '#d8cfc4'; x.fillText(sub, w / 2, h * 0.74); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function chainLink() {
  const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); x.strokeStyle = '#9a9a96'; x.lineWidth = 2.2;
  x.beginPath(); x.moveTo(0, 32); x.lineTo(32, 0); x.lineTo(64, 32); x.lineTo(32, 64); x.closePath(); x.stroke();
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
}
const box = (w, h, d, mat) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.castShadow = true; m.receiveShadow = true; return m; };
const rbox = (w, h, d, r, mat) => { const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, r), mat); m.castShadow = m.receiveShadow = true; return m; };
const cyl = (r, h, mat, seg = 16) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, seg), mat); m.castShadow = m.receiveShadow = true; return m; };
const put = (grp, m, x, y, z, rx = 0, ry = 0, rz = 0) => { m.position.set(x, y, z); m.rotation.set(rx, ry, rz); grp.add(m); return m; };
function hazard() {
  const c = document.createElement('canvas'); c.width = 128; c.height = 16; const x = c.getContext('2d'); x.fillStyle = '#d8a018'; x.fillRect(0, 0, 128, 16); x.fillStyle = '#141210';
  for (let i = -16; i < 128; i += 16) { x.beginPath(); x.moveTo(i, 16); x.lineTo(i + 8, 0); x.lineTo(i + 16, 0); x.lineTo(i + 8, 16); x.fill(); }
  const t = new THREE.CanvasTexture(c); t.wrapS = THREE.RepeatWrapping; t.repeat.set(3, 1); t.colorSpace = THREE.SRGBColorSpace; return t;
}

// shared sci-fi kit: dark gunmetal hull, white composite panels, chrome trim, neon accents (one material per colour)
let FUT;
function fut() {
  if (FUT) return FUT;
  FUT = {
    hull: new THREE.MeshStandardMaterial({ color: '#23272c', metalness: 0.75, roughness: 0.32 }),
    panel: new THREE.MeshStandardMaterial({ color: '#d6dade', metalness: 0.2, roughness: 0.35 }),
    chrome: new THREE.MeshStandardMaterial({ color: '#c8ccd0', metalness: 1, roughness: 0.18 }),
    rubber: new THREE.MeshStandardMaterial({ color: '#0e0f10', roughness: 0.8 }),
    neon: {},
  };
  return FUT;
}
const neon = (hex, k = 1.4) => fut().neon[hex + k] || (fut().neon[hex + k] = new THREE.MeshStandardMaterial({ color: '#050806', emissive: hex, emissiveIntensity: k }));

export class ZombieMap {
  constructor(game) {
    this.g = game; this.W = game.world; this.root = new THREE.Group(); game.scene.add(this.root);
    // Power-up glow lights are made once, here, and only switched on/off afterwards. Adding or removing a light (or
    // hiding its parent) changes three.js's light count, which recompiles every lit material in the level: that was
    // a 3-5 s freeze on each drop. A fixed pool keeps the count constant, so drops never trigger a shader rebuild.
    this.puLights = [];
    for (let i = 0; i < 5; i++) { const L = new THREE.PointLight('#5affc0', 0, 6, 2); L.position.set(0, -50, 0); L.userData.free = true; this.root.add(L); this.puLights.push(L); }
    this.L = LAYOUT; this.open = new Set([LAYOUT.startZone]); this.power = false; this.interact = []; this.barriers = []; this.gates = []; this.racks = []; this.kiosks = []; this.powerups = [];
    const M = this.M = {
      post: new THREE.MeshStandardMaterial({ color: '#5a5a58', metalness: 0.7, roughness: 0.45 }),
      link: new THREE.MeshStandardMaterial({ map: chainLink(), alphaTest: 0.4, side: THREE.DoubleSide, metalness: 0.6, roughness: 0.5, color: '#b0b0aa' }),
      gate: new THREE.MeshStandardMaterial({ color: '#6a2a20', metalness: 0.5, roughness: 0.6 }),
      stripe: new THREE.MeshStandardMaterial({ color: '#d8a018', roughness: 0.6 }),
      wood: new THREE.MeshStandardMaterial({ color: '#7a5a3a', roughness: 0.85 }), woodDark: new THREE.MeshStandardMaterial({ color: '#3a2a1e', roughness: 0.9 }),
      void: new THREE.MeshBasicMaterial({ color: '#050404' }), steel: new THREE.MeshStandardMaterial({ color: '#3a3c3e', metalness: 0.7, roughness: 0.45 }),
      glowG: new THREE.MeshStandardMaterial({ color: '#0a2a1e', emissive: '#5affc0', emissiveIntensity: 1.2, transparent: true, opacity: 0.85 }),
      beam: new THREE.MeshBasicMaterial({ color: '#5affc0', transparent: true, opacity: 0.12, blending: THREE.AdditiveBlending, depthWrite: false }),
    };
    this._fences(); this._barriers(); this._racks(); this._ammo(); this._crate(); this._kiosks(); this._press(); this._powerSwitch(); this._traps(); this._quest(); this._songItems();
    if (this.L.id === 'saltmarrow') this.extras = saltmarrowExtras(this); // the tide and the lighthouse lamp
    kitFlush(this.W, this.root); if (this.L.id === 'harbor' || this.W.fine) terminalFine(this.W, this, this.W.fine); this._bakeStatic();
    this.W.rebuildNav(); game.fields.clear();
  }
  // Merge every station's static parts into one mesh per material (was ~550 separate draws).
  // Parts that move or toggle on their own are kept; materials stay shared, so power-on glow still works.
  _bakeStatic() {
    const keep = new Set([...this.barriers.flatMap((b) => b.list.map((q) => q.m)), ...this.kiosks.flatMap((k) => k.anim.map((a) => a.o)), this.crateLid, this.crateAnchor, this.crateGlow, this.crateBeam, ...Object.values(this.crateModels), this.pressHead, this.pressGlow, this.lever, ...this.beacons.map((b) => b.beam)].filter(Boolean));
    this.root.updateMatrixWorld(true); let before = 0, after = 0;
    for (const grp of [this.root, ...this.root.children.filter((c) => c.isGroup)]) {
      const inv = grp.matrixWorld.clone().invert(); const byMat = new Map();
      const visit = (o, top) => {
        if (keep.has(o) || o.visible === false || o.userData.hero) return; // kit pieces are already merged and carry vertex colours
        if (o.isMesh && !o.isInstancedMesh && !o.material.transparent && !Array.isArray(o.material)) (byMat.get(o.material) || byMat.set(o.material, []).get(o.material)).push(o);
        if (!top) for (const c of o.children) visit(c, false);
      };
      for (const c of grp.children) visit(c, grp === this.root); // root: only its loose meshes (walls, posts); groups: everything inside
      for (const [mat, list] of byMat) {
        before += list.length; if (list.length < 2) { after += list.length; continue; }
        const geos = list.map((o) => { let gg = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(); for (const k of Object.keys(gg.attributes)) if (!['position', 'normal', 'uv'].includes(k)) gg.deleteAttribute(k);
          if (!gg.attributes.uv) gg.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(gg.attributes.position.count * 2), 2)); if (!gg.attributes.normal) gg.computeVertexNormals();
          gg.applyMatrix4(inv.clone().multiply(o.matrixWorld)); return gg; });
        const merged = mergeGeometries(geos, false); if (!merged) { after += list.length; continue; }
        for (const o of list) o.parent.remove(o);
        const m = new THREE.Mesh(merged, mat); m.castShadow = m.receiveShadow = true; grp.add(m); after++;
      }
    }
    this.bakeStats = { before, after };
  }
  // ---------- fences & gates ----------
  _fences() {
    const M = this.M;
    const gates = this.L.gates, lines = this.L.lines;
    const H = 3.3; const wall = this.L.fenceStyle === 'wall', kit = hasProp('hb_fence_bay'), dk = hasProp('hb_dk_bay0'), mk = hasProp('hb_mk_bay0'), sk = hasProp('hb_sk_bay0'), tk = dk || sk;   // dk: Ashfall Depot's brick and timber kit, mk: the Museum's panelling
    // the Terminal's modelled fence: finer mesh, blended so it thins to a haze with distance instead of shimmering
    if (kit) { M.link = M.link.clone(); M.link.map.anisotropy = 8; Object.assign(M.link, { transparent: true, depthWrite: false, alphaTest: 0.02 }); }
    // partition walls: Poly Haven CC0 sets, UVs projected in metres per wall (maps/pbr.js); a layout can pick its own
    if (wall) M.brick = pbr(this.L.wallTex || (this.L.wallStyle === 'plaster' ? 'painted_plaster_wall' : 'brick_wall_02'), 3, this.L.wallStyle === 'plaster' ? { color: '#e0d4bc' } : {});
    const WH = this.L.wallH || H + 0.6; // wall height (indoor maps run walls up to the ceiling)
    for (const L of lines) {
      const gs = gates.filter((g) => g.axis === L.axis && Math.abs((L.axis === 'x' ? g.z : g.x) - L.c) < 0.5 && !g.barricade);
      const cuts = gs.map((g) => [(L.axis === 'x' ? g.x : g.z) - g.w / 2, (L.axis === 'x' ? g.x : g.z) + g.w / 2]).sort((a, b) => a[0] - b[0]);
      let s = L.from; const segs = [];
      for (const [a, b] of cuts) { if (a > s) segs.push([s, a]); s = b; } if (L.to > s) segs.push([s, L.to]);
      for (const [a, b] of segs) {
        const len = b - a, mid = (a + b) / 2; const px = L.axis === 'x' ? mid : L.c, pz = L.axis === 'x' ? L.c : mid;
        if (wall) { // solid brick partition: blocks sight and bullets, unlike chain-link
          const wm = new THREE.Mesh(new THREE.BoxGeometry(L.axis === 'x' ? len : 0.5, WH, L.axis === 'x' ? 0.5 : len), M.brick); boxUV(wm.geometry, 3);
          wm.position.set(px, WH / 2, pz); wm.castShadow = wm.receiveShadow = true; this.root.add(wm);
          if (tk || mk) this._wallTrim(L, a, b, mk ? 'mk' : sk ? 'sk' : 'dk'); else { const cap = box(L.axis === 'x' ? len + 0.1 : 0.62, 0.12, L.axis === 'x' ? 0.62 : len + 0.1, this.L.wallStyle === 'plaster' ? M.woodDark : M.steel); cap.position.set(px, this.L.wallStyle === 'plaster' ? 0.06 : WH + 0.06, pz); this.root.add(cap); } // skirting board indoors, coping outdoors
          this.W.addCollider(px, WH / 2, pz, L.axis === 'x' ? len : 0.5, WH, L.axis === 'x' ? 0.5 : len, 'concrete');
          continue;
        }
        const panel = new THREE.Mesh(new THREE.PlaneGeometry(len, H), M.link.clone()); panel.material.map = M.link.map.clone(); panel.material.map.needsUpdate = true; const lk = kit ? 0.15 : 0.5; panel.material.map.repeat.set(len / lk, H / lk);
        panel.position.set(px, H / 2, pz); if (L.axis === 'z') panel.rotation.y = Math.PI / 2; this.root.add(panel);
        if (kit) {
          const n = Math.max(1, Math.round(len / 3)), st = len / n, ry = L.axis === 'x' ? 0 : -Math.PI / 2; // local +x runs from a to b
          for (let i = 0; i < n; i++) { const t = a + (i + 0.5) * st; kitAdd(this.W, 'hb_fence_bay', L.axis === 'x' ? t : L.c, 0, L.axis === 'x' ? L.c : t, ry, st / 3); }
          kitAdd(this.W, 'hb_fence_post', L.axis === 'x' ? b : L.c, 0, L.axis === 'x' ? L.c : b, ry);
        } else {
        const rail = box(L.axis === 'x' ? len : 0.06, 0.06, L.axis === 'x' ? 0.06 : len, M.post); rail.position.set(px, H, pz); this.root.add(rail);
        for (let t = a; t <= b + 0.01; t += 3) { const p = box(0.09, H + 0.4, 0.09, M.post); p.position.set(L.axis === 'x' ? t : L.c, (H + 0.4) / 2, L.axis === 'x' ? L.c : t); this.root.add(p); }
        }
        const c = this.W.addCollider(px, H / 2 + 0.1, pz, L.axis === 'x' ? len : 0.3, H + 0.2, L.axis === 'x' ? 0.3 : len, 'metal'); c.fence = true;
      }
    }
    for (const g of gates) {
      const grp = new THREE.Group(); grp.position.set(g.x, 0, g.z); if (g.axis === 'z') grp.rotation.y = Math.PI / 2; this.root.add(grp);
      const gk = kit && !g.barricade ? (g.w > 5 ? 'hb_gate6' : 'hb_gate36') : dk ? (g.w > 5 ? 'hb_dk_door6' : 'hb_dk_door4') : mk || sk ? `hb_${mk ? 'mk' : 'sk'}_door${g.w}` : null, gz = tk ? 0.5 : mk ? 0 : 0.24, leaf = gk && kitGroup(this.W, gk), bk = kit && g.barricade && kitGroup(this.W, 'hb_barricade');
      const slide = g.slide || 1;
      if (leaf) { // sliding yard gate: leaf rolls along the fence on its track
        leaf.scale.x = slide; leaf.position.z = gz; grp.add(leaf);
        if (tk) kitAdd(this.W, gk.replace('door', 'rail'), g.x + (g.axis === 'z' ? gz : 0), 0, g.z + (g.axis === 'z' ? 0 : gz), g.axis === 'z' ? Math.PI / 2 : 0, slide);
        else if (mk) kitAdd(this.W, gk.replace('door', 'case'), g.x, 0, g.z, g.axis === 'z' ? Math.PI / 2 : 0);
        else kitAdd(this.W, gk + '_posts', g.x, 0, g.z, (g.axis === 'z' ? Math.PI / 2 : 0), slide);
      } else if (bk) grp.add(bk);
      else if (g.barricade) { // crates & sandbags across the pier head
        for (let i = 0; i < 5; i++) { const c = box(2.1, 1.2 + (i % 2) * 0.6, 1.2, M.wood); c.position.set(-4.6 + i * 2.3, (1.2 + (i % 2) * 0.6) / 2, 0); c.rotation.y = (Math.random() - 0.5) * 0.2; grp.add(c); }
        const st = box(11, 0.25, 0.25, M.stripe); st.position.y = 2.2; grp.add(st);
      } else {
        const panel = box(g.w, H, 0.12, M.gate); panel.position.y = H / 2; grp.add(panel);
        for (let i = 0; i < 5; i++) { const r = box(g.w, 0.05, 0.14, M.steel); r.position.y = 0.3 + i * 0.7; grp.add(r); }
        const st = box(g.w, 0.3, 0.14, M.stripe); st.position.y = 2.6; grp.add(st);
      }
      if (wall && WH > H + 0.1) { const lt = new THREE.Mesh(new THREE.BoxGeometry(g.w + 0.02, WH - H, 0.5), M.brick); boxUV(lt.geometry, 3); lt.position.set(0, H + (WH - H) / 2, 0); lt.castShadow = true; if (leaf) { lt.position.add(grp.position); lt.rotation.y = grp.rotation.y; this.root.add(lt); } else grp.add(lt); } // lintel above the doorway
      const sign = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 0.5), new THREE.MeshBasicMaterial({ map: label(g.cost.toLocaleString('en-US'), ZONE_NAMES[g.b].toUpperCase(), '#ffb04a'), toneMapped: false }));
      const sz = leaf ? [gz + (sk ? 0.2 : dk || mk ? 0.15 : 0.1), gz - (sk ? 0.2 : dk || mk ? 0.15 : 0.1)] : bk ? [0.98, -0.7] : [0.2, -0.2]; sign.userData.hero = leaf ? 'sign' : undefined;
      sign.position.set(0, 1.7, sz[0]); grp.add(sign); const sign2 = sign.clone(); sign2.rotation.y = Math.PI; sign2.position.z = sz[1]; grp.add(sign2);
      const col = this.W.addCollider(g.x, 1.7, g.z, g.axis === 'x' ? g.w : 0.6, 3.4, g.axis === 'x' ? 0.6 : g.w, 'metal');
      const gate = { ...g, grp, col, opened: false, slide: leaf ? slide : 0 }; this.gates.push(gate);
      this.interact.push({ pos: new THREE.Vector3(g.x, 1, g.z), r: Math.max(2.6, g.w / 2 + 1), gate,
        prompt: () => (gate.opened ? null : `open the way to ${ZONE_NAMES[this.open.has(g.a) ? g.b : g.a]}`), cost: () => g.cost,
        use: () => this.openGate(gate) });
    }
  }
  // piers every second bay, dressed bays between; plain bays where a door slides or something hangs on the wall
  _wallTrim(L, a, b, kit) {
    const K = `hb_${kit}_`, mk = kit === 'mk';
    const X = L.axis === 'x', n = Math.max(1, Math.round((b - a) / 3)), st = (b - a) / n, ry = X ? 0 : -Math.PI / 2, at = (t) => (X ? [t, L.c] : [L.c, t]);
    const near = (t, r) => { const [x, z] = at(t); return [...this.L.racks.map((q) => [q[1], q[2]]), ...this.L.ammo, ...this.L.kiosks.map((q) => [q[1], q[2]]), this.L.elec.panel, this.L.power].some((q) => Math.hypot(q[0] - x, q[1] - z) < r); };
    const slides = (t, p) => this.L.gates.some((g) => g.axis === L.axis && Math.abs((X ? g.z : g.x) - L.c) < 0.5 && (X ? t > g.x - g.w / 2 - p && t < g.x + g.w * 1.5 + p : t < g.z + g.w / 2 + p && t > g.z - g.w * 1.5 - p));
    for (let i = 0; i < n; i++) { const t = a + (i + 0.5) * st, [x, z] = at(t); kitAdd(this.W, K + 'bay' + (near(t, mk ? 2.4 : 3) || (!mk && slides(t, 1.6)) ? 0 : (mk ? [1, 3, 2, 1, 2, 3] : [1, 2, 0, 3, 1, 0])[(i + Math.abs(Math.round(a))) % 6]), x, 0, z, ry, st / 3); }
    for (let i = 0; i <= n; i += 2) { const t = a + i * st, [x, z] = at(t); if (!near(t, 1.3) && (mk ? i > 0 && i < n : !slides(t, 0.4))) kitAdd(this.W, mk ? 'hb_mk_pilaster' : K + 'pier', x, 0, z, ry); }
  }
  _slideGate(g) { const k = g.anim || 0, d = g.slide * g.w * k * k * (3 - 2 * k); if (g.axis === 'z') g.grp.position.z = g.z - d; else g.grp.position.x = g.x + d; }
  openGate(gate) {
    gate.opened = true; gate.col.off = true; this.open.add(gate.a); this.open.add(gate.b);
    if (this.gates.every((q) => q.opened)) achieve('ACH_ALL_GATES');
    this.g.audio.play('door_open', { pos: gate.grp.position, vol: 1, ref: 10 }); this.g.shake(0.15);
    gate.anim = 0; this.W.rebuildNav(); this.g.fields.clear();
    this.g.hud.message(ZONE_NAMES[gate.b].toUpperCase(), 'AREA OPENED', 1.6);
  }

  // ---------- barriers ----------
  _barriers() {
    const defs = this.L.barriers;
    for (const [x, z, nx, nz, zone, water] of defs) {
      const n = new THREE.Vector3(nx, 0, nz); const grp = new THREE.Group(); grp.position.set(x, 0, z); grp.rotation.y = Math.atan2(nx, nz); this.root.add(grp);
      if (!water) { const hole = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.9), this.M.void); hole.position.set(0, 1.05, -0.03); grp.add(hole); }
      const sk = hasProp('hb_sk_window'), shed = hasProp('hb_dk_window') || (sk && !water), wk = kitAdd(this.W, sk ? (water ? 'hb_sk_slip' : 'hb_sk_window') : shed ? 'hb_dk_window' : hasProp('hb_mk_window') ? 'hb_mk_window' : water ? 'hb_window_water' : 'hb_window', x, 0, z, grp.rotation.y);
      if (shed) this.W.addCollider(x - nx * 1.45, 1.45, z - nz * 1.45, nx ? 2.5 : 2.8, 2.9, nx ? 2.8 : 2.5, 'concrete');
      if (!wk) for (const sx of [-0.8, 0.8]) { const p = box(0.12, 2.1, 0.12, this.M.woodDark); p.position.set(sx, water ? 0.55 : 1.05, 0.02); if (water) p.scale.y = 0.55; grp.add(p); }
      if (!water && !wk) { const t = box(1.75, 0.14, 0.14, this.M.woodDark); t.position.set(0, 2.05, 0.02); grp.add(t); }
      const boards = [];
      for (let i = 0; i < 6; i++) {
        const b = (wk && kitBoard(this.W, i % 3)) || box(1.7, 0.16, 0.05, this.M.wood); const y = water ? 0.12 + i * 0.17 : 0.3 + i * 0.28; const rot = (Math.random() - 0.5) * 0.35;
        b.position.set(0, y, wk ? (water ? 0.12 : 0.1) + (i % 2) * 0.012 : 0.06); b.rotation.z = rot; grp.add(b); boards.push({ m: b, home: b.position.clone(), rot, on: true, t: 0 });
      }
      const inside = water ? new THREE.Vector3(x - nx * 0.9, -1.7, z - nz * 0.9) : new THREE.Vector3(x - nx * 0.8, 0, z - nz * 0.8);
      const outside = new THREE.Vector3(x + nx * 1.0, 0, z + nz * 1.0);
      const bar = { pos: new THREE.Vector3(x, 0, z), normal: n, zone, grp, boards, inside, outside, water, occupant: null,
        get boards_on() { return this.boards.filter((b) => b.on).length; } };
      Object.defineProperty(bar, 'boards', { get: () => boards.filter((b) => b.on).length });
      bar.list = boards;
      bar.tear = (z2) => { const b = boards.slice().reverse().find((q) => q.on); if (!b) return; b.on = false; b.t = 0; b.dir = -1; this.g.audio.play('board_tear', { pos: bar.pos, vol: 0.8, ref: 6, max: 4 }); this.g.fx.debris.spawn(bar.pos.clone().setY(b.home.y), new THREE.Vector3(-nx * 2, 1.5, -nz * 2), 1.2, 1.5); };
      bar.repair = () => { const b = boards.find((q) => !q.on); if (!b) return false; b.on = true; b.t = 0; b.dir = 1; this.g.audio.play('board_repair', { pos: bar.pos, vol: 0.9, ref: 6, max: 3 }); return true; };
      this.barriers.push(bar);
      this.interact.push({ pos: outside.clone().setY(1), r: 2.2, hold: true, barrier: bar, repeat: 0.85,
        prompt: () => (bar.boards < 6 ? 'rebuild the barrier' : null), cost: () => 0, use: () => { if (bar.repair()) this.g.mode.addPoints(10, 'repair'); } });
    }
  }
  rebuildAll() { for (const b of this.barriers) while (b.repair()); }

  // ---------- wall racks ----------
  _racks() {
    const defs = this.L.racks;
    for (const [id, x, z, ry] of defs) {
      const grp = new THREE.Group(); grp.position.set(x, 0, z); grp.rotation.y = ry; this.root.add(grp);
      const rk = kitAdd(this.W, 'hb_rack', x, 0, z, ry);
      if (!rk) { const board = box(1.9, 1.1, 0.06, this.M.woodDark); board.position.set(0, 1.5, 0); grp.add(board); }
      if (!rk) for (const sx of [-0.85, 0.85]) { const p = box(0.08, 2.2, 0.08, this.M.steel); p.position.set(sx, 1.1, -0.04); grp.add(p); }
      const w = worldWeaponModel(id); w.rotation.y = Math.PI / 2; w.position.set(0.15, 1.55, 0.1); grp.add(w);
      const sign = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.36), new THREE.MeshBasicMaterial({ map: label(WEAPONS[id].name, `${WEAPONS[id].cost} · AMMO ${Math.round(WEAPONS[id].cost / 2)}`, '#d8cfc4'), toneMapped: false })); sign.position.set(0, 0.85, 0.04); grp.add(sign);
      const pos = new THREE.Vector3(x, 1, z).add(new THREE.Vector3(Math.sin(ry), 0, Math.cos(ry)).multiplyScalar(0.8));
      this.interact.push({ pos, r: 2.0, personal: true, prompt: () => { const P = this.g.player; const s = P.slotOf(id); if (!s) return `buy ${WEAPONS[id].name}`; return `buy ${s.up ? 'upgraded ' : ''}ammo`; },
        cost: () => { const s = this.g.player.slotOf(id); return !s ? WEAPONS[id].cost : s.up ? 4500 : Math.round(WEAPONS[id].cost / 2); },
        use: () => { const P = this.g.player; const s = P.slotOf(id); if (!s) P.giveWeapon(id); else P.refillWeapon(id); this.g.audio.play('pickup_ammo', { bus: 'ui', vol: 1 }); } });
    }
  }

  // ---------- ammo crates: refill every carried gun's reserve (wonder weapons stay scarce) ----------
  _ammoChest() {
    const o = propClone('ammo_crate'); if (!o) return null;
    o.traverse((m) => { if (!m.isMesh) return; const n = m.material.name, M = m.material; m.castShadow = n === 'kiosk_surface'; m.receiveShadow = true;
      if (n === 'kiosk_surface') { if (!M.aoMap) selfLit(M, '#ffd9a0', 0.2); }
      else if (!M.userData.lit) { M.userData.lit = true; M.emissiveMap = M.map; M.emissive.set(n === 'kiosk_glow' ? '#ffb03a' : '#ffffff'); M.emissiveIntensity = n === 'kiosk_glow' ? 1.6 : 0.8; } });
    return o;
  }
  _ammo() {
    for (const [x, z, ry, y = 0] of this.L.ammo) { // y: crates that stand on a raised floor
      const grp = new THREE.Group(); grp.position.set(x, y, z); grp.rotation.y = ry; this.root.add(grp);
      // supply locker: gunmetal shell on rubber feet, white lid panel, amber light seams, chrome latches and grab bars
      const F = fut(), amber = neon('#ffb03a', 1.2);
      const chest = this._ammoChest(); // tools/blender/make_machines_v4.py -> ammo_crate.glb; the older lockers below are the fallback
      if (chest) grp.add(chest);
      else if (!kitAdd(this.W, 'hb_ammo', x, y, z, ry)) {
      for (const sx of [-0.5, 0.5]) put(grp, box(0.16, 0.06, 0.56, F.rubber), sx, 0.03, 0);
      put(grp, rbox(1.2, 0.56, 0.6, 0.05, F.hull), 0, 0.34, 0);
      put(grp, rbox(1.16, 0.1, 0.58, 0.035, F.panel), 0, 0.66, 0);
      put(grp, box(1.17, 0.018, 0.59, amber), 0, 0.605, 0);
      for (const sx of [-0.52, 0.52]) { put(grp, box(0.025, 0.4, 0.02, amber), sx, 0.32, 0.302); put(grp, box(0.08, 0.06, 0.03, F.chrome), sx * 0.75, 0.6, 0.31); put(grp, cyl(0.016, 0.24, F.chrome, 10), sx * 1.18, 0.4, 0, 0, 0, Math.PI / 2); }
      for (let i = 0; i < 3; i++) put(grp, rbox(0.07, 0.14, 0.04, 0.012, i === 1 ? amber : F.chrome), -0.08 + i * 0.08, 0.74, 0); // three rounds in a clip on the lid
      }
      if (!chest) { const sign = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.28), new THREE.MeshBasicMaterial({ map: label('AMMO', 'REFILLS EVERY GUN', '#ffb03a'), toneMapped: false })); sign.position.set(0, 0.34, 0.305); grp.add(sign); }
      this.W.addCollider(x, y + 0.35, z, Math.abs(Math.sin(ry)) > 0.5 ? 0.6 : 1.2, 0.7, Math.abs(Math.sin(ry)) > 0.5 ? 1.2 : 0.6, 'metal');
      const guns = () => this.g.player.inv.filter((id) => !WEAPONS[id].wonder && this.g.player.needsAmmo(id));
      this.interact.push({ pos: new THREE.Vector3(x + Math.sin(ry) * 0.9, y + 1, z + Math.cos(ry) * 0.9), r: 2.0, personal: true, prompt: () => (guns().length ? 'resupply ammo' : null),
        cost: () => 1000 + 1500 * guns().filter((id) => this.g.player.up.has(id)).length, // upgraded ammo costs what the wall racks charge
        use: () => { for (const id of guns()) this.g.player.refillWeapon(id); this.g.hud.weapon(this.g.player); this.g.audio.play('pickup_ammo', { bus: 'ui', vol: 1 }); } });
    }
  }

  // ---------- Salvage Crate ----------
  _crate() {
    this.crateSpots = this.L.crateSpots;
    const grp = new THREE.Group(); this.root.add(grp); this.crateGrp = grp;
    const glowMat = this.M.glowG.clone(); // own material: turns gold on a legendary pull, with the beam
    // Blender model (tools/blender/build_crate.py): riveted steel-framed plank trunk + hinged armoured lid; the old
    // code-built cache below stays as the fallback when the GLBs are missing
    const cb = propClone('crate_body'), cl = propClone('crate_lid'), v3 = propClone('crate_v3');
    let stenZ = 0.49;
    if (v3) {
      // v3 (tools/blender/make_crate_v3.py): barnacled sea chest, one baked material; its lid nodes (anim_lid__*) are
      // modelled about the hinge, so they move into the lid pivot and the open / roll / reveal code runs unchanged
      this.crateLid = new THREE.Group(); this.crateLid.position.set(0, 0.75, -0.475); grp.add(this.crateLid);
      const lid = [];
      v3.traverse((o) => {
        if (o.isMesh) { o.castShadow = o.receiveShadow = true; if (o.material.name === 'kiosk_glow') o.material = glowMat;
          else if (o.material.name === 'kiosk_surface' && !o.material.aoMap) { o.material.aoMap = o.material.metalnessMap; o.material.aoMapIntensity = 1; } }
        if (/^anim_lid__/.test(o.name)) lid.push(o);
      });
      for (const o of lid) { o.parent.remove(o); o.position.set(0, 0, 0); this.crateLid.add(o); }
      grp.add(v3); stenZ = 0.528;   // label sits on the chest's front nameboard
    } else if (cb && cl) {
      const vc = { vertexColors: true };
      const CM = { steel: pbr('metal_plate', 0.8, { ...vc, color: '#7a7c80', metalness: 0.7 }), rust: pbr('rusty_metal_02', 1.2, { ...vc, metalness: 0.5 }),
        wood: pbr('brown_planks_04', 1.4, vc), woodDark: pbr('brown_planks_04', 1.4, { ...vc, color: '#5a4a3c' }),
        brass: new THREE.MeshStandardMaterial({ ...vc, color: '#b08a3a', metalness: 0.85, roughness: 0.35 }),
        plate: new THREE.MeshStandardMaterial({ ...vc, color: '#1a1c1e', metalness: 0.5, roughness: 0.6 }), void: new THREE.MeshBasicMaterial({ color: '#050505' }), neon: glowMat };
      for (const o of [cb, cl]) o.traverse((m) => { if (!m.isMesh) return; const k = CM[m.material.name]; if (k) m.material = k; m.castShadow = m.receiveShadow = true; });
      grp.add(cb); this.crateLid = new THREE.Group(); this.crateLid.position.set(0, 0.75, -0.475); this.crateLid.add(cl); grp.add(this.crateLid);
    } else {
    // salvage cache: hover-skid base, gunmetal hull with white side panels, neon edge trims, chrome corner caps, hinged armoured lid
    const F = fut(), mint = neon('#5affc0', 1.6);
    put(grp, rbox(2.0, 0.1, 1.05, 0.03, F.rubber), 0, 0.05, 0);
    for (const sx of [-0.7, 0.7]) put(grp, box(0.3, 0.02, 0.9, mint), sx, 0.005, 0); // underglow pads
    put(grp, rbox(1.9, 0.66, 0.95, 0.06, F.hull), 0, 0.42, 0);
    for (const s of [-1, 1]) {
      put(grp, rbox(0.02, 0.4, 0.6, 0.02, F.panel), s * 0.951, 0.42, 0);
      for (const sz of [-1, 1]) put(grp, rbox(0.12, 0.7, 0.12, 0.03, F.chrome), s * 0.92, 0.42, sz * 0.455);
    }
    for (const y of [0.13, 0.71]) put(grp, box(1.92, 0.02, 0.97, mint), 0, y, 0);
    put(grp, rbox(1.5, 0.44, 0.02, 0.02, F.rubber), 0, 0.42, 0.476); // dark screen behind the sign
    this.crateLid = new THREE.Group(); this.crateLid.position.set(0, 0.75, -0.475); grp.add(this.crateLid);
    put(this.crateLid, rbox(1.94, 0.1, 0.99, 0.035, F.hull), 0, 0.05, 0.475);
    put(this.crateLid, rbox(1.2, 0.03, 0.6, 0.01, F.panel), 0, 0.11, 0.475);
    put(this.crateLid, box(1.0, 0.035, 0.035, mint), 0, 0.11, 0.475); put(this.crateLid, box(0.035, 0.035, 0.45, mint), 0, 0.11, 0.475);
    }
    const sten = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 0.38), new THREE.MeshBasicMaterial({ map: label('SALVAGE', '950', '#5affc0', 'rgba(0,0,0,0)'), transparent: true, toneMapped: false })); sten.position.set(0, 0.4, stenZ); grp.add(sten);
    this.crateGlow = new THREE.Mesh(new THREE.BoxGeometry(1.7, 0.05, 0.8), glowMat); this.crateGlow.position.y = 0.76; grp.add(this.crateGlow);
    if (v3) { this.crateGlow.position.y = 0.735; this.crateGlow.scale.set(1.08, 0.4, 1.12); }   // sea chest: a glowing floor just under the rim, seen when the lid opens // own materials: they turn gold on a legendary pull
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.9, 60, 16, 1, true), this.M.beam.clone()); beam.position.y = v3 ? 31.4 : 30; grp.add(beam); this.crateBeam = beam;   // sea chest: the beam starts above the lid so it never hides the chest
    this.crateCol = { glow: this.crateGlow.material.emissive ? this.crateGlow.material.emissive.clone() : null, beam: this.crateBeam.material.color.clone() };
    this.crateModels = {}; for (const id of new Set(CRATE_POOL)) { const m = worldWeaponModel(id); m.visible = false; m.rotation.y = Math.PI / 2; m.position.y = 1.05; grp.add(m); this.crateModels[id] = m; }
    const anchor = new THREE.Group(); const ac = new THREE.MeshStandardMaterial({ color: '#4a4a46', metalness: 0.8, roughness: 0.5 });
    const shank = box(0.12, 1.1, 0.12, ac); shank.position.y = 0.55; anchor.add(shank); const arms = new THREE.Mesh(new THREE.TorusGeometry(0.45, 0.06, 8, 16, Math.PI), ac); arms.rotation.z = Math.PI; anchor.add(arms); const ring = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.04, 8, 12), ac); ring.position.y = 1.18; anchor.add(ring);
    anchor.visible = false; anchor.position.y = 1; grp.add(anchor); this.crateAnchor = anchor;
    this.crate = { spot: 0, state: 'idle', t: 0, uses: 0, moveAt: 4 + Math.floor(Math.random() * 6), weapon: null };
    this._placeCrate(0);
    this.crateIx = { pos: new THREE.Vector3(), r: 2.0,
      prompt: () => { const c = this.crate; if (c.state === 'idle') return 'open the Salvage Crate'; if (c.state === 'offer' && this._mine(c.owner)) return `take ${WEAPONS[c.weapon].name}${this._swapHint(c.weapon)}${this._timeHint(9 - c.t)}`; return null; },
      cost: () => (this.crate.state === 'idle' ? 950 : 0),
      personal: () => this.crate.state === 'offer',   // taking the gun is the opener's own business; opening is shared
      payload: () => (this.crate.state === 'idle' ? this._crateRoll() : null),
      use: (d) => { const c = this.crate; if (c.state === 'idle') this._openCrate(d); else if (c.state === 'offer' && this._mine(c.owner)) { const P = this.g.player; if (WEAPONS[c.weapon].tactical) { P.sirens = 3; this.g.audio.play('pickup_ammo', { bus: 'ui', vol: 1 }); this.g.hud.weapon(P); this.g.hud.message('SIREN CANS', `${this.g.input.lastDevice === 'pad' ? 'D-pad ↓' : 'Press T'} to throw — the Drowned can't resist`, 2.4); } else { P.giveWeapon(c.weapon); if (WEAPONS[c.weapon].joke) { this.g.hud.message('A FISH', 'It does nothing. Nothing at all.', 2.4); this.g.keeper.say('fishget', null, true); } } this._closeCrate(); if (this.g.net) this.g.net.crateTaken(); } } };
    this.crateIx.pos.copy(grp.position).setY(1); this.interact.push(this.crateIx);
  }
  _placeCrate(i) { const [x, z, ry] = this.crateSpots[i]; this.crateGrp.position.set(x, 0, z); this.crateGrp.rotation.y = ry; this.crate.spot = i; if (this.crateIx) this.crateIx.pos.set(x, 1, z); const c = this.W.colliders.find((q) => q.crate); if (c) c.off = true; const nc = this.W.addCollider(x, 0.4, z, ry ? 1.0 : 2.0, 0.8, ry ? 2.0 : 1.0, 'wood'); nc.crate = true; nc.fence = true; }
  // the opener's roll: the gun (never one they carry), whether the crate sinks, and where it resurfaces
  _crateRoll() {
    const c = this.crate, mv = c.uses + 1 >= c.moveAt && Math.random() < 0.55; const prev = c.moving; c.moving = mv; const w = this._rollWeapon(); c.moving = prev;
    let n; do { n = Math.floor(Math.random() * this.crateSpots.length); } while (n === c.spot && this.crateSpots.length > 1);
    return { w, mv: mv ? 1 : 0, n, by: this.g.net ? this.g.net.pid : 0 };
  }
  _mine(owner) { return !this.g.net || owner === undefined || owner === this.g.net.pid; }
  _openCrate(d) {
    d = d && d.w ? d : { ...this._crateRoll(), ...(d || {}) };
    const c = this.crate; c.state = 'spin'; c.t = 0; c.uses++; this.g.audio.play('crate_jingle', { pos: this.crateGrp.position, vol: 1, ref: 10 });
    c.moving = !!d.mv; c.weapon = d.w; c.next = d.n; c.owner = d.by;
  }
  // pity: after 8 pulls without a wonder weapon the next one is guaranteed (a sinking crate doesn't count as a pull)
  _rollWeapon() {
    const P = this.g.player, c = this.crate; const pool = CRATE_POOL.filter((id) => !P.slotOf(id) && !(WEAPONS[id].tactical && P.sirens > 0)); // Siren Cans live outside the gun slots
    const wonders = pool.filter((id) => WEAPONS[id].wonder);
    const id = (c.dry || 0) >= 8 && wonders.length ? wonders[Math.floor(Math.random() * wonders.length)] : pool[Math.floor(Math.random() * pool.length)] || 'smg';
    if (!c.moving) c.dry = WEAPONS[id].wonder ? 0 : (c.dry || 0) + 1; return id;
  }
  _crateTint(gold) {
    const G = this.crateGlow.material, B = this.crateBeam.material, C = this.crateCol;
    if (G.emissive && C.glow) G.emissive.copy(gold ? new THREE.Color('#ffb21a') : C.glow); B.color.copy(gold ? new THREE.Color('#ffc23a') : C.beam);
  }
  _closeCrate() { const c = this.crate; c.state = 'idle'; c.t = 0; for (const k in this.crateModels) this.crateModels[k].visible = false; this.crateLid.rotation.x = 0; this._crateTint(false); }
  _crateUpdate(dt) {
    const c = this.crate; c.t += dt; this.crateBeam.material.opacity = 0.1 + Math.sin(performance.now() * 0.002) * 0.03;
    if (c.state === 'spin') {
      this.crateLid.rotation.x = -Math.min(1, c.t * 3) * 1.9;
      const k = Math.min(1, c.t / 4.2); const show = Object.keys(this.crateModels); const cur = show[Math.floor(c.t * (14 - k * 11)) % show.length];
      for (const id in this.crateModels) { const m = this.crateModels[id]; m.visible = id === cur; m.position.y = 1.05 + k * 0.5; }
      if (c.t >= 4.2) {
        if (c.moving) { c.state = 'leaving'; c.t = 0; for (const id in this.crateModels) this.crateModels[id].visible = false; this.crateAnchor.visible = true; this.g.audio.play('crate_move', { pos: this.crateGrp.position, vol: 1, ref: 15 }); }
        else {
          c.state = 'offer'; c.t = 0; for (const id in this.crateModels) this.crateModels[id].visible = id === c.weapon; this.g.audio.play('pickup_ammo', { pos: this.crateGrp.position, vol: 0.8 });
          if (WEAPONS[c.weapon].wonder) { // legendary pull: the crate burns gold, a fanfare and a callout
            this._crateTint(true); this.g.fx.flash(this.crateGrp.position.clone().setY(2), 14, 12, 0.5, '#ffc23a');
            this.g.audio.play('crate_jingle', { pos: this.crateGrp.position, vol: 1, ref: 14, rate: 1.5 }); if (this._mine(c.owner)) { this.g.hud.message('LEGENDARY', WEAPONS[c.weapon].name, 2.0); achieve('ACH_CRATE_LEGENDARY'); }
          }
        }
      }
    } else if (c.state === 'offer') {
      const m = this.crateModels[c.weapon]; m.position.y = 1.55 - Math.max(0, c.t - 6) / 3 * 0.8; m.rotation.y = Math.PI / 2 + Math.sin(c.t * 2) * 0.2;
      if (c.t > 9) this._closeCrate();
    } else if (c.state === 'leaving') {
      this.crateAnchor.position.y = 1 + c.t * 1.2; this.crateAnchor.rotation.y = c.t * 3;
      if (c.t > 2.5) { this.crateGrp.position.y = -(c.t - 2.5) * 2; }
      if (c.t > 4) {
        this.crateAnchor.visible = false; this.crateAnchor.position.y = 1; this.crateGrp.position.y = 0; this._closeCrate();
        let n = c.next; if (n === undefined || n === c.spot) do { n = Math.floor(Math.random() * this.crateSpots.length); } while (n === c.spot);
        this._placeCrate(n); c.uses = 0; c.moveAt = 4 + Math.floor(Math.random() * 6); if (this._mine(c.owner)) this.g.mode.addPoints(950, 'refund', this.g.player);
        this.g.hud.message('THE CRATE SANK', `It resurfaced in ${ZONE_NAMES[zoneAt(this.crateSpots[n][0], this.crateSpots[n][1])]}`, 2.4);
      }
    }
  }

  // ---------- stim kiosks (perks) ----------
  // the v2 model, recoloured for one perk: cabinet paint tinted, every neon/vial/emitter part shares the perk glow
  // (powered on/off by the same k.glass / k.signM / k.bodyM switches as before), the perk label on the lightbox
  _kioskModel(grp, p, col, id) {
    // v3: this perk's own machine (tools/blender/make_perk_machines.py -> perk_<id>.glb): one baked material for the
    // body, perk glow on its vials / neon, the label on its sign face, and moving parts (anim_spin_* / anim_bob_*)
    const own = propClone('perk_' + id);
    if (own) {
      const glass = new THREE.MeshStandardMaterial({ color: col.clone().multiplyScalar(0.1), emissive: col, emissiveIntensity: 0, roughness: 0.12, metalness: 0.2 });
      let tex = null; own.traverse((o) => { if (o.isMesh && o.material.map) { if (o.material.name === 'kiosk_sign') tex = o.material.map; else if (o.material.name === 'kiosk_glow') glass.emissiveMap = o.material.map; } }); // v4: painted marquee and bottle art
      if (!tex) { tex = label(p.name, p.desc, p.color); tex.flipY = false; }   // glTF UVs
      const signM = new THREE.MeshStandardMaterial({ map: tex, emissiveMap: tex, emissive: '#ffffff', emissiveIntensity: 0, roughness: 0.45 });
      let lit = null; // the cabinet shows its own paint under its lamps once powered
      const anim = [], AX = { x: 'x', y: 'z', z: 'y' };   // Blender axis in the node name -> three axis
      own.traverse((o) => {
        const m = /^anim_(spin|bob)_([xyz])_(\d+)(?:_(\d+))?__/.exec(o.name);
        if (m) anim.push({ o, kind: m[1], ax: AX[m[2]], a: +m[3] / 100, f: +(m[4] || 0) / 100, home: o.position.clone(), t: 0 });
        if (!o.isMesh) return; const n = o.material.name;
        if (n === 'kiosk_glow') o.material = glass;
        else if (n === 'kiosk_sign') o.material = signM;
        else if (n === 'kiosk_surface') { // ORM: R = baked AO
          if (!lit) lit = selfLit(o.material.clone(), '#fff1dc', 0);
          o.material = lit;
        }
      });
      grp.add(own);
      return { glass, signM, bodyM: lit || new THREE.MeshStandardMaterial(), anim, glow: lit ? 0.3 : 0.12 };
    }
    const s = propClone('perk_kiosk'); if (!s) return null;
    const glass = new THREE.MeshStandardMaterial({ color: '#0a0a0a', emissive: col, emissiveIntensity: 0, roughness: 0.1, metalness: 0.3 });
    const signM = new THREE.MeshStandardMaterial({ map: label(p.name, p.desc, p.color), emissive: '#ffffff', emissiveIntensity: 0 }); signM.emissiveMap = signM.map;
    let bodyM = null;
    s.traverse((o) => {
      if (!o.isMesh) return; const n = o.material.name; o.castShadow = o.receiveShadow = true;
      if (n === 'kiosk_body') { if (!bodyM) { bodyM = o.material.clone(); bodyM.color.copy(col).multiplyScalar(0.5); } o.material = bodyM; }
      else if (n === 'kiosk_glow') o.material = glass;
      else if (n === 'kiosk_sign') o.visible = false;   // replaced by a flat label plane with proper UVs
    });
    grp.add(s); put(grp, new THREE.Mesh(new THREE.PlaneGeometry(1.06, 0.33), signM), 0, 2.32, 0.443);
    return { glass, signM, bodyM: bodyM || new THREE.MeshStandardMaterial() };
  }
  _kiosks() {
    const defs = this.L.kiosks;
    for (const [id, x, z, ry] of defs) {
      const p = PERKS[id]; const col = new THREE.Color(p.color);
      const grp = new THREE.Group(); grp.position.set(x, 0, z); grp.rotation.y = ry; this.root.add(grp);
      // v2: the Blender-built machine (tools/blender/make_perk_kiosk.py -> perk_kiosk.glb) when it loaded;
      // otherwise the original code-built machine below (also the rollback: delete the .glb to get it back)
      const km = this._kioskModel(grp, p, col, id); let bodyM, glass, signM;
      if (km) ({ bodyM, glass, signM } = km);
      else {
      // vending-machine shrine: lacquered cabinet, lightbox crown, backlit bottle rack behind glass, glowing corner trims
      bodyM = new THREE.MeshStandardMaterial({ color: col.clone().multiplyScalar(0.5), metalness: 0.55, roughness: 0.32 });
      const trimM = this.M.chrome || (this.M.chrome = new THREE.MeshStandardMaterial({ color: '#c8ccd0', metalness: 1, roughness: 0.18 }));
      const darkM = this.M.cabinet || (this.M.cabinet = new THREE.MeshStandardMaterial({ color: '#141416', metalness: 0.5, roughness: 0.6 }));
      glass = new THREE.MeshStandardMaterial({ color: '#0a0a0a', emissive: col, emissiveIntensity: 0, roughness: 0.1, metalness: 0.3 });
      put(grp, box(1.2, 0.12, 0.9, darkM), 0, 0.06, 0);
      put(grp, rbox(1.1, 2.0, 0.8, 0.06, bodyM), 0, 1.12, 0);
      put(grp, rbox(1.16, 0.4, 0.86, 0.05, darkM), 0, 2.32, 0);
      for (const sx of [-0.56, 0.56]) { put(grp, box(0.035, 1.9, 0.035, glass), sx, 1.15, 0.405); for (let i = 0; i < 6; i++) put(grp, box(0.02, 0.035, 0.5, darkM), sx * 0.995, 0.55 + i * 0.08, 0); }
      // bottle window: dark interior, three shelves of glowing vials, chrome frame, a reflective pane
      put(grp, box(0.84, 0.98, 0.02, darkM), 0, 1.32, 0.395);
      for (let s = 0; s < 3; s++) {
        const y = 0.98 + s * 0.3; put(grp, box(0.8, 0.02, 0.12, trimM), 0, y, 0.43);
        for (let i = 0; i < 4; i++) { put(grp, cyl(0.032, 0.17, glass, 10), -0.27 + i * 0.18, y + 0.095, 0.43); put(grp, cyl(0.018, 0.04, trimM, 8), -0.27 + i * 0.18, y + 0.2, 0.43); }
      }
      for (const [w, h, x, y] of [[0.9, 0.04, 0, 1.83], [0.9, 0.04, 0, 0.81], [0.04, 1.06, -0.45, 1.32], [0.04, 1.06, 0.45, 1.32]]) put(grp, box(w, h, 0.05, trimM), x, y, 0.42);
      const pane = new THREE.Mesh(new THREE.PlaneGeometry(0.86, 1.0), this.M.pane || (this.M.pane = new THREE.MeshStandardMaterial({ color: '#8090a0', transparent: true, opacity: 0.18, roughness: 0.04, metalness: 0.9, depthWrite: false })));
      put(grp, pane, 0, 1.32, 0.46);
      signM = new THREE.MeshStandardMaterial({ map: label(p.name, p.desc, p.color), emissive: '#ffffff', emissiveMap: null, emissiveIntensity: 0 }); signM.emissiveMap = signM.map;
      put(grp, new THREE.Mesh(new THREE.PlaneGeometry(1.06, 0.33), signM), 0, 2.32, 0.436);
      // crown beacon, dispenser tray and coin slot
      // holo crown: a chrome emitter puck projecting a perk-coloured ring and a spinning-top crystal
      put(grp, cyl(0.16, 0.05, trimM, 20), 0, 2.545, 0); put(grp, cyl(0.1, 0.012, glass, 20), 0, 2.575, 0);
      put(grp, new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.012, 8, 32), glass), 0, 2.78, 0, Math.PI / 2);
      put(grp, new THREE.Mesh(new THREE.OctahedronGeometry(0.07), glass), 0, 2.78, 0).scale.y = 1.5;
      // swept side fins with a neon leading edge, and a light strip around the plinth
      for (const sx of [-1, 1]) { put(grp, box(0.04, 1.7, 0.22, darkM), sx * 0.6, 1.25, -0.22); put(grp, box(0.045, 1.7, 0.02, glass), sx * 0.6, 1.25, -0.11); }
      put(grp, box(1.21, 0.02, 0.91, glass), 0, 0.125, 0);
      put(grp, box(0.56, 0.2, 0.08, trimM), 0, 0.46, 0.41); put(grp, box(0.5, 0.14, 0.04, this.M.void), 0, 0.46, 0.43);
      put(grp, box(0.16, 0.26, 0.03, trimM), 0.36, 0.62, 0.41); put(grp, box(0.03, 0.08, 0.035, glass), 0.36, 0.66, 0.415);
      }
      this.W.addCollider(x, 1.05, z, Math.abs(Math.sin(ry)) > 0.5 ? 0.8 : 1.1, 2.1, Math.abs(Math.sin(ry)) > 0.5 ? 1.1 : 0.8, 'metal');
      if (!bodyM.emissiveMap) bodyM.emissive = col; bodyM.emissiveIntensity = 0; // faint backlit cabinet once powered, so it reads at night
      const k = { id, glass, signM, grp, bodyM, glow: (km && km.glow) || 0.12, anim: (km && km.anim) || [] }; this.kiosks.push(k);
      const pos = new THREE.Vector3(x, 1, z).add(new THREE.Vector3(Math.sin(ry), 0, Math.cos(ry)).multiplyScalar(1.0));
      this.interact.push({ pos, r: 1.9, needPower: true, personal: true, prompt: () => (this.g.player.perks.has(id) ? null : `inject ${p.name} — ${p.desc}`), cost: () => p.cost, use: () => this.g.player.addPerk(id) });
    }
  }
  // ---------- Reforge Press ----------
  _press() {
    const [x, z] = this.L.press; const grp = new THREE.Group(); grp.position.set(x, 0, z); this.root.add(grp); this.pressGrp = grp;
    // hydraulic forge: hazard-banded plinth, anvil bed, twin chrome pistons, riveted crown, hoses, warning lamps
    const steel = this.M.steel, iron = new THREE.MeshStandardMaterial({ color: '#1c1d1f', metalness: 0.8, roughness: 0.35 });
    const chrome = this.M.chrome || (this.M.chrome = new THREE.MeshStandardMaterial({ color: '#c8ccd0', metalness: 1, roughness: 0.18 }));
    const rust = new THREE.MeshStandardMaterial({ color: '#7a3a1a', metalness: 0.6, roughness: 0.4 });
    const hose = new THREE.MeshStandardMaterial({ color: '#141210', roughness: 0.7 });
    this.pressLamp = new THREE.MeshStandardMaterial({ color: '#301000', emissive: '#ff7a1a', emissiveIntensity: 0 });
    const glowMat = new THREE.MeshStandardMaterial({ color: '#100', emissive: '#3fe8e0', emissiveIntensity: 0 }); // pulses while working
    this.pressHead = new THREE.Group(); this.pressHead.position.y = 2.6; grp.add(this.pressHead);
    // Blender model (tools/blender/build_press.py): cast forging press + moving die head; the code-built press below is the fallback
    const pb = propClone('press_body'), ph = propClone('press_head');
    if (pb && ph) {
      const vc = { vertexColors: true }, haz = hazard(); haz.wrapS = haz.wrapT = THREE.RepeatWrapping;
      const PM = { iron: pbr('rusty_metal_02', 1.2, { ...vc, color: '#4a4c50', metalness: 0.7 }), paint: pbr('metal_plate', 1.2, { ...vc, color: '#4c5a5a', metalness: 0.55 }),
        steel: pbr('metal_plate', 0.8, { ...vc, color: '#8a8e92', metalness: 0.75 }), chrome, rust: pbr('rusty_metal_02', 1.2, { ...vc, metalness: 0.55 }),
        hazard: new THREE.MeshStandardMaterial({ ...vc, map: haz, roughness: 0.6 }), hose: new THREE.MeshStandardMaterial({ ...vc, color: '#141210', roughness: 0.7 }),
        brass: new THREE.MeshStandardMaterial({ ...vc, color: '#b08a3a', metalness: 0.85, roughness: 0.35 }), concrete: pbr('concrete_wall_001', 2, vc),
        face: new THREE.MeshStandardMaterial({ color: '#e8e2d0', roughness: 0.5 }), void: new THREE.MeshBasicMaterial({ color: '#050505' }), lamp: this.pressLamp, glow: glowMat };
      for (const o of [pb, ph]) o.traverse((m) => { if (!m.isMesh) return; const k = PM[m.material.name]; if (k) m.material = k; m.castShadow = m.receiveShadow = true; });
      grp.add(pb); this.pressHead.add(ph);
    } else {
    put(grp, box(2.6, 0.22, 1.7, iron), 0, 0.11, 0);
    put(grp, rbox(2.2, 0.62, 1.4, 0.05, steel), 0, 0.53, 0);
    put(grp, box(2.22, 0.12, 1.42, new THREE.MeshStandardMaterial({ map: hazard(), roughness: 0.6 })), 0, 0.68, 0);
    put(grp, rbox(1.7, 0.12, 0.96, 0.03, iron), 0, 0.88, 0);
    for (const sx of [-0.95, 0.95]) {
      put(grp, cyl(0.17, 1.0, steel), sx, 1.4, 0); put(grp, cyl(0.1, 1.9, chrome), sx, 2.3, 0);
      for (const y of [0.92, 1.9, 3.08]) put(grp, cyl(0.21, 0.08, iron), sx, y, 0);
    }
    put(grp, rbox(2.5, 0.48, 1.1, 0.05, steel), 0, 3.35, 0); put(grp, box(2.52, 0.08, 1.12, rust), 0, 3.12, 0);
    for (let i = 0; i < 9; i++) put(grp, cyl(0.025, 0.03, chrome, 8), -1.1 + i * 0.275, 3.5, 0.555, Math.PI / 2);
    put(grp, cyl(0.28, 0.8, steel), 0, 3.95, 0); put(grp, cyl(0.31, 0.06, iron), 0, 4.36, 0); put(grp, cyl(0.24, 0.5, iron), 0, 2.9, 0);
    for (const sx of [-1.12, 1.12]) { put(grp, cyl(0.06, 0.12, iron, 10), sx, 3.65, 0.3); put(grp, new THREE.Mesh(new THREE.SphereGeometry(0.075, 12, 8), this.pressLamp), sx, 3.75, 0.3); }
    for (const [sx, sz] of [[-1, 0.4], [-1, -0.4], [1, 0.4], [1, -0.4]]) {
      const c = new THREE.CatmullRomCurve3([new THREE.Vector3(sx * 1.2, 3.2, sz), new THREE.Vector3(sx * 1.42, 2.2, sz * 1.1), new THREE.Vector3(sx * 1.32, 1.1, sz), new THREE.Vector3(sx * 1.12, 0.62, sz * 0.9)]);
      const t = new THREE.Mesh(new THREE.TubeGeometry(c, 20, 0.04, 8), hose); t.castShadow = true; grp.add(t);
    }
    put(grp, box(0.32, 0.4, 0.22, steel), 1.32, 1.05, 0.5); put(grp, cyl(0.04, 0.03, this.pressLamp, 10), 1.27, 1.12, 0.62, Math.PI / 2); put(grp, cyl(0.04, 0.03, this.pressLamp, 10), 1.37, 0.98, 0.62, Math.PI / 2);
    // moving die: rust head, glowing striking edge, chrome ram that slides inside the crown housing
    put(this.pressHead, rbox(1.6, 0.35, 0.9, 0.04, rust), 0, 0, 0); put(this.pressHead, new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.04, 0.8), glowMat), 0, -0.19, 0); put(this.pressHead, cyl(0.17, 1.6, chrome), 0, 0.95, 0);
    }
    this.pressGlow = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.04, 0.8), glowMat); this.pressGlow.position.y = 0.955; grp.add(this.pressGlow);
    // one teal work light under the crown (no shadows): lights the machine itself once powered
    this.pressLight = new THREE.PointLight('#5af0e8', 0, 7, 1.6); this.pressLight.position.set(0, 2.2, 1.0); grp.add(this.pressLight);
    const sign = new THREE.Mesh(new THREE.PlaneGeometry(1.9, 0.42), new THREE.MeshBasicMaterial({ map: label('REFORGE PRESS', '5000 REFORGE · 2500 RE-CHARGE', '#3fe8e0'), toneMapped: false })); sign.position.set(0, 3.35, 0.56); grp.add(sign);
    this.W.addCollider(x, 1.6, z, 2.9, 3.4, 1.7, 'metal');
    this.press = { state: 'idle', t: 0, weapon: null };
    this.interact.push({ pos: new THREE.Vector3(x, 1, z + 1.4), r: 2.0, needPower: true, personal: true,   // co-op: each player's own press
      // a plain gun is reforged (5000) and gets a random Tide Charge; a reforged one can be re-charged (2500) for a different charge
      prompt: () => { const pr = this.press; const P = this.g.player; if (pr.state === 'ready') return `take ${weaponStats(pr.weapon, true).name} · ${CHARGES[pr.charge].name}${this._swapHint(pr.weapon)}${this._pressAutoOk() ? this._timeHint(12 - pr.t) : ''}`; if (pr.state !== 'idle') return null; const s = P.slot; if (!s || WEAPONS[s.id].tactical || WEAPONS[s.id].joke) return null; return s.up ? `re-charge ${weaponStats(s.id, true).name}` : `reforge ${WEAPONS[s.id].name}`; },
      cost: () => (this.press.state === 'idle' ? (this.g.player.slot && this.g.player.slot.up ? 2500 : 5000) : 0),
      use: () => { const pr = this.press, P = this.g.player; if (pr.state === 'idle') { pr.weapon = P.slot.id; const old = P.charges[pr.weapon]; pr.charge = rollCharge(old); P.removeWeapon(pr.weapon); pr.state = 'work'; pr.t = 0; this.g.audio.play('press', { pos: this.pressGrp.position, vol: 1, ref: 10 }); const m = worldWeaponModel(pr.weapon); m.rotation.y = Math.PI / 2; m.position.y = 1.0; grp.add(m); pr.model = m; } else if (pr.state === 'ready') this._pressGive(false); } });
  }
  _pressGive(auto) {
    const pr = this.press, P = this.g.player; P.giveWeapon(pr.weapon, true, auto); P.charges[pr.weapon] = pr.charge; this.g.hud.weapon(P); this.pressGrp.remove(pr.model); pr.state = 'idle'; achieve('ACH_REFORGE');
    const C = CHARGES[pr.charge]; this.g.hud.message(auto ? 'WEAPON RETURNED' : `${C.name} CHARGE`, auto ? `Collected from the press · ${C.name}` : C.desc, 2.0);
  }
  // Prompt hints: which held weapon a pickup replaces, and how long an offer stays up.
  _swapHint(id) { const P = this.g.player; if (WEAPONS[id].tactical || P.inv.includes(id) || P.inv.length < P.maxSlots() || !P.cur) return ''; return ` <span class="swap">swaps ${WEAPONS[P.cur].name}</span>`; }
  _timeHint(left) { return ` <span class="tleft${left < 3 ? ' low' : ''}">${Math.max(0, Math.ceil(left))}s</span>`; }
  // Auto-return only when it would not silently overwrite a gun the player bought meanwhile.
  _pressAutoOk() { const P = this.g.player, id = this.press.weapon; return P.inv.includes(id) || P.inv.length < P.maxSlots(); }
  _pressUpdate(dt) {
    const pr = this.press; pr.t += dt;
    this.pressLamp.emissiveIntensity = pr.state === 'work' ? (Math.sin(pr.t * 14) > 0 ? 4 : 0.2) : this.power ? 0.8 : 0;
    if (pr.state === 'work') { const k = pr.t / 3.2; this.pressHead.position.y = 2.6 - Math.abs(Math.sin(k * Math.PI * 3)) * 1.4; this.pressGlow.material.emissiveIntensity = 1 + Math.sin(pr.t * 20) * 0.5; if (Math.random() < 0.3) this.g.fx.add.spawn(this.pressGrp.position.x + (Math.random() - 0.5), 1.1, this.pressGrp.position.z + (Math.random() - 0.5) * 0.5, (Math.random() - 0.5) * 3, 2 + Math.random() * 2, (Math.random() - 0.5) * 3, 0.4, 0.05, 0.4, 0.95, 0.9, 1, { grav: 10 });
      if (k >= 1) { pr.state = 'ready'; pr.t = 0; this.pressHead.position.y = 2.6; this.g.audio.play('pickup_armor', { pos: this.pressGrp.position, vol: 1 }); pr.model.traverse((o) => { if (o.isMesh && o.material && o.material.color && o.material.metalness > 0.5) o.material = this._camo || (this._camo = new THREE.MeshStandardMaterial({ color: '#1b2a30', emissive: '#3fe8e0', emissiveIntensity: 0.4, metalness: 0.7, roughness: 0.3 })); }); } }
    else if (pr.state === 'ready') { pr.model.position.y = 1.15 + Math.sin(pr.t * 3) * 0.05; this.pressGlow.material.emissiveIntensity = 0.6; if (pr.t > 12 && this._pressAutoOk()) this._pressGive(true); }
    else if (this.power) this.pressGlow.material.emissiveIntensity = 0.25;
  }
  // ---------- power ----------
  _powerSwitch() {
    const [x, z, ry] = this.L.power; const grp = new THREE.Group(); grp.position.set(x, 0, z); grp.rotation.y = ry; this.root.add(grp);
    const cab = box(1.4, 2.0, 0.5, new THREE.MeshStandardMaterial({ color: '#5a3a2a', metalness: 0.5, roughness: 0.6 })); cab.position.y = 1.2; if (!kitAdd(this.W, 'hb_breaker', x, 0, z, ry)) grp.add(cab);
    this.lever = new THREE.Group(); this.lever.position.set(0, 1.3, 0.3); grp.add(this.lever); const h = box(0.08, 0.7, 0.08, this.M.steel); h.position.y = 0.35; this.lever.add(h); const k = box(0.2, 0.12, 0.12, this.M.stripe); k.position.y = 0.7; this.lever.add(k); this.lever.rotation.x = 0.8;
    const sign = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 0.4), new THREE.MeshBasicMaterial({ map: label('MAIN POWER', 'yard breaker', '#ffb04a'), toneMapped: false })); sign.position.set(0, 2.4, 0.26); grp.add(sign);
    this.interact.push({ pos: new THREE.Vector3(x + Math.sin(ry), 1, z + Math.cos(ry)), r: 2.0, prompt: () => (this.power ? null : 'restore main power'), cost: () => 0, use: () => this.turnOnPower() });
  }
  turnOnPower() {
    this.power = true; this.lever.rotation.x = -0.8; this.g.audio.play('power_on', { bus: 'ui', vol: 1 }); this.g.shake(0.3);
    if (this.W.lampMat) this.W.lampMat.emissiveIntensity = 1.1;
    for (const k of this.kiosks) { k.glass.emissiveIntensity = 0.9; k.signM.emissiveIntensity = 0.8; k.bodyM.emissiveIntensity = k.glow; }
    this.pressLight.intensity = 6;
    this.g.hud.message('POWER RESTORED', 'Kiosks, press, traps and beacons are online', 2.6); this.g.mode.questUpdate();
  }
  // ---------- traps ----------
  _traps() {
    // crane swing (Crane Plaza)
    this.crane = { state: 'idle', t: 0, cd: 0, hitCD: 0 };
    if (this.L.crane) {
      const [cx, cz] = this.L.crane.panel;
      this.interact.push({ pos: new THREE.Vector3(cx, 1, cz), r: 2.0, needPower: true, prompt: () => (this.crane.state === 'idle' && this.crane.cd <= 0 ? 'swing the crane container' : null), cost: () => 1000,
        use: () => { this.crane.state = 'active'; this.crane.t = 0; this.g.audio.play('crane', { pos: new THREE.Vector3(0, 10, 2), vol: 1, ref: 20 }); } });
      if (!kitAdd(this.W, 'hb_panel', cx + 0.5, 0, cz, -Math.PI / 2)) { const panel = box(0.5, 0.8, 0.2, this.M.stripe); panel.position.set(cx + 0.5, 1.3, cz); this.root.add(panel); }
    }
    // electrified gate
    const EL = this.L.elec; this.elec = { state: 'idle', t: 0, cd: 0, x: EL.x, z: EL.z, half: EL.half };
    for (const sx of [-EL.half, EL.half]) { const p = box(0.25, 2.6, 0.25, this.M.steel); p.position.set(EL.x + sx, 1.3, EL.z); if (!kitAdd(this.W, 'hb_coilpost', EL.x + sx, 0, EL.z, 0)) this.root.add(p); const c = new THREE.Mesh(new THREE.SphereGeometry(0.16, 10, 8), this.M.glowG); c.position.set(EL.x + sx, 2.7, EL.z); this.root.add(c); }
    const arcGeo = new THREE.BufferGeometry(); arcGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(3 * 2 * 24 * 3), 3));
    this.arcs = new THREE.LineSegments(arcGeo, new THREE.LineBasicMaterial({ color: '#9ff8ff', transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending })); this.arcs.visible = false; this.arcs.frustumCulled = false; this.root.add(this.arcs);
    const ep = box(0.5, 0.8, 0.2, this.M.stripe); ep.position.set(EL.panel[0], 1.3, EL.panel[1]); if (!kitAdd(this.W, 'hb_panel', EL.panel[0], 0, EL.panel[1], 0)) this.root.add(ep);
    this.interact.push({ pos: new THREE.Vector3(EL.panel[0], 1, EL.panel[1] + 0.8), r: 2.0, needPower: true, prompt: () => (this.elec.state === 'idle' && this.elec.cd <= 0 ? EL.label : null), cost: () => 1000,
      use: () => { this.elec.state = 'active'; this.elec.t = 0; this.g.audio.play('elec', { pos: new THREE.Vector3(EL.x, 1, EL.z), vol: 1, ref: 12 }); } });
  }
  _trapUpdate(dt) {
    const g = this.g, P = g.player, Cr = this.crane, piv = this.L.crane ? this.W.cranePivot : null; Cr.cd -= dt; Cr.hitCD -= dt;
    if (piv) {
      if (Cr.state === 'active') {
        Cr.t += dt; const lower = Math.min(1, Cr.t / 1.5) * (Cr.t > 18 ? Math.max(0, 1 - (Cr.t - 18) / 1.5) : 1);
        this.W.craneBox.position.y = -10.4 - lower * 6.8; for (const c of this.W.craneCables) { c.scale.y = 10 + lower * 6.8; c.position.y = -c.scale.y / 2; }
        piv.rotation.x = Math.sin(Math.max(0, Cr.t - 1.2) * 1.5) * 0.7 * lower;
        if (lower > 0.6) {
          const box3 = this.W.craneBox; const loc = new THREE.Vector3();
          for (const b of g.bots) { if (!b.alive) continue; loc.copy(b.center()); box3.worldToLocal(loc); if (Math.abs(loc.x) < 6.6 && Math.abs(loc.y) < 1.9 && Math.abs(loc.z) < 1.8) { g.damage(b, b.hp + 1, { source: null, trap: true, kind: 'explosion', dir: new THREE.Vector3(0, 0.4, Math.cos(piv.rotation.x) * Math.sign(Math.cos(Cr.t * 1.5))) }); g.fx.blood(b.center(), new THREE.Vector3(0, 1, 0), 1.5); } }
          loc.copy(P.center()); box3.worldToLocal(loc); if (Cr.hitCD <= 0 && Math.abs(loc.x) < 6.4 && Math.abs(loc.y) < 1.8 && Math.abs(loc.z) < 1.6) { Cr.hitCD = 1; g.damage(P, 70, { source: null, from: box3.getWorldPosition(new THREE.Vector3()), kind: 'melee', dir: new THREE.Vector3(0, 0, Math.sign(loc.z) || 1), knock: 10 }); }
        }
        if (Cr.t > 19.5) { Cr.state = 'idle'; Cr.cd = 40; piv.rotation.x = 0; }
      }
    }
    const E = this.elec; E.cd -= dt;
    if (E.state === 'active') {
      E.t += dt; this.arcs.visible = true; const a = this.arcs.geometry.attributes.position; let k = 0;
      const ex = E.x, ez = E.z, hw = E.half;
      for (let l = 0; l < 3; l++) { let px = ex - hw, py = 0.5 + l * 0.9 + Math.random() * 0.3; for (let s = 0; s < 24; s++) { const nx = ex - hw + (s + 1) / 24 * hw * 2, ny = 0.5 + l * 0.9 + (Math.random() - 0.5) * 0.5; a.setXYZ(k++, px, py, ez + (Math.random() - 0.5) * 0.3); a.setXYZ(k++, nx, ny, ez + (Math.random() - 0.5) * 0.3); px = nx; py = ny; } }
      a.needsUpdate = true;
      if (Math.random() < 0.4) g.fx.flash(new THREE.Vector3(ex, 1.5, ez), 4, 8, 0.08, '#9ff8ff');
      for (const b of g.bots) if (b.alive && Math.abs(b.pos.x - ex) < hw && Math.abs(b.pos.z - ez) < 2.2) g.damage(b, b.hp + 1, { source: null, trap: true, kind: 'bullet', zap: true, dir: new THREE.Vector3(0, 1, 0) });
      if (Math.abs(P.pos.x - ex) < hw && Math.abs(P.pos.z - ez) < 1.6) g.damage(P, 60 * dt, { source: null, from: new THREE.Vector3(ex, 1, ez), kind: 'bullet' });
      if (E.t > 20) { E.state = 'idle'; E.cd = 40; this.arcs.visible = false; }
    }
  }
  // ---------- quest: beacons + reactor ----------
  _quest() {
    this.beacons = [];
    for (const [x, z, name] of this.L.beacons) {
      const grp = new THREE.Group(); grp.position.set(x, 0, z); this.root.add(grp);
      // signal pylon: hex plinth, tapered mast with three fins and light strips, ringed emitter holding a floating crystal
      const F = fut(); const lampM = new THREE.MeshStandardMaterial({ color: '#102018', emissive: '#5affc0', emissiveIntensity: 0.0 });
      put(grp, cyl(0.6, 0.22, F.hull, 6), 0, 0.11, 0); put(grp, cyl(0.5, 0.06, F.chrome, 6), 0, 0.25, 0); put(grp, cyl(0.62, 0.02, lampM, 6), 0, 0.225, 0);
      put(grp, new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.17, 3.5, 6), F.hull), 0, 2.0, 0);
      put(grp, cyl(0.2, 0.9, F.panel, 6), 0, 0.75, 0);
      for (let i = 0; i < 3; i++) {
        const a = i * 2.094, c = Math.cos(a), s = Math.sin(a);
        put(grp, box(0.04, 1.3, 0.42, F.panel), c * 0.32, 0.9, s * 0.32, 0, -a, 0);
        put(grp, box(0.03, 2.6, 0.03, lampM), c * 0.14, 2.2, s * 0.14);
      }
      for (const [y, r, m] of [[3.75, 0.36, F.chrome], [3.95, 0.3, lampM], [4.15, 0.24, F.chrome]]) put(grp, new THREE.Mesh(new THREE.TorusGeometry(r, 0.035, 8, 28), m), 0, y, 0, Math.PI / 2);
      const lamp = put(grp, new THREE.Mesh(new THREE.OctahedronGeometry(0.22), lampM), 0, 4.45, 0); lamp.scale.y = 1.6;
      const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 80, 10, 1, true), this.M.beam.clone()); beam.position.y = 44; beam.visible = false; grp.add(beam);
      this.W.addCollider(x, 2, z, 0.9, 4, 0.9, 'metal');
      const b = { pos: new THREE.Vector3(x, 0, z), name, lampM, beam, active: false, charge: 0, done: false, grp }; this.beacons.push(b);
      this.interact.push({ pos: new THREE.Vector3(x, 1, z), r: 2.2, needPower: true, prompt: () => (b.active ? null : 'activate the signal beacon'), cost: () => 0,
        use: () => { b.active = true; b.lampM.emissiveIntensity = 0.4; this.g.audio.play('beacon', { pos: b.pos, vol: 1, ref: 15 }); this.g.hud.message('BEACON ACTIVE', 'Kill the Drowned near it to charge it', 2); this.g.mode.questUpdate(); } });
    }
    const { x, z } = this.L.reactor; const grp = new THREE.Group(); grp.position.set(x, 0, z); this.root.add(grp); this.reactorGrp = grp;
    const base = box(3, 0.6, 3, this.M.steel); base.position.y = 0.3; const rk = kitAdd(this.W, ['hb_dk_heart', 'hb_mk_stand', 'hb_sk_signal'].find(hasProp) || 'hb_reactor', x, 0, z, 0); if (!rk) grp.add(base);
    this.reactorCore = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 2.4, 20), new THREE.MeshStandardMaterial({ color: '#06201a', emissive: '#5affc0', emissiveIntensity: 0.15, transparent: true, opacity: 0.9 })); this.reactorCore.position.y = 1.8; grp.add(this.reactorCore);
    if (!rk) for (let i = 0; i < 3; i++) { const r = new THREE.Mesh(new THREE.TorusGeometry(0.85, 0.08, 8, 24), this.M.steel); r.rotation.x = Math.PI / 2; r.position.y = 1 + i * 0.8; grp.add(r); }
    this.W.addCollider(x, 1.5, z, 3, 3, 3, 'metal');
    this.reactor = { armed: false, used: false };
    this.interact.push({ pos: new THREE.Vector3(x, 1, z + 2.2), r: 2.4, prompt: () => (this.reactor.armed && !this.reactor.used ? this.L.reactor.prompt : null), cost: () => 0, use: () => { this.reactor.used = true; this.g.mode.startBoss(); } });
  }
  // hidden-song objects: small, unlabelled, no prompt text beyond a hint once you're right on top of them
  _songItems() {
    this.songObjs = [];
    const brass = new THREE.MeshStandardMaterial({ color: '#8a6a30', metalness: 0.85, roughness: 0.4 });
    const glow = new THREE.MeshStandardMaterial({ color: '#201004', emissive: '#ffb04a', emissiveIntensity: 0 });
    for (const [i, [x, z]] of this.L.song.spots.entries()) {
      const grp = new THREE.Group(); grp.position.set(x, 0, z); this.root.add(grp);
      if (this.L.song.kind === 'bell') { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.2, 0.3, 14, 1, true), brass); b.position.y = 0.2; b.material.side = THREE.DoubleSide; grp.add(b); const top = new THREE.Mesh(new THREE.TorusGeometry(0.05, 0.015, 6, 10), brass); top.position.y = 0.38; grp.add(top); }
      else { const body = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.26, 0.18), brass); body.position.y = 0.13; grp.add(body); const flame = new THREE.Mesh(new THREE.SphereGeometry(0.06, 8, 6), glow.clone()); flame.position.y = 0.14; grp.add(flame); grp.userData.flame = flame; }
      grp.traverse((o) => { if (o.isMesh) o.castShadow = true; });
      const o = { id: i, grp, found: false }; this.songObjs.push(o);
      this.interact.push({ pos: new THREE.Vector3(x, 0.6, z), r: 1.4, prompt: () => (o.found ? null : this.L.song.kind === 'bell' ? 'ring the old bell' : 'light the lantern'), cost: () => 0,
        use: () => { o.found = true; if (grp.userData.flame) grp.userData.flame.material.emissiveIntensity = 2.5; else grp.rotation.z = 0.3; this.g.mode.songItem(i); } });
    }
  }
  beaconKill(p) {
    for (const b of this.beacons) if (b.active && !b.done && b.pos.distanceTo(p) < 10) {
      b.charge++; b.lampM.emissiveIntensity = 0.4 + b.charge / 12 * 2; this.g.fx.tracer(p.clone().setY(1.2), b.pos.clone().setY(4.2), 'b');
      if (b.charge >= 12) { b.done = true; b.beam.visible = true; this.g.audio.play('beacon', { bus: 'ui', vol: 1, rate: 1.4 }); this.g.hud.message('BEACON CHARGED', `${b.name} is signalling`, 2); this.g.mode.questUpdate(); }
    }
  }
  // co-op joiner: the host's charge count for beacon i (snapshot)
  setBeaconCharge(i, c) {
    const b = this.beacons[i]; if (!b || b.charge === c) return; b.charge = c; if (b.active) b.lampM.emissiveIntensity = 0.4 + c / 12 * 2;
    if (c >= 12 && !b.done) { b.done = true; b.beam.visible = true; this.g.audio.play('beacon', { bus: 'ui', vol: 1, rate: 1.4 }); this.g.hud.message('BEACON CHARGED', `${b.name} is signalling`, 2); this.g.mode.questUpdate(); }
  }
  // ---------- power-ups ----------
  spawnPowerup(kind, p, id) {
    // original look: each drop is its own colour, set inside a spinning ring token (not one shared green glow)
    const PUC = { resupply: '#ffb04a', payday: '#ffe066', deadline: '#ff5a4a', firestorm: '#ff8a2a', rebuild: '#6fd0ff' }[kind] || '#ffb04a';
    const grp = new THREE.Group(); const m = (this.M.pu || (this.M.pu = {}))[kind] || (this.M.pu[kind] = new THREE.MeshStandardMaterial({ color: '#1a1410', emissive: PUC, emissiveIntensity: 1.3, transparent: true, opacity: 0.9 }));
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.025, 8, 40), m); grp.add(ring);
    for (let i = 0; i < 4; i++) { const t = box(0.05, 0.05, 0.05, m); const a = i * Math.PI / 2 + Math.PI / 4; t.position.set(Math.cos(a) * 0.42, Math.sin(a) * 0.42, 0); t.rotation.z = a; grp.add(t); }
    if (kind === 'resupply') { const b = box(0.5, 0.32, 0.26, m); grp.add(b); const h = box(0.2, 0.06, 0.06, m); h.position.y = 0.2; grp.add(h); }
    else if (kind === 'payday') { for (let i = 0; i < 2; i++) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.05, 20), m); c.rotation.x = Math.PI / 2; c.position.set(i * 0.14 - 0.07, i * 0.1, 0); grp.add(c); } }
    else if (kind === 'deadline') { const s = new THREE.Shape(); s.moveTo(0.05, 0.35); s.lineTo(-0.15, 0); s.lineTo(0, 0); s.lineTo(-0.08, -0.35); s.lineTo(0.17, 0.06); s.lineTo(0.02, 0.06); s.lineTo(0.12, 0.35); grp.add(new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 0.06, bevelEnabled: false }), m)); }
    else if (kind === 'firestorm') { grp.add(new THREE.Mesh(new THREE.SphereGeometry(0.22, 14, 10), m)); for (let i = 0; i < 8; i++) { const sp = new THREE.Mesh(new THREE.ConeGeometry(0.04, 0.14, 6), m); const a = i / 8 * Math.PI * 2; sp.position.set(Math.cos(a) * 0.24, Math.sin(a) * 0.24, 0); sp.rotation.z = a - Math.PI / 2; grp.add(sp); } }
    else { const h = box(0.06, 0.45, 0.06, m); grp.add(h); const hd = box(0.28, 0.1, 0.1, m); hd.position.y = 0.22; grp.add(hd); }
    grp.position.set(p.x, 1.1, p.z); this.root.add(grp);
    const L = this.puLights.find((l) => l.userData.free) || null;   // borrow a pooled light (none free: the drop just glows less)
    if (L) { L.userData.free = false; L.intensity = 4; L.color.set(PUC); L.position.set(p.x, 1.3, p.z); }
    const u = { kind, grp, t: 0, light: L, id, spark: this.g.efk ? this.g.efk.play('sparkle', grp.position, 0.3) : null }; this.powerups.push(u); this.g.audio.play('powerup_spawn', { pos: grp.position, vol: 0.9, ref: 10 });
    const net = this.g.net; if (net && net.isHost && id === undefined) net.powerupSpawned(u, p);
  }
  _puRemove(u) { if (this.g.efk) this.g.efk.stop(u.spark); u.spark = null; this.root.remove(u.grp); if (u.light) { u.light.intensity = 0; u.light.position.set(0, -50, 0); u.light.userData.free = true; } }
  _powerupUpdate(dt) {
    const P = this.g.player;
    for (let i = this.powerups.length - 1; i >= 0; i--) {
      const u = this.powerups[i]; u.t += dt; u.grp.rotation.y += dt * 2; u.grp.position.y = 1.1 + Math.sin(u.t * 2.5) * 0.12;
      u.grp.visible = u.t < 20 || Math.floor(u.t * (u.t > 25 ? 10 : 5)) % 2 === 0;
      if (u.light) { u.light.position.y = u.grp.position.y + 0.2; u.light.intensity = u.grp.visible ? 4 : 0; }   // blink by intensity, never by visibility
      if (this.g.efk && !u.asked && u.t < 25 && !(u.spark && u.spark.exists)) u.spark = this.g.efk.play('sparkle', u.grp.position, 0.3);   // spark cloud, looped while it lies there
      if (P.alive && !(P.downed > 0) && !u.asked && Math.hypot(P.pos.x - u.grp.position.x, P.pos.z - u.grp.position.z) < 1.4) {
        const net = this.g.net;
        if (net && !net.isHost) { u.asked = true; u.grp.visible = false; net.grabPowerup(u); continue; }   // the host confirms and everyone gets it
        this._puRemove(u); this.powerups.splice(i, 1); if (net) net.powerupGrabbed(u, net.pid); this.g.mode.grabPowerup(u.kind); continue;
      }
      if (u.asked) { u.grp.visible = false; if (u.light) u.light.intensity = 0; }
      if (u.t > 30) { this._puRemove(u); this.powerups.splice(i, 1); }
    }
  }
  update(dt) {
    this._crateUpdate(dt); this._pressUpdate(dt); this._trapUpdate(dt); this._powerupUpdate(dt); if (this.extras) this.extras.update(dt);
    if (this.power) for (const k of this.kiosks) for (const a of k.anim) { // perk machine moving parts run once powered
      if (a.kind === 'spin') a.o.rotation[a.ax] += a.a * dt;
      else { a.t += dt; a.o.position[a.ax] = a.home[a.ax] + a.a * 0.5 * (1 - Math.cos(2 * Math.PI * a.f * a.t)); }
    }
    for (const gt of this.gates) if (gt.opened && gt.anim !== undefined && gt.anim < 1) { gt.anim = Math.min(1, gt.anim + dt * 0.8); if (gt.slide) this._slideGate(gt); else { gt.grp.position.y = -gt.anim * 3.6; if (gt.anim >= 1) gt.grp.visible = false; } }
    for (const b of this.barriers) for (const bd of b.list) {
      if (bd.dir === -1 && bd.t < 1) { bd.t = Math.min(1, bd.t + dt * 3); bd.m.position.copy(bd.home).add(new THREE.Vector3(0, -bd.t * 0.3, -bd.t * 0.9)); bd.m.rotation.z = bd.rot + bd.t * 1.2; if (bd.t >= 1) bd.m.visible = false; }
      if (bd.dir === 1 && bd.t < 1) { bd.m.visible = true; bd.t = Math.min(1, bd.t + dt * 5); const k = 1 - bd.t; bd.m.position.copy(bd.home).add(new THREE.Vector3(0, k * 0.5, k * 1.4)); bd.m.rotation.z = bd.rot + k * 0.8; }
    }
    if (this.reactor.armed && !this.reactor.used) this.reactorCore.material.emissiveIntensity = 1 + Math.sin(performance.now() * 0.006) * 0.6;
  }
  reset() {
    this.open = new Set([this.L.startZone]); this.power = false; this.lever.rotation.x = 0.8; if (this.W.lampMat) this.W.lampMat.emissiveIntensity = 0.15;
    for (const k of this.kiosks) { k.glass.emissiveIntensity = 0; k.signM.emissiveIntensity = 0; k.bodyM.emissiveIntensity = 0; }
    this.pressLight.intensity = 0;
    for (const gt of this.gates) { gt.opened = false; gt.col.off = false; gt.grp.visible = true; gt.grp.position.set(gt.x, 0, gt.z); gt.anim = undefined; }
    for (const b of this.barriers) { b.occupant = null; for (const bd of b.list) { bd.on = true; bd.dir = 0; bd.t = 1; bd.m.visible = true; bd.m.position.copy(bd.home); bd.m.rotation.z = bd.rot; } }
    this._closeCrate(); this.crateAnchor.visible = false; this.crateGrp.position.y = 0; this._placeCrate(0); Object.assign(this.crate, { uses: 0, moveAt: 4 + Math.floor(Math.random() * 6) });
    if (this.press.model) this.pressGrp.remove(this.press.model); this.press = { state: 'idle', t: 0, weapon: null }; this.pressHead.position.y = 2.6; this.pressGlow.material.emissiveIntensity = 0;
    this.crane = { state: 'idle', t: 0, cd: 0, hitCD: 0 }; if (this.W.cranePivot) { this.W.cranePivot.rotation.x = 0; this.W.craneBox.position.y = -10.4; for (const c of this.W.craneCables) { c.scale.y = 10; c.position.y = -5; } }
    Object.assign(this.elec, { state: 'idle', t: 0, cd: 0 }); this.arcs.visible = false;
    for (const b of this.beacons) { b.active = false; b.done = false; b.charge = 0; b.lampM.emissiveIntensity = 0; b.beam.visible = false; }
    this.reactor = { armed: false, used: false }; this.reactorCore.material.emissiveIntensity = 0.15;
    for (const o of this.songObjs) { o.found = false; o.grp.rotation.z = 0; if (o.grp.userData.flame) o.grp.userData.flame.material.emissiveIntensity = 0; }
    for (const u of this.powerups) this._puRemove(u); this.powerups = [];
    this.W.rebuildNav(); this.g.fields.clear();
  }
  // nearest usable interactable in front of the player
  nearest(P) {
    const eye = P.eyePos(new THREE.Vector3()); const f = P.forward(new THREE.Vector3()); let best = null, bd = 1e9;
    for (const it of this.interact) {
      const d = Math.hypot(it.pos.x - P.pos.x, it.pos.z - P.pos.z); if (d > it.r) continue;
      const to = it.pos.clone().sub(eye); to.y = 0; to.normalize(); const ff = f.clone(); ff.y = 0; ff.normalize(); if (ff.dot(to) < 0.1 && d > 1.0) continue;
      const pr = it.prompt(); if (!pr) continue; if (d < bd) { bd = d; best = it; }
    }
    return best;
  }
}
