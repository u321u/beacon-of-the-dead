// Going down and dying, and enemies kept out of the camera (Saltmarrow, round 7, standing in the Ice House).
//   pad        a controller whose rumble API is not Chrome's (it used to throw before the death check: stuck at 0 health)
//   plain      no perks: health runs out -> game over
//   secondwind Second Wind: down, back up, then dead on the next run-out
//   stuck      health set to zero outside the hit code: the per-frame safety net must end the run
//   clip       zombies crowding an invulnerable player: no enemy vertex within MIN_GAP of the eye
//   cliphounds the same on a hound round
// usage: node scripts/downtest.mjs [port] [variants]   (dev server or vite preview; exits 1 on any FAIL)
import { chromium } from 'playwright';
const port = process.argv[2] || 5173, list = (process.argv[3] || 'pad,plain,secondwind,stuck,clip,cliphounds').split(','), MIN_GAP = 0.15;
let fails = 0;
for (const variant of list) {
  const browser = await chromium.launch({ headless: false, args: ['--window-size=1280,760', '--use-angle=vulkan', '--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } }); const errs = [];
  page.on('pageerror', (e) => errs.push('pageerror: ' + e.message + ' @ ' + (e.stack || '').split('\n').slice(1, 3).join(' | ')));
  page.on('console', (m) => { if (m.type() === 'error') errs.push(m.text().slice(0, 200)); });
  await page.goto(`http://localhost:${port}/?map=saltmarrow`);
  await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 300000 });
  const r = await page.evaluate(async (variant) => {
    const g = window.__game; g.audio.init(); g.startMode('zombies'); const M = g.mode, P = g.player, Z = g.zmap;
    for (const gt of Z.gates) if (!gt.opened) Z.openGate(gt);
    M.round = /hounds/.test(variant) ? M.nextDogRound - 1 : 6; M.state = 'break'; M.t = 0.01;
    P.giveWeapon('lmg', false, true); P.giveWeapon('rl', false, true); P.pos.set(-36, 0, 2); P.vel.set(0, 0, 0);
    if (variant === 'secondwind') P.perks.add('secondwind');
    // a controller whose rumble API differs from Chrome's (Firefox has vibrationActuator.pulse, no playEffect)
    if (variant === 'pad') { const pad = { index: 0, connected: true, id: 'test pad', axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })), vibrationActuator: { type: 'vibration', pulse() {} } };
      navigator.getGamepads = () => [pad]; g.input.pad.idx = 0; }
    const dt = 1 / 60, I = (o = {}) => ({ moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0, ...o });
    const log = [], ex = []; let frames = 0, minCam = 99, minCamWho = '', zeroUp = 0, firstZero = -1, endState = '';
    const cam = g.camera.position, god = /^clip/.test(variant), V = P.pos.clone(); let vMin = 99, vWho = '', vBad = 0, vSamples = 0;
    // closest real (skinned) vertex of any enemy body to the eye
    const vertGap = () => { let best = 99, who = '';
      for (const b of g.bots) { if (!b.alive || b.team !== 'enemy') continue; if (Math.hypot(b.pos.x - cam.x, b.pos.z - cam.z) > 2.6) continue;
        b.rig.updateMatrixWorld(true);
        b.rig.traverse((o) => { if (!o.isMesh || !o.visible || !o.geometry.attributes.position) return; const n = o.geometry.attributes.position.count, step = n > 6000 ? 3 : 1;
          for (let i = 0; i < n; i += step) { o.getVertexPosition(i, V); o.localToWorld(V); const d = V.distanceTo(cam); if (d < best) { best = d; who = b.type + ' ' + (b.kind || b.name); } } }); }
      return [best, who]; };
    while (frames < 60 * (god ? 75 : 150)) {
      frames++;
      // face the nearest zombie, as a player would while being swarmed
      const zs = g.bots.filter((b) => b.alive && b.team === 'enemy');
      if (zs.length) { const z = zs.reduce((a, b) => (a.pos.distanceToSquared(P.pos) < b.pos.distanceToSquared(P.pos) ? a : b)); const dx = z.pos.x - P.pos.x, dz = z.pos.z - P.pos.z; P.yaw = Math.atan2(-dx, -dz); P.pitch = -0.2; }
      if (god) P.invuln = 1;
      if (variant === 'stuck' && frames === 300) { P.hp = -0.4; P.invuln = 0; }   // health gone without the hit code's check
      if (variant === 'stuck' && frames < 300) P.invuln = 1;
      try { g.frame++; g._play(dt, dt, I()); } catch (e) { ex.push(e.message + ' | ' + (e.stack || '').split('\n').slice(1, 3).join(' | ')); }
      if (god) { P.hp = P.maxHp; P.armor = P.maxArmor; }
      if (frames % 6 === 0) { g._render(); if (god) { const [d, w] = vertGap(); vSamples++; if (d < vMin) { vMin = d; vWho = w; } if (d < 0.2) vBad++; } }
      // how far into a zombie's body is the camera? (horizontal gap from the camera to the body's edge, at camera height)
      for (const b of zs) { if (cam.y < b.pos.y - 0.1 || cam.y > b.pos.y + b.height + 0.2) continue; const gap = Math.hypot(cam.x - b.pos.x, cam.z - b.pos.z) - b.radius; if (gap < minCam) { minCam = gap; minCamWho = b.type + (b.flesh ? '/flesh' : '') + ' ' + b.name; } }
      if (P.hp <= 0 && g.state === 'playing' && P.alive) { zeroUp++; if (firstZero < 0) firstZero = frames; }
      if (frames % 60 === 0) log.push(`${frames / 60}s r${M.round} hp${P.hp.toFixed(1)} ar${P.armor.toFixed(0)} alive${+P.alive} down${P.downed.toFixed(1)} ${g.state} z${zs.length}`);
      if (g.state !== 'playing') { endState = g.state; for (let i = 0; i < 30; i++) { try { g._play(dt, dt, I()); } catch (e) {} } break; }
      if (frames % 300 === 0) await new Promise((res) => setTimeout(res, 0));
    }
    const goVisible = !document.getElementById('gameover')?.classList.contains('hidden');
    return { vertexMinGap: +vMin.toFixed(3), vertexWho: vWho, samplesUnder20cm: vBad, samples: vSamples, endState: endState || g.state, goScreenShown: goVisible, hp: P.hp, alive: P.alive, deaths: P.deaths, simS: +(frames / 60).toFixed(1), framesAtZeroStillUp: zeroUp, firstZeroS: firstZero / 60, minCamGapToZombieBody: +minCam.toFixed(2), closestType: minCamWho, exceptions: ex.length, firstException: ex[0], log: log.filter((_, i) => i % 5 === 0 || i > log.length - 4) };
  }, variant);
  const clip = /^clip/.test(variant);
  const ok = !errs.length && !r.exceptions && (clip ? r.vertexMinGap >= MIN_GAP && r.alive : r.endState === 'gameover' && r.goScreenShown && !r.alive && r.framesAtZeroStillUp === 0);
  if (!ok) fails++;
  console.log(variant.padEnd(11), ok ? 'PASS' : 'FAIL', clip ? `closest enemy vertex ${r.vertexMinGap} m (${r.vertexWho}), ${r.samplesUnder20cm}/${r.samples} samples under 0.2 m`
    : `${r.endState} after ${r.simS} s, frames standing at 0 health: ${r.framesAtZeroStillUp}`, errs.length || r.exceptions ? `errors: ${r.firstException || errs[0]}` : '');
  await browser.close();
}
console.log(fails ? `${fails} FAIL` : 'ALL PASS'); process.exit(fails ? 1 : 0);
