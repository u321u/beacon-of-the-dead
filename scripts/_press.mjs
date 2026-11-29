// temp: render the Reforge Press idle / striking / side. MAP=depot node scripts/_press.mjs <outdir>
import { chromium } from 'playwright';
import fs from 'fs';
const out = process.argv[2]; fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 960, height: 540 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto('http://localhost:5173/?map=' + (process.env.MAP || 'depot'));
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 420000 });
const shots = await page.evaluate(() => {
  const g = window.__game; g.startMode('zombies'); const z = g.zmap, grp = z.pressGrp; const p = grp.position;
  const C = g.camera.clone(); C.fov = 55; C.aspect = 16 / 9; C.updateProjectionMatrix();
  const shot = (dx, h, dz) => { C.position.set(p.x + dx, h, p.z + dz); C.lookAt(p.x, 2.0, p.z); C.updateMatrixWorld(); g.renderer.render(g.scene, C); return g.renderer.domElement.toDataURL('image/jpeg', 0.9); };
  const r = { idle: shot(1.6, 1.8, 4.2) };
  z.pressHead.position.y = 1.25; z.pressGlow.material.emissiveIntensity = 1.4; z.pressLamp.emissiveIntensity = 2; z.pressLight.intensity = 6;
  r.strike = shot(-1.4, 1.7, 3.8); r.side = shot(4.2, 2.4, 1.2);
  return r;
});
for (const [k, v] of Object.entries(shots)) fs.writeFileSync(`${out}/${k}.jpg`, Buffer.from(v.split(',')[1], 'base64'));
console.log('errors', JSON.stringify(errors.slice(0, 5)));
await browser.close();
