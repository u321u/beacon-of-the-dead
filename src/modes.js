import * as THREE from 'three';
import { Bot } from './enemies.js';

export const AUGMENTS = [
  { id: 'dmg', name: 'Hollow Points', desc: '+12% damage with all weapons and melee.' },
  { id: 'rof', name: 'Hair Trigger', desc: '+10% fire rate on every weapon.' },
  { id: 'armor', name: 'Plate Inserts', desc: '+25 maximum armor.' },
  { id: 'regen', name: 'Fast Capacitors', desc: 'Armor starts recharging 0.15s sooner and +10/s faster.' },
  { id: 'hp', name: 'Trauma Kit', desc: '+20 maximum health, fully healed.' },
  { id: 'nade', name: 'Bandolier', desc: '+1 grenade capacity and a free grenade.' },
  { id: 'mag', name: 'Extended Mags', desc: '+20% magazine size.' },
  { id: 'od', name: 'Overclock', desc: 'Overdrive lasts +1.5s and charges 15% faster.' },
  { id: 'leech', name: 'Bloodline', desc: 'Headshot and weak-point kills restore 12 health.' },
  { id: 'speed', name: 'Featherweight', desc: '+7% movement speed.' },
  { id: 'blast', name: 'Shaped Charge', desc: '+20% explosive radius for rockets and grenades.' },
  { id: 'magnet', name: 'Scavenger', desc: '+60% pickup pull range and more drops.' },
  { id: 'reload', name: 'Speed Loader', desc: '-15% reload time.' },
];

const WAVES = [
  { list: { merc: 6 }, max: 5 },
  { list: { merc: 9 }, max: 6 },
  { list: { merc: 7, robot: 3 }, max: 7, stage: 'robots' },
  { list: { merc: 6, robot: 5 }, max: 8, stage: 'robots' },
  { list: { merc: 6, robot: 3, dog: 4 }, max: 9, stage: 'dogs' },
  { list: { merc: 6, robot: 4, dog: 6 }, max: 10, stage: 'dogs' },
  { list: { merc: 6, robot: 4, dog: 4, exo: 2 }, max: 10, stage: 'exo' },
  { list: { boss: 1, merc: 3 }, max: 6, stage: 'exo', boss: true },
];
export const WAVE_STAGES = WAVES.map((w) => w.stage || 'core');

function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }

export class Survival {
  constructor(game) { this.game = game; this.kind = 'survival'; this.wave = 0; this.state = 'idle'; this.queue = []; this.spawnCD = 0; this.t = 0; this.playerAggro = 1; this.kills = 0; }
  start() {
    this.wave = 0; this.kills = 0; this.startTime = 0; this.t = 0; this.beginWave(1);
  }
  beginWave(n) {
    const g = this.game; this.wave = n; const W = WAVES[n - 1];
    g.loader.ensure(W.stage || 'core'); // stream on demand if background loading hasn't finished
    this.queue = []; for (const [t, c] of Object.entries(W.list)) for (let i = 0; i < c; i++) this.queue.push(t);
    shuffle(this.queue); if (W.boss) { this.queue = this.queue.filter((t) => t !== 'boss'); this.queue.unshift('boss'); }
    this.max = W.max; this.total = this.queue.length; this.state = 'countdown'; this.t = 3.2; this.spawnCD = 0;
    g.hud.wave(n === 8 ? 'FINAL WAVE' : `WAVE ${n}`, n === 8 ? 'The Juggernaut approaches' : `${this.total} hostiles inbound`);
    g.hud.message(n === 8 ? 'FINAL WAVE' : `WAVE ${n}`, n === 8 ? 'JUGGERNAUT INBOUND' : 'HOSTILES INBOUND', 2.6);
    g.audio.play('wave_start', { bus: 'ui', vol: 0.8 }); if (n === 8 || n === 1) g.audio.play('horn', { vol: 0.5, rev: 0.6 });
    g.audio.playMusic(W.boss ? 'boss' : 'combat');
  }
  alive() { return this.game.bots.filter((b) => b.alive && b.team === 'enemy').length; }
  update(dt) {
    const g = this.game;
    if (this.state === 'countdown') { this.t -= dt; if (this.t <= 0) this.state = 'active'; return; }
    if (this.state !== 'active') return;
    this.spawnCD -= dt;
    const alive = this.alive();
    if (this.queue.length && alive < this.max && this.spawnCD <= 0) { this.spawn(this.queue.shift()); this.spawnCD = 0.7 + Math.random() * 0.8; }
    g.hud.wave(this.wave === 8 ? 'FINAL WAVE' : `WAVE ${this.wave}`, `Hostiles ${alive + this.queue.length}`);
    if (!this.queue.length && alive === 0) this.clear();
  }
  spawn(type, near) {
    const g = this.game; const p = near || g.pickSpawn(type === 'boss' ? 30 : 26);
    const b = new Bot(g, type, { team: 'enemy' }); b.spawn(p); b.yaw = Math.atan2(g.player.pos.x - p.x, g.player.pos.z - p.z); g.addBot(b);
    if (type === 'boss') { g.boss = b; g.hud.boss(b); }
    return b;
  }
  bossSummon(phase) {
    const g = this.game; const adds = phase === 2 ? ['merc', 'merc', 'dog', 'dog'] : ['robot', 'robot', 'dog', 'dog', 'merc'];
    for (const t of adds) this.queue.push(t); this.max = 8; g.hud.message('REINFORCEMENTS', phase === 2 ? 'Mercs and turret dogs' : 'Android squad deployed', 1.8);
  }
  onBossPhase(phase) {
    const g = this.game;
    g.hud.message(`PHASE ${phase === 2 ? 'II' : 'III'}`, phase === 2 ? 'CHEST REACTOR EXPOSED — HIT THE CORE' : 'ENRAGED — JUMP THE SHOCKWAVES', 2.8);
    if (phase === 2) this.bossSummon(2);
  }
  clear() {
    const g = this.game; this.state = 'cleared';
    if (this.wave === 8) { g.after(2.4, () => g.victory()); g.hud.message('JUGGERNAUT DOWN', 'TERMINAL SECURED', 3); g.audio.play('wave_clear', { bus: 'ui', vol: 1 }); return; }
    g.hud.message('WAVE CLEARED', `+${(this.wave * 250).toLocaleString('en-US')} bonus`, 2); g.hud.addScore(this.wave * 250); g.audio.play('wave_clear', { bus: 'ui', vol: 0.9 });
    g.after(2.2, () => g.showAugments(this.wave));
  }
  nextWave() { this.beginWave(this.wave + 1); }
}

const FFA_BOTS = [
  { name: 'WOLF', type: 'merc', variant: 0 }, { name: 'BOAR', type: 'merc', variant: 1 }, { name: 'GREYMANE', type: 'merc', variant: 0 },
  { name: 'UNIT-07', type: 'robot' }, { name: 'UNIT-12', type: 'robot' }, { name: 'UNIT-31', type: 'robot' },
];
export class FreeForAll {
  constructor(game) { this.game = game; this.kind = 'ffa'; this.limit = 20; this.time = 300; this.respawns = []; this.playerAggro = 1.3; this.enemyAccMul = 0.85; this.reactMul = 1.1; }
  start() {
    const g = this.game; g.loader.ensure('robots');
    this.time = 300; this.over = false;
    for (const d of FFA_BOTS) { const b = new Bot(g, d.type, { team: 'ffa_' + d.name, name: d.name, variant: d.variant }); b.spawn(g.pickSpawn(18)); g.addBot(b); }
    g.hud.wave('FREE-FOR-ALL', `First to ${this.limit} — 5:00`); g.hud.message('FREE-FOR-ALL', `FIRST TO ${this.limit} ELIMINATIONS`, 2.6);
    g.audio.play('wave_start', { bus: 'ui', vol: 0.8 }); g.audio.playMusic('combat');
  }
  update(dt) {
    const g = this.game; if (this.over) return;
    this.time -= dt;
    for (let i = this.respawns.length - 1; i >= 0; i--) {
      const r = this.respawns[i]; r.t -= dt;
      if (r.t <= 0) { this.respawns.splice(i, 1); if (r.ent.isPlayer) g.respawnPlayer(g.pickSpawn(18)); else { const b = r.ent; b.remove(); const nb = new Bot(g, b.type, { team: b.team, name: b.name, variant: b.variant }); nb.kills = b.kills; nb.deaths = b.deaths; nb.spawn(g.pickSpawn(18)); g.replaceBot(b, nb); } }
    }
    const m = Math.max(0, Math.floor(this.time / 60)), s = Math.max(0, Math.floor(this.time % 60));
    const lead = this.standings()[0];
    g.hud.wave('FREE-FOR-ALL', `${m}:${String(s).padStart(2, '0')} — Leader ${lead.name} ${lead.k}/${this.limit}`);
    if (lead.k >= this.limit || this.time <= 0) this.finish();
  }
  onDeath(ent, killer) { this.respawns.push({ ent, t: ent.isPlayer ? 3 : 3.5 }); if (ent.isPlayer) this.game.hud.message('ELIMINATED', `by ${killer ? killer.name : 'the yard'} — respawning`, 2.6); }
  standings() {
    const g = this.game; const rows = [{ name: 'YOU', k: g.player.kills, d: g.player.deaths, me: true }];
    for (const b of g.bots) if (b.team.startsWith('ffa_') && !rows.find((r) => r.name === b.name)) rows.push({ name: b.name, k: b.kills, d: b.deaths });
    return rows.sort((a, b) => b.k - a.k || a.d - b.d);
  }
  finish() { this.over = true; const st = this.standings(); this.game.ffaEnd(st); }
}
