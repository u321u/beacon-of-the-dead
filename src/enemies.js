import * as THREE from 'three';
import { buildHumanoid, animateHumanoid, buildRobotDog, animateDog } from './characters.js';
import { houndReady, buildFleshHound, animateHound, animateHoundDeath } from './zombies/hound.js';

export const TYPES = {
  merc:  { hp: 100, speed: 4.4, radius: 0.42, height: 1.8, range: [7, 22], burst: [3, 5], rof: 0.11, dmg: 7, acc: 0.5, react: 0.55, cool: [0.9, 1.6], score: 100, name: 'Mercenary' },
  robot: { hp: 150, speed: 3.3, radius: 0.42, height: 1.85, range: [10, 26], burst: [2, 3], rof: 0.35, dmg: 13, acc: 1, react: 0.7, cool: [1.4, 2.2], score: 150, name: 'Android' },
  dog:   { hp: 80, speed: 8.2, radius: 0.5, height: 0.95, range: [6, 13], burst: [5, 7], rof: 0.08, dmg: 4, acc: 0.45, react: 0.35, cool: [1.0, 1.6], score: 140, name: 'Turret Dog' },
  exo:   { hp: 650, speed: 2.6, radius: 0.7, height: 2.25, range: [8, 30], burst: [14, 22], rof: 0.075, dmg: 4.5, acc: 0.38, react: 0.8, cool: [2.0, 3.0], score: 450, name: 'Exo Heavy' },
  boss:  { hp: 5200, speed: 2.3, radius: 1.05, height: 3.0, range: [6, 40], burst: [24, 34], rof: 0.065, dmg: 4.5, acc: 0.36, react: 0.5, cool: [1.6, 2.4], score: 5000, name: 'Juggernaut' },
};

const _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _v3 = new THREE.Vector3();
let NEXT_ID = 1;

export class Bot {
  constructor(game, type, opts = {}) {
    this.game = game; this.type = type; this.cfg = TYPES[type]; this.id = NEXT_ID++;
    this.team = opts.team || 'enemy'; this.name = opts.name || this.cfg.name; this.variant = opts.variant ?? Math.floor(Math.random() * 2);
    this.isPlayer = false; this.kills = 0; this.deaths = 0;
    this.rig = type === 'dog' ? (opts.flesh && houndReady() ? buildFleshHound(this.variant) : buildRobotDog()) : buildHumanoid(type, this.variant);
    this.flesh = !!this.rig.userData.flesh; this.biteT = 0; this.biteCD = 0; this.bitHit = false;
    this.J = this.rig.userData.joints; this.S = this.rig.userData.scale || 1;
    this.pos = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.yaw = 0; this.alive = false;
    this.hp = this.cfg.hp; this.maxHp = this.cfg.hp; this.radius = this.cfg.radius; this.height = this.cfg.height;
    this.anim = { phase: Math.random() * 6, speed: 0, aimPitch: 0, recoil: 0, crouch: 0, kind: type, slam: 0, bite: 0 };
    this.state = 'chase'; this.target = null; this.cool = 1 + Math.random(); this.burstLeft = 0; this.burstT = 0; this.losT = 0; this.strafe = Math.random() < 0.5 ? 1 : -1; this.strafeT = 0;
    this.flowDir = new THREE.Vector3(); this.dead = 0; this.flinch = 0; this.stepT = 0; this.rocketT = 4 + Math.random() * 3;
    this.boss = type === 'boss' ? { phase: 1, trans: 0, summonT: 12, slamT: 6, chargeT: 0, charging: 0, barrageT: 5 } : null;
    this.spheres = []; this.sphereFrame = -1; this.lastHitBy = null; this.crouchT = 0; this.stagger = 0;
  }
  spawn(p) {
    this.pos.copy(p); this.alive = true; this.hp = this.maxHp; this.dead = 0; this.rig.visible = true;
    this.rig.position.copy(p); this.rig.rotation.set(0, 0, 0); this.game.scene.add(this.rig);
    this.cool = 1.2 + Math.random() * 1.2; this.state = 'chase'; this.losT = 0;
  }
  remove() { this.game.scene.remove(this.rig); }
  center(out = new THREE.Vector3()) { return out.set(this.pos.x, this.pos.y + this.height * 0.6, this.pos.z); }
  headPos(out = new THREE.Vector3()) { if (this.J.head) { this.J.head.getWorldPosition(out); out.y += 0.1 * this.S; return out; } return this.center(out); }

  // world-space hit spheres for precise hit detection
  hitSpheres() {
    if (this.sphereFrame === this.game.frame) return this.spheres;
    this.sphereFrame = this.game.frame; const J = this.J, S = this.S; const out = this.spheres; out.length = 0;
    const add = (obj, r, part, oy = 0, oz = 0) => { const c = new THREE.Vector3(0, oy, oz); obj.localToWorld(c); out.push({ c, r: r, part }); };
    if (this.type === 'dog') {
      add(J.body, 0.3, 'body', 0, 0.15); add(J.body, 0.3, 'body', 0, -0.25); add(J.head, 0.13, 'weak'); add(J.turret, 0.14, 'weak', 0.1);
      for (const l of J.legs) add(l.knee, 0.09, 'limb', -0.12);
    } else {
      add(J.head, 0.15 * S * (this.type === 'exo' || this.type === 'boss' ? 0.95 : 1), 'head', 0.1);
      add(J.chest, 0.24 * S, 'body', 0.1, 0.02); add(J.spine, 0.2 * S, 'body', 0.05); add(J.hips, 0.2 * S, 'body');
      for (const s of ['l', 'r']) { add(J[s + 'Thigh'], 0.1 * S, 'limb', -0.2); add(J[s + 'Shin'], 0.09 * S, 'limb', -0.2); add(J[s + 'Upper'], 0.08 * S, 'limb', -0.14); }
      if (this.type === 'robot') add(J.chest, 0.09, 'weak', 0.12, 0.13);
      if (this.type === 'exo' || this.type === 'boss') add(J.chest, 0.2 * S, 'weak', 0.12, -0.36);
      if (this.type === 'boss' && this.boss.phase >= 2) add(J.chest, 0.14 * S, 'weak', 0.1, 0.24);
    }
    return out;
  }
  partMultiplier(part, fromDir) {
    const t = this.type;
    if (part === 'head') return t === 'exo' ? 1.6 : t === 'boss' ? 1.3 : 2.0;
    if (part === 'weak') return t === 'robot' ? 2.5 : t === 'dog' ? 2.0 : t === 'exo' ? 3.0 : t === 'boss' ? (this.boss.phase >= 2 ? 3.0 : 2.5) : 1;
    if (t === 'exo' || t === 'boss') return t === 'boss' ? 0.5 : 0.65; // armored
    if (part === 'limb') return 0.8;
    return 1;
  }

  pickTarget() {
    const g = this.game; let best = null, bd = 1e9;
    for (const e of g.entities) {
      if (e === this || !e.alive || e.team === this.team || (g.net && (e.downed > 0 || e.dead || (e.isRemote && !e.got)))) continue;
      let d = e.pos.distanceToSquared(this.pos); if (e === this.target) d *= 0.6; if (e.isPlayer) d *= g.mode.playerAggro || 1;
      if (d < bd) { bd = d; best = e; }
    }
    this.target = best;
  }

  update(dt) {
    const g = this.game, W = g.world;
    if (this.net) return this._netUpdate(dt);
    if (!this.alive) { this._deadUpdate(dt); return; }
    if (!this.target || !this.target.alive || (g.net && this.target.downed > 0) || Math.random() < dt * 0.3) this.pickTarget();
    const T = this.target; const cfg = this.cfg; const B = this.boss;
    let speed = cfg.speed * (g.mode.enemySpeedMul || 1);
    if (B) speed *= B.phase === 3 ? 1.7 : B.phase === 2 ? 1.2 : 1;
    this.flinch = Math.max(0, this.flinch - dt * 5); this.stagger = Math.max(0, this.stagger - dt);
    let want = _v.set(0, 0, 0), hasLOS = false, dist = 999;
    if (T) {
      const eye = this.headPos(_v2); const tc = T.center(_v3);
      dist = Math.hypot(T.pos.x - this.pos.x, T.pos.z - this.pos.z);
      hasLOS = dist < 70 && W.lineOfSight(eye, tc);
      this.losT = hasLOS ? this.losT + dt : 0;
      const [rmin, rmax] = cfg.range;
      if (B && B.trans > 0) { B.trans -= dt; speed = 0; }
      else if (B && B.charging > 0) {
        B.charging -= dt; speed = 13; want.set(B.cx, 0, B.cz);
        if (T.isPlayer && dist < 2.2 && !B.chargeHit) { B.chargeHit = true; g.damage(T, 38, { source: this, kind: 'melee', dir: _v2.subVectors(T.pos, this.pos).normalize(), knock: 14 }); g.shake(0.8); }
      } else if (!hasLOS || dist > rmax || (this.type === 'dog' && this._fenced(dt, T))) {
        g.steer(this, T, this.flowDir); want.copy(this.flowDir);
        if (want.lengthSq() < 0.01 && dist < 4) want.set(T.pos.x - this.pos.x, 0, T.pos.z - this.pos.z).normalize();   // at the end of the route: close the last steps
        this.state = 'chase';
      } else {
        this.state = 'engage';
        const to = _v2.set(T.pos.x - this.pos.x, 0, T.pos.z - this.pos.z).normalize();
        this.strafeT -= dt; if (this.strafeT <= 0) { this.strafe *= Math.random() < 0.6 ? -1 : 1; this.strafeT = 1 + Math.random() * 2; }
        const side = _v3.set(-to.z * this.strafe, 0, to.x * this.strafe);
        // flesh hounds close in to bite (weaving as they come, turret firing); the others hold their preferred range
        const radial = this.flesh ? (this.retreatT > 0 ? -0.9 : dist > 1.35 ? 1 : 0) : dist < rmin ? -1 : dist > (rmin + rmax) / 2 ? 0.6 : 0;
        want.copy(side).multiplyScalar(this.flesh ? (this.retreatT > 0 ? 0.9 : dist > 5 ? 0.45 : 0.15) : this.type === 'dog' ? 1 : 0.7).addScaledVector(to, radial);
        if (!W.isOpen(this.pos.x + want.x * 1.2, this.pos.z + want.z * 1.2)) { this.strafe *= -1; want.set(0, 0, 0).addScaledVector(to, radial); }
        if (this.burstLeft > 0 && this.type !== 'dog') speed *= 0.45;
      }
      // facing
      // a running flesh hound faces where it is going (its legs only run forward: facing the player while weaving in or
      // backing off made the paws slide sideways or backward); its head and turret still track the target. Slow,
      // close or biting, it squares up to the target as before.
      const fleshRun = this.flesh && !B && Math.hypot(this.vel.x, this.vel.z) > 1.5;
      const faceTo = (B && B.charging > 0) ? Math.atan2(B.cx, B.cz) : fleshRun ? Math.atan2(this.vel.x, this.vel.z) : (this.state === 'engage' || this.losT > 0.2) ? Math.atan2(T.pos.x - this.pos.x, T.pos.z - this.pos.z) : (want.lengthSq() > 0.01 ? Math.atan2(want.x, want.z) : this.yaw);
      let dy = faceTo - this.yaw; while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2;
      this.yaw += dy * Math.min(1, dt * (fleshRun ? 30 : this.type === 'dog' ? 10 : 6));   // running: stay tight on the (already smoothed) velocity, any lag is sideways paw slide
      this.anim.aimPitch = Math.atan2(tc.y - eye.y, Math.max(1, dist)) * (hasLOS ? 1 : 0);
      this._combat(dt, T, hasLOS, dist);
    }
    // separation
    for (const o of g.bots) { if (o === this || !o.alive) continue; const dx = this.pos.x - o.pos.x, dz = this.pos.z - o.pos.z; const d2 = dx * dx + dz * dz; const rr = this.radius + o.radius + 0.3; if (d2 < rr * rr && d2 > 1e-4) { const d = Math.sqrt(d2); want.x += dx / d * 0.8; want.z += dz / d * 0.8; } }
    if (want.lengthSq() > 1) want.normalize();
    const crouching = this.anim.crouch > 0.5; if (crouching) speed *= 0.4;
    if (this.stagger > 0) speed *= 0.2;
    const tv = _v2.copy(want).multiplyScalar(speed);
    this.vel.x += (tv.x - this.vel.x) * Math.min(1, dt * 6); this.vel.z += (tv.z - this.vel.z) * Math.min(1, dt * 6);
    this.pos.x += this.vel.x * dt; this.pos.z += this.vel.z * dt;
    const gy = W.collide(this.pos, this.radius, this.height, 0.4); this.pos.y += (gy - this.pos.y) * Math.min(1, dt * 12);
    if (this.type === 'dog') { // wedged on a corner: hop sideways, like the Drowned do
      const l = this.lastPos || (this.lastPos = this.pos.clone()); this.stuckT = want.lengthSq() > 0.2 && dist > 1.8 && this.pos.distanceToSquared(l) < (0.5 * dt) ** 2 ? (this.stuckT || 0) + dt : 0; l.copy(this.pos);
      if (this.stuckT > 0.8) { this.pos.x += (Math.random() - 0.5) * 0.7; this.pos.z += (Math.random() - 0.5) * 0.7; W.collide(this.pos, this.radius, this.height, 0.4); this.navPath = null; this.stuckT = 0; }
    }
    // animation
    const sp = Math.hypot(this.vel.x, this.vel.z); const ns = Math.min(1, sp / Math.max(2.5, cfg.speed));
    this.anim.speed += (ns - this.anim.speed) * Math.min(1, dt * 8);
    this.anim.phase += dt * (this.type === 'dog' ? 12 : 7.5 * (this.type === 'boss' || this.type === 'exo' ? 0.6 : 1)) * Math.max(0.25, ns) * (sp > 0.3 ? 1 : 0);
    this.anim.recoil *= Math.exp(-dt * 14); this.anim.slam = Math.max(0, this.anim.slam - dt * 2);
    this.rig.position.copy(this.pos); this.rig.rotation.y = this.yaw;
    this.rig.rotation.x = this.flinch * -0.12;
    if (this.type === 'dog') {
      const ty = T ? Math.atan2(T.pos.x - this.pos.x, T.pos.z - this.pos.z) - this.yaw : 0;
      if (this.flesh) animateHound(this.rig, this.anim, Math.atan2(Math.sin(ty), Math.cos(ty)), this.anim.aimPitch, dt, sp);   // mixer: clip speed follows real ground speed
      else animateDog(this.rig, this.anim.phase, this.anim.speed, Math.atan2(Math.sin(ty), Math.cos(ty)), this.anim.aimPitch);
    } else animateHumanoid(this.rig, this.anim, dt);
    this.rig.updateMatrixWorld(true); // keep hit spheres in sync with the pose this frame
    // footsteps
    if (sp > 0.6) { this.stepT -= dt * sp * (this.type === 'dog' ? 1.5 : 0.55); if (this.stepT <= 0) { this.stepT = 1; this._step(); } }
  }
  _netUpdate(dt) {
    const g = this.game, A = this.anim, B = this.boss;
    if (!this.alive) { this._deadUpdate(dt); return; }
    const k = 1 - Math.exp(-dt * 12), ox = this.pos.x, oz = this.pos.z; this.pos.lerp(this.netT, k);
    let dy = this.netYaw - this.yaw; while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2; this.yaw += dy * Math.min(1, k * 1.4);
    if (dt > 0) { this.vel.x += ((this.pos.x - ox) / dt - this.vel.x) * Math.min(1, dt * 10); this.vel.z += ((this.pos.z - oz) / dt - this.vel.z) * Math.min(1, dt * 10); }
    this.flinch = Math.max(0, this.flinch - dt * 5);
    if (B) { // phase changes: the chest core opens at II, burns hot at III
      const ph = this.netF & 3; if (ph > B.phase) { B.phase = ph; if (ph === 2 && this.J.chestCore) this.J.chestCore.visible = true; if (ph === 3 && this.J.core) { this.J.core.material = this.J.core.material.clone(); this.J.core.material.emissiveIntensity = 2.0; } g.audio.play('boss_roar', { pos: this.pos, vol: 1.2, ref: 30 }); g.shake(0.6); g.fx.shockwave(this.pos, 14, 0.9, '#ff7040'); }
      B.trans = this.netF & 4 ? 1 : 0; B.charging = this.netF & 8 ? 1 : 0; A.slam = this.netA;
    } else if (this.flesh) { if (this.netA > (A.bite || 0) + 0.2 && !(A.bite > 0.05)) g.audio.play('zattack', { pos: this.pos, vol: 0.9, ref: 8, rate: 1.5 }); A.bite = this.netA; }
    const sp = Math.hypot(this.vel.x, this.vel.z); A.speed += (this.netSp - A.speed) * Math.min(1, dt * 8);
    A.phase += dt * (this.type === 'dog' ? 12 : 7.5 * (this.type === 'boss' ? 0.6 : 1)) * Math.max(0.25, A.speed) * (sp > 0.3 ? 1 : 0); A.recoil *= Math.exp(-dt * 14);
    this.rig.position.copy(this.pos); this.rig.rotation.y = this.yaw; this.rig.rotation.x = this.flinch * -0.12;
    if (this.type === 'dog') {
      let T = null, bd = 1e9; for (const p of g.net ? g.net.players() : [g.player]) { if (!p.alive || p.dead) continue; const d = p.pos.distanceToSquared(this.pos); if (d < bd) { bd = d; T = p; } }
      const ty = T ? Math.atan2(T.pos.x - this.pos.x, T.pos.z - this.pos.z) - this.yaw : 0; const tw = Math.atan2(Math.sin(ty), Math.cos(ty));
      if (this.flesh) animateHound(this.rig, A, tw, 0, dt, sp); else animateDog(this.rig, A.phase, A.speed, tw, 0);
    } else animateHumanoid(this.rig, A, dt);
    this.rig.updateMatrixWorld(true);
    if (sp > 0.6) { this.stepT -= dt * sp * (this.type === 'dog' ? 1.5 : 0.55); if (this.stepT <= 0) { this.stepT = 1; this._step(); } }
  }
  _step() {
    const a = this.game.audio; const p = this.pos;
    if (this.type === 'exo' || this.type === 'boss') { a.play('exo_step', { pos: p, vol: this.type === 'boss' ? 1 : 0.7, ref: 10 }); if (this.type === 'boss') this.game.shake(0.12 * Math.max(0, 1 - p.distanceTo(this.game.player.pos) / 25)); }
    else if (this.flesh) a.play(Math.random() < 0.5 ? 'step0' : 'step1', { pos: p, vol: 0.32, ref: 4, max: 6, rate: 1.35 });
    else if (this.type === 'dog') a.play('dog_step', { pos: p, vol: 0.5, ref: 4 });
    else a.play(Math.random() < 0.5 ? 'step0' : 'step1', { pos: p, vol: 0.45, ref: 4, max: 6 });
  }
  _combat(dt, T, hasLOS, dist) {
    const g = this.game, cfg = this.cfg, B = this.boss;
    if (B) { this._bossLogic(dt, T, hasLOS, dist); if (B.trans > 0 || B.charging > 0) return; }
    if (this.flesh) this._bite(dt, T, dist);
    // exo rockets
    if ((this.type === 'exo' || (B && B.phase >= 1)) && hasLOS && dist > 7) {
      this.rocketT -= dt;
      if (this.rocketT <= 0) {
        this.rocketT = this.type === 'boss' ? (B.phase === 3 ? 4 : 6) : 7 + Math.random() * 3;
        const n = this.type === 'boss' ? (B.phase >= 2 ? 3 : 2) : 1;
        for (let i = 0; i < n; i++) g.after(i * 0.26, () => { if (this.alive && T.alive) this._fireRocket(T); });
      }
    }
    if (!hasLOS) { this.burstLeft = 0; return; }
    this.cool -= dt;
    if (this.burstLeft <= 0 && this.cool <= 0 && this.losT > cfg.react * (g.mode.reactMul || 1)) {
      this.burstLeft = cfg.burst[0] + Math.floor(Math.random() * (cfg.burst[1] - cfg.burst[0] + 1));
      this.burstT = this.type === 'exo' || this.type === 'boss' ? 0.45 : 0; // minigun spin-up
      if ((this.type === 'exo' || this.type === 'boss') && this.burstT > 0) g.audio.play('hydraulic', { pos: this.pos, vol: 0.6, ref: 8 });
      if (this.type === 'merc' && Math.random() < 0.3) this.crouchT = 1.5;
    }
    this.crouchT -= dt; this.anim.crouch += ((this.crouchT > 0 ? 1 : 0) - this.anim.crouch) * Math.min(1, dt * 8);
    if (this.burstLeft > 0) {
      this.burstT -= dt;
      if (this.burstT <= 0) {
        this.burstT = cfg.rof; this.burstLeft--;
        if (this.type === 'robot') this._fireBolt(T); else this._fireHitscan(T, dist);
        if (this.burstLeft <= 0) this.cool = cfg.cool[0] + Math.random() * (cfg.cool[1] - cfg.cool[0]);
      }
    }
  }
  // flesh hounds: lunge and bite at close range (the turret keeps working at any range)
  // a hound sees (and shoots) through chain-link but has to run round it; checked ~7 times a second
  _fenced(dt, T) { this.fenceT = (this.fenceT || 0) - dt; if (this.fenceT <= 0) { this.fenceT = 0.14; this.fenced = this.game.world.walkBlocked(this.pos, T.pos); } return this.fenced; }
  _bite(dt, T, dist) {
    const g = this.game; this.biteCD -= dt; this.retreatT = Math.max(0, (this.retreatT || 0) - dt);
    if (this.biteT > 0) {
      this.biteT -= dt; const k = 1 - this.biteT / 0.42; this.anim.bite = Math.sin(Math.min(1, k) * Math.PI);
      if (!this.bitHit && k > 0.45) {
        this.bitHit = true;
        if (T.alive && dist < (T.pos.y > this.pos.y + 0.3 ? 2.6 : 2.0)) {
          const dir = new THREE.Vector3(T.pos.x - this.pos.x, 0, T.pos.z - this.pos.z).normalize();
          g.damage(T, this.cfg.bite || 25, { source: this, kind: 'melee', dir, knock: 5 }); g.audio.play('hit_flesh', { pos: T.pos, vol: 0.8, ref: 6 });
        }
      }
      if (this.biteT <= 0) { this.anim.bite = 0; this.retreatT = 0.6 + Math.random() * 0.5; }   // hit and run: peel off and circle before the next lunge
      return;
    }
    const up = T.pos.y > this.pos.y + 0.3 ? 0.65 : 0;   // a player up on a crate or barrier: the lunge reaches up and over its edge
    if (this.biteCD <= 0 && dist < 1.75 + up && T.alive && !this.game.world.walkBlocked(this.pos, T.pos)) {
      this.biteT = 0.42; this.bitHit = false; this.biteCD = 1.7 + Math.random() * 0.8;
      this.game.audio.play('zattack', { pos: this.pos, vol: 0.9, ref: 8, rate: 1.45 + Math.random() * 0.2 });
    }
  }
  muzzlePos(out) { if (this.J.muzzle) { this.J.muzzle.getWorldPosition(out); return out; } return this.headPos(out); }
  _fireHitscan(T, dist) {
    const g = this.game; const cfg = this.cfg; const from = this.muzzlePos(new THREE.Vector3());
    const tc = T.center(new THREE.Vector3());
    // fairness model: hit chance by distance, target motion and stance
    let chance = cfg.acc * Math.min(1.2, 12 / Math.max(6, dist));
    const tsp = Math.hypot(T.vel.x, T.vel.z);
    if (tsp > 5) chance *= 0.65; if (T.sliding) chance *= 0.5; if (T.airborne) chance *= 0.7; if (T.crouched) chance *= 0.75;
    chance *= g.mode.enemyAccMul || 1;
    const hit = Math.random() < chance;
    const to = tc.clone();
    if (!hit) { to.x += (Math.random() - 0.5) * 2.2; to.y += (Math.random() - 0.3) * 1.4; to.z += (Math.random() - 0.5) * 2.2; }
    const dir = to.clone().sub(from).normalize();
    const wh = g.world.raycast(from, dir, 120);
    let end;
    if (hit && (!wh || wh.t > from.distanceTo(tc) - 0.3)) {
      end = tc; g.damage(T, cfg.dmg, { source: this, kind: 'bullet', dir, point: tc });
    } else {
      end = wh ? from.clone().addScaledVector(dir, wh.t) : from.clone().addScaledVector(dir, 80);
      if (wh) { g.fx.impact(end, { x: wh.nx, y: wh.ny, z: wh.nz }, wh.mat, { decal: Math.random() < 0.5 }); if (Math.random() < 0.3) g.audio.play(wh.mat === 'metal' ? 'impact_metal' : 'impact_concrete', { pos: end, vol: 0.5, max: 4 }); }
      if (T.isPlayer && Math.random() < 0.35) g.audio.play('flyby', { pos: tc, vol: 0.6, max: 3 });
    }
    g.fx.tracer(from, end, 'e'); g.fx.muzzle(from, dir, this.type === 'boss'); if (g.net && g.net.isHost) g.net.botShot(this, end);
    g.audio.play(this.type === 'dog' ? 'dog_turret' : (this.type === 'exo' || this.type === 'boss') ? 'minigun' : 'merc_shot', { pos: from, vol: this.type === 'merc' ? 0.8 : 0.7, ref: 12, max: 10 });
    this.anim.recoil = 1;
  }
  _fireBolt(T) {
    const g = this.game; const from = this.muzzlePos(new THREE.Vector3()); const tc = T.center(new THREE.Vector3());
    const lead = tc.clone().addScaledVector(T.vel, from.distanceTo(tc) / 38 * 0.6);
    lead.x += (Math.random() - 0.5) * 0.8; lead.y += (Math.random() - 0.5) * 0.5; lead.z += (Math.random() - 0.5) * 0.8;
    const dir = lead.sub(from).normalize();
    g.spawnProjectile('bolt', from, dir.multiplyScalar(38), this);
    g.audio.play('robot_bolt', { pos: from, vol: 0.8, ref: 10, max: 6 }); this.anim.recoil = 1;
    g.fx.flash(from, 3, 5, 0.08, '#6fe0ff');
  }
  _fireRocket(T) {
    const g = this.game; const from = new THREE.Vector3(); (this.J.pod || this.J.head).getWorldPosition(from); from.y += 0.2;
    const tc = T.center(new THREE.Vector3()); tc.x += (Math.random() - 0.5) * 2; tc.z += (Math.random() - 0.5) * 2; tc.y -= 0.6;
    const dir = tc.sub(from).normalize(); g.spawnProjectile('erocket', from, dir.multiplyScalar(24), this);
    g.audio.play('rl_shot', { pos: from, vol: 0.7, ref: 12 });
  }
  _bossLogic(dt, T, hasLOS, dist) {
    const g = this.game, B = this.boss; const frac = this.hp / this.maxHp;
    const want = frac > 0.66 ? 1 : frac > 0.33 ? 2 : 3;
    if (want > B.phase) {
      B.phase = want; B.trans = 2.2; this.burstLeft = 0; g.audio.play('boss_roar', { pos: this.pos, vol: 1.2, ref: 30 }); g.shake(0.6);
      g.fx.shockwave(this.pos, 14, 0.9, '#ff7040'); g.onBossPhase(B.phase);
      if (B.phase === 2 && this.J.chestCore) this.J.chestCore.visible = true;
      if (B.phase === 3) { this.J.core.material = this.J.core.material.clone(); this.J.core.material.emissiveIntensity = 2.0; }
    }
    if (B.trans > 0) return;
    // stomp / slam shockwave (jumpable)
    B.slamT -= dt;
    if (B.slamT <= 0 && (dist < 9 || B.phase === 3)) {
      B.slamT = B.phase === 3 ? 6 : 8; this.anim.slam = 1;
      g.after(0.45, () => { if (!this.alive) return; g.audio.play('stomp', { pos: this.pos, vol: 1.3, ref: 25 }); g.shake(0.7); g.addHazardRing(this.pos.clone(), B.phase === 3 ? 30 : 16, 16, 30, this); g.fx.shockwave(this.pos, 4, 0.5, '#ffb070'); });
    }
    // phase 3 charge
    if (B.phase === 3) {
      B.chargeT -= dt;
      if (B.chargeT <= 0 && hasLOS && dist > 8 && dist < 30) { B.chargeT = 7; B.charging = 1.3; B.chargeHit = false; const d = _v.set(T.pos.x - this.pos.x, 0, T.pos.z - this.pos.z).normalize(); B.cx = d.x; B.cz = d.z; g.audio.play('boss_roar', { pos: this.pos, vol: 0.7, ref: 25, rate: 1.3 }); }
    }
    // summons
    B.summonT -= dt;
    if (B.summonT <= 0 && B.phase >= 2) { B.summonT = B.phase === 3 ? 20 : 26; g.mode.bossSummon && g.mode.bossSummon(B.phase); }
  }
  onHit(dmg, info) {
    this.flinch = Math.min(1, this.flinch + dmg / 60);
    if ((this.type === 'exo') && info.part === 'weak' && dmg > 40) this.stagger = 0.6;
    if (this.type === 'merc' && Math.random() < 0.3) this.strafe *= -1;
    this.cool = Math.max(this.cool, 0.15);
    if (info.source && info.source !== this && (!this.target || Math.random() < 0.5)) this.target = info.source;
  }
  die(info) {
    this.alive = false; this.dead = 0; this.deathDir = info.dir ? info.dir.clone() : new THREE.Vector3(0, 0, 1); this.fallSign = Math.random() < 0.5 ? 1 : -1;
    const g = this.game; const c = this.center(new THREE.Vector3());
    if (this.flesh) { g.fx.blood(c, this.deathDir, 2.2); g.fx.robotBurst(c.clone().setY(c.y + 0.3), 0.5); g.audio.play('zdie', { pos: c, vol: 1, ref: 10, rate: 1.55 }); g.audio.play('robot_die', { pos: c, vol: 0.45, ref: 8 }); this.anim.bite = 0; if (this.rig.userData.mix) this.rig.userData.mix.mixer.stopAllAction(); }
    else if (this.type === 'dog') { g.fx.robotBurst(c, 1); g.audio.play('robot_die', { pos: c, vol: 1, ref: 10 }); g.fx.explosion(c, 3, 0.4); this.rig.visible = false; }
    else if (this.type === 'robot') { g.fx.robotBurst(c, 0.7); g.audio.play('robot_die', { pos: c, vol: 1, ref: 10 }); }
    else if (this.type === 'exo' || this.type === 'boss') { g.audio.play('hydraulic', { pos: c, vol: 1, ref: 12, rate: 0.6 }); }
    else g.fx.blood(c, this.deathDir, 1.5);
  }
  _deadUpdate(dt) {
    const g = this.game; this.dead += dt;
    if (this.flesh) { animateHoundDeath(this.rig, this.dead, this.fallSign, this.pos.y); this.rig.updateMatrixWorld(true); if (this.dead > 4.2) { this.remove(); this.gone = true; } return; }
    if (this.type === 'dog') { if (this.dead > 0.1) this.remove(); return; }
    const big = this.type === 'exo' || this.type === 'boss';
    const fallDur = big ? 1.2 : 0.55; const k = Math.min(1, this.dead / fallDur); const e = k * k;
    // topple away from the shot direction
    const away = Math.atan2(this.deathDir.x, this.deathDir.z) - this.yaw; const fwd = Math.cos(away) >= 0 ? 1 : -1;
    this.rig.rotation.x = fwd * e * Math.PI / 2 * 0.98; this.rig.rotation.z = this.fallSign * e * 0.25;
    if (this.J.hips) { this.J.hips.position.y = 0.98 * (1 - e * 0.5) * (this.type === 'merc' ? 1 : 1); }
    if (this.J.lUpper) { this.J.lUpper.rotation.x = -e * 2.2; this.J.rUpper.rotation.x = -e * 1.6; this.J.lThigh.rotation.x = e * 0.3; this.J.rShin.rotation.x = e * 0.6; }
    this.pos.y = Math.max(0, this.pos.y - dt * 2); this.rig.position.y = this.pos.y + e * 0.15;
    if (big && this.dead > 1.1 && !this.blown) {
      this.blown = true; const c = this.center(new THREE.Vector3()); g.fx.explosion(c, this.type === 'boss' ? 10 : 5, this.type === 'boss' ? 2.5 : 1); g.audio.play('explosion', { pos: c, vol: 1.3, ref: 20 }); g.shake(this.type === 'boss' ? 1.2 : 0.5);
      g.fx.robotBurst(c, this.type === 'boss' ? 2 : 1);
    }
    if (this.dead > 4) this.rig.position.y -= (this.dead - 4) * 0.6;
    if (this.dead > 5.5) { this.remove(); this.gone = true; }
  }
}
