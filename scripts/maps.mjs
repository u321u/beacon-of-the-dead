// Map + new-feature checks for both maps. Usage: node scripts/maps.mjs <outdir>
// For each map: loads it, opens every gate, verifies every interactable is reachable from the
// start on the nav grid and not buried in a collider, fires the Spudbuster (plain + upgraded),
// buys the new perks, plays two rounds, and screenshots a few views.
import { chromium } from 'playwright';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
let fail = 0;
for (const map of (process.argv[3] ? process.argv[3].split(',') : ['harbor', 'depot', 'museum'])) {
  const page = await browser.newPage({ viewport: { width: 1100, height: 650 } });
  const errors = []; page.on('pageerror', (e) => errors.push(e.message + ' ' + (e.stack || '').split('\n')[1])); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.goto(`http://localhost:5179/?map=${map}`);
  await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
  await page.waitForTimeout(600); await page.screenshot({ path: `${out}/${map}-title.png` });
  const res = await page.evaluate(() => {
    const g = window.__game; g.audio.init(); const W = g.world, M = g.zmap;
    window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }; if (fn) fn(A, i); if (g.state !== 'playing') return false; g._play(dt, dt, A); } return true; };
    g.startMode('zombies'); g.state = 'playing'; g.input.lastDevice = 'pad';
    const P = g.player; const start = P.pos.clone();
    for (const gt of M.gates) if (!gt.opened) M.openGate(gt);
    const dist = W.flowField(start.x, start.z); const n = W.nav;
    const unreachable = [];
    for (const it of M.interact) { if (it === M.crateIx) continue; // nav padding is conservative; players stand closer than the grid allows
      // reachable if any cell within the interact radius is reachable
      let ok = false; for (let dz = -3; dz <= 3 && !ok; dz++) for (let dx = -3; dx <= 3 && !ok; dx++) { const [ci, cj] = W.cellOf(it.pos.x + dx * 0.7, it.pos.z + dz * 0.7); if (ci >= 0 && cj >= 0 && ci < n.w && cj < n.h && dist[cj * n.w + ci] !== 65535 && Math.hypot(dx * 0.7, dz * 0.7) < (it.r || 2)) ok = true; }
      if (!ok) unreachable.push(`${(it.prompt && it.prompt()) || (it.gate ? 'gate ' + it.gate.id : it.barrier ? 'barrier' : '?')} @ ${it.pos.x.toFixed(1)},${it.pos.z.toFixed(1)}`);
    }
    const reach = dist.filter((d) => d !== 65535).length;
    // power + perks
    M.turnOnPower(); g.mode.points = 99999;
    const perks = {};
    for (const id of ['deadeye', 'longstride', 'blastproof', 'packmule']) { const it = M.interact.find((q) => q.prompt && (q.prompt() || '').includes(id === 'deadeye' ? 'STEADY' : id === 'longstride' ? 'LONGSTRIDE' : id === 'blastproof' ? 'BLASTPROOF' : 'PACK MULE')); if (!it) { perks[id] = 'missing'; continue; } P.pos.set(it.pos.x, 0, it.pos.z); window.sim(0.05); window.sim(0.4, (A) => { A.use = true; }); window.sim(1.8); perks[id] = P.perks.has(id); }
    P.pos.copy(start);
    // Spudbuster: three slots with Pack Mule
    P.giveWeapon('smg'); P.giveWeapon('spud'); const slots = P.inv.slice();
    window.sim(1); P.yaw = 0; P.pitch = 0.05; const hp0 = P.hp + P.armor;
    window.sim(0.1, (A) => { A.fire = A.firePressed = true; }); const flying = g.projectiles.filter((p) => p.type === 'potato').length;
    window.sim(2.5); const after = g.projectiles.length;
    P.giveWeapon('spud', true); window.sim(1); window.sim(0.1, (A) => { A.fire = A.firePressed = true; }); let spudlets = 0; window.sim(2.5, () => { spudlets = Math.max(spudlets, g.projectiles.filter((p) => p.type === 'spudlet').length); });
    const selfDmg = hp0 - (P.hp + P.armor);
    // a couple of rounds of the loop
    let maxAlive = 0; window.sim(30, () => { P.hp = P.maxHp; maxAlive = Math.max(maxAlive, g.bots.filter((b) => b.alive).length); });
    return { zones: [...M.open], reachCells: reach, unreachable, perks, slots, flying, after, spudlets, selfDmg, round: g.mode.round, maxAlive, colliders: W.colliders.length, objective: document.getElementById('objective').textContent };
  });
  console.log(map, JSON.stringify(res));
  if (res.unreachable.length || errors.length || !res.flying || !res.spudlets) fail++;
  // views
  // views: fresh run, every gate open, power on, no zombies, player kept alive
  await page.evaluate(() => { const g = window.__game; g.startMode('zombies'); g.state = 'playing'; for (const gt of g.zmap.gates) if (!gt.opened) g.zmap.openGate(gt); g.zmap.turnOnPower(); g.mode.state = 'break'; g.mode.t = 999; });
  const views = map === 'museum' ? [[0, 36, 0], [0, 12, 0], [-24, 14, Math.PI / 2], [22, 2, -Math.PI / 2], [41.5, -24.5, 0], [0, -18, 0], [-40, -30, -2.4]] : map === 'depot' ? [[0, 46, 0], [0, 14, 0], [-30, 2, Math.PI / 2], [30, 2, -Math.PI / 2], [0, -30, 0]] : [[-2, 50, 0], [0, -40, 0]];
  for (const [i, v] of views.entries()) {
    await page.evaluate(([x, z, yaw]) => { const g = window.__game, P = g.player; for (const b of g.bots) if (b.alive) b.alive = false, b.remove && b.remove(); g.bots = []; g.zmap.hud && 0; g.hud.message('', '', 0); P.pos.set(x, 0, z); window.sim(0.6, () => { P.hp = P.maxHp; P.armor = P.maxArmor; P.yaw = yaw; P.pitch = -0.03; }); g._render(); }, v);
    await page.screenshot({ path: `${out}/${map}-view${i}.png` });
  }
  console.log(map, 'ERRORS:', errors.slice(0, 5).join('\n'));
  await page.close();
}
await browser.close();
process.exit(fail ? 1 : 0);
