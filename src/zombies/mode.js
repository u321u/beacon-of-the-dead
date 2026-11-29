import * as THREE from 'three';
import { Zombie } from './undead.js';
import { ZombieMap, zoneAt, ZONE_NAMES } from './map.js';
import { Bot } from '../enemies.js';
import { LAYOUT } from '../maps/layouts.js';
import { achieve, achieveRound } from '../steam.js';
import { prog } from '../progression.js';

const PU_NAMES = { resupply: 'RESUPPLY', payday: 'PAYDAY ×2', deadline: 'DEADLINE', firestorm: 'FIRESTORM', rebuild: 'REBUILD' };
const BEST_KEY = LAYOUT.bestKey; // high scores are kept per map
export function loadBest() { try { return JSON.parse(localStorage.getItem(BEST_KEY) || 'null'); } catch { return null; } }
function saveBest(b) { try { localStorage.setItem(BEST_KEY, JSON.stringify(b)); } catch {} }

// Endless round-based survival on the expanded terminal.
export class ZombiesMode {
  constructor(game) {
    this.game = game; this.kind = 'zombies'; this.playerAggro = 1; this.reactMul = 1; this.enemyAccMul = 0.8;
  }
  start() {
    const g = this.game;
    if (!g.zmap) g.zmap = new ZombieMap(g); else g.zmap.reset();
    this.map = g.zmap; this.points = 500; this.round = 0; this.kills = 0; this.heads = 0; this.state = 'break'; this.t = 2.5;
    this.timers = { payday: 0, deadline: 0 }; this.puThisRound = 0; this.nextDogRound = 5 + Math.floor(Math.random() * 2); this.dogRound = false;
    this.quest = 0; this.bossActive = false; this.won = false; this.gas = []; this.lastCue = false; this.songFound = new Set(); this.seenKinds = new Set(); this.songT = 0;
    g.hud.setPoints(this.points); g.hud.setRound(0); this.questUpdate();
    g.audio.playMusic(this.ambientTrack());
    g.hud.message(LAYOUT.title, LAYOUT.intro, 3);
    this.qDone = 0; prog.beginRun(g, LAYOUT.id);
  }
  get instaKill() { return this.timers.deadline > 0; }
  addPoints(n, why) { const m = this.timers.payday > 0 && n > 0 ? 2 : 1; this.points += n * m; this.game.hud.setPoints(this.points, n * m); }
  spend(cost) { if (this.points < cost) { this.game.audio.ui('denied'); return false; } if (cost > 0) { this.points -= cost; this.game.hud.setPoints(this.points, -cost); this.game.audio.ui('buy'); } return true; }

  // ---------- rounds ----------
  zombieHp(r) { return r < 10 ? 100 + 75 * (r - 1) : Math.round(700 * Math.pow(1.12, r - 9)); } // r1 dies to one sidearm headshot; late rounds still climb
  zombieDmg(r) { return Math.round(Math.min(90, 48 + r * 2.2)); }
  beginRound() {
    const g = this.game; this.round++; const r = this.round;
    this.dogRound = r === this.nextDogRound; if (this.dogRound) this.nextDogRound = r + 5 + Math.floor(Math.random() * 2);
    this.total = this.dogRound ? Math.round(5 + r * 0.6) : Math.min(300, Math.round(4 + 2 * r + 0.25 * r * r));
    // hounds come a few at a time (3 alive, +1 per 10 rounds): all of them at once was a wall of turret fire
    this.left = this.total; this.max = this.dogRound ? 3 + Math.floor(r / 10) : Math.min(24, 6 + r * 2); this.spawnCD = 1; this.puThisRound = 0; this.state = 'active'; this.pistolOnly = true; // "Sidearm Only" achievement: cleared by any other gun or an explosive
    achieveRound(r);
    g.hud.setRound(r, true); g.audio.play(this.dogRound ? 'boss_roar' : 'round_start', { bus: 'ui', vol: 0.9 });
    if (this.dogRound) { g.loader.ensure('dogs'); g.hud.message('THE HOUNDS', 'Infected turret dogs inbound', 2.6); }
    const P = g.player; P.grenades = Math.min(4, P.grenades + 2); g.hud.weapon(P);
  }
  endRound() {
    const g = this.game; this.state = 'break'; this.t = this.dogRound ? 6 : 9;
    if (this.lastCue) { this.lastCue = false; if (!(this.songT > 0)) g.audio.playMusic(this.ambientTrack()); }
    g.audio.play('round_end', { bus: 'ui', vol: 0.9 }); if (this.pistolOnly && this.round > 5) achieve('ACH_PISTOL_ROUND');
    if (this.dogRound) { const P = g.player; this.map.spawnPowerup('resupply', P.pos.clone().add(new THREE.Vector3(Math.sin(P.yaw) * -2, 0, Math.cos(P.yaw) * -2))); }
    this._saveBest(); prog.round(this.round);
  }
  aliveZ() { let n = 0; for (const b of this.game.bots) if (b.alive && b.team === 'enemy' && !b.isBoss) n++; return n; }
  update(dt) {
    const g = this.game; const P = g.player; this.map.update(dt);
    if (this.map.power) achieve('ACH_POWER_ON');
    for (const k in this.timers) if (this.timers[k] > 0) { this.timers[k] -= dt; if (this.timers[k] <= 0) g.audio.ui('od_off', 0.7); }
    g.hud.powerTimers(Object.entries(this.timers).filter(([, v]) => v > 0).map(([k, v]) => ({ name: PU_NAMES[k], left: v })));
    // interaction prompt + use
    const it = P.alive && P.downed <= 0 ? this.map.nearest(P) : null; this._interact(it, dt);
    // downed / Second Wind
    if (P.downed > 0) { P.downed -= dt; if (P.downed <= 0) this._revive(); }
    if (this.state === 'break') { this.t -= dt; if (this.t <= 0) this.beginRound(); return; }
    if (this.state !== 'active') return;
    this.spawnCD -= dt; const alive = this.aliveZ();
    if (this.left > 0 && alive < this.max && this.spawnCD <= 0) { this._spawnOne(); this.left--; this.spawnCD = Math.max(0.25, 1.7 - this.round * 0.09) * (this.dogRound ? 1.4 : 1); }
    this._stragglers(dt, alive); this._shadowLod(dt); this._gasUpdate(dt); this._musicCues(dt, alive);
    if (this.left <= 0 && alive === 0 && !this.bossActive) this.endRound();
  }
  // The last few Drowned of a round speed up, and any lost far away resurface near the player,
  // so nobody has to hunt a lone walker across the map.
  _stragglers(dt, alive) {
    if (this.left > 0 || alive > 2 || alive === 0 || this.bossActive || this.dogRound) { this.straggleT = 0; return; }
    this.straggleT = (this.straggleT || 0) + dt;
    const P = this.game.player;
    for (const b of this.game.bots) {
      if (!b.alive || b.type !== 'zombie' || b.state !== 'chase') continue;
      if (this.straggleT > 18 && b.gait !== 'sprint') { b.gait = b.anim.gait = 'sprint'; b.speed = Math.max(b.speed, 4.6); }
      if (this.straggleT > 35 && b.pos.distanceTo(P.pos) > 30) { b.spawnRise(this._risePoint(10, 22)); b.stuckT = 0; this.straggleT = 20; }
    }
  }
  ambientTrack() { return LAYOUT.ambient; }
  // Music cues: a tense bed when only one Drowned is left; the hidden song overrides everything but the boss.
  _musicCues(dt, alive) {
    const a = this.game.audio; if (this.songT > 0) { this.songT -= dt; if (this.songT <= 0 && !this.bossActive) a.playMusic(this.ambientTrack()); return; }
    if (this.bossActive || this.dogRound) return;
    const last = this.left <= 0 && alive === 1;
    if (last && !this.lastCue) { this.lastCue = true; a.playMusic('zlast'); }
  }
  // Hidden song: find the three hidden objects on the map to play it.
  songItem(id) {
    if (this.songFound.has(id)) return; this.songFound.add(id); const g = this.game, n = this.songFound.size;
    g.audio.play('beacon', { bus: 'ui', vol: 0.9, rate: 0.8 + n * 0.25 });
    if (n < 3) { g.hud.message(`${n} / 3`, LAYOUT.songMsg, 1.6); return; }
    achieve('ACH_HIDDEN_SONG'); prog.event('song');
    g.hud.message('♪  SOMETHING STIRS', 'The hidden song is playing', 2.6); this.songT = 120; if (!this.bossActive) g.audio.playMusic('zsecret');
  }
  // Bloater gas: a green cloud that chokes the player (armor first, like any damage) for a few seconds.
  spawnGas(pos) { (this.gas || (this.gas = [])).push({ pos, t: 0, tick: 0 }); }
  _gasUpdate(dt) {
    if (!this.gas || !this.gas.length) return; const g = this.game, P = g.player;
    for (let i = this.gas.length - 1; i >= 0; i--) {
      const c = this.gas[i]; c.t += dt; c.tick -= dt; const R = 3.2 * Math.min(1, c.t * 3);
      if (Math.random() < dt * 30) { const a = Math.random() * 6.28, d = Math.random() * R; g.fx.smoke.spawn(c.pos.x + Math.cos(a) * d, 0.3 + Math.random() * 1.4, c.pos.z + Math.sin(a) * d, (Math.random() - 0.5) * 0.4, 0.15, (Math.random() - 0.5) * 0.4, 1.8, 0.55, 0.55, 0.75, 0.3, 0.45, { grow: 2.5, drag: 1.5 }); }
      if (c.tick <= 0 && P.alive && P.pos.distanceTo(c.pos) < R) { c.tick = 0.25; g.damage(P, 6, { source: null, from: c.pos, kind: 'gas' }); g.audio.play('flesh_hurt', { bus: 'ui', vol: 0.35, max: 2, rate: 1.3 }); }
      if (c.t > 5.5) this.gas.splice(i, 1);
    }
  }
  // Only Drowned near the player cast shadows: each one is ~17 meshes, so this halves the cost of a packed round.
  _shadowLod(dt) {
    this.shadowT = (this.shadowT || 0) - dt; if (this.shadowT > 0) return; this.shadowT = 0.3;
    const P = this.game.player;
    for (const b of this.game.bots) {
      if (b.type !== 'zombie') continue;
      const cast = b.pos.distanceTo(P.pos) < 15; if (b._cast === cast) continue; b._cast = cast;
      b.rig.traverse((o) => { if (o.isMesh) o.castShadow = cast && o.userData.shadow !== false; });
    }
  }
  _spawnOne() {
    const g = this.game, P = g.player, r = this.round;
    if (this.dogRound) {
      const p = this._risePoint(12, 30); const d = new Bot(g, 'dog', { team: 'enemy', name: 'Hound', flesh: true, variant: Math.floor(Math.random() * 2) }); d.maxHp = d.hp = 110 + r * 35;
      // tuned to be a fun scramble, not a wall of fire: the turret plinks while they rush you, the bite is the real threat
      d.cfg = d.flesh ? { ...d.cfg, range: [0, 14], dmg: 3, acc: 0.26 + Math.min(0.14, r * 0.005), burst: [3, 5], cool: [1.5, 2.4], bite: Math.min(50, 17 + r), score: 0 } : { ...d.cfg, dmg: 5, acc: 0.4, score: 0 }; d.spawn(p); g.addBot(d);
      g.fx.flash(p.clone().setY(2), 30, 14, 0.25, '#9ff8ff'); g.fx.shockwave(p, 3, 0.4, '#9ff8ff'); g.audio.play('zap', { pos: p, vol: 1, ref: 12 }); return;
    }
    const sprintP = Math.min(0.8, Math.max(0, (r - 4) * 0.12)), jogP = Math.min(0.7, Math.max(0, (r - 1) * 0.22));
    const roll = Math.random(); const gait = roll < sprintP ? 'sprint' : roll < sprintP + jogP * (1 - sprintP) ? 'jog' : 'walk';
    // Hits get heavier as rounds climb: 5 hits to down at round 1, 3 by round 19 (250 hp+armor base).
    // specials join the mix as rounds climb: runts from 4, bloaters from 6, divers from 9
    const k = Math.random(); const pr = Math.min(0.18, Math.max(0, (r - 3) * 0.03)), pb = Math.min(0.1, Math.max(0, (r - 5) * 0.02)), pd = Math.min(0.12, Math.max(0, (r - 8) * 0.02));
    const kind = k < pr ? 'runt' : k < pr + pb ? 'bloater' : k < pr + pb + pd ? 'diver' : 'drowned';
    const z = new Zombie(g, { hp: this.zombieHp(r), gait, kind, dmg: this.zombieDmg(r), hot: r >= 15 && Math.random() < 0.3 });
    if (kind !== 'drowned' && !this.seenKinds.has(kind)) { // first sighting this run: one clear warning
      this.seenKinds.add(kind); const T = { runt: ['RUNTS', 'Small, starved and fast'], bloater: ['BLOATERS', 'Don\'t stand in the gas when they burst'], diver: ['DIVERS', 'Crack the helmet before headshots count'] }[kind];
      g.after(1.2, () => { if (this.state === 'active') { g.hud.message(`NEW THREAT: ${T[0]}`, T[1], 2.4); g.audio.ui('boss_roar', 0.5); } });
    }
    const bars = this.map.barriers.filter((b) => this.map.open.has(b.zone) && !b.occupant && b.pos.distanceTo(P.pos) < 45);
    if (bars.length && Math.random() < 0.55) { const b = bars[Math.floor(Math.random() * bars.length)]; b.occupant = z; z.spawnBarrier(b); }
    else z.spawnRise(this._risePoint(9, 32));
    g.addBot(z);
  }
  _risePoint(minD, maxD) {
    const g = this.game, P = g.player; const cells = g.world.openCells; let best = null;
    for (let i = 0; i < 40; i++) { const c = cells[Math.floor(Math.random() * cells.length)]; if (!this.map.open.has(zoneAt(c.x, c.z))) continue; const d = c.distanceTo(P.pos); if (d < minD || d > maxD) continue; best = c; if (Math.random() < 0.5) break; }
    if (!best) { for (const c of cells) if (this.map.open.has(zoneAt(c.x, c.z)) && c.distanceTo(P.pos) > 6) { best = c; if (Math.random() < 0.02) break; } }
    return (best || P.pos).clone().add(new THREE.Vector3((Math.random() - 0.5) * 0.8, 0, (Math.random() - 0.5) * 0.8));
  }

  // ---------- interaction ----------
  _interact(it, dt) {
    const g = this.game, A = g.lastA || {}; const P = g.player;
    if (!it) { g.hud.prompt(null); this.holdT = 0; this.holdIt = null; return; }
    const need = it.needPower && !this.map.power; const cost = it.cost ? it.cost() : 0;
    const key = g.input.lastDevice === 'pad' ? 'X' : g.input.lastDevice === 'touch' ? 'USE' : 'E';
    g.hud.prompt(need ? `${it.prompt()} — <span class="cost no">REQUIRES POWER</span>` : `Hold <kbd>${key}</kbd> to ${it.prompt()}${cost ? `<span class="cost${this.points < cost ? ' no' : ''}">${cost.toLocaleString('en-US')}</span>` : ''}`);
    if (!A.use) { this.holdT = 0; this.holdIt = null; return; }
    if (this.holdIt !== it) { this.holdIt = it; this.holdT = 0; }
    this.holdT += dt;
    if (it.hold) { if (this.holdT >= (it.repeat || 0.8)) { this.holdT = 0; if (!need) it.use(); } return; }
    if (this.holdT >= 0.22 && this.holdT - dt < 0.22) { if (need) { g.audio.ui('denied'); return; } if (this.spend(cost)) this._use(it, cost); }
  }
  // use an interactable and credit XP by what it changed, so map.js needs no progression hooks
  _use(it, cost) {
    const M = this.map, P = this.game.player, perks = P.perks.size, pw = M.power, pr = M.press && M.press.state, re = !!(P.slot && P.slot.up), act = M.beacons.filter((b) => b.active).length;
    it.use();
    try {
      if (it.gate) { if (it.gate.opened) prog.event('gate', { all: M.gates.every((q) => q.opened) }); }
      else if (P.perks.size > perks) prog.event('perk', { n: P.perks.size });
      else if (!pw && M.power) prog.event('power');
      else if (pr === 'idle' && M.press.state === 'work') prog.event('reforge', { re });
      else if (M.beacons.filter((b) => b.active).length > act) prog.event('beacon');
      else if (it === M.crateIx && cost > 0) prog.event('crate');
    } catch {}
  }

  // ---------- combat hooks ----------
  onHit(bot, dmg, info) {
    if (info.source === this.game.player && ((info.weapon && info.weapon !== 'pistol') || info.kind === 'explosion')) this.pistolOnly = false;
    if (info.source === this.game.player && bot.hp > 0 && !info.trap) this.addPoints(10, 'hit');
  }
  onKill(bot, info) {
    const g = this.game, P = g.player; this.kills++; if (bot.slot) bot.slot = null;
    if (bot.barrier) bot.barrier.occupant = null;
    if (info.source === P) {
      const pts = (info.kind === 'melee' ? 130 : info.part === 'head' ? 100 : 60) + (bot.kind && bot.kind !== 'drowned' ? 40 : 0); if (info.part === 'head') this.heads++; this.addPoints(pts, 'kill');
      achieve('ACH_FIRST_BLOOD'); if (this.heads >= 100) achieve('ACH_HEADSHOTS_100'); prog.kill(bot, info);
    }
    this.map.beaconKill(bot.pos);
    if (bot.isBoss) { this.bossDown(); return; }
    // power-up drops
    if (!this.dogRound && this.puThisRound < 4 && Math.random() < 0.028) {
      const pool = ['resupply', 'payday', 'deadline', 'firestorm', 'rebuild']; this.puThisRound++;
      this.map.spawnPowerup(pool[Math.floor(Math.random() * pool.length)], bot.pos.clone());
    }
  }
  grabPowerup(kind) {
    const g = this.game, P = g.player; g.audio.ui('powerup_grab', 1); g.hud.message(PU_NAMES[kind], { resupply: 'All ammo restored', payday: 'Double points for 30s', deadline: 'One-hit kills for 30s', firestorm: 'Every zombie burns', rebuild: 'All barriers restored' }[kind], 1.8);
    if (kind === 'resupply') P.refillAll();
    else if (kind === 'payday') this.timers.payday = 30;
    else if (kind === 'deadline') this.timers.deadline = 30;
    else if (kind === 'rebuild') { this.map.rebuildAll(); this.addPoints(200, 'pu'); }
    else if (kind === 'firestorm') {
      g.shake(0.6); g.audio.play('explosion', { bus: 'ui', vol: 1 }); this.addPoints(400, 'pu');
      for (const b of [...g.bots]) if (b.alive && b.team === 'enemy' && !b.isBoss) { g.after(Math.random() * 0.6, () => { if (!b.alive) return; g.fx.explosion(b.center(), 2, 0.3); g.damage(b, b.hp + 1, { source: null, trap: true, kind: 'explosion', dir: new THREE.Vector3(0, 1, 0) }); }); }
      if (this.left > 0 && !this.dogRound) { /* the round keeps going */ }
    }
  }
  // Called when health reaches zero
  onPlayerDown() {
    const g = this.game, P = g.player;
    if (P.perks.has('secondwind')) {
      P.perks.delete('secondwind'); P.alive = true; P.hp = 1; P.downed = 6; g.hud.message('DOWN', 'Second Wind — hold on…', 2.5); g.audio.ui('sting_death', 0.4);
      for (const b of g.bots) if (b.alive && b.pos.distanceTo(P.pos) < 5) { const d = b.pos.clone().sub(P.pos).setY(0).normalize(); b.pos.addScaledVector(d, 3); }
      return true;
    }
    return false;
  }
  _revive() {
    const g = this.game, P = g.player; P.losePerks(); P.hp = P.maxHp; P.armor = P.maxArmor; g.fx.shockwave(P.pos, 8, 0.6, '#5affc0'); g.audio.ui('pickup_armor', 1); g.hud.message('BACK UP', 'Perks lost — rebuy them', 1.8);
    for (const b of g.bots) if (b.alive && b.pos.distanceTo(P.pos) < 6) g.damage(b, b.hp + 1, { source: null, trap: true, kind: 'explosion', dir: b.pos.clone().sub(P.pos).normalize() });
  }

  // ---------- quest ----------
  questUpdate() {
    const g = this.game, M = this.map; let txt;
    const L = LAYOUT;
    if (this.won) txt = L.boss.winObj;
    else if (this.bossActive) txt = `Destroy ${L.boss.name.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase()).replace(/^The /, 'the ')}.`;
    else if (!M.power) txt = `Restore main power in ${ZONE_NAMES[L.powerZone]}.`;
    else {
      const act = M.beacons.filter((b) => b.active).length, done = M.beacons.filter((b) => b.done).length;
      if (done > this.qDone) prog.event('beaconDone'); this.qDone = done;
      if (act < 3) txt = `Activate the signal beacons (${act}/3) — ${L.beacons.map((b) => b[2]).join(', ')}.`;
      else if (done < 3) txt = `Charge the beacons: kill the Drowned near them (${done}/3).`;
      else { M.reactor.armed = true; txt = `All beacons signalling. Head to ${L.reactor.where}.`; }
    }
    g.hud.objective(txt);
  }
  startBoss() {
    const g = this.game; g.loader.ensure('exo'); this.bossActive = true;
    const B = LAYOUT.boss;
    const b = new Bot(g, 'boss', { team: 'enemy', name: B.name }); b.isBoss = true; b.maxHp = b.hp = Math.min(9000 + this.round * 400, 2000 + this.round * 1000);
    b.cfg = { ...b.cfg, dmg: b.cfg.dmg * Math.min(1, 0.55 + this.round * 0.04) }; // an early boss hits softer; full strength by round 12
    b.spawn(new THREE.Vector3(B.spawn[0], 0, B.spawn[1])); g.addBot(b); g.boss = b; g.hud.boss(b);
    g.audio.playMusic('zboss'); g.hud.message(B.name, B.sub, 3); g.shake(0.8); this.questUpdate(); prog.event('reactor');
  }
  bossSummon(phase) { this.left += Math.min(phase === 2 ? 8 : 12, 3 + this.round); if (this.state !== 'active') { this.state = 'active'; } this.max = Math.max(this.max, 14); }
  onBossPhase(phase) { this.game.hud.message(`PHASE ${phase === 2 ? 'II' : 'III'}`, phase === 2 ? 'Chest reactor exposed — hit the core' : 'Enraged — jump the shockwaves', 2.6); this.bossSummon(phase); }
  bossDown() {
    const g = this.game; this.bossActive = false; this.won = true; g.boss = null; g.hud.boss(null); this.addPoints(5000, 'boss'); this.questUpdate();
    achieve(`ACH_BOSS_${LAYOUT.id.toUpperCase()}`); prog.event('boss');
    g.audio.playMusic(this.songT > 0 ? 'zsecret' : this.ambientTrack()); this._saveBest(true);
    g.after(3, () => g.victory()); // victory menu offers CONTINUE: the run keeps going if the player wants
  }
  _saveBest(won) {
    const b = loadBest() || { round: 0, points: 0, kills: 0, wins: 0 };
    const nb = { round: Math.max(b.round, this.round), points: Math.max(b.points, this.points), kills: Math.max(b.kills, this.kills), wins: (b.wins || 0) + (won ? 1 : 0) };
    saveBest(nb); return nb;
  }
  summary() { const b = this._saveBest(); return { round: this.round, points: this.points, kills: this.kills, heads: this.heads, best: b }; }
}
