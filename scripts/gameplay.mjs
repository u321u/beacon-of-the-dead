// Accelerated gameplay simulation: steps the game loop directly to verify AI, combat,
// waves, augments, boss phases and FFA without needing real-time play.
import { chromium } from 'playwright';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message + '\n' + e.stack)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto('http://localhost:5179/');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 120000 });
await page.evaluate(() => {
  const g = window.__game;
  window.A0 = () => ({ moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, fire: false, firePressed: false, aim: false, sprint: false, crouch: false, crouchPressed: false, jump: false, reload: false, swap: false, grenade: false, melee: false, overdrive: false, pause: false, slot: -1, cycle: 0, scoreboard: false });
  window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = window.A0(); if (fn) fn(A, i); if (g.state !== 'playing') break; g._play(dt, dt, A); } };
  window.aimAt = (b) => { const P = g.player; const c = b.center(); c.y -= 0.05; const e = P.eyePos(); const d = c.sub(e); P.yaw = Math.atan2(-d.x, -d.z); P.pitch = Math.atan2(d.y, Math.hypot(d.x, d.z)); g.camera.position.copy(P.eyePos()); g.camera.rotation.set(P.pitch, P.yaw, 0); g.camera.updateMatrixWorld(); };
});
const R = {};
// --- Survival wave 1: enemies approach and shoot ---
R.w1 = await page.evaluate(() => {
  const g = window.__game; g.startMode('survival'); g.state = 'playing';
  const P = g.player; const start = g.bots.map((b) => b.pos.clone());
  window.sim(14);
  const moved = g.bots.filter((b) => b.alive).map((b) => b.pos.distanceTo(new THREE_V(b))).length;
  return { bots: g.bots.length, alive: g.bots.filter((b) => b.alive).length, hp: P.hp, armor: +P.armor.toFixed(1), sinceDamage: +P.sinceDamage.toFixed(2), states: g.bots.map((b) => b.state), dists: g.bots.map((b) => +b.pos.distanceTo(P.pos).toFixed(1)) };
  function THREE_V(b) { return b.pos; }
});
console.log('wave1 after 14s', JSON.stringify(R.w1));
// --- player shoots the nearest visible bot ---
R.shoot = await page.evaluate(() => {
  const g = window.__game; const P = g.player; P.hp = 100; P.armor = 150;
  const before = g.stats.kills; let fired = 0;
  window.sim(8, (A, i) => {
    const vis = g.bots.filter((b) => b.alive && g.world.lineOfSight(P.eyePos(), b.center())).sort((a, b) => a.pos.distanceTo(P.pos) - b.pos.distanceTo(P.pos))[0];
    if (vis) { window.aimAt(vis); A.fire = true; A.aim = true; fired++; } else { A.moveY = -0.6; }
    P.hp = 100;
  });
  return { killsGained: g.stats.kills - before, fired, score: g.hud.score, style: g.hud.style.toFixed(0), rank: g.hud.rankIdx, pickups: g.pickups.length, ammo: P.ammo.ar, od: P.od.toFixed(2) };
});
console.log('shooting', JSON.stringify(R.shoot));
// --- armor recharge timing ---
R.armor = await page.evaluate(() => {
  const g = window.__game; const P = g.player; g._hideMenus(); g.state = 'playing'; g.mode.state = 'hold'; for (const b of g.bots) { b.alive = false; b.remove(); } g.bots = []; g.entities = [P]; g.mode.queue = [];
  P.armor = 150; g.damage(P, 100, { source: null, from: P.pos.clone().add({ x: 3, y: 0, z: 0 }) });
  const a0 = P.armor; window.sim(0.9); const a1 = P.armor; window.sim(0.5); const a2 = P.armor; window.sim(2); const a3 = P.armor;
  g.damage(P, 200, { source: null, from: P.pos.clone() }); const broken = P.armorBroken; const hpAfter = P.hp;
  return { afterHit: a0, at0_9s: +a1.toFixed(1), at1_4s: +a2.toFixed(1), at3_4s: +a3.toFixed(1), brokenFlag: broken, hpAfterBreak: hpAfter };
});
console.log('armor', JSON.stringify(R.armor));
// --- wave clear -> augments -> wave 2 ---
R.waves = await page.evaluate(() => {
  const g = window.__game; const P = g.player; P.hp = P.maxHp; g.mode.state = 'active';
  window.sim(4); const st = g.state; const cards = document.querySelectorAll('.aug').length;
  document.querySelector('.aug').click(); const augs = { ...g.augs };
  g.state = 'playing'; window.sim(5);
  return { stateAfterClear: st, cards, augs, wave: g.mode.wave, queue: g.mode.queue.length + g.bots.filter((b) => b.alive).length };
});
console.log('waves', JSON.stringify(R.waves));
// --- jump through waves 3..7 by killing everything, ensure each stage composition spawns ---
R.later = await page.evaluate(() => {
  const g = window.__game; const P = g.player; const seen = {};
  for (let w = 3; w <= 7; w++) {
    for (const b of g.bots) b.remove(); g.bots = []; g.entities = [P]; g.state = 'playing'; g.mode.beginWave(w);
    for (let k = 0; k < 40 && (g.mode.queue.length || g.bots.some((b) => b.alive)); k++) { window.sim(1.2, () => { P.hp = 999; P.armor = 150; }); for (const b of g.bots) { seen[b.type] = (seen[b.type] || 0) + 1; if (b.alive) g.damage(b, 99999, { source: P, kind: 'bullet', part: 'head', dir: g.player.pos.clone().set(0, 0, 1) }); } }
    window.sim(3);
    if (g.state === 'augment') { document.querySelector('.aug').click(); }
  }
  return { seen, wave: g.mode.wave, state: g.state, augs: g.augs };
});
console.log('later waves', JSON.stringify(R.later));
// --- boss fight phases ---
R.boss = await page.evaluate(() => {
  const g = window.__game; const P = g.player; for (const b of g.bots) b.remove(); g.bots = []; g.entities = [P]; g.state = 'playing'; g.mode.beginWave(8);
  window.sim(5, () => { P.hp = 999; P.armor = 150; });
  const boss = g.boss; if (!boss) return 'no boss';
  const phases = []; let rings = 0, rockets = 0;
  for (let k = 0; k < 6; k++) {
    g.damage(boss, boss.maxHp * 0.12, { source: P, kind: 'bullet', part: 'weak', dir: g.player.pos.clone().set(0, 0, 1) });
    window.sim(3, () => { P.hp = 999; P.armor = 150; rings = Math.max(rings, g.hazards.length); rockets = Math.max(rockets, g.projectiles.filter((p) => p.type === 'erocket').length); });
    phases.push(boss.boss.phase);
  }
  g.damage(boss, 1e6, { source: P, kind: 'bullet', part: 'weak', dir: g.player.pos.clone().set(0, 0, 1) });
  for (const b of g.bots) if (b.alive) g.damage(b, 1e6, { source: P, kind: 'bullet', part: 'head', dir: g.player.pos.clone().set(0, 0, 1) });
  g.mode.queue = []; window.sim(8, () => { for (const b of g.bots) if (b.alive) g.damage(b, 1e6, { source: P, kind: 'bullet', dir: g.player.pos.clone().set(0, 0, 1) }); });
  return { phases, rings, rockets, state: g.state, title: document.getElementById('go-title').textContent, track: g.audio.track && g.audio.track.name };
});
console.log('boss', JSON.stringify(R.boss));
await page.screenshot({ path: `${out}/g-victory.png` });
// --- FFA: bots fight each other ---
R.ffa = await page.evaluate(() => {
  const g = window.__game; g.startMode('ffa'); g.state = 'playing'; const P = g.player; P.pos.set(0, 0, 58);
  window.sim(60, () => { P.hp = 999; P.armor = 150; P.alive = true; });
  return { bots: g.bots.length, standings: g.mode.standings().map((r) => `${r.name}:${r.k}/${r.d}`) };
});
console.log('ffa', JSON.stringify(R.ffa));
await page.evaluate(() => { const g = window.__game; g.hud.scoreboard(true, g.mode.standings()); });
await page.screenshot({ path: `${out}/g-ffa.png` });
console.log('ERRORS:\n' + errors.slice(0, 10).join('\n'));
await browser.close();
