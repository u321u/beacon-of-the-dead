// Zombies-mode simulation + screenshots. Usage: node scripts/zombies.mjs <outdir>
import { chromium } from 'playwright';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message + '\n' + (e.stack || '').split('\n').slice(0, 4).join('\n'))); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto('http://localhost:5179/');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 180000 });
await page.waitForTimeout(800); await page.screenshot({ path: `${out}/z0-title.png` });
await page.evaluate(() => {
  const g = window.__game; g.audio.init();
  window.A0 = () => ({ moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 });
  window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = window.A0(); if (fn) fn(A, i); if (g.state !== 'playing') return false; g._play(dt, dt, A); } return true; };
  window.aimAt = (b) => { const P = g.player; const c = b.center(); c.y += 0.05; const e = P.eyePos(); const d = c.sub(e); P.yaw = Math.atan2(-d.x, -d.z); P.pitch = Math.atan2(d.y, Math.hypot(d.x, d.z)); g.camera.position.copy(P.eyePos()); g.camera.rotation.set(P.pitch, P.yaw, 0); g.camera.updateMatrixWorld(); };
  window.useAt = (pred, secs = 0.5) => { const P = g.player; const it = g.zmap.interact.find(pred); if (!it) return 'no interactable'; P.pos.set(it.pos.x, 0, it.pos.z); const before = g.mode.points; window.sim(0.05); const d = it.pos.clone().sub(P.eyePos()); P.yaw = Math.atan2(-d.x, -d.z); window.sim(secs, (A) => { A.use = true; }); return { prompt: it.prompt && it.prompt(), spent: before - g.mode.points }; };
  window.killAll = () => { for (const b of g.bots) if (b.alive) g.damage(b, b.hp + 1, { source: g.player, kind: 'bullet', part: 'body', dir: g.player.pos.clone().set(0, 0, 1) }); };
  g.startMode('zombies'); g.state = 'playing'; g.input.lastDevice = 'pad';
});
const R = {};
R.r1 = await page.evaluate(() => { const g = window.__game, P = g.player; window.sim(6, () => { P.hp = P.maxHp; }); return { round: g.mode.round, zombies: g.bots.filter((b) => b.alive).length, states: g.bots.map((b) => b.state), points: g.mode.points }; });
console.log('round1 start', JSON.stringify(R.r1));
await page.screenshot({ path: `${out}/z1-round1.png` });
// fight round 1 with the pistol: aim + fire at nearest visible zombie
R.fight = await page.evaluate(() => {
  const g = window.__game, P = g.player; let shots = 0;
  window.sim(40, (A) => { P.hp = P.maxHp; const vis = g.bots.filter((b) => b.alive && b.state === 'chase' && g.world.lineOfSight(P.eyePos(), b.center())).sort((a, b) => a.pos.distanceTo(P.pos) - b.pos.distanceTo(P.pos))[0]; if (vis) { window.aimAt(vis); A.firePressed = (g.frame % 4 === 0); A.fire = A.firePressed; A.aim = true; shots++; } if (P.ammo.pistol.mag === 0) A.reload = true; });
  return { round: g.mode.round, kills: g.mode.kills, points: g.mode.points, state: g.mode.state, hp: P.hp, ammo: P.ammo.pistol, shots };
});
console.log('fight', JSON.stringify(R.fight));
await page.evaluate(() => { const g = window.__game; const z = g.bots.find((b) => b.alive); if (z) window.aimAt(z); });
await page.screenshot({ path: `${out}/z2-fight.png` });
// economy: buy SMG wall rack + open gatehouse gate
R.buy = await page.evaluate(() => {
  const g = window.__game, P = g.player; window.killAll(); g.mode.points = 20000; g.hud.setPoints(20000);
  const smg = window.useAt((i) => i.prompt && /SMG/.test(i.prompt() || ''));
  const gate = window.useAt((i) => i.gate && i.gate.id === 'gA');
  return { smg, inv: [...P.inv], cur: P.cur, gate, open: [...g.zmap.open], gateCollOff: g.zmap.gates[0].col.off };
});
console.log('buy', JSON.stringify(R.buy));
// power, perks, press, crate, traps
R.stations = await page.evaluate(() => {
  const g = window.__game, P = g.player; for (const gt of g.zmap.gates) if (!gt.opened) g.zmap.openGate(gt);
  const perkNoPower = window.useAt((i) => /IRONHIDE/.test(i.prompt() || ''));
  const power = window.useAt((i) => /power/.test(i.prompt() || '')); const powered = g.zmap.power;
  const perk = window.useAt((i) => /IRONHIDE/.test(i.prompt() || '')); window.sim(2);
  const crate = window.useAt((i) => /Salvage/.test(i.prompt() || '')); window.sim(4.6); const offer = g.zmap.crate.state + ':' + g.zmap.crate.weapon; const take = g.zmap.crate.state === 'offer' ? window.useAt((i) => /^take/.test(i.prompt() || '') && i === g.zmap.crateIx) : 'moved';
  const inv1 = [...P.inv];
  const press = window.useAt((i) => /reforge/.test(i.prompt() || '')); window.sim(3.5); const pressState = g.zmap.press.state; const take2 = window.useAt((i) => /^take/.test(i.prompt() || '') && /STORM|BILGE|HULL|DEAD|DEPTH|MAEL|GRAVE/.test(i.prompt()));
  const crane = window.useAt((i) => /crane/.test(i.prompt() || '')); window.sim(3); const craneY = g.world.craneBox.position.y.toFixed(1);
  return { perkNoPower, power, powered, perk, perks: [...P.perks], maxArmor: P.maxArmor, crate, offer, take, inv1, press, pressState, take2, inv: [...P.inv], up: [...P.up], cur: P.cur, wname: document.getElementById('wname').textContent, crane, craneY, points: g.mode.points };
});
console.log('stations', JSON.stringify(R.stations));
await page.evaluate(() => { const g = window.__game, P = g.player; P.pos.set(-3, 0, 14); P.yaw = 0; P.pitch = 0.25; window.sim(0.1); });
await page.screenshot({ path: `${out}/z3-crane.png` });
await page.evaluate(() => { const g = window.__game, P = g.player; P.pos.set(-20, 0, -51.5); P.yaw = 0; P.pitch = -0.05; window.sim(0.1); });
await page.screenshot({ path: `${out}/z4-press.png` });
await page.evaluate(() => { const g = window.__game, P = g.player; const c = g.zmap.crateGrp.position; P.pos.set(c.x + 2.5, 0, c.z + 2.5); const d = c.clone().sub(P.eyePos()); P.yaw = Math.atan2(-d.x, -d.z); P.pitch = -0.25; window.sim(0.1); });
await page.screenshot({ path: `${out}/z5-crate.png` });
// later rounds: speed mix + hp scaling, barrier spawns
R.rounds = await page.evaluate(() => {
  const g = window.__game, P = g.player; const res = [];
  for (let r = 0; r < 12; r++) { window.killAll(); g.mode.left = 0; window.sim(0.2); g.mode.state = 'break'; g.mode.t = 0; window.sim(4, () => { P.hp = P.maxHp; P.armor = P.maxArmor; }); const zs = g.bots.filter((b) => b.alive && b.type === 'zombie'); res.push(`${g.mode.round}:${g.mode.dogRound ? 'DOGS' : ''}${g.mode.total}/${zs.length} hp${zs[0] ? zs[0].maxHp : '-'} ${['walk', 'jog', 'sprint'].map((k) => zs.filter((z) => z.gait === k).length).join('/')} bar${zs.filter((z) => z.state === 'breach' || z.state === 'climb').length}`); }
  return res;
});
console.log('rounds', JSON.stringify(R.rounds));
await page.evaluate(() => { const g = window.__game, P = g.player; const z = g.bots.find((b) => b.alive && b.type === 'zombie'); if (z) { P.pos.copy(z.pos).add({ x: 3, y: 0, z: 3 }); window.sim(0.1); window.aimAt(z); window.sim(0.05); } });
await page.screenshot({ path: `${out}/z6-horde.png` });
// power-ups
R.pu = await page.evaluate(() => { const g = window.__game, P = g.player; const r = {}; for (const k of ['payday', 'deadline', 'firestorm', 'rebuild', 'resupply']) { g.zmap.spawnPowerup(k, P.pos.clone()); window.sim(0.2); r[k] = { ...g.mode.timers }; } r.alive = g.bots.filter((b) => b.alive).length; return r; });
console.log('powerups', JSON.stringify(R.pu));
// quest -> boss -> victory
R.quest = await page.evaluate(() => {
  const g = window.__game, P = g.player; const o = [document.getElementById('objective').textContent];
  for (const b of g.zmap.beacons) { window.useAt((i) => i.pos.distanceTo(b.pos.clone().setY(1)) < 0.1); }
  o.push(document.getElementById('objective').textContent);
  for (const b of g.zmap.beacons) for (let i = 0; i < 12; i++) g.zmap.beaconKill(b.pos.clone().add({ x: 1, y: 0, z: 1 }));
  o.push(document.getElementById('objective').textContent);
  const re = window.useAt((i) => /REACTOR/.test(i.prompt() || '')); o.push(document.getElementById('objective').textContent);
  window.sim(3, () => { P.hp = P.maxHp; P.armor = P.maxArmor; });
  const boss = g.boss; const ph = [];
  for (let k = 0; k < 5; k++) { if (!boss.alive) break; g.damage(boss, boss.maxHp * 0.2, { source: P, kind: 'bullet', part: 'weak', dir: P.pos.clone().set(0, 0, 1) }); window.sim(3, () => { P.hp = P.maxHp; P.armor = P.maxArmor; }); ph.push(boss.boss.phase); }
  window.sim(5, () => { P.hp = P.maxHp; });
  return { o, re, ph, bossAlive: boss.alive, state: g.state, title: document.getElementById('go-title').textContent, track: g.audio.track && g.audio.track.name };
});
console.log('quest', JSON.stringify(R.quest));
await page.screenshot({ path: `${out}/z7-victory.png` });
// second wind + game over
R.down = await page.evaluate(() => {
  const g = window.__game; g.startMode('zombies'); g.state = 'playing'; const P = g.player; P.addPerk('secondwind');
  g.damage(P, 999, { source: null, from: P.pos.clone() }); const downed = P.downed > 0 && P.alive; window.sim(7); const revived = P.alive && P.downed <= 0 && !P.perks.has('secondwind');
  g.damage(P, 999, { source: null, from: P.pos.clone() }); const a = g.audio;
  return { downed, revived, state: g.state, music: a.track, loops: Object.keys(a.loops), title: document.getElementById('go-title').textContent, best: localStorage.getItem('deadtide.best') };
});
console.log('down', JSON.stringify(R.down));
await page.screenshot({ path: `${out}/z8-gameover.png` });
console.log('ERRORS:\n' + errors.slice(0, 12).join('\n'));
await browser.close();
