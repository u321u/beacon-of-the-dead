// usage: node hound.mjs url map [scan]  One hound per player spot, real AI + collision, 12 s each. Counts spots where it never gets within bite range with nothing solid (fence, wall) between.
import { chromium } from 'file:///C:/Users/manue/node_modules/playwright/index.mjs'; import fs from 'node:fs';
const [url, map = 'harbor', out = 'hound.json', list] = process.argv.slice(2); const b = await chromium.launch({ headless: false, args: ['--use-angle=vulkan', '--disable-background-timer-throttling', '--disable-renderer-backgrounding'] }); const p = await b.newPage(); const e = []; p.on('pageerror', (x) => e.push(x.message));
await p.goto(`${url}/?map=${map}`); await p.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 90000 });
const r = await p.evaluate(async (list) => {
  const g = window.__game; g.startMode('zombies'); await new Promise((r) => setTimeout(r, 2500)); g.state = 'paused'; const W = g.world, Z = g.zmap, P = g.player, M = g.mode;
  for (const q of Z.gates) if (!q.opened) Z.openGate(q);
  for (const b of [...g.bots]) b.alive = false; g.bots.length = 0;
  M.dogRound = true; M.round = 5; M._spawnOne(); const H = g.bots.find((b) => b.type === 'dog'); if (!H) return { err: 'no hound' };
  H.alive = true; g.bots.length = 0; g.bots.push(H); H._combat0 = H._combat; g.damage = () => {}; g.state = 'paused';
  const top = (x, z, maxStep) => 0;
  // standable spots: ground, then tops you can jump to from a standable spot (1.09 m jump + 0.45 m step)
  const S = 1, B = W.bounds, free = (x, y, z) => !W.colliders.some((c) => !c.off && c.maxY > y + 0.45 && c.minY < y + 1.8 && c.minX < x + 0.35 && c.maxX > x - 0.35 && c.minZ < z + 0.35 && c.maxZ > z - 0.35);
  const tops = new Map(), key = (x, y, z) => `${x}|${y.toFixed(2)}|${z}`; const water = (x, z) => W.mapId === 'harbor' && z < -58.5 && Math.abs(x) > 5.2;
  const cand = []; for (let x = Math.ceil(B.minX) + 1.5; x < B.maxX - 1; x += S) for (let z = Math.ceil(B.minZ) + 1.5; z < B.maxZ - 1; z += S) { const ys = new Set([0]); for (const c of W.colliders) if (!c.off && (c.floor || c.maxY <= (W.climbCap || 99)) && c.maxY > 0.05 && c.maxY < 9 && x > c.minX - 0.15 && x < c.maxX + 0.15 && z > c.minZ - 0.15 && z < c.maxZ + 0.15) ys.add(+c.maxY.toFixed(2)); for (const y of ys) if (!water(x, z) && free(x, y, z)) cand.push({ x, y, z }); }
  // thin tops a 1 m grid can miss
  for (const c of W.colliders) if (!c.off && (c.floor || c.maxY <= (W.climbCap || 99)) && c.maxY > 0.3 && c.maxY < 5) { const x = (c.minX + c.maxX) / 2, z = (c.minZ + c.maxZ) / 2; if (!water(x, z) && free(x, c.maxY, z)) cand.push({ x, y: +c.maxY.toFixed(2), z, mid: 1, mat: c.mat }); }
  const L = P.pos.clone(); const open = [cand.reduce((a, c) => (c.y === 0 && Math.hypot(c.x - L.x, c.z - L.z) < Math.hypot(a.x - L.x, a.z - L.z) ? c : a), { x: 999, z: 999 })]; open[0].ok = 1;
  const hash = new Map(); for (const c of cand) { const k = `${Math.floor(c.x / 4)}|${Math.floor(c.z / 4)}`; (hash.get(k) || hash.set(k, []).get(k)).push(c); }
  const clearAir = (a, c) => { const y = Math.max(a.y, c.y) + 0.05; for (let i = 1; i < 6; i++) { const x = a.x + (c.x - a.x) * i / 6, z = a.z + (c.z - a.z) * i / 6; if (W.colliders.some((q) => !q.off && q.maxY > Math.min(y + 0.45, a.y + 1.5) && q.minY < y + 1.7 && q.minX < x + 0.3 && q.maxX > x - 0.3 && q.minZ < z + 0.3 && q.maxZ > z - 0.3)) return false; } return true; };
  while (open.length) { const a = open.pop(); for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const c of hash.get(`${Math.floor(a.x / 4) + i}|${Math.floor(a.z / 4) + j}`) || []) { if (c.ok || c.y - a.y > 1.5) continue; const d = Math.hypot(c.x - a.x, c.z - a.z); if (d > (c.y > a.y + 0.4 ? 2.3 : 1.6)) continue; if (clearAir(a, c)) { c.ok = 1; open.push(c); } } }
  const all = cand.filter((c) => c.ok); const nearFence = (c) => W.colliders.some((q) => q.fence && c.x > q.minX - 3 && c.x < q.maxX + 3 && c.z > q.minZ - 3 && c.z < q.maxZ + 3);
  let spots = list ? JSON.parse(list).map(([x, y, z]) => ({ x, y, z })) : all.filter((c) => c.y > 0.3 || nearFence(c) || (Math.round(c.x) % 4 === 0 && Math.round(c.z) % 4 === 0));
  const CAP = 300, LG = spots.filter((c) => c.y > 0.3 && c.y < 1.7), HI = spots.filter((c) => c.y >= 1.7), GR = spots.filter((c) => c.y <= 0.3), samp = (a, n) => a.filter((_, i) => i % Math.max(1, Math.ceil(a.length / n)) === 0); if (!list) spots = [...samp(LG, 130), ...samp(GR, 150), ...samp(HI, 40)]; const T0 = performance.now();
  // solid between hound and player, not counting what the player stands on
  const blocked = (a, t) => W.colliders.some((q) => { if (q.off || q.maxY < a.y + 0.45 || q.minY > a.y + 0.9) return false; if (q.maxY <= t.y + 0.1 && t.x > q.minX - 0.4 && t.x < q.maxX + 0.4 && t.z > q.minZ - 0.4 && t.z < q.maxZ + 0.4) return false; let t0 = 0, t1 = 1; for (const [p0, d, lo, hi] of [[a.x, t.x - a.x, q.minX, q.maxX], [a.z, t.z - a.z, q.minZ, q.maxZ]]) { if (Math.abs(d) < 1e-6) { if (p0 < lo || p0 > hi) return false; continue; } let u = (lo - p0) / d, v = (hi - p0) / d; if (u > v) [u, v] = [v, u]; t0 = Math.max(t0, u); t1 = Math.min(t1, v); if (t0 > t1) return false; } return true; });
  for (let i = 0; i < 400 && !W.recast; i++) { g.steer(H, P, H.flowDir); g.gameTime += 0.02; await new Promise((r) => setTimeout(r, 20)); }
  const ground = all.filter((c) => c.y === 0), bad = []; let n = 0, bites = 0; H.target = P; H.pickTarget = () => { H.target = P; };
  for (const s of spots) { if (performance.now() - T0 > 400000) break;
    // start it across the nearest fence when there is one, else 8-12 m away
    let st = ground.filter((c) => { const d = Math.hypot(c.x - s.x, c.z - s.z); return d > 3 && d < 11; }); const f = st.filter((c) => W.colliders.some((q) => q.fence && blocked({ x: c.x, y: 0, z: c.z }, s) && ((q.maxX - q.minX < 1 && (c.x - q.minX) * (s.x - q.minX) < 0) || (q.maxZ - q.minZ < 1 && (c.z - q.minZ) * (s.z - q.minZ) < 0)))); if (f.length) st = f; if (!st.length) continue;
    const a = st[(n * 37) % st.length]; P.pos.set(s.x, s.y, s.z); P.alive = true; H.pos.set(a.x, 0, a.z); H.vel.set(0, 0, 0); H.navPath = null; H.retreatT = 0; H.biteT = 0; H.biteCD = 0; H.stuckT = 0; H.hp = H.maxHp; H.alive = true; g.gameTime += 1; let ok = false, best = 99;
    for (let k = 0; k < 60 * 40; k++) { g.gameTime += 1 / 60; H.update(1 / 60); const d = Math.hypot(H.pos.x - s.x, H.pos.z - s.z); if (d < best) best = d; if (H.biteT > 0 && d < 2.5 && !blocked(H.pos, s) && Math.abs(s.y - H.pos.y) < 1.7) { ok = true; break; } }
    n++; if (!ok) bad.push({ x: +s.x.toFixed(1), y: s.y, z: +s.z.toFixed(1), from: [a.x, a.z], end: [+H.pos.x.toFixed(1), +H.pos.y.toFixed(1), +H.pos.z.toFixed(1)], best: +best.toFixed(2), mat: s.mat });
    if (n % 20 === 0) await new Promise((r) => setTimeout(r, 0));
  }
  return { tested: n, bad, recast: !!W.recast, concrete: W.colliders.filter((c) => c.mat === 'concrete').map((c) => [(c.minX + c.maxX) / 2, c.maxY, (c.minZ + c.maxZ) / 2, c.maxX - c.minX, c.maxZ - c.minZ].map((v) => +v.toFixed(1))), highs: all.filter((c) => c.y > 1.7).length };
}, list);
if (r.err) console.log(JSON.stringify(r)); else { fs.writeFileSync(out, JSON.stringify(r)); console.log(map, 'tested', r.tested, 'bad', r.bad.length, 'ground', r.bad.filter((b) => b.y < 0.3).length, 'low ledges', r.bad.filter((b) => b.y >= 0.3 && b.y <= 1.7).length, 'high', r.bad.filter((b) => b.y > 1.7).length, 'recast', r.recast, 'climbable high spots', r.highs, 'errors', e.length); console.log(JSON.stringify(r.concrete)); console.log(JSON.stringify(r.bad.filter((_, i) => i % Math.ceil(r.bad.length / 14) === 0))); } await b.close();
