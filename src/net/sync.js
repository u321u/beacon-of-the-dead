// Co-op game sync. The host runs the real world (zombies, hounds, the boss, rounds, power-ups, shared machines)
// and sends snapshots about 15 times a second. Joiners show copies of the enemies driven by those snapshots, run
// their own player locally, and send their hits to the host, which applies them and pays out points.
//   Shared: doors, power, traps, beacons, reactor, barriers, the crate, the hidden song. They run on the host and
//           are replayed everywhere.
//   Personal: perks, wall guns, ammo crates, the reforge press. Each player buys and uses their own.
//   Self-applied: gas, traps and the boss shockwave hurt whoever stands in them, on that player's own machine.
import * as THREE from 'three';
import { RemotePlayer } from './remote.js';
import { Zombie } from '../zombies/undead.js';
import { Bot } from '../enemies.js';
import { WEAPONS } from '../weapons.js';
import { LAYOUT } from '../maps/layouts.js';

const r2 = (v) => Math.round(v * 100) / 100;
const V = (a) => new THREE.Vector3(a[0], a[1], a[2]);
const arr = (v) => [r2(v.x), r2(v.y), r2(v.z)];
const SPAWN_OFFSETS = [[0, 0], [1.6, 0.4], [-1.6, 0.4], [0, 1.8]];
export const BLEED_OUT = 30;       // seconds a downed co-op player waits for a slap before bleeding out
export const REVIVE_HOLD = 0.5;    // seconds holding Use before the reviver grabs a downed teammate (revive.js plays the rest)

export class CoopSync {
  constructor(game, session) {
    this.g = game; this.s = session; this.remotes = new Map(); this.bots = new Map(); this.nid = 0; this.puId = 0;
    this.stateT = 0; this.snapT = 0; this.timeoutT = 0; this.over = false;
    session.onMessage = (m, from) => this._msg(m, from);
    session.onLeave = (pid, name) => this._left(pid, name);
    session.onEnd = (why) => this.g.coopEnded(why);
  }
  get isHost() { return this.s.isHost; }
  get pid() { return this.s.pid; }
  get count() { return this.s.roster.length; }
  name(pid) { return this.s.name(pid); }
  players() { return [this.g.player, ...this.remotes.values()]; }
  spawnOffset(pid) { const o = SPAWN_OFFSETS[pid % 4]; return o; }

  // ---------- match start ----------
  // host: lobby START. Everyone (host included) builds the same fresh map and spawns at the start, a step apart.
  startMatch() { if (!this.isHost) return; this.s.phase = 'playing'; this.s.broadcast({ t: 'go!', roster: this.s.roster }); this.g.startMode('zombies'); }
  // called from game.startMode once the world is reset
  begin() {
    for (const r of this.remotes.values()) r.dispose(); this.remotes.clear(); this.bots.clear(); this.nid = 0; this.over = false;
    for (const r of this.s.roster) if (r.pid !== this.pid) { const R = new RemotePlayer(this.g, r.pid, r.name, r.sv); const o = this.spawnOffset(r.pid); R.pos.set(LAYOUT.start[0] + o[0], 0, LAYOUT.start[1] + o[1]); this.remotes.set(r.pid, R); this.g.entities.push(R); }
  }
  end() { for (const r of this.remotes.values()) r.dispose(); this.remotes.clear(); this.bots.clear(); }
  leave() { this.end(); this.s.leave(); }

  // ---------- per frame ----------
  // lobby and game-over screens: no state messages flow, so send a heartbeat to stay connected
  idle(dt) {
    this.stateT -= dt; if (this.stateT <= 0) { this.stateT = 1; if (this.isHost) this.s.broadcast({ t: 'hb' }); else this.s.send({ t: 'hb' }); }
    this.timeoutT -= dt; if (this.timeoutT <= 0) { this.timeoutT = 1; this.s.checkTimeouts(); }
  }
  update(dt) {
    const g = this.g, P = g.player;
    this.stateT -= dt;
    if (this.stateT <= 0) { this.stateT = 0.05; this._sendState(); }
    if (this.isHost) { this.snapT -= dt; if (this.snapT <= 0) { this.snapT = 1 / 15; this.s.broadcast(this._snapshot()); } this._checkOver(); }
    const cam = g.camera.position; for (const r of this.remotes.values()) r.update(dt, cam);
    if (!this.isHost) this._staleBots();
    this.timeoutT -= dt; if (this.timeoutT <= 0) { this.timeoutT = 1; this.s.checkTimeouts(); }
    if (P) P.netShown = true;
  }
  _sendState() {
    const g = this.g, P = g.player, M = g.mode;
    const m = { t: 'ps', x: r2(P.pos.x), y: r2(P.pos.y), z: r2(P.pos.z), yw: r2(P.yaw), pt: r2(P.pitch), vx: r2(P.vel.x), vz: r2(P.vel.z), a: P.alive ? 1 : 0, d: P.downed > 0 ? 1 : 0,
      c: r2(P.crouchAmt), w: P.cur, b: P.coopDown ? r2(Math.max(0, P.downed / BLEED_OUT)) : 1, hp: r2(Math.max(0, P.hp / P.maxHp)), pts: M ? M.points : 0, k: M ? M.kills : 0 };
    if (this.isHost) { m.p = 0; this.s.broadcast(m); } else this.s.send(m);
  }
  // host: everyone down or out ends the run for everyone
  _checkOver() {
    const g = this.g; if (this.over || g.state === 'gameover' || !g.mode || !g.mode.round) return;
    const P = g.player; const up = (p) => p.alive && !(p.downed > 0) && !p.dead;
    if (up(P) || [...this.remotes.values()].some((r) => r.got && up(r))) return;
    this.over = true; this.s.broadcast({ t: 'over', r: g.mode.round }); g.gameOver();
  }

  // ---------- host: world snapshot ----------
  _snapshot() {
    const g = this.g, M = g.mode, Z = g.zmap; const b = [];
    for (const bot of g.bots) {
      if (!bot.netId || !bot.alive) continue; const A = bot.anim; let f = 0, a = 0;
      if (bot.type === 'zombie') { f = (bot.crawler ? 1 : 0) | (bot.state === 'rise' ? 2 : 0) | (bot.state === 'climb' ? 4 : 0) | (bot.state === 'breach' ? 8 : 0) | (bot.helmet !== undefined && bot.helmet <= 0 ? 16 : 0) | (bot.burnT > 0 ? 32 : 0) | (bot.slowT > 0 ? 64 : 0); a = bot.state === 'climb' ? A.climb : A.attack; }
      else if (bot.boss) { f = bot.boss.phase | (bot.boss.trans > 0 ? 4 : 0) | (bot.boss.charging > 0 ? 8 : 0); a = A.slam || 0; }
      else a = A.bite || 0;
      b.push(bot.netId, r2(bot.pos.x), r2(bot.pos.y), r2(bot.pos.z), r2(bot.yaw), f, r2(A.speed || 0), r2(a || 0), r2(Math.max(0, bot.hp / bot.maxHp)));
    }
    return { t: 's', b, bars: Z ? Z.barriers.map((x) => x.boards).join(',') : '', bc: Z ? Z.beacons.map((x) => x.charge) : [], l: M ? M.left : 0 };
  }
  // host: a new enemy joined the fight
  botAdded(b) {
    if (!this.isHost || b.netId) return; b.netId = ++this.nid;
    const m = { t: 'sp', id: b.netId, x: r2(b.pos.x), y: r2(b.pos.y), z: r2(b.pos.z), yaw: r2(b.yaw), hp: Math.round(b.hp), mhp: Math.round(b.maxHp) };
    if (b.type === 'zombie') Object.assign(m, { k: 'z', v: b.variant, kind: b.kind, hot: b.hot ? 1 : 0, gait: b.gait, st: b.state });
    else Object.assign(m, { k: b.isBoss ? 'b' : 'd', v: b.variant, nm: b.name });
    this.s.broadcast(m);
  }
  killed(bot, info) {
    if (!this.isHost || !bot.netId) return; const s = info.source; const d = info.dir || { x: 0, y: 0, z: 1 };
    this.s.broadcast({ t: 'k', id: bot.netId, by: s && s.isPlayer ? (s.isRemote ? s.pid : this.pid) : -1, p: info.part || 'body', k: info.kind || 'bullet', d: [r2(d.x), r2(d.y), r2(d.z)], z: info.zap ? 1 : 0 });
  }
  // host: an enemy hurt a teammate; they apply it on their own machine (armor, perks, downed)
  hurt(R, amount, info) {
    const src = info.source && info.source.pos ? info.source.pos : info.from; const d = info.dir;
    this.s.sendTo(R.pid, { t: 'hu', a: r2(amount), k: info.kind || 'melee', s: src ? [r2(src.x), r2(src.z)] : null, d: d ? [r2(d.x), r2(d.z)] : null, kn: info.knock || 0 });
  }
  points(R, n, why) { this.s.sendTo(R.pid, { t: 'pt', n, w: why }); }
  round(r, dog) { this.s.broadcast({ t: 'rd', r, dog: dog ? 1 : 0 }); }
  roundEnd() { this.s.broadcast({ t: 're' }); }
  bossPhase(phase) { this.s.broadcast({ t: 'bp', ph: phase }); }
  ring(center, maxR, speed, dmg) { this.s.broadcast({ t: 'rg', c: [r2(center.x), r2(center.z)], mr: maxR, sp: speed, dm: dmg }); }
  botShot(bot, end) { if (bot.netId) this.s.broadcast({ t: 'bs', id: bot.netId, e: arr(end) }); }
  powerupSpawned(u, p) { u.id = ++this.puId; this.s.broadcast({ t: 'pu', id: u.id, k: u.kind, p: [r2(p.x), r2(p.z)] }); }
  powerupGrabbed(u, by) { this.s.broadcast({ t: 'pg', id: u.id, k: u.kind, by }); }

  // ---------- joiner: our hit on a host-owned enemy ----------
  hit(bot, amount, info, charge) {
    const d = info.dir || { x: 0, y: 0, z: 1 };
    this.s.send({ t: 'h', id: bot.netId, a: r2(amount), p: info.part || 'body', k: info.kind || 'bullet', w: info.weapon || null, d: [r2(d.x), r2(d.y), r2(d.z)], z: info.zap ? 1 : 0, ch: charge || null });
  }

  // ---------- shared interactions ----------
  // A shared machine was used on this machine. Host: it already ran, tell everyone. Joiner: ask the host to run it.
  use(idx, cost, d) {
    if (this.isHost) this.s.broadcast({ t: 'U', i: idx, by: this.pid, d: d || null });
    else this.s.send({ t: 'u', i: idx, c: cost, d: d || null });
  }
  crateTaken() { const m = { t: 'ct' }; if (this.isHost) this.s.broadcast(m); else this.s.send(m); }
  grabPowerup(u) { this.s.send({ t: 'pg?', id: u.id }); }

  // ---------- cosmetic events ----------
  shot(w, end) {
    const m = { t: 'sh', w: w.id, up: w.up ? 1 : 0, e: arr(end) };
    if (this.isHost) { m.p = this.pid; this.s.broadcast(m); } else this.s.send(m);
  }
  projectile(type, pos, vel, owner) {
    const m = { t: 'pj', ty: type, p: arr(pos), v: arr(vel) };
    if (owner === this.g.player) { m.pl = this.pid; if (this.isHost) this.s.broadcast(m); else this.s.send(m); }
    else if (this.isHost && owner && owner.netId) { m.o = owner.netId; this.s.broadcast(m); }
  }
  revive(R) { const m = { t: 'rv', tp: R.pid, by: this.pid }; if (this.isHost) this.s.broadcast(m); else this.s.send(m); }
  downed() { const m = { t: 'dn', by: this.pid }; if (this.isHost) this.s.broadcast(m); else this.s.send(m); }

  // ---------- incoming ----------
  _msg(m, from) {
    const g = this.g;
    try {
      switch (m.t) {
        case 'go!': if (!this.isHost) { this.s.roster = m.roster || this.s.roster; g.startMode('zombies'); } break;
        case 'ps': this._playerState(m, from); break;
        case 's': if (!this.isHost) this._applySnap(m); break;
        case 'sp': if (!this.isHost) this._spawnBot(m); break;
        case 'k': if (!this.isHost) this._kill(m); break;
        case 'hu': if (!this.isHost) this._hurt(m); break;
        case 'pt': if (!this.isHost && g.mode) g.mode.addPoints(m.n, m.w); break;
        case 'rf': if (!this.isHost && g.mode) { g.mode.addPoints(m.c, 'refund'); g.audio.ui('denied'); } break;
        case 'h': if (this.isHost) this._hostHit(m, from); break;
        case 'u': if (this.isHost) this._hostUse(m, from); break;
        case 'U': if (!this.isHost) this._replayUse(m); break;
        case 'ct': this._crateTake(m, from); break;
        case 'pu': if (!this.isHost && g.zmap) g.zmap.spawnPowerup(m.k, new THREE.Vector3(m.p[0], 0, m.p[1]), m.id); break;
        case 'pg?': if (this.isHost) this._hostGrab(m, from); break;
        case 'pg': if (!this.isHost) this._grabbed(m); break;
        case 'rd': if (!this.isHost && g.mode) g.mode.netBeginRound(m.r, !!m.dog); break;
        case 're': if (!this.isHost && g.mode) g.mode.netEndRound(); break;
        case 'bp': if (!this.isHost && g.mode) g.mode.onBossPhase(m.ph); break;
        case 'rg': if (!this.isHost) g.addHazardRing(new THREE.Vector3(m.c[0], 0, m.c[1]), m.mr, m.sp, m.dm, null); break;
        case 'bs': if (!this.isHost) this._botShot(m); break;
        case 'sh': this._shot(m, from); break;
        case 'pj': this._projectile(m, from); break;
        case 'rv': this._revive(m, from); break;
        case 'dn': this._downed(m, from); break;
        case 'over': if (!this.isHost && g.state !== 'gameover') { this.over = true; g.gameOver(); } break;
        case 'left': if (!this.isHost) this._left(m.pid, this.name(m.pid)); break;
      }
    } catch (e) { console.error('[coop] message failed', m && m.t, e); }
  }
  _relay(m, from) { if (this.isHost) { m.p = from; this.s.broadcast(m, from); } }
  _who(m, from) { const pid = this.isHost ? from : m.p ?? m.by ?? 0; return pid === this.pid ? this.g.player : this.remotes.get(pid); }

  _playerState(m, from) {
    const pid = this.isHost ? from : m.p; if (pid === this.pid) return;
    const R = this.remotes.get(pid); if (!R) return;
    const wasDown = R.downed, wasDead = R.dead; R.applyState(m);
    if (this.isHost) this._relay(m, from);
    const K = this.g.keeper;
    if (K && !wasDead && R.dead && R.got) { K.say('bleedout', R.name); this.g.hud.killfeed(`<em>${R.name}</em> bled out`); }
  }
  _applySnap(m) {
    const g = this.g, b = m.b, now = performance.now();
    for (let i = 0; i < b.length; i += 9) {
      const bot = this.bots.get(b[i]); if (!bot || !bot.alive) continue;
      bot.netT.set(b[i + 1], b[i + 2], b[i + 3]); bot.netYaw = b[i + 4]; bot.netF = b[i + 5]; bot.netSp = b[i + 6]; bot.netA = b[i + 7]; bot.netSeen = now;
      const hp = b[i + 8] * bot.maxHp; bot.hp = now - (bot.predT || 0) > 500 ? hp : Math.min(bot.hp, hp);
    }
    const Z = g.zmap; if (!Z) return;
    if (m.bars) { const t = m.bars.split(',').map(Number); Z.barriers.forEach((bar, i) => { const n = t[i]; if (Number.isNaN(n)) return; let guard = 8; while (bar.boards > n && guard--) bar.tear(); while (bar.boards < n && guard--) bar.repair(); }); }
    if (m.bc) m.bc.forEach((c, i) => Z.setBeaconCharge(i, c));
    if (g.mode) g.mode.left = m.l;
  }
  _staleBots() { // an enemy the host stopped listing (a missed kill) is cleared after a few seconds
    const now = performance.now();
    for (const [id, b] of this.bots) if (b.alive && b.netSeen && now - b.netSeen > 3000) { b.alive = false; b.remove(); b.gone = true; this.bots.delete(id); }
  }
  _spawnBot(m) {
    const g = this.g; let b; const p = new THREE.Vector3(m.x, m.y, m.z);
    if (m.k === 'z') {
      b = new Zombie(g, { hp: m.hp, gait: m.gait, kind: m.kind, hot: !!m.hot, variant: m.v, dmg: 0 }); b.maxHp = m.mhp; b.hp = m.hp;
      if (m.st === 'rise') b.spawnRise(p); else b.spawnAt(p); b.yaw = m.yaw; if (m.st === 'breach') b.state = 'breach';
    } else {
      if (m.k === 'b') g.loader.ensure('exo'); else g.loader.ensure('dogs');
      b = new Bot(g, m.k === 'b' ? 'boss' : 'dog', { team: 'enemy', name: m.nm, flesh: true, variant: m.v }); b.maxHp = m.mhp; b.spawn(p); b.hp = m.hp; b.yaw = m.yaw;
      if (m.k === 'b') { b.isBoss = true; g.boss = b; g.hud.boss(b); }
    }
    b.net = true; b.netId = m.id; b.netT = p.clone(); b.netYaw = m.yaw; b.netF = 0; b.netSp = 0; b.netA = 0; b.netSeen = performance.now();
    g.addBot(b); this.bots.set(m.id, b);
  }
  _kill(m) {
    const g = this.g, bot = this.bots.get(m.id); if (!bot) return; this.bots.delete(m.id); if (!bot.alive) return;
    const src = m.by === this.pid ? g.player : m.by >= 0 ? this.remotes.get(m.by) || null : null;
    bot.hp = 0; g._kill(bot, { source: src, part: m.p, kind: m.k, dir: V(m.d), zap: !!m.z });
  }
  _hurt(m) {
    const g = this.g; if (g.state !== 'playing' && g.state !== 'paused' && g.state !== 'resuming') return;
    g._damagePlayer(m.a, { source: m.s ? { pos: new THREE.Vector3(m.s[0], 0, m.s[1]) } : null, kind: m.k, dir: m.d ? new THREE.Vector3(m.d[0], 0, m.d[1]) : null, knock: m.kn });
  }
  _hostHit(m, from) {
    const g = this.g, bot = this.bots.get(m.id) || g.bots.find((b) => b.netId === m.id), R = this.remotes.get(from);
    if (!bot || !bot.alive || !R || !(m.a > 0) || m.a > 5000) return;
    const info = { source: R, kind: m.k, part: m.p, weapon: m.w, dir: V(m.d), zap: !!m.z };
    g.damage(bot, m.a, info);
    if (m.ch && bot.alive && bot.applyCharge) bot.applyCharge(m.ch, m.a, R);
  }
  _hostUse(m, from) {
    const g = this.g, Z = g.zmap, M = g.mode, R = this.remotes.get(from); const it = Z && Z.interact[m.i];
    const refund = () => { if (m.c > 0) this.s.sendTo(from, { t: 'rf', c: m.c }); };
    const personal = it && (typeof it.personal === 'function' ? it.personal() : it.personal);
    if (!it || !R || personal || !it.prompt() || (it.needPower && !Z.power)) return refund();
    if (it === Z.crateIx && Z.crate.state !== 'idle') return refund();
    M.actor = R; try { it.use(m.d ? { ...m.d, by: from } : { by: from }); } finally { M.actor = null; }
    if (!it.hold) this.s.broadcast({ t: 'U', i: m.i, by: from, d: m.d || null });
  }
  _replayUse(m) {
    const g = this.g, Z = g.zmap, M = g.mode; const it = Z && Z.interact[m.i]; if (!it) return;
    const d = m.d ? { ...m.d, by: m.by } : { by: m.by };
    if (m.by === this.pid) { M._use(it, it.cost ? it.cost() : 0, d); return; }   // ours, confirmed by the host: run it and credit the XP
    M.replaying = true; try { it.use(d); } finally { M.replaying = false; }
  }
  _crateTake(m, from) { const Z = this.g.zmap; if (!Z) return; if (Z.crate.state === 'offer') Z._closeCrate(); if (this.isHost) this.s.broadcast({ t: 'ct' }, from); }
  _hostGrab(m, from) {
    const Z = this.g.zmap; if (!Z) return; const i = Z.powerups.findIndex((u) => u.id === m.id); if (i < 0) return;
    const u = Z.powerups[i]; Z._puRemove(u); Z.powerups.splice(i, 1);
    this.powerupGrabbed(u, from); this.g.mode.grabPowerup(u.kind, this.remotes.get(from));
  }
  _grabbed(m) {
    const g = this.g, Z = g.zmap; if (!Z) return; const i = Z.powerups.findIndex((u) => u.id === m.id);
    if (i >= 0) { Z._puRemove(Z.powerups[i]); Z.powerups.splice(i, 1); }
    g.mode.grabPowerup(m.k, m.by === this.pid ? g.player : this.remotes.get(m.by));
  }
  _botShot(m) {
    const g = this.g, bot = this.bots.get(m.id); if (!bot || !bot.alive) return;
    const from = bot.muzzlePos(new THREE.Vector3()), end = V(m.e), dir = end.clone().sub(from).normalize();
    g.fx.tracer(from, end, 'e'); g.fx.muzzle(from, dir, bot.type === 'boss'); bot.anim.recoil = 1;
    g.audio.play(bot.type === 'dog' ? 'dog_turret' : bot.type === 'boss' ? 'minigun' : 'merc_shot', { pos: from, vol: 0.7, ref: 12, max: 10 });
  }
  _shot(m, from) {
    const pid = this.isHost ? from : m.p; if (pid === this.pid) return; if (this.isHost) this._relay(m, from);
    const g = this.g, R = this.remotes.get(pid); if (!R || !R.rig.visible) return; const W = WEAPONS[m.w]; if (!W) return;
    const J = R.rig.userData.joints; const o = new THREE.Vector3(); if (J.gun) J.gun.getWorldPosition(o); else R.eyePos(o);
    const end = V(m.e); const dir = end.clone().sub(o).normalize(); o.addScaledVector(dir, 0.35);
    if (!W.projectile) g.fx.tracer(o, end, m.up ? 'b' : 'p'); g.fx.muzzle(o, dir, m.w === 'sg'); R.fired();
    g.audio.play(W.sound, { pos: o, vol: 0.85, ref: 14, max: 8, rate: (W.rate || 1) * (m.up ? 0.88 : 1) });
  }
  _projectile(m, from) {
    const g = this.g; const plPid = this.isHost && m.pl !== undefined ? from : m.pl;
    if (plPid === this.pid) return; if (this.isHost && m.pl !== undefined) this._relay(m, from);
    let owner = null; if (plPid !== undefined) owner = this.remotes.get(plPid); else if (m.o) owner = this.bots.get(m.o);
    if (!owner) return;
    // the host runs a joiner's Siren Can for real: the zombies it lures live here
    const real = this.isHost && m.ty === 'siren';
    g.spawnProjectile(m.ty, V(m.p), V(m.v), owner, !real);
  }
  _revive(m, from) {
    const g = this.g; const by = this.isHost ? from : m.by;
    if (this.isHost) this.s.broadcast({ t: 'rv', tp: m.tp, by }, from);
    if (m.tp === this.pid) { if (g.mode) g.mode.slapped(this.name(by), by); }
    else if (by !== this.pid) {   // two teammates elsewhere: watch it happen
      const R = this.remotes.get(m.tp), S = this.remotes.get(by);
      if (R && !R.reviving) R.startRevive('target', S || null); if (S && !S.reviving) S.startRevive('reviver', R || null);
    }
  }
  _downed(m, from) {
    const by = this.isHost ? from : m.by; if (this.isHost) this.s.broadcast({ t: 'dn', by }, from);
    if (by === this.pid) return; const K = this.g.keeper; if (K) K.say('teamdown', this.name(by));
    this.g.hud.killfeed(`<em>${this.name(by)}</em> is down — slap them awake`, true);
  }
  _left(pid, name) {
    const g = this.g, R = this.remotes.get(pid);
    if (R) { R.alive = false; R.dead = true; R.dispose(); this.remotes.delete(pid); const i = g.entities.indexOf(R); if (i >= 0) g.entities.splice(i, 1); }
    if (g.state !== 'title') g.hud.message(`${name.toUpperCase()} LEFT`, this.count > 1 ? 'The fight goes on' : 'You are on your own now', 2.2);
    if (g.lobbyRefresh) g.lobbyRefresh();
  }
}
