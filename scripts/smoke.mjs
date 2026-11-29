// Headless smoke test: loads the game, captures console errors and screenshots of
// loading, title, gameplay (hip + ADS for each weapon), a later wave, and pause.
import { chromium } from 'playwright';
import fs from 'node:fs';

const out = process.argv[2] || 'shots';
const url = process.argv[3] || 'http://localhost:5179/';
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = [];
page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errors.push(`[${m.type()}] ${m.text()}`); });
page.on('pageerror', (e) => errors.push(`[pageerror] ${e.message}\n${e.stack}`));
await page.goto(url);
await page.waitForTimeout(1500);
await page.screenshot({ path: `${out}/0-loading.png` });
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 120000 });
await page.waitForTimeout(1500);
await page.screenshot({ path: `${out}/1-title.png` });
const step = async (name, js, wait = 600) => { await page.evaluate(js); await page.waitForTimeout(wait); await page.screenshot({ path: `${out}/${name}.png` }); };
// start survival; pointer lock is unavailable headless, so we force the playing state
await page.evaluate(() => { const g = window.__game; g.startMode('survival'); g.state = 'playing'; g.input.lastDevice = 'pad'; });
await page.waitForTimeout(1200);
await page.screenshot({ path: `${out}/2-play-hip.png` });
await step('3-ar-ads', () => { const g = window.__game; g.input.mouse.r = true; }, 800);
await step('4-sg-ads', () => { const g = window.__game; g.input.pressed.add('Digit2'); }, 900);
await step('5-sg-hip', () => { const g = window.__game; g.input.mouse.r = false; }, 600);
await step('6-rl', () => { const g = window.__game; g.input.pressed.add('Digit3'); }, 800);
await step('7-ar-fire', () => { const g = window.__game; g.input.pressed.add('Digit1'); setTimeout(() => { g.input.mouse.l = true; }, 400); setTimeout(() => { g.input.mouse.l = false; }, 900); }, 650);
// let enemies engage
await page.waitForTimeout(6000);
await page.evaluate(() => { const g = window.__game; const b = g.bots.find((x) => x.alive); if (b) { const P = g.player; P.yaw = Math.atan2(-(b.pos.x - P.pos.x), -(b.pos.z - P.pos.z)); P.pitch = -0.02; } });
await page.waitForTimeout(400);
await page.screenshot({ path: `${out}/8-combat.png` });
const info = await page.evaluate(() => { const g = window.__game; return { state: g.state, bots: g.bots.length, alive: g.bots.filter((b) => b.alive).length, hp: g.player.hp, armor: g.player.armor, wave: g.mode.wave, fps: 0, loaded: [...g.loader.done], calls: g.renderer.info.render.calls, tris: g.renderer.info.render.triangles }; });
console.log(JSON.stringify(info));
// jump to boss wave to view exo / boss
await page.evaluate(() => { const g = window.__game; g.player.hp = 9999; g.player.maxHp = 9999; for (const b of g.bots) { b.remove(); } g.bots = []; g.entities = [g.player]; g.mode.beginWave(8); });
await page.waitForTimeout(9000);
await page.evaluate(() => { const g = window.__game; const b = g.boss || g.bots[0]; if (b) { const P = g.player; P.pos.set(b.pos.x + 6, 0, b.pos.z + 6); P.yaw = Math.atan2(-(b.pos.x - P.pos.x), -(b.pos.z - P.pos.z)); P.pitch = 0.1; } });
await page.waitForTimeout(500);
await page.screenshot({ path: `${out}/9-boss.png` });
// showcase lineup of every enemy type close to the camera
await page.evaluate(async () => {
  const g = window.__game; const { Bot } = await import('/src/enemies.js');
  for (const b of g.bots) b.remove(); g.bots = []; g.entities = [g.player];
  const types = ['merc', 'merc', 'robot', 'dog', 'exo']; const P = g.player; P.pos.set(0, 0, 40); P.yaw = 0; P.pitch = -0.05;
  types.forEach((t, i) => { const b = new Bot(g, t, { variant: i % 2, team: 'show' }); b.spawn({ x: -4 + i * 2, y: 0, z: 33 }); b.yaw = Math.PI; g.addBot(b); b.update = () => {}; b.rig.rotation.y = Math.PI; b.rig.position.set(-4 + i * 2, 0, 33); });
});
await page.waitForTimeout(800);
await page.screenshot({ path: `${out}/10-lineup.png` });
await step('11-pause', () => window.__game.pause(), 500);
const audio = await page.evaluate(() => { const a = window.__game.audio; return a.ctx ? { world: a.worldBus.gain.value, music: a.musicGate.gain.value, ui: a.uiBus.gain.value } : 'no ctx'; });
console.log('audio after pause', JSON.stringify(audio));
await page.evaluate(() => { const g = window.__game; g._resumeNow(); g.player.hp = 1; g.player.armor = 0; g.damage(g.player, 50, { source: null, from: g.player.pos.clone().add({ x: 5, y: 0, z: 0 }) }); });
await page.waitForTimeout(300);
await page.screenshot({ path: `${out}/12-gameover.png` });
const audio2 = await page.evaluate(() => { const a = window.__game.audio; return a.ctx ? { world: a.worldBus.gain.value, music: a.musicGate.gain.value, track: a.track, loops: Object.keys(a.loops) } : 'no ctx'; });
console.log('audio after game over', JSON.stringify(audio2));
console.log('ERRORS:\n' + errors.slice(0, 30).join('\n'));
await browser.close();
