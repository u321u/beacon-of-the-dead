import { chromium } from 'playwright';
const out = process.argv[2]; const weapon = process.argv[3] || 'ar';
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
await page.goto('http://localhost:5179/');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 120000 });
for (const [name, cpos] of [['side', [0.9, 0.05, -0.3]], ['front', [0.1, 0.0, 0.25]], ['top', [0.15, 0.8, -0.3]]]) {
  await page.evaluate(({ cpos, weapon }) => {
    const g = window.__game; g.state = 'inspect'; const vm = g.vm; vm.setWeapon(weapon);
    vm.weaponPivot.position.copy(vm.hip); vm.weaponPivot.rotation.set(0, 0, 0);
    const c = vm.camera.clone(); c.fov = 50; c.near = 0.01; c.position.set(...cpos); c.lookAt(0.15, -0.15, -0.35); c.updateProjectionMatrix();
    document.getElementById('title').classList.add('hidden');
    g.debugRender = () => { const r = g.renderer; r.setClearColor('#556070'); r.clear(); r.render(vm.scene, c); };
  }, { cpos, weapon });
  await page.waitForTimeout(300); await page.screenshot({ path: `${out}/vmdbg-${weapon}-${name}.png` });
}
await browser.close();
