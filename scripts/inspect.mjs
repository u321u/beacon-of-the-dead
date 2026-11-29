// Debug inspection: viewmodel state + close-up renders of every model.
import { chromium } from 'playwright';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto('http://localhost:5179/');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 120000 });
await page.evaluate(() => { const g = window.__game; g.startMode('survival'); g.state = 'playing'; g.input.lastDevice = 'pad'; g.mode.state = 'paused-test'; });
await page.waitForTimeout(500);
for (const [k, slot] of [['ar', 'Digit1'], ['sg', 'Digit2'], ['rl', 'Digit3']]) {
  await page.evaluate((s) => { const g = window.__game; g.input.mouse.r = false; g.input.pressed.add(s); }, slot);
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${out}/vm-${k}-hip.png` });
  await page.evaluate(() => { window.__game.input.mouse.r = true; });
  await page.waitForTimeout(700);
  const st = await page.evaluate(() => { const v = window.__game.vm; return { cur: v.cur, vis: Object.fromEntries(Object.entries(v.models).map(([a, m]) => [a, m.visible])), pos: v.weaponPivot.position.toArray().map((n) => +n.toFixed(3)), rot: v.weaponPivot.rotation.toArray().slice(0, 3).map((n) => +n.toFixed(3)), ads: v.state.ads.toFixed(2) }; });
  console.log(k, JSON.stringify(st));
  await page.screenshot({ path: `${out}/vm-${k}-ads.png` });
}
// render each enemy model in a studio view
await page.evaluate(async () => {
  const g = window.__game; const { Bot } = await import('/src/enemies.js');
  g.state = 'inspect'; g.input.mouse.r = false;
  const types = ['merc', 'merc', 'robot', 'dog', 'exo', 'boss'];
  types.forEach((t, i) => { const b = new Bot(g, t, { variant: i % 2, team: 'show' }); b.spawn({ x: -7 + i * 2.6, y: 0, z: 50 }); b.rig.rotation.y = 0.35; window.__show = (window.__show || []).concat(b); });
  const cam = g.camera; cam.position.set(0, 2.2, 58.5); cam.lookAt(0, 1.4, 50); cam.fov = 50; cam.updateProjectionMatrix();
  g.player.shadowBody.visible = false; for (const el of document.querySelectorAll('#hud')) el.classList.add('hidden');
});
await page.waitForTimeout(600);
await page.screenshot({ path: `${out}/models.png` });
await page.evaluate(() => { const cam = window.__game.camera; cam.position.set(-5.6, 1.6, 52.6); cam.lookAt(-5.6, 1.2, 50); });
await page.waitForTimeout(400);
await page.screenshot({ path: `${out}/models-merc-close.png` });
await page.evaluate(() => { const cam = window.__game.camera; cam.position.set(4.2, 2.6, 54.5); cam.lookAt(4.5, 1.8, 50); });
await page.waitForTimeout(400);
await page.screenshot({ path: `${out}/models-exo-close.png` });
await page.evaluate(() => { const cam = window.__game.camera; cam.position.set(-0.2, 1.4, 53); cam.lookAt(0.3, 0.8, 50); });
await page.waitForTimeout(400);
await page.screenshot({ path: `${out}/models-robot-close.png` });
console.log('ERR', errors.join('\n'));
await browser.close();
