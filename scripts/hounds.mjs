// Drowned hounds: model loads, turret + bite behaviour, damage pacing, death, and close-up renders.
// Usage (dev server on 5179): node scripts/hounds.mjs <outdir> [map]
import { chromium } from 'playwright';
import { writeFileSync, mkdirSync } from 'fs';
const out = process.argv[2] || 'hound_shots'; const map = process.argv[3] || 'museum'; mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
const page = await browser.newPage({ viewport: { width: 900, height: 700 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message + ' ' + (e.stack || '').split('\n')[1]));
page.on('console', (m) => { if (m.type() === 'warning' || m.type() === 'error') errors.push('console: ' + m.text()); });
await page.goto(`http://localhost:5179/?map=${map}`);
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 300000 });
const res = await page.evaluate(async () => {
  const g = window.__game; g.audio.init(); const V3 = g.player.pos.constructor;
  window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }; if (fn) fn(A, i); if (g.state !== 'playing') return false; g._play(dt, dt, A); } return true; };
  g.startMode('zombies'); g.state = 'playing'; const M = g.mode; const P = g.player; const R = {};
  M.state = 'break'; M.t = 9999; M.round = 5; M.dogRound = true;
  // three hounds at 12-30 m, as a real hound round spawns them
  for (let i = 0; i < 3; i++) M._spawnOne();
  const H = g.bots.filter((b) => b.type === 'dog'); R.spawned = H.length; R.flesh = H.map((h) => h.flesh); R.hp = H.map((h) => h.maxHp);
  R.cfg = H[0] && { dmg: H[0].cfg.dmg, acc: +H[0].cfg.acc.toFixed(3), bite: H[0].cfg.bite };
  // player stands still and takes it for 12 s (god mode off, but refilled so we can measure total damage)
  let taken = 0, bites = 0, shots = 0; const g0 = g.damage.bind(g);
  g.damage = (t, amt, info) => { if (t === P) { taken += amt; if (info.kind === 'melee') bites++; else shots++; } return g0(t, amt, info); };
  const d0 = H.map((h) => h.pos.distanceTo(P.pos).toFixed(1));
  window.sim(12, () => { P.hp = P.maxHp; P.armor = P.maxArmor; });
  R.startDist = d0; R.endDist = H.map((h) => h.pos.distanceTo(P.pos).toFixed(1));
  R.damage12s = { total: Math.round(taken), bites, bulletHits: shots, perSecond: +(taken / 12).toFixed(1) };
  g.damage = g0;
  // kill one: death roll then removal
  const k = H[0]; g.damage(k, k.hp + 5, { source: P, kind: 'bullet', part: 'body', dir: new V3(0, 0, 1) });
  window.sim(0.6); R.deathRoll = +k.rig.rotation.z.toFixed(2); window.sim(4); R.removed = !!k.gone;
  // close-up: freeze a live hound mid-stride in front of a camera
  for (const b of g.bots) { b.alive = false; b.remove(); } g.bots = g.bots.filter(() => false); g.entities = [P];
  const { Bot } = await import('/src/enemies.js');
  const shots_ = [];
  const snap = (cam, tgt) => { const c = g.camera.clone(); c.fov = 45; c.aspect = 900 / 700; c.position.copy(cam); c.lookAt(tgt); c.updateProjectionMatrix(); c.updateMatrixWorld(); g.renderer.setSize(900, 700, false); g.renderer.clear(); g.renderer.render(g.scene, c); return g.renderer.domElement.toDataURL('image/png'); };
  const base = P.pos.clone().add(new V3(0, 0, -4));
  for (const [v, x] of [[0, -0.7], [1, 0.7]]) { const d = new Bot(g, 'dog', { team: 'enemy', name: 'Hound', flesh: true, variant: v }); d.spawn(base.clone().add(new V3(x, 0, 0))); g.addBot(d); d.yaw = 0.6 - v * 1.2; }
  window.sim(0.7, () => { for (const b of g.bots) { b.vel.set(0, 0, 0); } });
  for (const b of g.bots) { b.anim.speed = 0.8; b.anim.phase = 1.2 + b.variant; b.rig.rotation.y = b.yaw; }
  const { animateHound } = await import('/src/zombies/hound.js');
  for (const b of g.bots) { animateHound(b.rig, b.anim, 0.3, 0.05); b.rig.updateMatrixWorld(true); }
  shots_.push(snap(base.clone().add(new V3(1.6, 1.1, 2.4)), base.clone().add(new V3(0, 0.55, 0))));
  const b0 = g.bots[0]; b0.anim.bite = 1; b0.anim.speed = 0; animateHound(b0.rig, b0.anim, 0, 0); b0.rig.updateMatrixWorld(true);
  const hp = new V3(); b0.J.head.getWorldPosition(hp);
  shots_.push(snap(hp.clone().add(new V3(Math.sin(b0.yaw) * 1.1 + 0.4, 0.15, Math.cos(b0.yaw) * 1.1)), hp));
  R.shots = shots_; return R;
});
const shots = res.shots; delete res.shots;
shots.forEach((u, i) => writeFileSync(`${out}/hound_${i}.png`, Buffer.from(u.split(',')[1], 'base64')));
console.log(JSON.stringify({ ...res, errors }, null, 1));
await browser.close();
