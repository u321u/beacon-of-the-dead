import * as THREE from 'three';
import { softDot, smokePuff, bulletHole, scorch, ringTexture } from './textures.js';

// GPU point-sprite particle pool
class Particles {
  constructor(scene, max, tex, blending) {
    this.max = max; this.n = 0;
    this.pos = new Float32Array(max * 3); this.col = new Float32Array(max * 4); this.size = new Float32Array(max); this.rot = new Float32Array(max);
    this.vel = new Float32Array(max * 3); this.life = new Float32Array(max); this.maxLife = new Float32Array(max); this.grow = new Float32Array(max);
    this.drag = new Float32Array(max); this.grav = new Float32Array(max); this.base = new Float32Array(max * 4); this.size0 = new Float32Array(max);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aColor', new THREE.BufferAttribute(this.col, 4).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aSize', new THREE.BufferAttribute(this.size, 1).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('aRot', new THREE.BufferAttribute(this.rot, 1).setUsage(THREE.DynamicDrawUsage));
    this.geo = g;
    this.mat = new THREE.ShaderMaterial({
      uniforms: { map: { value: tex }, scale: { value: 800 } },
      vertexShader: `attribute vec4 aColor; attribute float aSize; attribute float aRot; uniform float scale; varying vec4 vC; varying float vR;
        void main(){ vC = aColor; vR = aRot; vec4 mv = modelViewMatrix*vec4(position,1.0); gl_PointSize = aSize * scale / -mv.z; gl_Position = projectionMatrix*mv; }`,
      fragmentShader: `uniform sampler2D map; varying vec4 vC; varying float vR;
        void main(){ vec2 uv = gl_PointCoord - 0.5; float c = cos(vR), s = sin(vR); uv = mat2(c,-s,s,c)*uv + 0.5; vec4 t = texture2D(map, uv); gl_FragColor = vec4(vC.rgb * t.rgb, vC.a * t.a); }`,
      transparent: true, depthWrite: false, blending,
    });
    this.points = new THREE.Points(g, this.mat); this.points.frustumCulled = false; scene.add(this.points);
  }
  spawn(x, y, z, vx, vy, vz, life, size, r, g, b, a, { grow = 0, drag = 0, grav = 0 } = {}) {
    let i = this.n < this.max ? this.n++ : Math.floor(Math.random() * this.max);
    this.pos[i * 3] = x; this.pos[i * 3 + 1] = y; this.pos[i * 3 + 2] = z;
    this.vel[i * 3] = vx; this.vel[i * 3 + 1] = vy; this.vel[i * 3 + 2] = vz;
    this.life[i] = life; this.maxLife[i] = life; this.size0[i] = size; this.grow[i] = grow; this.drag[i] = drag; this.grav[i] = grav;
    this.base[i * 4] = r; this.base[i * 4 + 1] = g; this.base[i * 4 + 2] = b; this.base[i * 4 + 3] = a; this.rot[i] = Math.random() * 6.28;
  }
  update(dt) {
    let i = 0;
    while (i < this.n) {
      this.life[i] -= dt;
      if (this.life[i] <= 0) { this._swap(i, --this.n); continue; }
      const k = i * 3, d = Math.max(0, 1 - this.drag[i] * dt);
      this.vel[k] *= d; this.vel[k + 1] = this.vel[k + 1] * d - this.grav[i] * dt; this.vel[k + 2] *= d;
      this.pos[k] += this.vel[k] * dt; this.pos[k + 1] += this.vel[k + 1] * dt; this.pos[k + 2] += this.vel[k + 2] * dt;
      if (this.pos[k + 1] < 0.02 && this.grav[i] > 0) { this.pos[k + 1] = 0.02; this.vel[k + 1] *= -0.3; this.vel[k] *= 0.6; this.vel[k + 2] *= 0.6; }
      const t = 1 - this.life[i] / this.maxLife[i];
      this.size[i] = this.size0[i] * (1 + this.grow[i] * t);
      const fade = t < 0.1 ? t / 0.1 : 1 - (t - 0.1) / 0.9;
      this.col[i * 4] = this.base[i * 4]; this.col[i * 4 + 1] = this.base[i * 4 + 1]; this.col[i * 4 + 2] = this.base[i * 4 + 2]; this.col[i * 4 + 3] = this.base[i * 4 + 3] * fade;
      this.rot[i] += dt * 0.5;
      i++;
    }
    this.geo.setDrawRange(0, this.n);
    for (const a of ['position', 'aColor', 'aSize', 'aRot']) this.geo.attributes[a].needsUpdate = true;
  }
  _swap(a, b) {
    if (a === b) return;
    for (const [arr, w] of [[this.pos, 3], [this.vel, 3], [this.base, 4], [this.col, 4]]) for (let k = 0; k < w; k++) arr[a * w + k] = arr[b * w + k];
    for (const arr of [this.life, this.maxLife, this.size0, this.grow, this.drag, this.grav, this.size, this.rot]) arr[a] = arr[b];
  }
}

// Instanced rigid bits (shell casings, debris chunks)
class Bits {
  constructor(scene, max, geo, mat, onBounce) {
    this.mesh = new THREE.InstancedMesh(geo, mat, max); this.mesh.castShadow = true; this.mesh.frustumCulled = false; this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.items = []; this.max = max; this.onBounce = onBounce; scene.add(this.mesh); this.mesh.count = 0;
    this._m = new THREE.Matrix4(); this._q = new THREE.Quaternion(); this._e = new THREE.Euler(); this._s = new THREE.Vector3();
  }
  spawn(p, v, life, scale = 1, spin = 10) {
    if (this.items.length >= this.max) this.items.shift();
    this.items.push({ p: p.clone(), v: v.clone(), r: new THREE.Vector3(Math.random() * 6, Math.random() * 6, Math.random() * 6), w: new THREE.Vector3((Math.random() - 0.5) * spin, (Math.random() - 0.5) * spin, (Math.random() - 0.5) * spin), life, scale, bounced: 0 });
  }
  update(dt, world) {
    const its = this.items;
    for (let i = its.length - 1; i >= 0; i--) {
      const b = its[i]; b.life -= dt; if (b.life <= 0) { its.splice(i, 1); continue; }
      b.v.y -= 18 * dt; b.p.addScaledVector(b.v, dt); b.r.addScaledVector(b.w, dt);
      const floor = 0.015 * b.scale;
      if (b.p.y < floor) { b.p.y = floor; if (b.v.y < -1.2 && b.bounced < 3) { b.bounced++; this.onBounce && this.onBounce(b); } b.v.y *= -0.35; b.v.x *= 0.55; b.v.z *= 0.55; b.w.multiplyScalar(0.5); }
    }
    for (let i = 0; i < its.length; i++) { const b = its[i]; this._e.set(b.r.x, b.r.y, b.r.z); this._q.setFromEuler(this._e); const s = b.scale * Math.min(1, b.life * 3); this._s.set(s, s, s); this._m.compose(b.p, this._q, this._s); this.mesh.setMatrixAt(i, this._m); }
    this.mesh.count = its.length; this.mesh.instanceMatrix.needsUpdate = true;
  }
}

export class FX {
  constructor(scene, audio) {
    this.scene = scene; this.audio = audio;
    this.add = new Particles(scene, 2500, softDot(), THREE.AdditiveBlending);
    this.smoke = new Particles(scene, 1400, smokePuff(), THREE.NormalBlending);
    const brass = new THREE.MeshStandardMaterial({ color: '#b8893a', metalness: 0.9, roughness: 0.3, envMapIntensity: 0.6 });
    const shellRed = new THREE.MeshStandardMaterial({ color: '#8a1e18', metalness: 0.3, roughness: 0.5 });
    const shellGeo = new THREE.CylinderGeometry(0.006, 0.006, 0.04, 6); shellGeo.rotateZ(Math.PI / 2);
    const sgGeo = new THREE.CylinderGeometry(0.011, 0.011, 0.065, 8); sgGeo.rotateZ(Math.PI / 2);
    this.shells = new Bits(scene, 80, shellGeo, brass, (b) => this.audio.play(Math.random() < 0.5 ? 'shell0' : 'shell1', { pos: b.p, vol: 0.5, ref: 3, max: 6 }));
    this.sgShells = new Bits(scene, 30, sgGeo, shellRed, (b) => this.audio.play('shellsg', { pos: b.p, vol: 0.5, ref: 3, max: 4 }));
    const debrisMat = new THREE.MeshStandardMaterial({ color: '#6a625a', roughness: 0.85 });
    const metalMat = new THREE.MeshStandardMaterial({ color: '#d8d6d2', roughness: 0.4, metalness: 0.4 });
    this.debris = new Bits(scene, 220, new THREE.BoxGeometry(0.06, 0.04, 0.05), debrisMat);
    this.scrap = new Bits(scene, 160, new THREE.BoxGeometry(0.14, 0.05, 0.1), metalMat);
    // wet flesh chunks for dismemberment: lumpy, glossy dark red
    this.meat = new Bits(scene, 160, new THREE.DodecahedronGeometry(0.045, 0).scale(1, 0.7, 1.3), new THREE.MeshStandardMaterial({ color: '#5a0a08', roughness: 0.25, metalness: 0.05 }));
    // decals
    this.decalGeo = new THREE.PlaneGeometry(1, 1);
    this.holeMat = new THREE.MeshStandardMaterial({ map: bulletHole(), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, roughness: 0.9 });
    this.scorchMat = new THREE.MeshStandardMaterial({ map: scorch(), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, roughness: 1 });
    this.decals = []; this.maxDecals = 160;
    // tracers
    this.tracers = []; this.tracerGeo = new THREE.PlaneGeometry(1, 1); this.tracerGeo.translate(0, 0.5, 0); this.tracerGeo.rotateX(Math.PI / 2);
    this.tracerMat = new THREE.MeshBasicMaterial({ color: '#ffcf8a', transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
    this.tracerMatE = new THREE.MeshBasicMaterial({ color: '#ff7a4a', transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
    this.tracerMatB = new THREE.MeshBasicMaterial({ color: '#6fe0ff', transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
    // shockwaves
    this.rings = []; this.ringMat = new THREE.MeshBasicMaterial({ map: ringTexture(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, color: '#ffc890', side: THREE.DoubleSide });
    // pooled flash lights (restrained)
    this.lights = []; for (let i = 0; i < 4; i++) { const l = new THREE.PointLight('#ffb070', 0, 10, 2); scene.add(l); this.lights.push({ l, t: 0, dur: 1, peak: 0 }); }
    this._v = new THREE.Vector3(); this._q = new THREE.Quaternion(); this._up = new THREE.Vector3(0, 0, 1);
  }
  flash(pos, intensity = 6, dist = 8, dur = 0.06, color = '#ffb070') {
    const L = this.lights.reduce((a, b) => (a.t < b.t ? a : b)); L.l.position.copy(pos); L.l.color.set(color); L.l.distance = dist; L.peak = this.calm ? intensity * 0.3 : intensity; L.t = dur; L.dur = dur;
  }
  muzzle(pos, dir, big = false) {
    const s = big ? 1.6 : 1;
    for (let i = 0; i < (big ? 10 : 5); i++) {
      const f = Math.random(); this.add.spawn(pos.x + dir.x * f * 0.25 * s, pos.y + dir.y * f * 0.25 * s, pos.z + dir.z * f * 0.25 * s, dir.x * 3, dir.y * 3, dir.z * 3, 0.05, (0.22 - f * 0.1) * s, 1, 0.65, 0.3, 0.9);
    }
    for (let i = 0; i < (big ? 6 : 2); i++) this.smoke.spawn(pos.x, pos.y, pos.z, dir.x * 1.5 + (Math.random() - 0.5), dir.y * 1.5 + 0.4, dir.z * 1.5 + (Math.random() - 0.5), 0.8, 0.15 * s, 0.6, 0.58, 0.56, 0.18, { grow: 4, drag: 2 });
    this.flash(pos, big ? 9 : 5, big ? 10 : 7, 0.05);
  }
  tracer(from, to, kind = 'p') {
    const m = new THREE.Mesh(this.tracerGeo, kind === 'e' ? this.tracerMatE : kind === 'b' ? this.tracerMatB : this.tracerMat);
    const d = this._v.subVectors(to, from); const L = d.length(); if (L < 0.5) return;
    m.position.copy(from); m.lookAt(to); m.scale.set(kind === 'b' ? 0.06 : 0.025, 1, Math.min(L, 9));
    this.scene.add(m); this.tracers.push({ m, from: from.clone(), dir: d.clone().normalize(), L, t: 0, speed: kind === 'b' ? 60 : 320 });
  }
  impact(p, n, mat, opts = {}) {
    const { x, y, z } = p;
    if (mat === 'flesh') {
      for (let i = 0; i < 8; i++) this.smoke.spawn(x, y, z, n.x * 1.5 + (Math.random() - 0.5) * 2, n.y * 1.5 + Math.random() * 1.5, n.z * 1.5 + (Math.random() - 0.5) * 2, 0.45, 0.12, 0.35, 0.03, 0.03, 0.75, { grow: 2.5, drag: 3, grav: 4 });
      return;
    }
    if (mat === 'robot') {
      for (let i = 0; i < 14; i++) this.add.spawn(x, y, z, n.x * 4 + (Math.random() - 0.5) * 7, n.y * 4 + Math.random() * 5, n.z * 4 + (Math.random() - 0.5) * 7, 0.35 + Math.random() * 0.3, 0.05, 1, 0.75, 0.4, 1, { grav: 12, drag: 1 });
      for (let i = 0; i < 3; i++) this.smoke.spawn(x, y, z, n.x, 0.5, n.z, 0.6, 0.1, 0.2, 0.2, 0.22, 0.45, { grow: 3, drag: 2 });
      return;
    }
    // world surface: sparks for metal, dust & chips for concrete
    const metal = mat === 'metal';
    for (let i = 0; i < (metal ? 9 : 4); i++) this.add.spawn(x, y, z, n.x * 3 + (Math.random() - 0.5) * 5, n.y * 3 + Math.random() * 3, n.z * 3 + (Math.random() - 0.5) * 5, 0.25 + Math.random() * 0.2, 0.04, 1, 0.7, 0.35, 1, { grav: 14 });
    for (let i = 0; i < 4; i++) this.smoke.spawn(x + n.x * 0.05, y + n.y * 0.05, z + n.z * 0.05, n.x * 1.4 + (Math.random() - 0.5) * 0.6, n.y * 1.4 + 0.3, n.z * 1.4 + (Math.random() - 0.5) * 0.6, 0.9, 0.1, metal ? 0.55 : 0.62, metal ? 0.52 : 0.58, metal ? 0.5 : 0.52, 0.45, { grow: 5, drag: 3 });
    if (!metal) for (let i = 0; i < 3; i++) this.debris.spawn(p, this._v.set(n.x * 3 + (Math.random() - 0.5) * 2, n.y * 3 + Math.random() * 2, n.z * 3 + (Math.random() - 0.5) * 2), 1.5, 0.5 + Math.random());
    if (opts.decal !== false) this.decal(p, n, this.holeMat, 0.09 + Math.random() * 0.04);
  }
  decal(p, n, mat, size) {
    const m = new THREE.Mesh(this.decalGeo, mat); m.position.set(p.x + n.x * 0.01, p.y + n.y * 0.01, p.z + n.z * 0.01);
    this._v.set(n.x, n.y, n.z); this._q.setFromUnitVectors(this._up, this._v); m.quaternion.copy(this._q); m.rotateZ(Math.random() * 6.28);
    m.scale.setScalar(size); m.receiveShadow = true; this.scene.add(m); this.decals.push(m);
    if (this.decals.length > this.maxDecals) { const o = this.decals.shift(); this.scene.remove(o); }
  }
  explosion(p, radius = 6, big = 1) {
    const { x, y, z } = p;
    for (let i = 0; i < 40 * big; i++) {
      const a = Math.random() * 6.28, e = Math.random() * 1.2, sp = 3 + Math.random() * 9;
      this.add.spawn(x, y + 0.3, z, Math.cos(a) * Math.cos(e) * sp, Math.sin(e) * sp + 2, Math.sin(a) * Math.cos(e) * sp, 0.35 + Math.random() * 0.35, 0.9 + Math.random() * 0.9, 1, 0.55 + Math.random() * 0.2, 0.25, 0.9, { drag: 4, grow: 1.5 });
    }
    for (let i = 0; i < 40 * big; i++) this.add.spawn(x, y + 0.3, z, (Math.random() - 0.5) * 26, Math.random() * 16, (Math.random() - 0.5) * 26, 0.6 + Math.random() * 0.8, 0.07, 1, 0.75, 0.35, 1, { grav: 16, drag: 0.6 });
    for (let i = 0; i < 26 * big; i++) {
      const a = Math.random() * 6.28, sp = 1 + Math.random() * 4;
      this.smoke.spawn(x + Math.cos(a) * 0.6, y + 0.5 + Math.random() * 1.2, z + Math.sin(a) * 0.6, Math.cos(a) * sp, 1 + Math.random() * 3, Math.sin(a) * sp, 2.2 + Math.random() * 1.6, 1.0, 0.24, 0.2, 0.2, 0.6, { grow: 3.5, drag: 1.5 });
    }
    for (let i = 0; i < 12 * big; i++) this.debris.spawn(p, this._v.set((Math.random() - 0.5) * 14, 4 + Math.random() * 9, (Math.random() - 0.5) * 14), 2.5, 1 + Math.random() * 2);
    this.shockwave(p, radius * 1.3, 0.45);
    this.flash(new THREE.Vector3(x, y + 1.2, z), 40 * big, radius * 4, 0.35, '#ff9a50');
    this.decal({ x, y: Math.max(0, y) , z }, { x: 0, y: 1, z: 0 }, this.scorchMat, radius * 0.9);
  }
  shockwave(p, radius, dur, color) {
    const m = new THREE.Mesh(new THREE.RingGeometry(0.2, 1, 48), this.ringMat.clone()); if (color) m.material.color.set(color);
    m.rotation.x = -Math.PI / 2; m.position.set(p.x, Math.max(0.08, p.y + 0.08), p.z); this.scene.add(m); this.rings.push({ m, t: 0, dur, radius });
  }
  // a body part torn off: a spray, a burst of blood mist and flying chunks (big = a whole head's worth)
  gore(p, dir, big = 1) {
    this.blood(p, dir, 1.5 * big);
    for (let i = 0; i < 18 * big; i++) this.smoke.spawn(p.x, p.y, p.z, dir.x * 2 + (Math.random() - 0.5) * 5, Math.random() * 5, dir.z * 2 + (Math.random() - 0.5) * 5, 0.6 + Math.random() * 0.4, 0.04, 0.4, 0.02, 0.02, 0.95, { grav: 14, drag: 0.8 });
    for (let i = 0; i < 5 * big; i++) this.meat.spawn(p, this._v.set(dir.x * 3 + (Math.random() - 0.5) * 5, 2 + Math.random() * 4, dir.z * 3 + (Math.random() - 0.5) * 5), 4 + Math.random() * 2, (0.6 + Math.random() * 0.9) * (big > 1 ? 1.4 : 1), 14);
  }
  blood(p, dir, amount = 1) {
    for (let i = 0; i < 10 * amount; i++) this.smoke.spawn(p.x, p.y, p.z, dir.x * 3 + (Math.random() - 0.5) * 2.5, dir.y * 3 + Math.random() * 2, dir.z * 3 + (Math.random() - 0.5) * 2.5, 0.5, 0.12, 0.32, 0.02, 0.02, 0.8, { grow: 3, drag: 2.5, grav: 5 });
  }
  robotBurst(p, scale = 1) {
    for (let i = 0; i < 30 * scale; i++) this.add.spawn(p.x, p.y, p.z, (Math.random() - 0.5) * 12, Math.random() * 9, (Math.random() - 0.5) * 12, 0.5 + Math.random() * 0.5, 0.06, 1, 0.8, 0.45, 1, { grav: 14 });
    for (let i = 0; i < 14 * scale; i++) this.scrap.spawn(p, this._v.set((Math.random() - 0.5) * 8, 3 + Math.random() * 6, (Math.random() - 0.5) * 8), 3, 0.7 + Math.random() * 1.2, 14);
    for (let i = 0; i < 10 * scale; i++) this.smoke.spawn(p.x, p.y, p.z, (Math.random() - 0.5) * 3, 1 + Math.random() * 2, (Math.random() - 0.5) * 3, 1.6, 0.45, 0.18, 0.17, 0.17, 0.6, { grow: 3, drag: 1.5 });
    this.flash(p, 10, 8, 0.2, '#ffaa66');
  }
  update(dt, world) {
    this.add.update(dt); this.smoke.update(dt);
    this.shells.update(dt, world); this.sgShells.update(dt, world); this.debris.update(dt, world); this.scrap.update(dt, world); this.meat.update(dt, world);
    for (let i = this.tracers.length - 1; i >= 0; i--) {
      const t = this.tracers[i]; t.t += dt; const head = t.t * t.speed; const len = Math.min(t.m.scale.z, t.L);
      if (head - len > t.L) { this.scene.remove(t.m); this.tracers.splice(i, 1); continue; }
      const start = Math.max(0, Math.min(head - len, t.L)); const end = Math.min(head, t.L);
      t.m.position.copy(t.from).addScaledVector(t.dir, start); t.m.scale.z = Math.max(0.01, end - start);
    }
    for (let i = this.rings.length - 1; i >= 0; i--) {
      const r = this.rings[i]; r.t += dt; const k = r.t / r.dur;
      if (k >= 1) { this.scene.remove(r.m); r.m.geometry.dispose(); r.m.material.dispose(); this.rings.splice(i, 1); continue; }
      const e = 1 - Math.pow(1 - k, 3); r.m.scale.setScalar(0.3 + e * r.radius); r.m.material.opacity = (1 - k) * 0.85;
    }
    for (const L of this.lights) { if (L.t > 0) { L.t -= dt; L.l.intensity = Math.max(0, L.t / L.dur) * L.peak; } else L.l.intensity = 0; }
  }
  clear() {
    for (const t of this.tracers) this.scene.remove(t.m); this.tracers = [];
    for (const d of this.decals) this.scene.remove(d); this.decals = [];
    for (const r of this.rings) this.scene.remove(r.m); this.rings = [];
    this.add.n = 0; this.smoke.n = 0; for (const b of [this.shells, this.sgShells, this.debris, this.scrap]) b.items = [];
  }
}
