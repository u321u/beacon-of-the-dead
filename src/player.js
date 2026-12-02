import * as THREE from 'three';
import { WEAPONS, weaponStats, MELEE_T, MELEE_HIT } from './weapons.js';
import { buildShadowBody, animateHumanoid } from './characters.js';

const _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _d = new THREE.Vector3(), _o = new THREE.Vector3();
export const PLAYER_DAMAGE_MULT = 1.25;
// upgraded shot per gun sound (audio.js up_shot*): rifles, light guns (pistol / smg / revolver), shotguns
const UP_SHOT = { ar_shot: 'up_shot', lmg_shot: 'up_shot', dmr_shot: 'up_shot', pistol_shot: 'up_shot_light', smg_shot: 'up_shot_light', revolver_shot: 'up_shot_light', sg_shot: 'up_shot_heavy' };

export class Player {
  constructor(game) {
    this.game = game; this.isPlayer = true; this.team = 'player'; this.name = 'YOU'; this.id = 0;
    this.pos = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.yaw = 0; this.pitch = 0;
    this.shadowBody = buildShadowBody(); this.sbAnim = { phase: 0, speed: 0, aimPitch: 0, recoil: 0, crouch: 0, kind: 'operator' };
    this.reset();
  }
  reset(full = true) {
    const A = this.game.augs;
    this.alive = true; this.maxHp = 100 + 20 * (A.hp || 0); this.hp = this.maxHp; this.maxArmor = 150 + 25 * (A.armor || 0); this.armor = this.maxArmor;
    this.armorBroken = false; this.sinceDamage = 99; this.recharging = false;
    this.vel.set(0, 0, 0); this.grounded = true; this.sliding = 0; this.slideCD = 0; this.crouchAmt = 0; this.airborne = false; this.crouched = false;
    this.eye = 1.65; this.height = 1.8; this.radius = 0.38; this.recoilP = 0; this.recoilY = 0; this.landT = 0;
    if (full) {
      this.inv = ['pistol']; this.up = new Set(); this.charges = {}; this.perks = new Set(); this.ammo = { pistol: { mag: 8, reserve: 80 } };
      this.cur = 'pistol'; this.last = 'pistol'; this.grenades = 2; this.sirens = 0; this.od = 0; this.kills = 0; this.deaths = 0; this.downed = 0;
      this.coopDown = false; this.coopDead = false;
    }
    this.fireCD = 0; this.reloadT = 0; this.reloadDur = 1; this.swapT = 0; this.swapDur = 0.2; this.swapKillWindow = 0; this.meleeCD = 0; this.nadeCD = 0;
    this.odActive = 0; this.stepT = 0; this.wasAir = false; this.fallV = 0;
    this.game.vm.setWeapon(this.cur, this.up.has(this.cur));
  }
  magSize(id) { return weaponStats(id, this.up.has(id)).mag; }
  get slot() { return { id: this.cur, up: this.up.has(this.cur) }; }
  slotOf(id) { return this.inv.includes(id) ? { id, up: this.up.has(id) } : null; }
  maxSlots() { return this.perks && this.perks.has('packmule') ? 3 : 2; }
  equip(id, fast = false) { if (id === this.cur) return; this.last = this.cur; this.cur = id; this.swapDur = fast ? 0.16 : 0.22; this.swapT = this.swapDur; this.reloadT = 0; this.fireCD = Math.max(this.fireCD, this.swapDur * 0.6); this.game.vm.setWeapon(id, this.up.has(id)); this.game.audio.play('swap', { vol: 0.7, rev: 0 }); this.swapKillWindow = 1.5; this.game.hud.weapon(this); }
  giveWeapon(id, up = false, silent = false) {
    if (!this.inv.includes(id)) { if (this.inv.length >= this.maxSlots()) { const i = this.inv.indexOf(this.cur); this.inv[i] = id; this.up.delete(this.cur); delete this.ammo[this.cur]; this.cur = null; } else this.inv.push(id); }
    if (up) this.up.add(id); const w = weaponStats(id, up); this.ammo[id] = { mag: w.mag, reserve: w.maxReserve };
    if (this.cur !== id) { this.last = this.cur && this.inv.includes(this.cur) ? this.cur : id; this.cur = null; this.equip(id); } else { this.game.vm.setWeapon(id, up); this.game.hud.weapon(this); }
    if (!silent) this.game.audio.play('swap', { vol: 0.8, rev: 0 });
  }
  // a resupply fills the magazine too: refilling only the reserve felt like the purchase did nothing
  refillWeapon(id) { const w = weaponStats(id, this.up.has(id)); this.ammo[id].reserve = w.maxReserve; this.ammo[id].mag = w.mag; this.game.hud.ammoPulse(); }
  needsAmmo(id) { const a = this.ammo[id], w = weaponStats(id, this.up.has(id)); return !!a && (a.reserve < w.maxReserve || a.mag < w.mag); }
  refillAll() { for (const id of this.inv) this.refillWeapon(id); this.grenades = 4; this.game.hud.weapon(this); }
  removeWeapon(id) {
    this.inv = this.inv.filter((x) => x !== id); this.up.delete(id); delete this.ammo[id];
    if (!this.inv.length) { this.inv = ['pistol']; this.ammo.pistol = { mag: 8, reserve: 40 }; }
    this.cur = null; this.equip(this.inv[0]); this.last = this.inv[this.inv.length - 1];
  }
  addPerk(id) {
    this.perks.add(id); this.game.vm.state.inject = 1; this.fireCD = 1.6; this.game.audio.play('perk_inject', { bus: 'ui', vol: 1 });
    if (id === 'ironhide') { this.maxArmor = 250; this.maxHp = 150; this.hp = this.maxHp; this.armor = this.maxArmor; }
    this.game.hud.perks(this);
  }
  losePerks() {
    // losing Loadbearer drops the third gun (never the one in hand)
    if (this.perks.has('packmule') && this.inv.length > 2) { const drop = this.inv.slice().reverse().find((id) => id !== this.cur); this.inv = this.inv.filter((id) => id !== drop); this.up.delete(drop); delete this.ammo[drop]; this.game.hud.weapon(this); }
    this.perks.clear(); this.maxArmor = 150; this.maxHp = 100; this.armor = Math.min(this.armor, this.maxArmor); this.hp = Math.min(this.hp, this.maxHp); this.game.hud.perks(this); }
  maxGrenades() { return 3 + (this.game.augs.nade || 0); }
  center(out = new THREE.Vector3()) { return out.set(this.pos.x, this.pos.y + this.height * 0.62, this.pos.z); }
  eyePos(out = new THREE.Vector3()) { return out.set(this.pos.x, this.pos.y + this.eye, this.pos.z); }
  get weapon() { return weaponStats(this.cur, this.up.has(this.cur)); }
  forward(out) { return out.set(-Math.sin(this.yaw) * Math.cos(this.pitch), Math.sin(this.pitch), -Math.cos(this.yaw) * Math.cos(this.pitch)); }

  update(dt, A) {
    const g = this.game, W = g.world, aug = g.augs;
    if (!this.alive) return;
    // look
    const assist = A.padActive && g.settings.aimAssist !== false ? this._aimAssist(A, dt) : null;
    this.yaw -= A.lookX * (assist ? assist.slow : 1); this.pitch -= A.lookY * (assist ? assist.slow : 1);
    if (assist && assist.pull) { this.yaw += assist.dy * assist.pull; this.pitch += assist.dp * assist.pull; }
    this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch));
    // recoil recovery
    // recoil recovery: drift the pitch back down toward where the player was aiming
    const back = this.recoilP * (1 - Math.exp(-dt * 6)); this.pitch -= back; this.recoilP -= back;

    // ---------- movement ----------
    const speedMul = (1 + 0.07 * (aug.speed || 0)) * (this.perks.has('longstride') ? 1.14 : 1);
    if (this.downed > 0) { A.sprint = false; A.jump = false; A.crouchPressed = false; }
    const wantSprint = A.sprint && A.moveY < -0.3 && !A.aim;
    const sprint = wantSprint && !this.sliding && this.crouchAmt < 0.5;
    // slide: crouch pressed while sprinting & grounded
    if (A.crouchPressed && this.grounded && !this.sliding && this.slideCD <= 0 && Math.hypot(this.vel.x, this.vel.z) > 6.2) {
      this.sliding = 0.85; this.slideCD = 0.5; const f = _v.set(this.vel.x, 0, this.vel.z).normalize();
      this.vel.x = f.x * 12.5 * speedMul; this.vel.z = f.z * 12.5 * speedMul; g.audio.play('slide', { vol: 0.8, rev: 0.3, max: 2 }); g.shake(0.08);
    }
    this.slideCD -= dt;
    const crouchHeld = A.crouch && !this.sliding;
    const fwd = _v.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw)), right = _v2.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const wish = _d.set(0, 0, 0).addScaledVector(fwd, -A.moveY).addScaledVector(right, A.moveX); const wl = wish.length(); if (wl > 1) wish.divideScalar(wl);
    const adsSlow = A.aim ? 0.62 : 1;
    let maxSpeed = (sprint ? 8.4 : 5.3) * speedMul * adsSlow; if (crouchHeld || this.crouchAmt > 0.5) maxSpeed = 2.7 * speedMul;
    const wade = this.game.world.slowAt; if (wade) maxSpeed *= wade(this.pos.x, this.pos.z); // flood water (Saltmarrow tide)
    if (this.sliding > 0) {
      this.sliding -= dt; const fr = Math.exp(-dt * 1.6); this.vel.x *= fr; this.vel.z *= fr;
      this.vel.addScaledVector(wish, dt * 3); // slight steering
      if (this.sliding <= 0 || Math.hypot(this.vel.x, this.vel.z) < 3.5) this.sliding = 0;
    } else if (this.grounded) {
      const accel = 14, tx = wish.x * maxSpeed, tz = wish.z * maxSpeed;
      this.vel.x += (tx - this.vel.x) * Math.min(1, dt * accel); this.vel.z += (tz - this.vel.z) * Math.min(1, dt * accel);
    } else {
      // air control
      this.vel.x += wish.x * dt * 9; this.vel.z += wish.z * dt * 9; const hs = Math.hypot(this.vel.x, this.vel.z); const cap = Math.max(maxSpeed, 8.4 * speedMul); if (hs > cap) { this.vel.x *= cap / hs; this.vel.z *= cap / hs; }
    }
    if (A.jump && this.grounded) { this.vel.y = 6.6; this.grounded = false; if (this.sliding) { this.sliding = 0; this.vel.x *= 1.08; this.vel.z *= 1.08; } g.audio.play('jump', { vol: 0.7, rev: 0.2 }); }
    this.vel.y -= 20 * dt;
    this.pos.addScaledVector(this.vel, dt);
    const crouchTarget = this.sliding > 0 ? 1.2 : crouchHeld ? 1 : 0;
    this.crouchAmt += (crouchTarget - this.crouchAmt) * Math.min(1, dt * 12);
    this.crouched = this.crouchAmt > 0.5;
    this.height = 1.8 - Math.min(1, this.crouchAmt) * 0.65;
    const gy = W.collide(this.pos, this.radius, this.height, 0.45);
    if (this.pos.y <= gy) {
      if (!this.grounded && this.vel.y < -4) { const imp = Math.min(1, -this.vel.y / 14); this.landT = imp; g.vm.state.land = imp; g.audio.play('land', { vol: 0.5 + imp * 0.5, rev: 0.3 }); g.shake(imp * 0.15); }
      this.pos.y = gy; this.vel.y = Math.max(0, this.vel.y); this.grounded = true;
    } else if (this.pos.y > gy + 0.05) this.grounded = false;
    this.airborne = !this.grounded;
    if (this.invuln > 0) this.invuln -= dt;
    const targetEye = this.eyeTo != null ? this.eyeTo : this.downed > 0 ? 0.55 : this.sliding > 0 ? 0.85 : 1.65 - Math.min(1, this.crouchAmt) * 0.6;
    if (this.downed > 0) { this.vel.x *= 0.35; this.vel.z *= 0.35; }
    this.eye += (targetEye - this.eye) * Math.min(1, dt * 14);
    // footsteps
    const hs = Math.hypot(this.vel.x, this.vel.z);
    if (this.grounded && !this.sliding && hs > 1) { this.stepT -= dt * hs * 0.36; if (this.stepT <= 0) { this.stepT = 1; g.audio.play(Math.random() < 0.5 ? 'step0' : 'step1', { vol: this.crouched ? 0.25 : 0.55, rev: 0.25, max: 3 }); } }

    // ---------- armor ----------
    this.sinceDamage += dt;
    const delay = Math.max(0.4, 1.0 - 0.15 * (aug.regen || 0)), rate = 55 + 10 * (aug.regen || 0);
    const wasRecharging = this.recharging;
    if (this.sinceDamage >= delay && this.armor < this.maxArmor) {
      this.armor = Math.min(this.maxArmor, this.armor + rate * dt); this.recharging = true;
      if (!wasRecharging) g.audio.play('armor_charge', { vol: 0.7, rev: 0, max: 1 });
      if (this.armor >= this.maxArmor) { this.recharging = false; this.armorBroken = false; g.audio.play('armor_full', { vol: 0.6, rev: 0 }); g.hud.armorFull(); }
    } else this.recharging = false;
    if (this.armor > 0) this.armorBroken = false;

    // ---------- weapons ----------
    this._weapons(dt, A);
    // overdrive
    if (this.odActive > 0) { this.odActive -= dt; if (this.odActive <= 0) { this.odActive = 0; g.audio.play('od_off', { bus: 'ui', vol: 0.8 }); g.hud.overdrive(false); } }
    else if (A.overdrive && this.od >= 1) { this.od = 0; this.odActive = 8 + 1.5 * (aug.od || 0); g.audio.play('od_on', { bus: 'ui', vol: 1 }); g.hud.overdrive(true); g.shake(0.25); g.hitStop(0.06); }

    // shadow body
    const sb = this.shadowBody; sb.position.set(this.pos.x, this.pos.y, this.pos.z); sb.rotation.y = this.yaw + Math.PI;
    this.sbAnim.speed = Math.min(1, hs / 6); this.sbAnim.phase += dt * hs * 1.35; this.sbAnim.crouch = Math.min(1, this.crouchAmt); this.sbAnim.aimPitch = this.pitch;
    animateHumanoid(sb, this.sbAnim, dt);
  }

  _weapons(dt, A) {
    const g = this.game, vm = g.vm, aug = g.augs; const w = this.weapon; const am = this.ammo[this.cur];
    this.fireCD -= dt; this.meleeCD -= dt; this.nadeCD -= dt; this.swapKillWindow -= dt;
    if (this.swapT > 0) this.swapT -= dt;
    // switching
    let next = null;
    const INV = this.inv; if (vm.state.inject > 0 || this.downed > 0) { A.swap = false; A.slot = -1; A.cycle = 0; }
    if (A.swap) next = INV.includes(this.last) && this.last !== this.cur ? this.last : INV.find((x) => x !== this.cur);
    if (A.slot >= 0) next = INV[A.slot];
    if (A.cycle) { const i = INV.indexOf(this.cur); next = INV[(i + A.cycle + INV.length) % INV.length]; }
    if (next && next !== this.cur) this.equip(next, A.swap);
    const W2 = this.weapon, am2 = this.ammo[this.cur];
    const od = this.odActive > 0;
    // reload
    const relMul = (1 - 0.15 * (aug.reload || 0)) * (this.perks.has('quickhands') ? 0.5 : 1);
    if (!od && A.reload && this.reloadT <= 0 && am2.mag < this.magSize(this.cur) && am2.reserve > 0) this._startReload(relMul);
    if (this.reloadT > 0) {
      const prev = this.reloadT; this.reloadT -= dt;
      if (W2.shellReload) {
        if (this.reloadT <= 0) {
          am2.mag++; am2.reserve--; g.audio.play('shell_in', { vol: 0.7, rev: 0 }); g.hud.ammoPulse();
          if (am2.mag < this.magSize(this.cur) && am2.reserve > 0) this.reloadT = this.reloadDur; else { this.reloadT = 0; g.audio.play('sg_pump', { vol: 0.6, rev: 0 }); vm.state.pump = 1; }
        }
        if (A.firePressed && am2.mag > 0) this.reloadT = 0; // interrupt shell reload to fire
      } else {
        const k0 = 1 - prev / this.reloadDur, k1 = 1 - this.reloadT / this.reloadDur;
        if (k0 < 0.18 && k1 >= 0.18) g.audio.play('reload_out', { vol: 0.7, rev: 0 });
        if (k0 < 0.62 && k1 >= 0.62) g.audio.play('reload_in', { vol: 0.8, rev: 0 });
        if (k0 < 0.85 && k1 >= 0.85 && this.cur !== 'rl') g.audio.play('bolt', { vol: 0.7, rev: 0 });
        if (this.reloadT <= 0) { const need = this.magSize(this.cur) - am2.mag; const take = Math.min(need, am2.reserve); am2.mag += take; am2.reserve -= take; this.reloadT = 0; g.hud.ammoPulse(); }
      }
    }
    if (od && this.reloadT > 0 && !W2.shellReload) { am2.mag = this.magSize(this.cur); this.reloadT = 0; }
    // melee
    if (A.melee && this.meleeCD <= 0) { this._melee(); this.meleeCD = 0.55; }
    // grenade
    if (A.grenade && this.nadeCD <= 0 && this.grenades > 0) { this._grenade(); this.nadeCD = 0.7; }
    if (A.tactical && this.nadeCD <= 0 && this.sirens > 0) { this._grenade('siren'); this.nadeCD = 0.9; }
    // fire
    const rofMul = (1 + 0.1 * (aug.rof || 0)) * (od ? 1.6 : 1) * (this.perks.has('hammerfall') ? 1.33 : 1);
    const canFire = this.swapT <= this.swapDur * 0.35 && vm.state.melee <= 0 && vm.state.inject <= 0 && (W2.shellReload ? true : this.reloadT <= 0);
    if (W2.fish) { if (A.firePressed && canFire && this.fireCD <= 0) { this._fishSlap(); this.fireCD = W2.interval; } return; }   // no ammo, no damage, no hope
    const trigger = W2.auto ? A.fire : A.firePressed;
    if (trigger && canFire && this.fireCD <= 0) {
      if (am2.mag > 0 || od) {
        if (W2.shellReload && this.reloadT > 0) this.reloadT = 0;
        this._fire(W2, A.aim && this.sliding <= 0);
        if (!od) am2.mag--;
        this.fireCD = W2.interval / rofMul;
        if (am2.mag === 0 && am2.reserve > 0 && !od) this.game.after(0.25, () => { if (this.cur === W2.id && this.ammo[W2.id] && this.ammo[W2.id].mag === 0 && this.reloadT <= 0) this._startReload(relMul); });
      } else if (A.firePressed) { g.audio.play('dry', { vol: 0.6, rev: 0 }); this.fireCD = 0.25; if (am2.reserve > 0 && this.reloadT <= 0) this._startReload(relMul); }
    }
  }
  // Controller aim assist: the stick slows down over a zombie, and aiming down sights eases the
  // crosshair onto the nearest one in a small cone. Mouse and touch never get it.
  _aimAssist(A, dt) {
    const g = this.game; const e = this.eyePos(new THREE.Vector3()); let best = null, bestA = 0.16;
    for (const b of g.bots) {
      if (!b.alive || b.team !== 'enemy' || b.state === 'rise') continue;
      const c = b.center(new THREE.Vector3()); if (b.headPos && !b.crawler) c.lerp(b.headPos(new THREE.Vector3()), 0.35);
      const dx = c.x - e.x, dy = c.y - e.y, dz = c.z - e.z, d = Math.hypot(dx, dz); if (d > 45 || d < 0.5) continue;
      let ya = Math.atan2(-dx, -dz) - this.yaw; while (ya > Math.PI) ya -= Math.PI * 2; while (ya < -Math.PI) ya += Math.PI * 2;
      const pa = Math.atan2(dy, d) - this.pitch; const ang = Math.hypot(ya, pa) * Math.min(1.6, Math.max(0.6, d / 12)); // far targets get a tighter cone
      if (ang < bestA) { bestA = ang; best = { dy: ya, dp: pa, c }; }
    }
    const adsEdge = A.aim && !this._wasAim; this._wasAim = A.aim; if (adsEdge) this._snapT = 0.18;
    this._snapT = Math.max(0, (this._snapT || 0) - dt);
    if (!best || !g.world.lineOfSight(e, best.c)) return null;
    const slow = bestA < 0.07 ? 0.5 : 0.72;
    const pull = this._snapT > 0 ? Math.min(1, dt * 9) : A.aim && (Math.abs(A.moveX) + Math.abs(A.moveY) > 0.2) ? dt * 2.2 : 0;
    return { slow, pull, dy: best.dy, dp: best.dp };
  }
  _startReload(mul) { const w = this.weapon; this.reloadDur = w.reload * mul; this.reloadT = this.reloadDur; if (w.shellReload) this.reloadT = this.reloadDur * 1.2; }

  aimRay(spread) {
    const cam = this.game.camera; _o.copy(cam.position);
    const f = new THREE.Vector3(0, 0, -1).applyQuaternion(cam.quaternion);
    if (spread > 0) { const r = new THREE.Vector3(1, 0, 0).applyQuaternion(cam.quaternion), u = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion); const a = Math.random() * 6.28, m = Math.sqrt(Math.random()) * spread; f.addScaledVector(r, Math.cos(a) * m).addScaledVector(u, Math.sin(a) * m).normalize(); }
    return { o: _o.clone(), d: f };
  }
  _fire(w, ads) {
    const g = this.game, vm = g.vm, aug = g.augs;
    const moving = Math.hypot(this.vel.x, this.vel.z);
    let spread = ads ? w.ads : w.hip; if (!ads) spread *= 1 + moving * 0.06 + (this.airborne ? 0.8 : 0) - (this.crouched ? 0.3 : 0);
    if (this.perks.has('deadeye')) spread *= 0.6;
    const muzzle = vm.muzzleWorld(g.camera, new THREE.Vector3()); let shotEnd = null;   // co-op: where the shot went, for teammates' tracers
    if (w.projectile) {
      const r = this.aimRay(spread); const hit = g.traceShot(r.o, r.d, 200, true); const aim = r.o.clone().addScaledVector(r.d, hit ? hit.t : 200); shotEnd = aim.clone();
      const dir = aim.sub(muzzle).normalize();
      if (w.potato) { // lobbed: slight upward loft so it arcs into the crowd
        const v = dir.clone().multiplyScalar(38); v.y += 2.5; g.spawnProjectile('potato', muzzle.clone().addScaledVector(dir, 0.3), v, this); g.projectiles[g.projectiles.length - 1].w = w;
        g.audio.play('nade_throw', { vol: 0.8, rev: 0 }); g.fx.smoke.spawn(muzzle.x, muzzle.y, muzzle.z, dir.x * 2, dir.y * 2 + 0.5, dir.z * 2, 0.9, 0.18, 0.6, 0.85, 0.8, 0.7, { grow: 3, drag: 2 });
      } else if (w.ray) { g.spawnProjectile('ray', muzzle.clone().addScaledVector(dir, 0.2), dir.clone().multiplyScalar(75), this); g.projectiles[g.projectiles.length - 1].w = w; g.fx.flash(muzzle, 6, 5, 0.08, w.energy); }
      else { g.spawnProjectile('rocket', muzzle.clone().addScaledVector(dir, 0.3), dir.clone().multiplyScalar(48), this); g.projectiles[g.projectiles.length - 1].w = w; }
      if (!w.ray) g.fx.muzzle(muzzle, dir, true); g.shake(w.potato ? 0.12 : w.ray ? 0.06 : 0.18);
    } else if (w.chain) {
      // Tidecaller: a bolt that arcs from zombie to zombie
      const r = this.aimRay(0); const res = g.traceShot(r.o, r.d, 120); const end = res ? r.o.clone().addScaledVector(r.d, res.t) : r.o.clone().addScaledVector(r.d, 60);
      g.fx.tracer(muzzle, end, 'b'); g.fx.flash(end, 8, 8, 0.15, '#6fe0ff'); shotEnd = end;
      if (res && res.bot) {
        const hit = new Set(); let cur = res.bot; let dmg = w.dmg; let from = end;
        for (let n = 0; n <= w.chain && cur; n++) {
          hit.add(cur); const c = cur.center(new THREE.Vector3()); if (n) g.fx.tracer(from, c, 'b');
          g.damage(cur, dmg, { source: this, kind: 'bullet', part: 'body', dir: r.d.clone(), zap: true, point: c }); g.fx.impact(c, { x: 0, y: 1, z: 0 }, 'robot');
          from = c; dmg *= 0.85; let nb = null, nd = 7;
          for (const b of g.bots) { if (!b.alive || hit.has(b)) continue; const d = b.pos.distanceTo(cur.pos); if (d < nd) { nd = d; nb = b; } }
          cur = nb;
        }
      } else if (res) g.fx.impact(end, { x: res.nx, y: res.ny, z: res.nz }, 'robot');
      g.fx.muzzle(muzzle, r.d, true);
    } else {
      const hits = new Map();
      for (let p = 0; p < w.pellets; p++) {
        const r = this.aimRay(spread); const res = g.traceShot(r.o, r.d, 220);
        const end = res ? r.o.clone().addScaledVector(r.d, res.t) : r.o.clone().addScaledVector(r.d, 120);
        if (p < (w.pellets > 1 ? 4 : 1)) g.fx.tracer(muzzle, end, w.up ? 'b' : 'p'); if (p === 0) shotEnd = end;
        if (res && res.bot) {
          let dmg = w.dmg * res.mult * (1 + 0.12 * (aug.dmg || 0));
          if (this.perks.has('deadeye') && res.part === 'head') dmg *= 1.5;
          if (w.id === 'sg') dmg *= Math.max(0.35, 1 - Math.max(0, res.t - 10) / 22);
          const h = hits.get(res.bot) || { dmg: 0, part: 'body', point: end, dir: r.d }; h.dmg += dmg; if (res.part === 'head' || res.part === 'weak') h.part = res.part; h.point = end; hits.set(res.bot, h);
          g.fx.impact(end, { x: -r.d.x, y: -r.d.y, z: -r.d.z }, res.bot.type === 'merc' ? 'flesh' : 'robot');
          // shortcut: pierce ignores walls behind the first target (40 m), fine for zombie crowds; trace per victim if it matters
          if (w.pierce) {
            const behind = [];
            for (const b of g.bots) { if (!b.alive || b === res.bot || b.team !== 'enemy') continue; const c = b.center(new THREE.Vector3()).sub(r.o); const t = c.dot(r.d); if (t > res.t && t < res.t + 40 && c.addScaledVector(r.d, -t).lengthSq() < 0.5) behind.push([t, b]); }
            behind.sort((a, b) => a[0] - b[0]);
            for (const [t, b] of behind.slice(0, w.pierce)) { const pt = r.o.clone().addScaledVector(r.d, t); const h2 = hits.get(b) || { dmg: 0, part: 'body', point: pt, dir: r.d }; h2.dmg += w.dmg * (1 + 0.12 * (aug.dmg || 0)); hits.set(b, h2); g.fx.impact(pt, { x: -r.d.x, y: -r.d.y, z: -r.d.z }, 'robot'); }
          }
        } else if (res) {
          g.fx.impact(end, { x: res.nx, y: res.ny, z: res.nz }, res.mat, { decal: p < 6 });
          if (p === 0) { g.audio.play(res.mat === 'metal' ? 'impact_metal' : 'impact_concrete', { pos: end, vol: 0.6, max: 5 }); if (res.mat === 'metal' && Math.random() < 0.25) g.audio.play('ricochet', { pos: end, vol: 0.6, max: 2 }); }
        }
      }
      for (const [bot, h] of hits) g.damage(bot, h.dmg, { source: this, kind: 'bullet', part: h.part, point: h.point, dir: h.dir, weapon: w.id });
      g.fx.muzzle(muzzle, new THREE.Vector3(0, 0, -1).applyQuaternion(g.camera.quaternion), w.id === 'sg');
      // shell ejection to the right
      const ej = vm.ejectWorld(g.camera, new THREE.Vector3()); const rgt = new THREE.Vector3(1, 0, 0).applyQuaternion(g.camera.quaternion);
      const v = rgt.multiplyScalar(2.2 + Math.random()).add(new THREE.Vector3(0, 1.6 + Math.random(), 0)).add(this.vel.clone().multiplyScalar(0.9));
      (w.id === 'sg' ? g.fx.sgShells : g.fx.shells).spawn(ej, v, 2.2, 1, 20);
      if (w.id === 'sg') g.after(0.12, () => g.audio.play('sg_pump', { vol: 0.5, rev: 0 }));
    }
    // upgraded guns fire their own energy shot (by class); anything without one keeps the old pitched-down shot + zap
    const upSnd = w.up && UP_SHOT[w.sound];
    if (upSnd) g.audio.play(upSnd, { vol: 0.9, rev: 0.6, max: 6, rate: w.rate || 1 });
    else { g.audio.play(w.sound, { vol: w.id === 'ar' ? 0.75 : 0.95, rev: 0.6, max: 6, rate: (w.rate || 1) * (w.up ? 0.88 : 1) }); if (w.up) g.audio.play('zap', { vol: 0.25, rev: 0, max: 3, rate: 1.6 }); }
    vm.fireKick(w);
    const kick = w.recoil * (ads ? 0.6 : 1) * (this.crouched ? 0.75 : 1);
    this.pitch += kick; this.yaw += (Math.random() - 0.5) * w.yaw * 2; this.recoilP += kick;
    g.shake(w.id === 'ar' ? 0.025 : 0.09); g.hud.shotFired(w.id); g.input.rumble(w.id === 'ar' ? 0.2 : 0.6, 0.4, 60);
    if (g.net && shotEnd) g.net.shot(w, shotEnd);
  }
  // Soggy Steve: a limp overhand whack. Zero damage, no points; a zombie in reach barely flinches.
  _fishSlap() {
    const g = this.game, vm = g.vm; vm.state.flop = 1; vm.state.kick += 0.03; g.audio.play('whoosh', { vol: 0.45, rev: 0, rate: 0.65 });
    const f = this.forward(new THREE.Vector3()), eye = this.eyePos(new THREE.Vector3()); let best = null, bd = 2.4;
    for (const b of g.bots) { if (!b.alive || b.team !== 'enemy') continue; const c = b.center(_v); const d = c.distanceTo(eye); if (d > 2.4 + b.radius) continue; if (_v2.subVectors(c, eye).normalize().dot(f) < 0.55) continue; if (d < bd + b.radius) { bd = d; best = b; } }
    g.after(0.13, () => {
      g.audio.play('fish_slap', { vol: best ? 1 : 0.6, rev: 0.15, max: 3, rate: 0.9 + Math.random() * 0.2 });
      if (best && best.alive) { best.flinch = Math.min(1, (best.flinch || 0) + 0.1); if (Math.random() < 0.3) g.keeper.say('fish'); }
    });
  }
  _melee() {
    const g = this.game; g.vm.state.melee = 1; g.after(MELEE_T * 0.18, () => g.audio.play('whoosh', { vol: 0.8, rev: 0 }));   // whoosh with the slash, after the wind-up
    const f = this.forward(new THREE.Vector3()); const eye = this.eyePos(new THREE.Vector3());
    let best = null, bd = 2.6;
    for (const b of g.bots) { if (!b.alive) continue; const c = b.center(_v); const d = c.distanceTo(eye); if (d > 2.6 + b.radius) continue; const dir = _v2.subVectors(c, eye).normalize(); if (dir.dot(f) < 0.55) continue; if (d < bd + b.radius) { bd = d; best = b; } }
    if (best) {
      g.after(MELEE_HIT, () => {   // the blade connects mid-slash
        if (!best.alive) return; const c = best.center(new THREE.Vector3());
        g.damage(best, 95 * (1 + 0.12 * (g.augs.dmg || 0)), { source: this, kind: 'melee', part: 'body', point: c, dir: f });
        g.audio.play('melee_hit', { vol: 1, rev: 0.2 }); g.fx.impact(c, { x: -f.x, y: -f.y, z: -f.z }, best.type === 'merc' ? 'flesh' : 'robot'); g.shake(0.22);
        // weight on impact: a small camera kick (eases back like gun recoil) and a brief hit-stop
        this.pitch += 0.03; this.recoilP += 0.03; this.yaw += 0.012; if (g.hitStop) g.hitStop(0.045);
        // lunge
        this.vel.x += f.x * 4; this.vel.z += f.z * 4;
      });
    }
  }
  _grenade(kind = 'grenade') {
    const g = this.game; if (kind === 'siren') this.sirens--; else this.grenades--; g.vm.state.throw = 1; g.audio.play('nade_throw', { vol: 0.8, rev: 0 }); g.hud.weapon(this);
    g.after(0.2, () => {
      const f = this.forward(new THREE.Vector3()); const p = this.eyePos(new THREE.Vector3()).addScaledVector(f, 0.5); p.y -= 0.15;
      const v = f.multiplyScalar(17).add(new THREE.Vector3(0, 4.2, 0)).add(this.vel.clone().multiplyScalar(0.6));
      g.spawnProjectile(kind, p, v, this);
    });
  }
}
