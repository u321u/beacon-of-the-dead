// Blackwood Museum checks: the player can climb the Engine Gallery stairs, can't leave through a
// window, and a Drowned follows the player up the stairs. Usage: node scripts/museum.mjs <outdir>
import { chromium } from 'playwright';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1100, height: 650 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message + ' ' + (e.stack || '').split('\n')[1]));
await page.goto('http://localhost:5179/?map=museum');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
const R = await page.evaluate(async () => {
  const g = window.__game; g.audio.init(); const { Zombie } = await import('/src/zombies/undead.js');
  window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }; if (fn) fn(A, i); if (g.state !== 'playing') return false; g._play(dt, dt, A); } return true; };
  g.startMode('zombies'); g.state = 'playing'; g.mode.state = 'break'; g.mode.t = 1e9; const P = g.player; const V = P.pos.constructor; const keep = () => { P.hp = P.maxHp; P.armor = P.maxArmor; };
  for (const gt of g.zmap.gates) if (!gt.opened) g.zmap.openGate(gt);
  const out = {};
  // 1. climb: start at the foot of the stairs facing -z, walk forward
  P.pos.set(41.5, 0, -21.5); P.vel.set(0, 0, 0); P.yaw = 0; window.sim(4, (A) => { keep(); A.moveY = -1; P.yaw = 0; });
  out.climb = { y: P.pos.y.toFixed(2), z: P.pos.z.toFixed(2) };
  // 2. walk along the gallery to the railing; the player must not fall off
  window.sim(3, (A) => { keep(); A.moveX = -1; P.yaw = 0; }); out.railing = { x: P.pos.x.toFixed(2), y: P.pos.y.toFixed(2) };
  // 3. a Drowned on the hall floor follows the player up onto the gallery
  P.pos.set(38, 2.4, -33); P.vel.set(0, 0, 0); window.sim(0.5, keep);
  const z = new Zombie(g, { hp: 1e6, gait: 'jog', dmg: 0 }); z.spawnAt(new V(34, 0, -12)); g.addBot(z);
  let maxY = 0, reachT = -1; window.sim(25, (A, i) => { keep(); P.pos.set(38, P.pos.y, -33); maxY = Math.max(maxY, z.pos.y); if (reachT < 0 && z.pos.distanceTo(P.pos) < 2.2) reachT = i / 30; });
  out.zombie = { maxY: maxY.toFixed(2), reachedPlayerAfterS: reachT, at: [z.pos.x.toFixed(1), z.pos.y.toFixed(1), z.pos.z.toFixed(1)] };
  // 4. windows: the player can't walk out through a barrier opening
  z.remove(); g.bots = []; g.entities = [P];
  P.pos.set(-46, 0, 20); P.vel.set(0, 0, 0); window.sim(3, (A) => { keep(); P.yaw = Math.PI / 2; A.moveY = -1; }); out.window = { x: P.pos.x.toFixed(2), inside: P.pos.x > -47.9 };
  // 5. rotunda dais: walk up the two steps
  P.pos.set(0, 0, 9); P.vel.set(0, 0, 0); window.sim(3, (A) => { keep(); P.yaw = 0; A.moveY = -1; }); out.dais = P.pos.y.toFixed(2);
  return out;
});
console.log(JSON.stringify(R, null, 1));
await page.evaluate(() => { const g = window.__game, P = g.player; P.pos.set(43, 2.4, -38); P.yaw = 2.6; P.pitch = -0.25; window.sim(0.5, () => { P.hp = P.maxHp; P.yaw = 2.6; P.pitch = -0.25; }); g._render(); });
await page.screenshot({ path: `${out}/museum-gallery-top.png` });
console.log('ERRORS:', errors.join('\n'));
await browser.close();
