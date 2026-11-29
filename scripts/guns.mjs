// New guns check: renders each new gun's viewmodel (hip + ADS), checks the Hailstorm pierces a line of
// zombies in full-auto, the new zombie HP curve, and the round-scaled boss. Usage: node scripts/guns.mjs <outdir>
import { chromium } from 'playwright';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 900, height: 560 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message + ' ' + (e.stack || '').split('\n')[1])); page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') { const t = m.text().slice(0, 200); if (!t.includes('already non-indexed')) errors.push(t); } });
await page.goto('http://localhost:5179/?map=harbor');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
await page.evaluate(() => {
  const g = window.__game; g.audio.init();
  window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }; if (fn) fn(A, i); if (g.state !== "playing") return; g.player.hp = g.player.maxHp; if (!window.keepBots) { for (const b of g.bots) b.remove(); g.bots.length = 0; } g._play(dt, dt, A); } };
  g.startMode('zombies'); g.state = 'playing'; g.mode.spawnLeft = 0; g.mode.left = 0;
});
for (const id of (process.env.GUNS || 'revolver,dmr,coach,fifty,pistol,smg,lmg,spud').split(',')) {
  for (const ads of [false, true]) {
    await page.evaluate(({ id, ads }) => { const g = window.__game; const P = g.player; P.giveWeapon(id, false, true); P.pos.set(-2, 0, 50); P.yaw = Math.PI; P.pitch = 0; window.sim(1.2, (A) => { A.aim = ads; }); g.render ? g.render() : null; }, { id, ads });
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    await page.screenshot({ path: `${out}/gun-${id}${ads ? '-ads' : ''}.png` });
  }
}
const res = await page.evaluate(async () => {
  const g = window.__game; const P = g.player; const V = P.pos.constructor; const { Zombie } = await import('/src/zombies/undead.js');
  for (const b of g.bots) b.remove(); g.bots.length = 0;
  P.pos.set(-4, 0, 38); P.yaw = Math.PI; P.pitch = 0; P.giveWeapon('fifty', false, true); window.sim(1);
  // P faces -z at yaw 0? find the facing from the camera instead of guessing
  const f = new V(0, 0, -1).applyQuaternion(g.camera.quaternion); f.y = 0; f.normalize();
  const zs = []; window.keepBots = true;
  for (let i = 0; i < 5; i++) { const z = new Zombie(g, { hp: 2000, gait: 'walk', dmg: 1 }); z.spawnAt(new V(P.pos.x + f.x * (6 + i * 1.5), 0, P.pos.z + f.z * (6 + i * 1.5))); z.speed = 0; g.addBot ? g.addBot(z) : g.bots.push(z); zs.push(z); }
  const ar = P.aimRay(0); const tr = g.traceShot(ar.o, ar.d, 120); const dbg = { tr: tr && { t: tr.t, bot: !!tr.bot, part: tr.part }, o: [ar.o.x, ar.o.y, ar.o.z].map(Math.round), d: [ar.d.x, ar.d.y, ar.d.z].map((v) => v.toFixed(2)), z0: [zs[0].pos.x, zs[0].pos.z].map(Math.round), state: g.state, cur: P.cur, alive: P.alive, mag: P.ammo.fifty.mag, swap: P.swapT, cd: P.fireCD, down: P.downed }; const mag0 = P.ammo.fifty.mag; let shots = 0;
  window.sim(0.6, (A) => { A.fire = true; A.firePressed = shots++ === 0; });
  const hp = zs.map((z) => Math.round(z.alive ? z.hp : 0));
  const mode = g.mode; const hps = [1, 2, 5, 9, 10, 15, 20].map((r) => [r, mode.zombieHp(r)]);
  mode.round = 5; mode.startBoss(); const boss = { hp: g.boss.maxHp, dmg: g.boss.cfg.dmg, baseDmg: (await import('/src/enemies.js')).TYPES?.boss?.dmg };
  return { dbg, fired: mag0 - P.ammo.fifty.mag, hp, hps, boss };
});
console.log(JSON.stringify(res, null, 1)); console.log('ERRORS', errors);
await browser.close();
