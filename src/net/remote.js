// A teammate in co-op as seen on this machine: their survivor (survivor.js; the operator body until it loads) driven by
// the state messages they send (position, look, stance, weapon, downed), a name tag, and a pulsing marker when they are
// down. The pick-up-and-slap revive (revive.js) plays on this body from the 'rv' message.
import * as THREE from 'three';
import { buildHumanoid, animateHumanoid } from '../characters.js';
import { SLOT_COLORS } from './coop.js';
import { loadSurvivor, dressRig, survivorFor } from './survivor.js';
import { RV, liftK, headJolt, bodyJolt, slapsBetween, stagger, swing, smooth, smoother, lerp, yawTo } from './revive.js';

// ---- two-bone arm IK for the revive: put the wrist on a world point, elbow bent down and out to its own side.
// `wt` blends from the arm's current (animated) rotation to the solved one, so the arms ease in and out of the grip.
const _up = new THREE.Vector3(0, 1, 0), _v1 = new THREE.Vector3(), _v2 = new THREE.Vector3(), _v3 = new THREE.Vector3();
const _S = new THREE.Vector3(), _E = new THREE.Vector3(), _T = new THREE.Vector3(), _d = new THREE.Vector3(), _p = new THREE.Vector3();
const _dir = new THREE.Vector3(), _rest = new THREE.Vector3(), _sc = new THREE.Vector3(), _qp = new THREE.Quaternion(), _qa = new THREE.Quaternion();
function aimJoint(j, child, from, to, wt) {
  _dir.subVectors(to, from).normalize(); j.parent.getWorldQuaternion(_qp); _dir.applyQuaternion(_qp.invert());
  _qa.setFromUnitVectors(_rest.copy(child.position).normalize(), _dir); j.quaternion.slerp(_qa, wt); j.updateMatrixWorld(true);
}
function solveArm(upper, fore, hand, target, right, side, wt) {
  const sc = upper.getWorldScale(_sc).x, L1 = fore.position.length() * sc, L2 = hand.position.length() * sc;
  upper.getWorldPosition(_S); _d.subVectors(target, _S);
  // soft reach: near full extension the distance eases toward the arm's length instead of hitting it, so the elbow never
  // snaps straight (plain two-bone IK pops there: the elbow's offset changes infinitely fast as the arm locks)
  const Lm = (L1 + L2) * 0.999, soft = Lm * 0.08, raw = _d.length();
  const D = Math.max(Math.abs(L1 - L2) + 1e-3, raw > Lm - soft ? Lm - soft + soft * (1 - Math.exp(-(raw - (Lm - soft)) / soft)) : raw); _d.normalize();
  const a = (L1 * L1 + D * D - L2 * L2) / (2 * D), h = Math.sqrt(Math.max(0, L1 * L1 - a * a));
  _p.set(0, -0.8, 0).addScaledVector(right, 0.6 * side); _p.addScaledVector(_d, -_p.dot(_d)).normalize();   // the elbow's bend direction
  _E.copy(_S).addScaledVector(_d, a).addScaledVector(_p, h); _T.copy(_S).addScaledVector(_d, D);
  aimJoint(upper, fore, _S, _E, wt);
  aimJoint(fore, hand, fore.getWorldPosition(_E), _T, wt);
}
// A teammate's walk and run (on top of animateHumanoid, whose stiff sine legs are shared with the NPCs): the knee folds
// through each swing and straightens to plant, the planted foot stays flat, the pelvis turns with the stride and the
// shoulders against it, and a run leans in with a longer, higher stride. A: speed 0..1 (6 m/s), phase, crouch.
function gait(J, A) {
  const sp = A.speed, run = smooth(0.45, 0.9, sp), p = A.phase, cr = A.crouch || 0, amp = sp * lerp(0.5, 0.78, run);
  for (const [th, sh, ft, o] of [[J.lThigh, J.lShin, J.lFoot, 0], [J.rThigh, J.rShin, J.rFoot, Math.PI]]) {
    const s = Math.sin(p + o), c = Math.cos(p + o), swingK = Math.max(0, c), stance = Math.min(1, Math.max(0, 0.5 - c * 1.5));
    th.rotation.x = -s * amp - run * 0.12 * sp - cr * 0.9;
    sh.rotation.x = sp * (0.1 + swingK * swingK * lerp(0.95, 1.7, run)) + cr * 1.6;
    ft.rotation.x = -(th.rotation.x + sh.rotation.x) * stance * 0.85 + (1 - stance) * sp * 0.25 - cr * 0.7 * (1 - stance);
  }
  const s = Math.sin(p);
  J.hips.rotation.y = 0.12 * s * sp; J.hips.rotation.z = 0.035 * s * sp;
  J.spine.rotation.y = -0.1 * s * sp; J.spine.rotation.x = 0.05 * sp + run * 0.2 + cr * 0.25;
  J.hips.position.y -= run * 0.03 * Math.abs(Math.cos(p));   // a run sinks a little more at each footfall
}

// Hands on the rifle (it rides on the chest): the trigger hand (rig 'r', the stock's side) on the pistol grip, the other
// under the handguard. Points are in the rifle's own frame (npcRifle: barrel toward -z). The fixed arm angles of
// animateHumanoid left both hands floating beside the gun. oneHand: downed, propped on the other arm.
const GRIP = new THREE.Vector3(0, -0.13, 0.01), FORE = new THREE.Vector3(0, -0.075, -0.34), _rx = new THREE.Vector3();
function gripGun(R, J, oneHand = false) {
  if (!J.gun || !J.gun.visible) return;
  R.updateMatrixWorld(true); _rx.set(1, 0, 0).transformDirection(R.matrixWorld);
  solveArm(J.rUpper, J.rFore, J.rHand, J.gun.localToWorld(_v1.copy(GRIP)), _rx, 1, 1);
  if (!oneHand) solveArm(J.lUpper, J.lFore, J.lHand, J.gun.localToWorld(_v2.copy(FORE)), _rx, -1, 1);
}

function tagTexture(text, color, sub = '') {
  const c = document.createElement('canvas'); c.width = 512; c.height = 128; const x = c.getContext('2d');
  x.font = '700 54px "Chakra Petch", "Segoe UI", sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
  x.lineWidth = 10; x.strokeStyle = 'rgba(0,0,0,0.75)'; x.strokeText(text, 256, sub ? 46 : 64); x.fillStyle = color; x.fillText(text, 256, sub ? 46 : 64);
  if (sub) { x.font = '600 34px "Chakra Petch", "Segoe UI", sans-serif'; x.lineWidth = 8; x.strokeText(sub, 256, 100); x.fillStyle = '#ff6a5a'; x.fillText(sub, 256, 100); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
// speaker with sound waves, drawn (an emoji is not in every canvas font)
function talkTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d');
  x.fillStyle = '#5affc0'; x.strokeStyle = '#5affc0'; x.lineWidth = 9; x.lineCap = 'round'; x.shadowColor = 'rgba(0,0,0,0.8)'; x.shadowBlur = 8;
  x.beginPath(); x.moveTo(18, 48); x.lineTo(40, 48); x.lineTo(66, 24); x.lineTo(66, 104); x.lineTo(40, 80); x.lineTo(18, 80); x.closePath(); x.fill();
  for (const r of [22, 40]) { x.beginPath(); x.arc(70, 64, r, -0.8, 0.8); x.stroke(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function sprite(tex, w, h) {
  const m = new THREE.SpriteMaterial({ map: tex, depthTest: false, depthWrite: false, transparent: true, sizeAttenuation: false, toneMapped: false });
  const s = new THREE.Sprite(m); s.scale.set(w, h, 1); s.renderOrder = 20; s.frustumCulled = false; return s;
}

export class RemotePlayer {
  constructor(game, pid, name, pick) {
    this.game = game; this.pid = pid; this.name = name; this.color = SLOT_COLORS[pid % SLOT_COLORS.length];
    this.isPlayer = true; this.isRemote = true; this.team = 'player'; this.id = `R${pid}`; this.fieldKey = `R${pid}`;
    this.pos = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.vis = new THREE.Vector3(); this.yaw = 0; this.pitch = 0; this.visYaw = 0;
    this.alive = true; this.downed = 0; this.dead = false; this.crouchAmt = 0; this.crouched = false; this.sliding = 0; this.airborne = false;
    this.radius = 0.38; this.height = 1.8; this.weapon = 'pistol'; this.points = 500; this.kills = 0; this.hpFrac = 1; this.bleed = 1; this.got = false;
    this.anim = { phase: 0, speed: 0, aimPitch: 0, recoil: 0, crouch: 0, kind: 'operator' }; this.talkT = 0; this.rv = null; this.rvGrace = 0;
    this.rig = buildHumanoid('operator', pid % 2); this.rig.visible = false;
    const J = this.rig.userData.joints;
    for (const n of ['lUpper', 'rUpper']) J[n].rotation.order = 'YXZ';   // yaw last: the slapping arm sweeps level across the body
    // slot colour on the shoulders and chest so teammates tell each other apart at a glance (until their survivor loads)
    const band = new THREE.MeshStandardMaterial({ color: this.color, emissive: this.color, emissiveIntensity: 0.35, roughness: 0.6 });
    this.bands = [];
    for (const s of [-1, 1]) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.05, 0.19), band); b.position.set(s * 0.2, 0.22, 0); J.chest.add(b); this.bands.push(b); }
    const st = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.035, 0.012), band); st.position.set(0, 0.1, 0.13); J.chest.add(st); this.bands.push(st);
    game.scene.add(this.rig);
    // the survivor they picked in the lobby, else their slot's: Hank, Mara, Old Fenwick, Tully
    loadSurvivor(survivorFor(pid, pick)).then((d) => { if (d && !this.gone) dressRig(this.rig, d); });
    // screen-sized labels (they stay readable at any distance): about 150 px wide at 720p
    this.tag = sprite(tagTexture(name, this.color), 0.32, 0.08); game.scene.add(this.tag);
    this.downTag = sprite(tagTexture(name, this.color, 'DOWN · REVIVE'), 0.4, 0.1); this.downTag.visible = false; game.scene.add(this.downTag);
    this.talkMark = sprite(talkTexture(), 0.045, 0.045); this.talkMark.center.set(2.6, 0.5); this.talkMark.visible = false; game.scene.add(this.talkMark);   // anchored to the left of the name
  }
  center(out = new THREE.Vector3()) { return out.set(this.pos.x, this.pos.y + this.height * 0.62, this.pos.z); }
  eyePos(out = new THREE.Vector3()) { return out.set(this.pos.x, this.pos.y + (this.downed > 0 ? 0.55 : 1.65 - this.crouchAmt * 0.6), this.pos.z); }
  // s: { x, y, z, yw, pt, vx, vz, a, d, c, w, b, hp, pts, k }
  applyState(s) {
    const first = !this.got; this.got = true;
    this.pos.set(s.x, s.y, s.z); this.vel.set(s.vx || 0, 0, s.vz || 0); this.yaw = s.yw; this.pitch = s.pt; this.stAt = performance.now();
    if (first) { this.vis.copy(this.pos); this.visYaw = this.yaw; }
    this.dead = !s.a; this.alive = !!s.a; this.downed = s.d ? 1 : 0; this.crouchAmt = s.c || 0; this.crouched = this.crouchAmt > 0.5;
    this.weapon = s.w || this.weapon; this.bleed = s.b ?? 1; this.hpFrac = s.hp ?? 1; this.points = s.pts ?? this.points; this.kills = s.k ?? this.kills;
    this.height = this.downed ? 0.8 : 1.8 - Math.min(1, this.crouchAmt) * 0.65;
  }
  // the pick-up-and-slap revive: role 'reviver' (hauls `partner` up and slaps them) or 'target' (the one being revived).
  // quiet: this machine's player is the partner and plays the slaps in first person.
  startRevive(role, partner, quiet = false) { this.rv = { role, partner, t: 0, quiet }; this.bodyYaw = this.visYaw; }
  get reviving() { return !!this.rv; }
  fired() { this.anim.recoil = 1; }
  update(dt, camPos) {
    // a revive runs its fixed length here; just after it the 'downed' flag may still be in flight, so it is ignored briefly
    const rv = this.rv, t0 = rv ? rv.t : 0; if (rv) { rv.t += dt; if (rv.t >= RV.LEN) { this.rv = null; this.rvGrace = 0.7; } }
    this.rvGrace = Math.max(0, this.rvGrace - dt);
    const downed = !!this.downed && !rv && this.rvGrace <= 0;
    // a revive's first 0.35 s starts from the downed pose (the revive pose blends in over it, see _revivePose)
    const lying = downed || (rv && rv.role === 'target' && rv.t < 0.35);
    const show = this.got && !this.dead; this.rig.visible = show; this.tag.visible = show && !downed; this.downTag.visible = show && downed;
    this.talkMark.visible = show && this.talkT > 0; this.talkT = Math.max(0, this.talkT - dt);
    if (!show) return;
    // smooth toward the latest report carried forward by its velocity (messages arrive 20 times a second: chasing the bare
    // report made a 20 Hz sawtooth in the body's speed, seen most as shake in the spectate camera)
    const age = Math.min(0.15, (performance.now() - (this.stAt || 0)) / 1000), aim = this._aim || (this._aim = new THREE.Vector3());
    const k = 1 - Math.exp(-dt * 14); this.vis.lerp(aim.copy(this.pos).addScaledVector(this.vel, age), k);
    let dy = this.yaw - this.visYaw; while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2; this.visYaw += dy * k;
    const A = this.anim, R = this.rig, J = R.userData.joints; const sp = Math.hypot(this.vel.x, this.vel.z);
    A.speed += (Math.min(1, sp / 6) - A.speed) * Math.min(1, dt * 8); A.phase += dt * sp * 1.35; A.crouch = Math.min(1, this.crouchAmt); A.aimPitch = this.pitch; A.recoil *= Math.exp(-dt * 14);
    const pp = rv && rv.partner ? (rv.partner.vis || rv.partner.pos) : null;
    // the hauled body turns to face the reviver, and back to its own heading afterwards, eased (it used to snap round)
    const wantYaw = pp && rv.role === 'target' ? yawTo(this.vis, pp) : this.visYaw;
    if (rv || this.rvGrace > 0) { let d = wantYaw - (this.bodyYaw ?? wantYaw); while (d > Math.PI) d -= Math.PI * 2; while (d < -Math.PI) d += Math.PI * 2; this.bodyYaw = (this.bodyYaw ?? wantYaw) + d * (1 - Math.exp(-dt * 9)); } else this.bodyYaw = wantYaw;
    R.position.copy(this.vis); R.rotation.set(0, this.bodyYaw + Math.PI, 0);
    J.chest.rotation.y = 0; J.chest.rotation.z = 0; J.neck.rotation.y = 0; J.neck.rotation.z = 0; J.spine.rotation.z = 0;
    animateHumanoid(R, A, dt);
    J.hips.rotation.y = 0; J.hips.rotation.z = 0; if (!lying) gait(J, A);
    if (lying) { // on the ground, propped on one arm, sidearm still up
      J.hips.position.y = 0.32; J.lThigh.rotation.x = -1.45; J.rThigh.rotation.x = -1.25; J.lShin.rotation.x = 0.25; J.rShin.rotation.x = 0.55;
      J.spine.rotation.x = -0.35; J.chest.rotation.x = -0.15 - this.pitch * 0.4; J.lUpper.rotation.set(0.5, 0, -0.5); J.lFore.rotation.set(-0.2, 0, 0);
      R.rotation.z = Math.sin(performance.now() * 0.004) * 0.04 * (rv ? 1 - smooth(0, 0.3, rv.t) : 1);
    }
    if (J.gun) { J.gun.visible = true; J.gun.rotation.x = lying ? 0.7 : 0; }   // downed: level the rifle (the chest leans back)
    gripGun(R, J, lying);
    if (rv) this._revivePose(J, Math.min(rv.t, RV.LEN), t0);
    R.updateMatrixWorld(true);
    const top = downed ? 1.25 : 2.15 - this.crouchAmt * 0.5;
    this.tag.position.set(this.vis.x, this.vis.y + top, this.vis.z); this.downTag.position.copy(this.tag.position);
    this.talkMark.position.copy(this.tag.position);
    if (downed) { const p = 0.75 + 0.25 * Math.sin(performance.now() * 0.008); this.downTag.material.opacity = p; }
    // far teammates keep a readable tag; very close ones fade it so it never covers their body
    const d = camPos ? camPos.distanceTo(this.vis) : 10; this.tag.material.opacity = Math.min(1, Math.max(0.25, (d - 1.5) / 3));
  }
  // where the reviver's hands go on partner P (k: how far they are hauled up): fwd/right are this player's horizontal
  // frame facing P; head is the middle of P's face, collar the front of P's collar. From P's own rig when it has one (a
  // teammate on this machine), else from where the local player's camera is (this machine's player being revived).
  _rvFrame(P, k) {
    const me = this.vis, pp = P.vis || P.pos, F = this._F || (this._F = { fwd: new THREE.Vector3(), right: new THREE.Vector3(), collar: new THREE.Vector3(), head: new THREE.Vector3() });
    F.fwd.set(pp.x - me.x, 0, pp.z - me.z); if (F.fwd.lengthSq() < 1e-6) F.fwd.set(0, 0, -1); F.fwd.normalize();
    F.right.crossVectors(F.fwd, _up);
    const PJ = P.rig && P.rig.userData && P.rig.userData.joints;
    if (PJ && PJ.head) {
      P.rig.updateMatrixWorld(true);
      // from the neck base, which the slap's head snap does not move (the hand must not chase the head it just hit)
      PJ.neck.getWorldPosition(F.collar); F.head.copy(F.collar); F.head.y += 0.15;
      F.collar.y -= 0.07; F.collar.addScaledVector(F.fwd, -0.1);
    } else {
      const eye = typeof P.eye === 'number' ? P.eye : lerp(0.55, 1.65, k);
      F.head.set(pp.x, pp.y + eye - 0.04, pp.z);
      F.collar.set(pp.x, pp.y + lerp(0.45, 1.48, k), pp.z).addScaledVector(F.fwd, -0.11);
    }
    return F;
  }
  // Third-person revive. The rig's 'r' arm is the player's left (the first-person free hand); 'l' is their right.
  _revivePose(J, t, t0) {
    const rv = this.rv || { role: 'target' };
    // weight of the revive pose over the base pose: blends in from the downed pose over the first 0.3 s (the hauled body was
    // snapping from propped-on-an-arm to limp in one frame), and back to the normal pose at the end
    const w = (rv.role === 'target' ? smoother(0, 0.3, t) : 1) * (1 - smooth(RV.RELEASE, RV.LEN - 0.2, t));
    const set = (o, k, v) => { o[k] = lerp(o[k], v, w); };
    if (J.gun) J.gun.visible = w < 0.35;
    if (rv.role === 'reviver') {
      // squat down to them, both fists in their collar, stand up hauling them with you; the left hand then lets go and
      // slaps (revive.js SWING) while the right keeps hold. The hands are placed by IK on points of the other body (its
      // collar, its cheek), so they really grip and really land, whatever the distance the network left between the two.
      const reach = smoother(0, 0.3, t), k = liftK(t), bend = reach * (1 - k), sk = smoother(0.62, 0.86, t), s = swing(t), u = (s + 1) / 2.1;
      set(J.hips.position, 'y', 0.98 - 0.24 * bend); set(J.spine.rotation, 'x', 1.05 * bend + 0.05 + 0.12 * sk);   // a hip hinge: knees stay clear of their legs
      for (const n of ['lThigh', 'rThigh']) set(J[n].rotation, 'x', -0.72 * bend);
      for (const n of ['lShin', 'rShin']) set(J[n].rotation, 'x', 1.25 * bend);
      for (const n of ['lFoot', 'rFoot']) set(J[n].rotation, 'x', -0.53 * bend);
      set(J.chest.rotation, 'x', 0.15 * bend); set(J.chest.rotation, 'y', sk * lerp(0.3, -0.34, u));   // the shoulders turn into each slap
      // after the last slap the left hand drops away first, then the right lets go of the collar and the rifle comes back up
      const ikR = reach * (1 - smoother(RV.RELEASE + 0.05, RV.RELEASE + 0.45, t)), ikL = reach * (1 - smoother(RV.RELEASE - 0.12, RV.RELEASE + 0.3, t));
      if (Math.max(ikR, ikL) > 0.001 && rv.partner) {
        this.rig.updateMatrixWorld(true);
        const F = this._rvFrame(rv.partner, k), collar = F.collar, face = F.head;
        // right fist (rig 'l'): the collar, its own side
        const gripR = _v1.copy(collar).addScaledVector(F.right, 0.075);
        solveArm(J.lUpper, J.lFore, J.lHand, gripR, F.right, 1, ikR);
        // left hand (rig 'r'): the collar, then out to the wind-up and through the face: the wrist sweeps across in front
        // of the face, far out and drawn back at the ends of each swing, palm-on-cheek as it crosses the middle
        const gripL = _v2.copy(collar).addScaledVector(F.right, -0.075);
        const slap = _v3.copy(face).addScaledVector(F.right, s * 0.42).addScaledVector(F.fwd, -(0.16 + 0.14 * s * s)).addScaledVector(_up, -0.03 + 0.05 * s * s);
        gripL.lerp(slap, sk);
        solveArm(J.rUpper, J.rFore, J.rHand, gripL, F.right, -1, ikL);
      }
    } else {
      // lying propped on an arm -> hauled upright by the collar, limp; the head snaps with each slap, then a wobble
      const k = liftK(t), j = headJolt(t), bj = bodyJolt(t), st = stagger(t), wob = Math.sin(t * 7) * 0.08 * (1 - k * 0.5);
      set(J.hips.position, 'y', lerp(0.32, 0.98, k));
      set(J.lThigh.rotation, 'x', lerp(-1.45, 0.05, k) + 0.12 * st); set(J.rThigh.rotation, 'x', lerp(-1.25, -0.05, k) - 0.12 * st);
      set(J.lShin.rotation, 'x', lerp(0.25, 0.12, k)); set(J.rShin.rotation, 'x', lerp(0.55, 0.12, k));
      for (const n of ['lFoot', 'rFoot']) set(J[n].rotation, 'x', 0);
      set(J.spine.rotation, 'x', lerp(-0.35, -0.12, k)); set(J.spine.rotation, 'z', 0.13 * st - 0.05 * bj);
      set(J.chest.rotation, 'x', lerp(-0.15, 0.04, k)); set(J.chest.rotation, 'y', 0.2 * bj);
      set(J.neck.rotation, 'y', 0.75 * j); set(J.neck.rotation, 'z', -0.2 * j); set(J.neck.rotation, 'x', lerp(0.35, 0.1, k));
      J.lUpper.rotation.set(lerp(J.lUpper.rotation.x, 0.12 + wob, w), lerp(J.lUpper.rotation.y, 0, w), lerp(J.lUpper.rotation.z, -0.1, w));
      J.rUpper.rotation.set(lerp(J.rUpper.rotation.x, 0.12 - wob, w), lerp(J.rUpper.rotation.y, 0, w), lerp(J.rUpper.rotation.z, 0.1, w));
      // limp forearms and hands, set on every axis: the gun grip under this pose differs lying down and standing, and a
      // partial override let the hands jump when the base pose switched (0.35 s)
      for (const n of ['lFore', 'rFore']) { set(J[n].rotation, 'x', -0.25); set(J[n].rotation, 'y', 0); set(J[n].rotation, 'z', 0); }
      for (const n of ['lHand', 'rHand']) { set(J[n].rotation, 'x', 0); set(J[n].rotation, 'y', 0); set(J[n].rotation, 'z', 0); }
      if (!rv.quiet) for (let i = 0; i < slapsBetween(t0, t).length; i++) this.game.audio.play('slap', { pos: this.vis, vol: 1, ref: 8 });
    }
  }
  dispose() { this.gone = true; for (const o of [this.rig, this.tag, this.downTag, this.talkMark]) this.game.scene.remove(o); for (const s of [this.tag, this.downTag, this.talkMark]) { s.material.map.dispose(); s.material.dispose(); } }
}
