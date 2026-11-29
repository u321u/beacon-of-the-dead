// Simulated Xbox controller (standard mapping) end to end. Usage: node scripts/gamepad.mjs <outdir>
// A fake pad is exposed through navigator.getGamepads() with NO gamepadconnected event, the way an
// already-plugged-in controller looks to a freshly loaded page.
import { chromium } from 'playwright';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
const page = await browser.newPage({ viewport: { width: 1100, height: 650 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message + ' ' + (e.stack || '').split('\n')[1]));
await page.addInitScript(() => {
  const pad = { id: 'Xbox Wireless Controller (STANDARD GAMEPAD)', index: 0, connected: true, mapping: 'standard', axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })), timestamp: 0 };
  window.__pad = pad; navigator.getGamepads = () => [pad, null, null, null];
  window.press = (i, v = true) => { pad.buttons[i].pressed = v; pad.buttons[i].value = v ? 1 : 0; };
});
await page.goto('http://localhost:5179/?map=harbor');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
const tick = (n = 2) => page.evaluate((n) => new Promise((r) => { let k = 0; const f = () => (++k >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
const tap = async (i) => { await page.evaluate((i) => window.press(i, true), i); await tick(3); await page.evaluate((i) => window.press(i, false), i); await tick(3); };
const R = {};
await tick(5);
R.detected = await page.evaluate(() => ({ idx: window.__game.input.pad.idx, toast: document.getElementById('padtoast').textContent }));
await tap(13); // first D-pad press -> controller mode; focus moves to the first map button
R.focus = await page.evaluate(() => document.querySelector('.focus') && document.querySelector('.focus').textContent.trim().slice(0, 20));
await page.screenshot({ path: `${out}/pad-title.png` });
// settings: move down to SETTINGS (title order: PLAY, map, map, CONTROLS, SETTINGS)
for (let i = 0; i < 3; i++) await tap(13);
R.onSettings = await page.evaluate(() => document.querySelector('.focus').textContent.trim());
await tap(0); R.settingsOpen = await page.evaluate(() => !document.getElementById('settings').classList.contains('hidden'));
const sens0 = await page.evaluate(() => window.__game.settings.sens);
await tap(15); await tap(15); // adjust the first slider (sensitivity) right
R.sens = [sens0, await page.evaluate(() => window.__game.settings.sens)];
await page.screenshot({ path: `${out}/pad-settings.png` });
await tap(1); R.backToTitle = await page.evaluate(() => !document.getElementById('title').classList.contains('hidden') && document.getElementById('settings').classList.contains('hidden'));
// start: focus PLAY then A
await page.evaluate(() => { window.__game.menuFocus = 0; window.__game._focusables(); });
await tap(0); await tick(10);
R.playing = await page.evaluate(() => window.__game.state);
// gameplay: stick moves, L3 toggles sprint, RT fires, Start pauses
const pos0 = await page.evaluate(() => window.__game.player.pos.clone());
await page.evaluate(() => { window.__pad.axes[1] = -1; }); await tap(10); await tick(30);
R.sprinting = await page.evaluate(() => window.__game.input.padSprint);
R.moved = await page.evaluate((p) => window.__game.player.pos.distanceTo(p).toFixed(2), pos0);
await page.evaluate(() => { window.__pad.axes[1] = 0; }); await tick(4); R.sprintDropped = await page.evaluate(() => !window.__game.input.padSprint);
const mag0 = await page.evaluate(() => window.__game.player.ammo.pistol.mag);
await page.evaluate(() => { window.__pad.buttons[7] = { pressed: true, value: 1 }; }); await tick(4); await page.evaluate(() => { window.__pad.buttons[7] = { pressed: false, value: 0 }; }); await tick(4);
R.fired = mag0 - await page.evaluate(() => window.__game.player.ammo.pistol.mag);
// aim assist: put a zombie slightly off-centre, pull LT, the view should ease toward it
R.assist = await page.evaluate(async () => {
  const g = window.__game, P = g.player; const { Zombie } = await import('/src/zombies/undead.js'); const V = P.pos.constructor;
  g.mode.state = 'break'; g.mode.t = 9999; for (const b of g.bots) b.remove(); g.bots = []; g.entities = [P]; P.pos.set(-2, 0, 50); P.yaw = 0; P.pitch = 0;
  const z = new Zombie(g, { hp: 1e6, gait: 'walk', dmg: 0 }); const at = P.pos.clone().add(new V(1.0, 0, -9)); z.spawnAt(at); z.speed = 0; g.addBot(z);
  const off0 = Math.abs(Math.atan2(-(at.x - P.pos.x), -(at.z - P.pos.z)) - P.yaw);
  window.__pad.buttons[6] = { pressed: true, value: 1 };
  for (let k = 0; k < 12; k++) await new Promise((r) => requestAnimationFrame(r));
  const off1 = Math.abs(Math.atan2(-(z.pos.x - P.pos.x), -(z.pos.z - P.pos.z)) - P.yaw);
  window.__pad.buttons[6] = { pressed: false, value: 0 }; z.remove(); g.bots = g.bots.filter((b) => b !== z); g.entities = g.entities.filter((b) => b !== z);
  return { before: off0.toFixed(3), after: off1.toFixed(3) };
});
await tap(9); R.paused = await page.evaluate(() => window.__game.state);
await page.screenshot({ path: `${out}/pad-pause.png` });
await tap(1); await tick(4); R.resumedWithB = await page.evaluate(() => window.__game.state);
// unplug mid-game pauses
await page.evaluate(() => { window.__game.input.onPad(false); }); await tick(2); R.unplugPause = await page.evaluate(() => window.__game.state);
console.log(JSON.stringify(R, null, 1));
console.log('ERRORS:', errors.join('\n'));
await browser.close();

// ---- Raw (non-standard) Xbox layout, as some browsers/drivers report it ----
{
  const b2 = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const pg = await b2.newPage({ viewport: { width: 1100, height: 650 } }); const errs = []; pg.on('pageerror', (e) => errs.push(e.message));
  await pg.addInitScript(() => {
    // xpad-style: axes LX LY LT RX RY RT DX DY (triggers idle at 0 until touched on some drivers), 11 buttons
    const pad = { id: 'Microsoft X-Box One pad (raw)', index: 0, connected: true, mapping: '', axes: [0, 0, 0, 0, 0, 0, 0, 0], buttons: Array.from({ length: 11 }, () => ({ pressed: false, value: 0 })) };
    window.__pad = pad; navigator.getGamepads = () => [pad];
  });
  await pg.goto('http://localhost:5179/?map=harbor&padtest');
  await pg.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
  const fr = (n) => pg.evaluate((n) => new Promise((r) => { let k = 0; const f = () => (++k >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
  await pg.waitForTimeout(1200); await pg.evaluate(() => { window.__pad.buttons[4].pressed = true; window.__pad.axes[5] = 1; }); await fr(4); // hold LB + RT for the tester
  const shown = await pg.evaluate(() => ({ status: document.getElementById('pt-status').textContent, lit: [...document.querySelectorAll('#pt-btns span.on')].map((s) => s.textContent) }));
  await pg.screenshot({ path: `${out}/pad-tester.png` });
  await pg.evaluate(() => { window.__pad.buttons[4].pressed = false; window.__pad.axes[5] = -1; }); await fr(3);
  const r = await pg.evaluate(async () => {
    const g = window.__game; g._show(null); g.startMode('zombies'); g.state = 'playing'; g.mode.state = 'break'; g.mode.t = 1e9; const P = g.player; P.pos.set(-2, 0, 50); P.yaw = 0;
    const fr = (n) => new Promise((r) => { let k = 0; const f = () => (++k >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); });
    await fr(6); const mag0 = P.ammo.pistol.mag; const idleFire = mag0; // triggers at 0 must not fire
    window.__pad.axes[5] = 1; await fr(4); window.__pad.axes[5] = -1; await fr(4); const fired = mag0 - P.ammo.pistol.mag;
    const y0 = P.yaw; window.__pad.axes[3] = 1; await fr(8); window.__pad.axes[3] = 0; const turned = (P.yaw - y0).toFixed(3);
    window.__pad.axes[7] = 1; await fr(2); const A = g.lastA || {}; window.__pad.axes[7] = 0; // D-pad down = tactical / navDown
    window.__pad.buttons[7].pressed = true; await fr(3); window.__pad.buttons[7].pressed = false; await fr(2);
    return { idleNoFire: idleFire === 8 || idleFire === P.ammo.pistol.mag + 0 ? true : idleFire, fired, turned, startPaused: g.state };
  });
  console.log('RAW', JSON.stringify({ shown, ...r }), 'ERRORS:', errs.join(' | '));
  await b2.close();
}
