// Checks crawlers, special Drowned, the Siren Can lure, bloater gas, music cues and the hidden song.
// Usage: node scripts/features.mjs <outdir>
import { chromium } from 'playwright';
import { writeFileSync } from 'fs';
const out = process.argv[2];
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
const page = await browser.newPage({ viewport: { width: 900, height: 700 } });
const errors = []; page.on('pageerror', (e) => errors.push(e.message + ' ' + (e.stack || '').split('\n')[1]));
await page.goto('http://localhost:5179/?map=harbor');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 240000 });
const res = await page.evaluate(async () => {
  const g = window.__game; g.audio.init(); const { Zombie } = await import('/src/zombies/undead.js'); const THREE = { Vector3: g.player.pos.constructor };
  window.sim = (secs, fn) => { const dt = 1 / 30; for (let i = 0; i < secs * 30; i++) { g.frame++; const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 }; if (fn) fn(A, i); if (g.state !== 'playing') return false; g._play(dt, dt, A); } return true; };
  g.startMode('zombies'); g.state = 'playing'; const M = g.mode; M.state = 'break'; M.t = 9999; const P = g.player;
  const keep = () => { P.hp = P.maxHp; P.armor = P.maxArmor; };
  const mk = (kind, x, z, hp = 2000) => { const zb = new Zombie(g, { hp, gait: 'walk', kind, dmg: 50 }); zb.spawnAt(new THREE.Vector3(x, 0, z)); g.addBot(zb); return zb; };
  const R = {};
  // crawler: a non-lethal explosion has a 50% chance; force a few tries
  let crawled = null; for (let i = 0; i < 12 && !crawled; i++) { const z = mk('drowned', 4 + i, 40, 5000); g.damage(z, 100, { source: P, kind: 'explosion', part: 'body', dir: new THREE.Vector3(0, 0, 1) }); if (z.crawler) crawled = z; }
  window.sim(3, keep);
  R.crawler = crawled ? { alive: crawled.alive, moved: crawled.pos.distanceTo(new THREE.Vector3()) > 0, height: crawled.height, spheres: crawled.hitSpheres().length } : 'never';
  for (const b of g.bots) { b.alive = false; b.remove(); } g.bots = []; g.entities = [P];
  // diver helmet
  const d = mk('diver', 0, 44, 1000); const hp0 = d.hp, h0 = d.helmet; g.damage(d, 300, { source: P, kind: 'bullet', part: 'head', dir: new THREE.Vector3(0, 0, 1) });
  R.diver = { hp0, after: d.hp, helmet0: h0, helmet: d.helmet, helmetVisible: d.J.helmet.visible };
  // runt and bloater stats
  const rt = mk('runt', 3, 44, 1000), bl = mk('bloater', -3, 44, 1000); R.runt = { hp: rt.hp, speed: rt.speed.toFixed(2) }; R.bloater = { hp: bl.hp, speed: bl.speed.toFixed(2) };
  // bloater gas hurts the player standing in it
  P.pos.set(-3, 0, 46); keep(); g.damage(bl, bl.hp + 1, { source: P, kind: 'bullet', part: 'body', dir: new THREE.Vector3(0, 0, 1) }); const pre = P.hp + P.armor; window.sim(1.5, () => { rt.hp = 1e9; d.hp = 1e9; });
  R.gas = { clouds: M.gas.length, damage: pre - (P.hp + P.armor) };
  // siren lure: zombies should walk to the can, not the player
  for (const b of g.bots) { b.alive = false; b.remove(); } g.bots = []; g.entities = [P];
  P.pos.set(-2, 0, 50); P.yaw = Math.PI / 2; P.pitch = 0; keep(); P.sirens = 1;
  const zs = [mk('drowned', 4, 44), mk('drowned', 0, 42), mk('drowned', -6, 44)];
  window.sim(0.1, (A) => { A.tactical = true; }); window.sim(2.5, keep);
  const lure = g.lure && g.lure.pos.clone();
  const dl0 = zs.map((z) => z.pos.distanceTo(lure)); window.sim(3, keep); const dl1 = zs.map((z) => z.pos.distanceTo(lure)); const dp = zs.map((z) => z.pos.distanceTo(P.pos));
  window.sim(3, keep);
  R.siren = { lure: !!lure, closerToCan: dl1.map((v, i) => v < dl0[i]), distToCan: dl1.map((v) => v.toFixed(1)), distToPlayer: dp.map((v) => v.toFixed(1)), killed: zs.filter((z) => !z.alive).length, lureCleared: !g.lure, sirens: P.sirens };
  // music: last-zombie cue
  for (const b of g.bots) { b.alive = false; b.remove(); } g.bots = []; g.entities = [P];
  M.state = 'active'; M.left = 0; M.dogRound = false; const last = mk('drowned', 20, 40); window.sim(0.3, keep); R.lastCue = g.audio.track && g.audio.track.name;
  g.damage(last, last.hp + 1, { source: P, kind: 'bullet', part: 'body', dir: new THREE.Vector3(0, 0, 1) }); window.sim(0.5, keep); R.afterRound = g.audio.track && g.audio.track.name;
  // hidden song
  for (const it of g.zmap.interact.filter((q) => q.prompt && /bell|lantern/.test(q.prompt() || ''))) it.use();
  R.song = { found: M.songFound.size, track: g.audio.track && g.audio.track.name };
  // pose the specials for a picture
  M.state = 'break'; M.t = 9999; for (const b of g.bots) { b.alive = false; b.remove(); } g.bots = [];
  const show = [mk('bloater', -2.4, 40), mk('runt', -0.8, 40.5), mk('diver', 0.8, 40), mk('drowned', 2.6, 40.5)]; const cz = mk('drowned', 0.5, 42.5); cz.makeCrawler();
  P.pos.set(0, 0, 47); window.sim(0.4, () => { keep(); for (const z of [...show, cz]) { z.pos.z = z.pos.z; z.vel.set(0, 0, 0); z.speed = 0.0001; } });
  return R;
});
console.log(JSON.stringify(res, null, 1));
const url = await page.evaluate(() => { const g = window.__game; const c = g.camera.clone(); c.fov = 50; c.aspect = 900 / 700; c.position.set(0.4, 1.7, 46.4); c.lookAt(0.2, 0.9, 40.5); c.updateProjectionMatrix(); c.updateMatrixWorld(); g.renderer.setSize(900, 700, false); g.renderer.clear(); g.renderer.render(g.scene, c); return g.renderer.domElement.toDataURL('image/png'); });
writeFileSync(`${out}/specials.png`, Buffer.from(url.split(',')[1], 'base64'));
console.log('ERRORS:', errors.join('\n'));
await browser.close();
