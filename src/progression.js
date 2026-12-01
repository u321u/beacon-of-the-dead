// Player profile + meta-progression: XP and levels, level unlocks (starting sidearm, bonus points, titles,
// calling-card colours, weapon finishes), challenges, and the Barracks / results UI.
// Progression is best-effort: a corrupt save or a bug here must never stop a run, so every public entry
// point is wrapped and a bad profile falls back to a fresh one.
//
// Weapon finish (camo) hook for weapons.js, not wired yet (that file belongs to another work stream):
//   import { camoFor, applyCamo } from './progression.js';
//   ...in Viewmodel.setWeapon(id, up), right after the gun model for `id` is shown:  applyCamo(model, camoFor(id));
// applyCamo tints the model's materials in place (cloning them once) and camoFor(id) === null restores them.
import * as THREE from 'three';
import { WEAPONS } from './weapons.js'; // only read inside functions: weapons.js may import this file later (cycle-safe)

const KEY = 'duskline.profile.v1';
export const MAX_LEVEL = 60;
export const MAPS = { harbor: 'The Terminal', depot: 'Ashfall Depot', museum: 'Blackwood Museum', saltmarrow: 'Saltmarrow Lighthouse' };

// ---------- level curve: 800 XP for level 2, growing smoothly to ~28k for level 60 (≈650k total) ----------
export function xpToNext(l) { return l >= MAX_LEVEL ? 0 : Math.round((800 + 120 * (l - 1) + 6 * (l - 1) ** 2) / 50) * 50; }
const REACH = [0, 0]; for (let l = 1; l < MAX_LEVEL; l++) REACH[l + 1] = REACH[l] + xpToNext(l); // REACH[L] = total XP to be level L
export function levelInfo(xp) {
  let l = 1; while (l < MAX_LEVEL && xp >= REACH[l + 1]) l++;
  const need = xpToNext(l), into = xp - REACH[l]; return { level: l, into, need, frac: need ? Math.min(1, into / need) : 1 };
}

// ---------- unlocks ----------
// Alternative starting sidearms carry less reserve ammo than their wall/crate versions so they're a choice, not a straight upgrade.
export const SIDEARMS = [
  { id: 'pistol', level: 1, note: 'Standard issue' },
  { id: 'revolver', level: 8, reserve: 24, note: 'Heavy hitter, 24 spare rounds' },
  { id: 'coach', level: 18, reserve: 16, note: 'Two barrels, 16 spare shells' },
  { id: 'smg', level: 30, reserve: 64, note: 'Full auto, 64 spare rounds' },
];
export const TITLES = [
  { id: 'recruit', name: 'Recruit', level: 1 }, { id: 'deckhand', name: 'Deckhand', level: 3 }, { id: 'lamplighter', name: 'Lamplighter', level: 10 },
  { id: 'tidebreaker', name: 'Tidebreaker', level: 20 }, { id: 'ferryman', name: 'Ferryman', level: 35 }, { id: 'gravewater', name: 'Gravewater', level: 45 },
  { id: 'lastlight', name: 'Last Lantern', level: 55 }, { id: 'deadtide', name: 'Beacon of the Dead', level: 60 },
];
export const CARDS = [
  { id: 'dusk', name: 'Beacon', level: 1, a: '#ffb04a', b: '#4a1a16' }, { id: 'rust', name: 'Harbor Rust', level: 2, a: '#c8643a', b: '#2a1410' },
  { id: 'lowtide', name: 'Low Tide', level: 5, a: '#5fd4d0', b: '#0e2a2e' }, { id: 'ember', name: 'Ember Line', level: 12, a: '#ff6a2a', b: '#3a0c08' },
  { id: 'saltglass', name: 'Saltglass', level: 25, a: '#cfe6ee', b: '#26343c' }, { id: 'signal', name: 'Deep Signal', level: 40, a: '#5affc0', b: '#06201a' },
  { id: 'abyssal', name: 'Abyssal', level: 50, a: '#8a7cff', b: '#0c0a24' }, { id: 'blacktide', name: 'Black Tide', level: 60, a: '#ff3d3d', b: '#050304' },
];
// Weapon finishes: earned per weapon (lifetime kills with it) once the profile reaches the tier's level.
export const CAMOS = [
  { id: 'rust', name: 'Rust Bloom', level: 5, kills: 75, tint: '#8a4a2a', mix: 0.45, rough: 0.85, metal: 0.3 },
  { id: 'brine', name: 'Brine Etch', level: 15, kills: 200, tint: '#3f7f86', mix: 0.5, rough: 0.5, metal: 0.6 },
  { id: 'ember', name: 'Ember Lacquer', level: 30, kills: 500, tint: '#c2471c', mix: 0.6, rough: 0.3, metal: 0.5, glow: '#ff5a1a', glowI: 0.15 },
  { id: 'pearl', name: 'Abyssal Pearl', level: 50, kills: 1000, tint: '#d8e8f0', mix: 0.65, rough: 0.2, metal: 0.85, glow: '#5affc0', glowI: 0.2 },
];
export function startBonus(level) { return level >= 40 ? 500 : level >= 15 ? 250 : 0; } // capped at +500
const wname = (id) => (WEAPONS[id] ? WEAPONS[id].name : id.toUpperCase());
export function allUnlocks() {
  const u = [];
  for (const s of SIDEARMS) if (s.level > 1 && WEAPONS[s.id]) u.push({ level: s.level, kind: 'Sidearm', name: wname(s.id), desc: s.note });
  for (const t of TITLES) if (t.level > 1) u.push({ level: t.level, kind: 'Title', name: t.name, desc: 'Shown on your calling card' });
  for (const c of CARDS) if (c.level > 1) u.push({ level: c.level, kind: 'Card', name: c.name, desc: 'Calling-card colours', c });
  for (const c of CAMOS) u.push({ level: c.level, kind: 'Finish', name: c.name, desc: `Weapon finish at ${c.kills} kills with a gun` });
  u.push({ level: 15, kind: 'Perk', name: '+250 starting points', desc: 'Every run starts richer' });
  u.push({ level: 40, kind: 'Perk', name: '+500 starting points', desc: 'Replaces the +250 bonus' });
  return u.sort((a, b) => a.level - b.level);
}

// ---------- challenges ----------
const W = (p, k, ...ids) => ids.reduce((n, id) => n + (p[k][id] || 0), 0);
export const CHALLENGES = [
  { id: 'longwatch', name: 'Long Watch', desc: 'Headshot kills with the Longshot DMR', target: 50, xp: 1500, val: (p) => W(p, 'wh', 'dmr') },
  { id: 'service', name: 'Service Record', desc: 'Kills with the standard Sidearm', target: 150, xp: 1000, val: (p) => W(p, 'wk', 'pistol') },
  { id: 'sixchambers', name: 'Six Chambers', desc: 'Headshot kills with the Ironwood .44', target: 60, xp: 1500, val: (p) => W(p, 'wh', 'revolver') },
  { id: 'closeq', name: 'Close Quarters', desc: 'Kills with the Combat Shotgun or Coach Gun', target: 150, xp: 1500, val: (p) => W(p, 'wk', 'sg', 'coach') },
  { id: 'bilgepump', name: 'Bilge Pump', desc: 'Kills with the rifle, SMG-9 or LMG-80', target: 500, xp: 2000, val: (p) => W(p, 'wk', 'ar', 'smg', 'lmg') },
  { id: 'demolition', name: 'Demolition Tide', desc: 'Explosive kills', target: 100, xp: 1500, val: (p) => p.c.boom || 0 },
  { id: 'handson', name: 'Hands On', desc: 'Melee kills', target: 50, xp: 1500, val: (p) => p.s.melee },
  { id: 'livecurrent', name: 'Live Current', desc: 'Kills with Tide Charges', target: 25, xp: 1500, val: (p) => p.c.charge || 0 },
  { id: 'keeper', name: "Keeper's Flame", desc: 'Drowned burned down by the Saltmarrow lamp', target: 30, xp: 1500, val: (p) => p.c.lamp || 0 },
  ...Object.entries(MAPS).map(([m, n]) => ({ id: `shift_${m}`, name: `${n.split(' ').pop()} Shift`, desc: `Reach round 15 at ${n}`, target: 15, xp: 2500, val: (p) => Math.min(15, p.best[m] || 0) })),
  { id: 'skeleton', name: 'Skeleton Crew', desc: 'Open every gate on a map in one run', target: 1, xp: 1500, val: (p) => p.c.allGates || 0 },
  { id: 'grid', name: 'Grid Restored', desc: 'Restore main power on all four maps', target: 4, xp: 1000, val: (p) => Object.keys(p.power).length },
  { id: 'forgemaster', name: 'Forgemaster', desc: 'Reforge or re-charge weapons at the press', target: 10, xp: 1500, val: (p) => p.c.reforge || 0 },
  { id: 'kennel', name: 'Kennel Closed', desc: 'Hounds put down', target: 100, xp: 1500, val: (p) => p.c.hounds || 0 },
  { id: 'oddones', name: 'Odd Ones Out', desc: 'Runts, Bloaters or Divers killed', target: 150, xp: 1500, val: (p) => p.c.odd || 0 },
  { id: 'fullrack', name: 'Full Rack', desc: 'Hold four perks at once', target: 4, xp: 1000, val: (p) => Math.min(4, p.c.perks || 0) },
  { id: 'deepwater', name: 'Deep Water', desc: 'Reach round 30 on any map', target: 30, xp: 4000, val: (p) => Math.min(30, Math.max(0, ...Object.values(p.best))) },
  { id: 'firstlight', name: 'First Light', desc: "Defeat a map's final enemy", target: 1, xp: 3000, val: (p) => Math.min(1, Object.keys(p.boss).length) },
  { id: 'fourlights', name: 'Four Lights', desc: 'Defeat the final enemy on every map', target: 4, xp: 6000, val: (p) => Object.keys(p.boss).length },
  { id: 'verse', name: 'Hidden Verse', desc: 'Play a hidden song', target: 1, xp: 1000, val: (p) => Math.min(1, p.c.songs || 0) },
];

// XP for one-off events; kills and rounds are computed in kill() / round()
const EVENT_XP = { gate: [100, 'buys'], perk: [75, 'buys'], crate: [25, 'buys'], reforge: [250, 'reforge'], power: [150, 'quest'], beacon: [50, 'quest'], beaconDone: [150, 'quest'], reactor: [300, 'quest'], song: [500, 'quest'], boss: [2500, 'boss'], revive: [100, 'team'] };
const CAT_NAMES = { kills: 'Kills', bonus: 'Headshot / melee / special bonus', rounds: 'Rounds survived', buys: 'Gates, perks & crate pulls', reforge: 'Reforging', quest: 'Power & objectives', boss: 'Final enemy', team: 'Teammates revived', challenges: 'Challenges' };

// ---------- profile storage ----------
function fresh() {
  return { v: 1, xp: 0, s: { kills: 0, heads: 0, melee: 0, rounds: 0, games: 0, time: 0, bosses: 0 }, best: {}, boss: {}, power: {}, wk: {}, wh: {}, c: {}, done: {}, sel: { sidearm: 'pistol', title: 'recruit', card: 'dusk' } };
}
const num = (v) => (Number.isFinite(+v) && +v >= 0 ? Math.min(+v, 1e12) : 0);
function numMap(o) { const r = {}; if (o && typeof o === 'object' && !Array.isArray(o)) for (const k of Object.keys(o)) if (/^[\w-]{1,32}$/.test(k)) r[k] = num(o[k]); return r; }
function sanitize(raw) {
  const p = fresh(); if (!raw || typeof raw !== 'object') return p;
  p.xp = num(raw.xp); for (const k in p.s) p.s[k] = num(raw.s && raw.s[k]);
  for (const k of ['best', 'boss', 'power', 'wk', 'wh', 'c']) p[k] = numMap(raw[k]);
  if (raw.done && typeof raw.done === 'object') for (const ch of CHALLENGES) if (raw.done[ch.id]) p.done[ch.id] = true;
  const sel = raw.sel || {}; for (const k in p.sel) if (typeof sel[k] === 'string' && sel[k].length < 32) p.sel[k] = sel[k];
  return p;
}
function load() {
  let raw = null;
  try { raw = localStorage.getItem(KEY); return raw ? sanitize(JSON.parse(raw)) : fresh(); } catch { try { if (raw) localStorage.setItem(KEY + '.corrupt', raw); } catch {} return fresh(); }
}

function guard(fn, fallback) { return function (...a) { try { return fn.apply(this, a); } catch (e) { console.warn('[progression]', e); return fallback; } }; }

class Progression {
  constructor() { this.p = load(); this.run = null; this.g = null; }
  get level() { return levelInfo(this.p.xp).level; }
  save() { try { localStorage.setItem(KEY, JSON.stringify(this.p)); } catch {} }
  unlocked(list, id) { const d = list.find((x) => x.id === id); return !!d && this.level >= d.level && (list !== SIDEARMS || !!WEAPONS[id]); }
  sel(kind) { const list = { sidearm: SIDEARMS, title: TITLES, card: CARDS }[kind]; const id = this.p.sel[kind]; return this.unlocked(list, id) ? list.find((x) => x.id === id) : list[0]; }
  select(kind, id) { const list = { sidearm: SIDEARMS, title: TITLES, card: CARDS }[kind]; if (!list || !this.unlocked(list, id)) return false; this.p.sel[kind] = id; this.save(); return true; }
  unlocksAt(level) { return allUnlocks().filter((u) => u.level === level); }

  beginRun(g, mapId) {
    if (this.run && this.run.active) this.endRun();
    const lv = this.level; this.g = g; this.p.s.games++;
    this.run = { active: true, map: mapId, startXp: this.p.xp, xp: {}, unlocks: [], challenges: [], timeAt: 0 };
    // starting loadout: swap the default sidearm for the chosen one
    const P = g.player, sa = this.sel('sidearm');
    if (sa.id !== 'pistol' && WEAPONS[sa.id]) {
      const w = WEAPONS[sa.id]; P.inv = [sa.id]; P.ammo = { [sa.id]: { mag: w.mag, reserve: sa.reserve ?? w.reserve } };
      P.cur = P.last = sa.id; g.vm.setWeapon(sa.id, false); g.hud.weapon(P);
    }
    const bonus = startBonus(lv); if (bonus && g.mode) { g.mode.points += bonus; g.hud.setPoints(g.mode.points, bonus); }
    this.save();
  }
  _gain(n, cat) {
    if (!this.run || !this.run.active || !(n > 0)) return;
    const before = this.level; this.run.xp[cat] = (this.run.xp[cat] || 0) + n; this.p.xp += n;
    const hud = this.g && this.g.hud; if (hud && hud.xpGain) hud.xpGain(n);
    const after = this.level;
    for (let l = before + 1; l <= after; l++) {
      const u = this.unlocksAt(l); this.run.unlocks.push(...u);
      if (hud && hud.progToast) hud.progToast(`LEVEL ${l}`, u.length ? `Unlocked: ${u.map((x) => x.name).join(', ')}` : 'Rank up', 'level');
    }
    if (after > before) { if (this.g) this.g.audio.ui('rankup', 0.9); this.save(); }
  }
  _check() {
    for (const ch of CHALLENGES) {
      if (this.p.done[ch.id] || ch.val(this.p) < ch.target) continue;
      this.p.done[ch.id] = true; if (this.run) this.run.challenges.push(ch);
      const hud = this.g && this.g.hud; if (hud && hud.progToast) hud.progToast('CHALLENGE COMPLETE', `${ch.name} · +${ch.xp.toLocaleString('en-US')} XP`, 'chal');
      this._gain(ch.xp, 'challenges'); this.save();
    }
  }
  _time() { if (!this.run || !this.g) return; const t = this.g.gameTime || 0; this.p.s.time += Math.max(0, t - this.run.timeAt); this.run.timeAt = t; }

  // a kill credited to the player (info is the damage info from game.damage)
  kill(bot, info) {
    if (!this.run || !this.run.active || bot.isBoss) return;
    const p = this.p, c = p.c, inc = (k) => { c[k] = (c[k] || 0) + 1; };
    const head = info.part === 'head' || info.part === 'weak', melee = info.kind === 'melee', odd = bot.kind && bot.kind !== 'drowned', dog = bot.type === 'dog';
    p.s.kills++; if (head) p.s.heads++; if (melee) p.s.melee++;
    if (info.weapon) { p.wk[info.weapon] = (p.wk[info.weapon] || 0) + 1; if (head) p.wh[info.weapon] = (p.wh[info.weapon] || 0) + 1; }
    if (info.kind === 'explosion') inc('boom');
    if (info.kind === 'charge' || (info.kind === 'burn' && !bot.lampHit)) inc('charge'); // shock arcs and ember burns come from Tide Charges...
    if (info.kind === 'burn' && bot.lampHit) inc('lamp'); // ...unless the Saltmarrow lamp lit this one
    if (dog) inc('hounds'); if (odd) inc('odd');
    this._gain(10, 'kills'); this._gain((head ? 5 : 0) + (melee ? 10 : 0) + (odd || dog ? 5 : 0), 'bonus');
    this._check();
  }
  round(r) {
    if (!this.run || !this.run.active) return;
    const m = this.run.map; this.p.s.rounds++; if (m) this.p.best[m] = Math.max(this.p.best[m] || 0, r);
    this._gain(50 + 15 * r, 'rounds'); this._time(); this._check(); this.save();
  }
  event(kind, x = {}) {
    if (!this.run || !this.run.active) return;
    const p = this.p, m = this.run.map, [xp, cat] = EVENT_XP[kind] || [0, 'quest'];
    if (kind === 'gate' && x.all) p.c.allGates = (p.c.allGates || 0) + 1;
    if (kind === 'perk') p.c.perks = Math.max(p.c.perks || 0, x.n || 0);
    if (kind === 'reforge') p.c.reforge = (p.c.reforge || 0) + 1;
    if (kind === 'power' && m) p.power[m] = 1;
    if (kind === 'song') p.c.songs = (p.c.songs || 0) + 1;
    if (kind === 'boss') { p.s.bosses++; if (m) p.boss[m] = 1; }
    this._gain(kind === 'reforge' && x.re ? 150 : xp, cat); this._check(); this.save();
  }
  endRun() {
    if (!this.run || !this.run.active) return;
    this._time(); this.run.active = false; this.save();
  }
}
for (const k of ['save', 'beginRun', '_gain', '_check', 'kill', 'round', 'event', 'endRun', 'select']) Progression.prototype[k] = guard(Progression.prototype[k]);

export const prog = new Progression();

// ---------- weapon finishes ----------
export function camoFor(id) {
  try { const lv = prog.level, k = prog.p.wk[id] || 0; let best = null; for (const c of CAMOS) if (lv >= c.level && k >= c.kills) best = c; return best; } catch { return null; }
}
const _c = new THREE.Color();
export function applyCamo(root, camo) {
  try {
    root.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      mats.forEach((m, i) => {
        if (!m.color || m.transparent || (m.emissiveIntensity > 1)) return; // leave sights, lenses and glowing parts alone
        let base = m.userData.camoBase;
        if (!camo) { if (base) { m.color.copy(base.color); m.roughness = base.rough; m.metalness = base.metal; if (m.emissive) m.emissive.copy(base.em); m.emissiveIntensity = base.emI; } return; }
        if (!base) { // clone once so a shared material on other guns / world models is not tinted
          const cm = m.clone(); base = cm.userData.camoBase = { color: m.color.clone(), rough: m.roughness ?? 0.5, metal: m.metalness ?? 0.5, em: m.emissive ? m.emissive.clone() : null, emI: m.emissiveIntensity ?? 0 };
          if (Array.isArray(o.material)) o.material[i] = cm; else o.material = cm; m = cm;
        }
        m.color.copy(base.color).lerp(_c.set(camo.tint), camo.mix);
        if (m.roughness !== undefined) m.roughness = THREE.MathUtils.lerp(base.rough, camo.rough, 0.7);
        if (m.metalness !== undefined) m.metalness = THREE.MathUtils.lerp(base.metal, camo.metal, 0.7);
        if (m.emissive) { if (camo.glow) { m.emissive.set(camo.glow); m.emissiveIntensity = camo.glowI; } else if (base.em) { m.emissive.copy(base.em); m.emissiveIntensity = base.emI; } }
      });
    });
  } catch {}
}

// ---------- UI (title card, Barracks panel, results) ----------
const fmt = (n) => Math.round(n).toLocaleString('en-US');
const LOCK = '<svg class="lock" viewBox="0 0 16 16" aria-label="Locked"><path d="M4 7V5a4 4 0 0 1 8 0v2h1v8H3V7zm2 0h4V5a2 2 0 0 0-4 0z" fill="currentColor"/></svg>';
function hms(s) { const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return h ? `${h}h ${m}m` : `${m}m`; }
function cardStyle() { const c = prog.sel('card'); return `--ca:${c.a};--cb:${c.b}`; }
function headHTML() {
  const L = levelInfo(prog.p.xp);
  return `<div class="pc-band" style="${cardStyle()}"><div class="pc-lv"><small>LV</small>${L.level}</div><div class="pc-mid"><div class="pc-title">${prog.sel('title').name}</div>
    <div class="xpbar"><i style="width:${(L.frac * 100).toFixed(1)}%"></i></div><div class="pc-xp">${L.need ? `${fmt(L.into)} / ${fmt(L.need)} XP` : 'MAX LEVEL'}</div></div></div>`;
}
export const renderTitleCard = guard((el) => { el.innerHTML = headHTML(); });

export const renderBarracks = guard((root, tab = 'stats') => {
  const p = prog.p, lv = prog.level, doneN = CHALLENGES.filter((c) => p.done[c.id]).length;
  const tabs = [['stats', 'SERVICE RECORD'], ['chal', `CHALLENGES <small>${doneN}/${CHALLENGES.length}</small>`], ['unlocks', 'UNLOCKS'], ['loadout', 'LOADOUT']];
  let pane = '';
  if (tab === 'stats') {
    const tiles = [['Kills', p.s.kills], ['Headshots', p.s.heads], ['Melee kills', p.s.melee], ['Rounds survived', p.s.rounds], ['Games played', p.s.games], ['Final enemies beaten', p.s.bosses], ['Time played', hms(p.s.time)], ['Total XP', p.xp]];
    pane += `<div class="bk-tiles">${tiles.map(([k, v]) => `<div><b>${typeof v === 'number' ? fmt(v) : v}</b><span>${k}</span></div>`).join('')}</div>`;
    pane += `<div class="h2">BEST ROUND</div><div class="bk-maps">${Object.entries(MAPS).map(([m, n]) => `<div><span>${n}</span><b>${p.best[m] ? `Round ${p.best[m]}` : '—'}</b>${p.boss[m] ? '<em>BEATEN</em>' : ''}</div>`).join('')}</div>`;
    const guns = Object.entries(p.wk).filter(([id, k]) => k > 0 && WEAPONS[id]).sort((a, b) => b[1] - a[1]).slice(0, 8);
    pane += `<div class="h2">WEAPON FINISHES</div>${guns.length ? `<div class="bk-guns">${guns.map(([id, k]) => {
      const cur = camoFor(id), next = CAMOS.find((c) => !(lv >= c.level && k >= c.kills));
      return `<div><span>${wname(id)}</span><b>${fmt(k)} kills</b><em style="${cur ? `color:${cur.tint}` : ''}">${cur ? cur.name : 'Factory'}</em><small>${next ? `${next.name}: ${next.kills} kills${lv < next.level ? `, level ${next.level}` : ''}` : 'All finishes earned'}</small></div>`;
    }).join('')}</div>` : '<div class="foot">Get kills with a gun to start earning its finishes.</div>'}`;
  } else if (tab === 'chal') {
    pane = `<div class="bk-list">${CHALLENGES.map((c) => {
      const v = Math.min(c.target, c.val(p)), d = !!p.done[c.id];
      return `<button class="mbtn bkrow${d ? ' done' : ''}"><div class="bkr-top"><b>${c.name}</b><span class="xpv">${d ? 'COMPLETE' : `+${fmt(c.xp)} XP`}</span></div><div class="bkr-desc">${c.desc}</div><div class="bkr-prog"><div class="xpbar"><i style="width:${(v / c.target * 100).toFixed(1)}%"></i></div><span>${fmt(v)} / ${fmt(c.target)}</span></div></button>`;
    }).join('')}</div>`;
  } else if (tab === 'unlocks') {
    pane = `<div class="bk-list">${allUnlocks().map((u) => {
      const ok = lv >= u.level;
      return `<button class="mbtn bkrow unl${ok ? '' : ' locked'}"><div class="bkr-top"><b>${ok ? '' : LOCK}${u.name}</b><span class="xpv">${ok ? 'UNLOCKED' : `LEVEL ${u.level}`}</span></div><div class="bkr-desc">${u.kind}${u.c ? ` <i class="sw" style="--ca:${u.c.a};--cb:${u.c.b}"></i>` : ''} · ${u.desc}</div></button>`;
    }).join('')}</div>`;
  } else {
    const opt = (kind, list, label, extra) => list.filter((x) => kind !== 'sidearm' || WEAPONS[x.id]).map((x) => {
      const ok = lv >= x.level, on = prog.sel(kind).id === x.id;
      return `<button class="mbtn bkopt${on ? ' on' : ''}${ok ? '' : ' locked'}" data-action="bk:${kind}:${x.id}">${ok ? '' : LOCK}${label(x)}<small>${ok ? extra(x) : `Level ${x.level}`}</small></button>`;
    }).join('');
    pane = `<div class="h2">STARTING SIDEARM</div><div class="bk-opts">${opt('sidearm', SIDEARMS, (x) => wname(x.id), (x) => x.note)}</div>
      <div class="h2">TITLE</div><div class="bk-opts">${opt('title', TITLES, (x) => x.name, () => 'Calling-card title')}</div>
      <div class="h2">CALLING CARD</div><div class="bk-opts">${opt('card', CARDS, (x) => `<i class="sw" style="--ca:${x.a};--cb:${x.b}"></i>${x.name}`, () => 'Colours')}</div>
      <div class="foot">Starting points bonus: <b>+${startBonus(lv)}</b>${lv < 40 ? ` (next at level ${lv < 15 ? 15 : 40})` : ''}</div>`;
  }
  root.innerHTML = `<div class="bk-head">${headHTML()}<div class="bk-name"><div class="h1">BARRACKS</div><div class="foot">${fmt(p.xp)} total XP · ${doneN} of ${CHALLENGES.length} challenges</div></div></div>
    <div class="bk-body"><div class="bk-tabs">${tabs.map(([id, n]) => `<button class="mbtn${id === tab ? ' on' : ''}" data-action="bk:tab:${id}">${n}</button>`).join('')}</div>
    <div class="bk-pane">${pane}</div><button class="mbtn bk-back" data-action="back">BACK</button></div>`;
});

// Results block for the game-over / victory panel. `final` = the run has ended (not a paused victory).
export const renderResults = guard((el, final) => {
  const r = prog.run; if (!r) { el.innerHTML = ''; return; }
  const total = prog.p.xp - r.startXp;
  const rows = Object.keys(CAT_NAMES).filter((k) => r.xp[k]).map((k) => `<span>${CAT_NAMES[k]}</span><b>+${fmt(r.xp[k])}</b>`).join('');
  const L0 = levelInfo(r.startXp);
  el.innerHTML = `<div class="xr-top" style="${cardStyle()}"><div class="pc-lv" id="xr-lv"><small>LV</small>${L0.level}</div><div class="pc-mid"><div class="xr-lab"><span>${final ? 'XP EARNED' : 'XP SO FAR'}</span><b>+${fmt(total)} XP</b></div>
    <div class="xpbar big"><i id="xr-fill" style="width:${(L0.frac * 100).toFixed(1)}%"></i></div><div class="pc-xp" id="xr-num"></div></div></div>
    <div class="xr-cols"><div class="xr-break">${rows || '<span>No XP this run</span><b></b>'}</div>
    <div class="xr-new">${r.unlocks.length ? `<div class="h2">NEW UNLOCKS</div>${r.unlocks.map((u) => `<div class="xr-item">${u.kind} · <b>${u.name}</b></div>`).join('')}` : ''}
    ${r.challenges.length ? `<div class="h2">CHALLENGES</div>${r.challenges.map((c) => `<div class="xr-item">${c.name} · <b>+${fmt(c.xp)}</b></div>`).join('')}` : ''}
    ${!r.unlocks.length && !r.challenges.length ? `<div class="h2">NEXT UNLOCK</div>${(() => { const n = allUnlocks().find((u) => u.level > prog.level); return n ? `<div class="xr-item">Level ${n.level} · <b>${n.name}</b></div>` : '<div class="xr-item">Everything unlocked</div>'; })()}` : ''}</div></div>`;
  // fill the bar from the run's starting XP to now, wrapping once per level gained
  const fill = el.querySelector('#xr-fill'), lvEl = el.querySelector('#xr-lv'), numEl = el.querySelector('#xr-num');
  const from = r.startXp, to = prog.p.xp, dur = Math.min(2600, 900 + 350 * (levelInfo(to).level - L0.level)), t0 = performance.now();
  const step = (now) => {
    if (!fill.isConnected) return;
    const k = Math.min(1, (now - t0) / dur), e = 1 - (1 - k) ** 3, L = levelInfo(from + (to - from) * e);
    fill.style.width = `${(L.frac * 100).toFixed(1)}%`; lvEl.innerHTML = `<small>LV</small>${L.level}`; numEl.textContent = L.need ? `${fmt(L.into)} / ${fmt(L.need)} XP` : 'MAX LEVEL';
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
});
