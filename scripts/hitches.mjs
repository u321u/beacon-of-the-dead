// Freeze hunt: plays rounds with real shooting and times every game update (CPU only; headless GPU timing is meaningless).
// Reports update spikes over 25 ms with round and enemy count. (Hit-stop runs in the render loop, not measured here.) Usage: node scripts/hitches.mjs [map] [weapon]
import { chromium } from 'playwright';
const map = process.argv[2] || 'harbor', gun = process.argv[3] || 'lmg';
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage(); const errors = []; p.on('pageerror', (e) => errors.push(e.message));
await p.goto(`http://localhost:5179/?map=${map}`);
await p.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
console.log(JSON.stringify(await p.evaluate((gun) => {
  const g = window.__game; g.audio.init(); g.startMode('zombies'); g.state = 'playing'; g.input.lastDevice = 'pad';
  const P = g.player, M = g.zmap; for (const gt of M.gates) if (!gt.opened) M.openGate(gt); P.giveWeapon(gun, true);
  const spikes = []; let frames = 0, worst = 0; const V = P.pos.constructor;
  const dt = 1 / 60; let t = performance.now();
  for (let i = 0; i < 60 * 150 && g.state === 'playing'; i++) {
    P.hp = P.maxHp; P.armor = P.maxArmor; if (P.ammo[gun]) { P.ammo[gun].reserve = 999; }
    const z = g.bots.filter((b) => b.alive).sort((a, c) => a.pos.distanceTo(P.pos) - c.pos.distanceTo(P.pos))[0];
    const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 };
    if (z) { const c = z.center(new V()); const dx = c.x - P.pos.x, dz = c.z - P.pos.z; P.yaw = Math.atan2(-dx, -dz); P.pitch = Math.atan2(c.y - 1.6, Math.hypot(dx, dz)); A.fire = true; A.firePressed = i % 4 === 0; }
    if (g.mode.state === 'break') g.mode.t = Math.min(g.mode.t, 0.5);
    const s = performance.now(); g.frame++; g._play(dt, dt, A); const ms = performance.now() - s;
    frames++; worst = Math.max(worst, ms);
    if (ms > 25) spikes.push(`${ms.toFixed(0)}ms r${g.mode.round}${g.mode.dogRound ? 'D' : ''} alive${g.bots.filter((b) => b.alive).length} proj${g.projectiles.length}`);
  }
  return { gun, round: g.mode.round, kills: g.stats.kills, frames, worstMs: +worst.toFixed(1), spikes: spikes.slice(0, 15), nSpikes: spikes.length };
}, gun)));
console.log('ERRORS:', errors.slice(0, 5).join(' | ')); await b.close();
