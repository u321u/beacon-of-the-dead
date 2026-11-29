// Checks this pass's changes: ammo resupply fills the mag, the ray gun fires and kills, station close-ups.
// Usage: node scripts/upgrades.mjs <outdir> [map]
import { chromium } from 'playwright';
const out = process.argv[2], map = process.argv[3] || 'harbor';
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(`http://localhost:5179/?map=${map}`);
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
const R = await page.evaluate(() => {
  const g = window.__game; g.audio.init(); const M = g.zmap, P = g.player;
  window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }; if (fn) fn(A, i); if (g.state !== 'playing') return false; g._play(dt, dt, A); } return true; };
  g.startMode('zombies'); g.state = 'playing'; g.input.lastDevice = 'pad'; g.mode.points = 50000;
  for (const gt of M.gates) if (!gt.opened) M.openGate(gt); M.turnOnPower();
  const r = {};
  // ammo crate: empty mag + full reserve must still be offered and fill the mag
  P.giveWeapon('smg'); P.ammo.smg.mag = 0; const crate = M.interact.find((i) => i.prompt && i.prompt() === 'resupply ammo');
  r.crateOffered = !!crate; if (crate) { const before = g.mode.points; P.pos.set(crate.pos.x, 0, crate.pos.z); window.sim(0.05); window.sim(0.4, (A) => { A.use = true; }); r.crateMag = P.ammo.smg.mag; r.crateSpent = before - g.mode.points; }
  r.crates = M.interact.filter((i) => i.prompt && /ammo/.test(String(i.cost))).length;
  // ray gun: kill zombies with it, base and upgraded
  P.giveWeapon('ray'); window.sim(1.5); r.cur = P.cur; r.mag = P.ammo.ray.mag;
  const kills0 = g.stats ? g.stats.kills : 0; let shots = 0, rays = 0;
  window.sim(12, (A, i) => { const z = g.bots.find((b) => b.alive); if (!z) return; const c = z.center(new P.pos.constructor()); const dx = c.x - P.pos.x, dz = c.z - P.pos.z; P.yaw = Math.atan2(-dx, -dz); P.pitch = Math.atan2(c.y - 1.6, Math.hypot(dx, dz)); if (i % 8 === 0) { A.fire = A.firePressed = true; shots++; } rays = Math.max(rays, g.projectiles.filter((p) => p.type === 'ray').length); });
  r.rayShots = shots; r.raysInFlight = rays; r.rayKills = (g.stats ? g.stats.kills : 0) - kills0;
  P.giveWeapon('ray', true); window.sim(1.5); r.upName = P.weapon.name; r.upEnergy = P.weapon.energy; r.upRadius = P.weapon.radius;
  return r;
});
console.log(JSON.stringify(R));
const shot = async (name, fn) => { await page.evaluate(fn); await page.waitForTimeout(300); await page.screenshot({ path: `${out}/${name}.png` }); };
await shot('u-ray', () => { const g = window.__game; g.player.giveWeapon('ray'); window.sim(1.5); g.player.pitch = 0.05; window.sim(0.1, (A) => { A.fire = A.firePressed = true; }); window.sim(0.08); });
await shot('u-ray-ads', () => { window.sim(1, (A) => { A.aim = true; }); });
await shot('u-press', () => { const g = window.__game, [x, z] = g.zmap.L.press; g.player.pos.set(x + 2.5, 0, z + 4.5); g.player.yaw = Math.atan2(2.5, 4.5); g.player.pitch = 0.15; window.sim(0.2); });
await shot('u-perk', () => { const g = window.__game, k = g.zmap.kiosks[0], p = k.grp.position, ry = k.grp.rotation.y; g.player.pos.set(p.x + Math.sin(ry) * 3 + Math.cos(ry) * 1.2, 0, p.z + Math.cos(ry) * 3 - Math.sin(ry) * 1.2); const dx = p.x - g.player.pos.x, dz = p.z - g.player.pos.z; g.player.yaw = Math.atan2(-dx, -dz); g.player.pitch = 0.1; window.sim(0.2); });
const look = (sel, dist, side, h) => [(a) => { const g = window.__game, o = window.__sel(g); const p = o.position, ry = o.rotation.y; g.player.pos.set(p.x + Math.sin(ry) * a.dist + Math.cos(ry) * a.side, 0, p.z + Math.cos(ry) * a.dist - Math.sin(ry) * a.side); const dx = p.x - g.player.pos.x, dz = p.z - g.player.pos.z; g.player.yaw = Math.atan2(-dx, -dz); g.player.pitch = a.h; window.sim(0.2); }, sel, { dist, side, h }];
const shotAt = async (name, [fn, sel, a]) => { await page.evaluate(`window.__sel = ${sel}`); await page.evaluate(fn, a); await page.waitForTimeout(300); await page.screenshot({ path: `${out}/${name}.png` }); };
await shotAt('u-beacon', look('(g) => { const b = g.zmap.beacons[0]; b.active = true; b.lampM.emissiveIntensity = 1.2; return b.grp; }', 5, 1.5, 0.3));
await shotAt('u-ammo', look('(g) => { const [x, z] = g.zmap.L.ammo[0]; return g.zmap.root.children.find((c) => c.isGroup && Math.abs(c.position.x - x) < 0.01 && Math.abs(c.position.z - z) < 0.01); }', 2.4, 0.8, -0.2));
await shotAt('u-salvage', look('(g) => g.zmap.crateGrp', 3.4, 1.2, -0.12));
await shotAt('u-hit', look('(g) => { const z = g.bots.find((b) => b.alive && b.state === "chase") || g.bots.find((b) => b.alive); if (z) { z.onHit(60, { part: "body", dir: new z.pos.constructor(1, 0, 0) }); window.sim(0.05); } return z ? z.rig : g.zmap.crateGrp; }', 3, 0, 0.05));
// victory: CONTINUE must resume the same run; a normal death must not offer it
const V = await page.evaluate(async () => { const g = window.__game, m = g.mode; m.won = true; const r0 = m.round; g.victory(); const s1 = g.state, btn = !document.getElementById('go-continue').classList.contains('hidden'); g.input.lastDevice = 'pad'; document.getElementById('go-continue').click(); await new Promise((r) => setTimeout(r, 50)); const s2 = g.state; window.sim(1); return { onWin: s1, continueShown: btn, afterContinue: s2, sameRound: m.round >= r0 }; });
console.log('victory', JSON.stringify(V));
console.log('death', JSON.stringify(await page.evaluate(() => { const g = window.__game; g.gameOver(); return { continueHidden: document.getElementById('go-continue').classList.contains('hidden'), state: g.state }; })));
console.log('bloom', JSON.stringify(await page.evaluate(() => { const g = window.__game; return { quality: g.settings.quality, composer: !!g.composer, passes: g.composer && g.composer.passes.map((p) => p.constructor.name) }; })));
console.log('ERRORS:', errors.filter((e) => !/Pointer Lock/.test(e)).slice(0, 10).join(' | ')); // headless can't take pointer lock
await browser.close();
