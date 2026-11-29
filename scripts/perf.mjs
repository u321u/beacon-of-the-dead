// Render cost per map with a full round of zombies: draw calls, triangles, lights, shadow casters.
// Usage: node scripts/perf.mjs [maps]   (headless GPU timings are meaningless; counts are not)
import { chromium } from 'playwright';
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
for (const map of (process.argv[2] || 'harbor,depot,museum').split(',')) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  await page.goto(`http://localhost:5179/?map=${map}`);
  await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
  const r = await page.evaluate(async () => {
    const g = window.__game; const { Zombie } = await import('/src/zombies/undead.js'); const V = g.player.pos.constructor;
    g.startMode('zombies'); g.state = 'playing'; g.mode.state = 'break'; g.mode.t = 1e9; const P = g.player;
    for (const gt of g.zmap.gates) if (!gt.opened) g.zmap.openGate(gt);
    for (let i = 0; i < 24; i++) { const z = new Zombie(g, { hp: 1e6, gait: 'walk', dmg: 0 }); z.spawnAt(P.pos.clone().add(new V((i % 6) * 1.5 - 4, 0, -4 - Math.floor(i / 6) * 1.5))); g.addBot(z); }
    const dt = 1 / 30; for (let i = 0; i < 10; i++) { g.frame++; g._play(dt, dt, { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }); }
    const info = g.renderer.info; info.autoReset = false; info.reset(); g._render(); const calls = info.render.calls, tris = info.render.triangles; info.autoReset = true;
    let meshes = 0, casters = 0, points = 0, mats = new Set(), textures = new Set();
    g.scene.traverse((o) => { if (o.isMesh || o.isInstancedMesh || o.isLineSegments) { meshes++; if (o.castShadow) casters++; const m = o.material; mats.add(m); if (m && m.map) textures.add(m.map.image); } if (o.isPointLight) points++; });
    const sun = g.world.sun; return { calls, tris, meshes, casters, points, materials: mats.size, shadow: sun.shadow.mapSize.x, softShadow: g.renderer.shadowMap.type, pixelRatio: g.renderer.getPixelRatio(), zombieMeshes: (() => { let n = 0; g.bots[0].rig.traverse((o) => { if (o.isMesh) n++; }); return n; })() };
  });
  console.log(map, JSON.stringify(r));
  await page.close();
}
await browser.close();
