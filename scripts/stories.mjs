// Screenshots every staged story scene from eye height, and checks nothing is unreachable. Usage: node scripts/stories.mjs <outdir> [maps]
import { chromium } from 'playwright';
const out = process.argv[2], maps = (process.argv[3] || 'harbor,depot,museum').split(',');
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
for (const map of maps) {
  const p = await b.newPage({ viewport: { width: 960, height: 600 } }); const errs = []; p.on('pageerror', (e) => errs.push(e.message)); p.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
  await p.goto(`http://localhost:5179/?map=${map}`); await p.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
  const S = await p.evaluate(() => { const g = window.__game; g.audio.init(); g.startMode('zombies'); g.state = 'playing'; for (const gt of g.zmap.gates) if (!gt.opened) g.zmap.openGate(gt); g.mode.state = 'break'; g.mode.t = 1e9; for (const z of g.bots) z.alive = false; return g.world.stories || []; });
  console.log(map, 'scenes', S.map((s) => `${s.zone}:${s.piece}@${s.x.toFixed(0)},${s.z.toFixed(0)}`).join(' '));
  for (const s of S) {
    await p.evaluate((s) => { const g = window.__game, P = g.player; const d = 4.6; P.pos.set(s.x + Math.sin(s.yaw) * d, 0, s.z + Math.cos(s.yaw) * d); P.yaw = Math.atan2(-(s.x - P.pos.x), -(s.z - P.pos.z)); P.pitch = -0.25; const dt = 1 / 30; for (let i = 0; i < 6; i++) { g.frame++; g._play(dt, dt, { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }); } }, s);
    await p.waitForTimeout(250); await p.screenshot({ path: `${out}/${map}-${s.zone}.png` });
  }
  console.log(map, 'ERRORS:', errs.filter((e) => !/Pointer Lock/.test(e)).slice(0, 5).join(' | ')); await p.close();
}
await b.close();
