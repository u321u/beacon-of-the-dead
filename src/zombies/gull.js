// The Gull: a harbor thief. During a round it swoops at the player, snatches half the reserve ammo of the gun in hand
// and flaps away. Shoot it before it gets clear and the ammo comes back in a burst of feathers. One gull at a time,
// never in the first round, hound rounds or the boss fight. Each player in co-op has their own gull (it steals their
// ammo on their machine). Hit by traceShot like an enemy, but it is not one: it never counts toward the round.
import * as THREE from 'three';

let MATS = null;
function mats() {
  return MATS || (MATS = {
    white: new THREE.MeshStandardMaterial({ color: '#eeeeea', roughness: 0.8 }), grey: new THREE.MeshStandardMaterial({ color: '#8b939a', roughness: 0.75 }),
    black: new THREE.MeshStandardMaterial({ color: '#1a1a1c', roughness: 0.7 }), beak: new THREE.MeshStandardMaterial({ color: '#f2c230', roughness: 0.5 }),
    red: new THREE.MeshStandardMaterial({ color: '#d0281c', roughness: 0.5 }), eye: new THREE.MeshStandardMaterial({ color: '#f4e6a0', roughness: 0.2 }),
    leg: new THREE.MeshStandardMaterial({ color: '#e8a040', roughness: 0.6 }), ammo: new THREE.MeshStandardMaterial({ color: '#c8a030', metalness: 0.6, roughness: 0.35, emissive: '#ffb04a', emissiveIntensity: 0.3 }),
  });
}
function buildGull() {
  const M = mats(), g = new THREE.Group(), add = (geo, m, x, y, z, sx = 1, sy = 1, sz = 1, p = g) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.scale.set(sx, sy, sz); o.castShadow = true; p.add(o); return o; };
  add(new THREE.SphereGeometry(0.16, 14, 10), M.white, 0, 0, 0, 0.8, 0.75, 1.6);                     // body, +z forward
  add(new THREE.SphereGeometry(0.1, 12, 10), M.white, 0, 0.08, 0.24);                                  // head
  add(new THREE.ConeGeometry(0.03, 0.12, 8), M.beak, 0, 0.07, 0.37, 1, 1, 1).rotation.x = Math.PI / 2; // beak
  add(new THREE.SphereGeometry(0.012, 6, 4), M.red, 0, 0.05, 0.37);                                    // the red spot gulls have
  for (const s of [-1, 1]) { add(new THREE.SphereGeometry(0.018, 8, 6), M.eye, s * 0.07, 0.11, 0.29); add(new THREE.SphereGeometry(0.009, 6, 4), M.black, s * 0.083, 0.113, 0.302); }
  add(new THREE.BoxGeometry(0.2, 0.03, 0.18), M.grey, 0, 0.02, -0.28);                                // tail
  const wings = [];
  for (const s of [-1, 1]) {
    const piv = new THREE.Group(); piv.position.set(s * 0.1, 0.05, 0.02); g.add(piv);
    add(new THREE.BoxGeometry(0.42, 0.025, 0.2), M.grey, s * 0.21, 0, 0, 1, 1, 1, piv);
    const tip = new THREE.Group(); tip.position.set(s * 0.42, 0, 0); piv.add(tip);
    add(new THREE.BoxGeometry(0.3, 0.02, 0.15), M.grey, s * 0.15, 0, -0.02, 1, 1, 1, tip); add(new THREE.BoxGeometry(0.1, 0.021, 0.12), M.black, s * 0.27, 0, -0.03, 1, 1, 1, tip);
    wings.push({ piv, tip, s });
  }
  for (const s of [-1, 1]) add(new THREE.CylinderGeometry(0.008, 0.008, 0.12, 5), M.leg, s * 0.04, -0.13, -0.06);
  const loot = add(new THREE.BoxGeometry(0.09, 0.06, 0.05), M.ammo, 0, -0.17, 0.02); loot.visible = false;   // the stolen ammo box in its feet
  g.scale.setScalar(1.25); g.userData = { wings, loot }; return g;
}

export class Gull {
  constructor(game) {
    this.g = game; this.critter = true; this.type = 'gull'; this.team = 'critter'; this.alive = true; this.S = 1; this.height = 0.4; this.radius = 0.35;
    this.rig = buildGull(); this.pos = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.state = 'approach'; this.t = 0; this.flapT = 0; this.squawkT = 0.5;
    this.stolen = null; this.spheres = [{ c: new THREE.Vector3(), r: 0.38, part: 'body' }];
    const P = game.player, a = Math.random() * Math.PI * 2;
    this.pos.set(P.pos.x + Math.cos(a) * 34, P.pos.y + 16, P.pos.z + Math.sin(a) * 34); this.rig.position.copy(this.pos); game.scene.add(this.rig);
    this.away = new THREE.Vector3(Math.cos(a + Math.PI * 0.7), 0, Math.sin(a + Math.PI * 0.7));
  }
  center(out = new THREE.Vector3()) { return out.copy(this.pos); }
  hitSpheres() { this.spheres[0].c.copy(this.pos); return this.spheres; }
  partMultiplier() { return 1; }
  remove() { this.g.scene.remove(this.rig); this.alive = false; this.gone = true; }
  // shot down: feathers, a squawk, and whatever it stole falls back into the gun it came from
  hit() {
    if (!this.alive || this.state === 'fall') return; const g = this.g, P = g.player, p = this.pos;
    this.state = 'fall'; this.t = 0; this.vel.set(this.vel.x * 0.3, 2, this.vel.z * 0.3);
    g.audio.play('gull_squawk', { pos: p, vol: 1, ref: 12, rate: 1.3 }); g.hud.hit(true, true);
    for (let k = 0; k < 26; k++) g.fx.add.spawn(p.x, p.y, p.z, (Math.random() - 0.5) * 4, Math.random() * 2.5, (Math.random() - 0.5) * 4, 1.4, 0.07, 0.95, 0.95, 0.93, 0.9, { grav: 1.2, drag: 2 });
    if (this.stolen) {
      const { id, n } = this.stolen; const a = P.ammo[id] || (P.inv.includes(P.cur) && P.ammo[P.cur]);
      if (a) { a.reserve += n; g.hud.weapon(P); g.hud.ammoPulse && g.hud.ammoPulse(); }
      g.audio.play('pickup_ammo', { bus: 'ui', vol: 0.9 }); g.hud.message('AMMO BACK', `${n} rounds recovered`, 1.8); g.keeper.say('gullshot');
      this.stolen = null; this.rig.userData.loot.visible = false;
    } else g.hud.message('GULL DOWN', 'Not today, bird', 1.4);
  }
  _steal() {
    const g = this.g, P = g.player; const id = P.cur, a = P.ammo[id];
    if (!a || id === 'fish') { this.state = 'escape'; this.t = 0; return; }
    let n = Math.ceil(a.reserve * 0.5); if (n < 1 && a.mag > 1) n = 0;
    if (n > 0) a.reserve -= n; this.stolen = { id, n }; this.rig.userData.loot.visible = n > 0;
    g.audio.play('gull_squawk', { pos: this.pos, vol: 1.2, ref: 10 }); g.shake(0.12);
    g.hud.message('SEAGULL!', n > 0 ? `It took ${n} rounds. Shoot it!` : 'It found nothing to steal', 2.2); g.hud.weapon(P);
    if (n > 0) g.keeper.say('gull');
    this.state = 'escape'; this.t = 0;
  }
  update(dt) {
    if (!this.alive) return; const g = this.g, P = g.player; this.t += dt;
    const head = new THREE.Vector3(P.pos.x, P.pos.y + 2.1, P.pos.z);
    let flapRate = 9, glide = false;
    if (this.state === 'approach') {   // circle in high, then dive at the player's head
      const to = head.clone().sub(this.pos); const d = to.length();
      const sp = d > 12 ? 13 : 9; this.vel.lerp(to.normalize().multiplyScalar(sp), Math.min(1, dt * 2.5)); glide = d < 8;
      if (d < 1.4 || this.t > 14) { if (P.alive && d < 3) this._steal(); else { this.state = 'escape'; this.t = 0; } }
      this.squawkT -= dt; if (this.squawkT <= 0 && d < 30) { this.squawkT = 2.5 + Math.random() * 2; g.audio.play('gull_squawk', { pos: this.pos, vol: 0.8, ref: 14 }); }
    } else if (this.state === 'escape') {   // flap hard away and up; gone after 9 s
      const want = this.away.clone().multiplyScalar(9).add(new THREE.Vector3(0, 4.5, 0)); this.vel.lerp(want, Math.min(1, dt * 2)); flapRate = 15;
      if (this.t > 9 || this.pos.distanceTo(P.pos) > 70) { if (this.stolen && this.stolen.n > 0) g.hud.message('IT GOT AWAY', `${this.stolen.n} rounds gone`, 1.6); this.remove(); return; }
    } else if (this.state === 'fall') {     // tumbling into the water / onto the ground
      this.vel.y -= 14 * dt; this.rig.rotation.z += dt * 8; flapRate = 0;
      if (this.pos.y < 0.15 || this.t > 4) { this.remove(); return; }
    }
    this.pos.addScaledVector(this.vel, dt); this.rig.position.copy(this.pos);
    if (this.state !== 'fall') { const h = Math.hypot(this.vel.x, this.vel.z); this.rig.rotation.set(-Math.atan2(this.vel.y, Math.max(0.1, h)) * 0.6, Math.atan2(this.vel.x, this.vel.z), 0); }
    // wings: flap, or hold a glide on the dive
    this.flapT += dt * (glide ? 0 : flapRate); const fl = glide ? 0.15 : Math.sin(this.flapT) * 0.75;
    for (const w of this.rig.userData.wings) { w.piv.rotation.z = w.s * fl; w.tip.rotation.z = w.s * fl * 0.6; }
    if (flapRate > 0 && !glide && Math.sin(this.flapT) > 0.95 && Math.random() < 0.3) g.audio.play('gull_flap', { pos: this.pos, vol: 0.5, ref: 8, max: 2 });
  }
}
