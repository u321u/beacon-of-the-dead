// Close-up renders of the title-screen Drowned for art review: node scripts/zclose.mjs <outdir>
import { chromium } from 'playwright';
import { writeFileSync } from 'fs';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 800, height: 800 } });
const errs = []; page.on('pageerror', (e) => errs.push(e.message));
await page.goto('http://localhost:5179/');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 180000 });
await page.waitForTimeout(1500);
for (const [name, idx, off, ty, fov] of [['full1', 1, [0, 1.1, 2.6], 0.95, 45], ['face1', 1, [0, 1.72, 0.6], 1.68, 35], ['full2', 2, [0.6, 1.1, 2.6], 0.95, 45], ['face3', 3, [0.2, 1.72, 0.6], 1.68, 35], ['group', 4, [0, 1.6, 7], 1.0, 50]]) {
  const url = await page.evaluate(({ idx, off, ty, fov }) => {
    const g = window.__game; const rigs = []; g.scene.traverse((o) => { if (o.userData && o.userData.joints && o.visible) rigs.push(o); });
    const R = rigs[idx % rigs.length]; const c = g.camera.clone(); c.fov = fov; c.near = 0.02; c.aspect = 1;
    R.updateMatrixWorld(true); const p = R.getWorldPosition(c.position.clone()); const q = R.getWorldQuaternion(c.quaternion.clone());
    const yaw = new c.rotation.constructor().setFromQuaternion(q, 'YXZ').y; const fx = Math.sin(yaw), fz = Math.cos(yaw), rx = Math.cos(yaw), rz = -Math.sin(yaw);
    c.position.set(p.x + fx * off[2] + rx * off[0], p.y + off[1], p.z + fz * off[2] + rz * off[0]); c.lookAt(p.x, p.y + ty, p.z); c.updateProjectionMatrix(); c.updateMatrixWorld();
    const r = g.renderer; r.setSize(800, 800, false); r.clear(); r.render(g.scene, c); return r.domElement.toDataURL('image/png');
  }, { idx, off, ty, fov });
  writeFileSync(`${out}/z-${name}.png`, Buffer.from(url.split(',')[1], 'base64'));
}
console.log('errors', errs);
await browser.close();
