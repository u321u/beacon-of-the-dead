// Recast / Detour navigation mesh for enemy pathing (recast-navigation-js, MIT; Recast/Detour zlib; WebAssembly).
// Built from the same collision boxes as the 1 m nav grid (world._nav), so it blocks exactly what the grid blocks,
// but paths are real corner-to-corner routes around docks, buildings and props instead of grid steps.
// The mesh is built in a worker (navworker.js) and imported here, so a rebuild (load, a gate opening) never stalls a
// frame: the old mesh keeps steering until the new one arrives. The grid's flow field stays as the fallback: before
// the WASM is ready, if it fails to load, or if a query fails. This module is loaded lazily (game.js), off the title load.
import { init, NavMeshQuery, importNavMesh, getNavMeshPositionsAndIndices } from 'recast-navigation';

let ready = null, ok = false;
export function initRecast() {
  return ready || (ready = init().then(() => { ok = true; return true; }, (e) => { console.warn('Recast unavailable, enemies keep the grid pathing', e); return false; }));
}
export const recastReady = () => ok;

// metres -> voxels: cells 0.25 m across, 0.1 m tall
const CS = 0.25, CH = 0.1;
const CONFIG = {
  cs: CS, ch: CH,
  walkableSlopeAngle: 50,
  walkableHeight: Math.ceil(1.8 / CH),   // a standing Drowned (Zombie.height)
  walkableClimb: Math.floor(0.4 / CH),   // same step-up as world.collide(..., 0.4)
  walkableRadius: Math.ceil(0.45 / CS),  // zombies are 0.38 m, hounds 0.5 m
  maxEdgeLen: Math.round(12 / CS), maxSimplificationError: 1.3,
  minRegionArea: 8, mergeRegionArea: 20, maxVertsPerPoly: 6,
  detailSampleDist: CS * 6, detailSampleMaxError: CH,
};

// triangle soup: the ground (minus open water on the Terminal) plus every collider the grid would treat as solid
// (floors included: raised floors and steps are walkable tops, Recast works out which are reachable)
function geometry(W) {
  const P = [], I = []; const n = W.nav, b = W.bounds;
  const quad = (x0, z0, x1, z1, y) => { const k = P.length / 3; P.push(x0, y, z0, x0, y, z1, x1, y, z1, x1, y, z0); I.push(k, k + 1, k + 2, k, k + 2, k + 3); };  // +y facing
  const water = (wx, wz) => W.mapId === 'harbor' && wz < -59 && Math.abs(wx) > 5.4;
  for (let z = 0; z < n.h; z++) {
    let run = -1; const wz = n.oz + z + 0.5;
    for (let x = 0; x <= n.w; x++) {
      const dry = x < n.w && !water(n.ox + x + 0.5, wz);
      if (dry && run < 0) run = x;
      if (!dry && run >= 0) { quad(n.ox + run, n.oz + z, Math.min(b.maxX, n.ox + x), Math.min(b.maxZ, n.oz + z + 1), 0); run = -1; }
    }
  }
  let boxes = 0;
  for (const c of W.colliders) {
    if (c.off || c.noNav || c.minY > 2) continue;
    const k = P.length / 3; boxes++;
    for (const y of [c.minY, c.maxY]) P.push(c.minX, y, c.minZ, c.minX, y, c.maxZ, c.maxX, y, c.maxZ, c.maxX, y, c.minZ);
    // top (+y), bottom (-y), four sides
    I.push(k + 4, k + 5, k + 6, k + 4, k + 6, k + 7, k, k + 2, k + 1, k, k + 3, k + 2,
      k, k + 1, k + 5, k, k + 5, k + 4, k + 3, k + 7, k + 6, k + 3, k + 6, k + 2,
      k, k + 4, k + 7, k, k + 7, k + 3, k + 1, k + 2, k + 6, k + 1, k + 6, k + 5);
  }
  // stairs with a short tread: Recast's ledge filter drops every step, so lay a ramp over them (x0..x1, up from zLow to zHigh)
  for (const { x0, x1, zLow, zHigh, h } of W.navRamps || []) { const k = P.length / 3; P.push(x0, h, zHigh, x0, 0, zLow, x1, 0, zLow, x1, h, zHigh); I.push(...(zLow > zHigh ? [k, k + 1, k + 2, k, k + 2, k + 3] : [k, k + 2, k + 1, k, k + 3, k + 2])); }
  return { positions: new Float32Array(P), indices: new Uint32Array(I), boxes };
}

let worker = null, seq = 0, failed = false;
// Ask for a (re)build from W's colliders; done(R) runs on the main thread once the worker's mesh is imported.
// Only the newest request lands: one made while another is building replaces it.
export function requestRecast(W, done) {
  if (!ok || failed) return false;
  if (!worker) {
    try { worker = new Worker(new URL('./navworker.js', import.meta.url), { type: 'module' }); }
    catch (e) { failed = true; console.warn('Recast worker unavailable, enemies keep the grid pathing', e); return false; }
    worker.onerror = (e) => { failed = true; console.warn('Recast worker failed, enemies keep the grid pathing', e.message || e); };
  }
  const id = ++seq, t0 = performance.now(), { positions, indices, boxes } = geometry(W);
  worker.onmessage = (e) => {
    const m = e.data; if (m.id !== seq) return;   // a newer build is on its way
    if (!m.ok) { console.warn('Recast nav mesh failed:', m.error); return; }
    const t1 = performance.now(), r = importNavMesh(m.data); if (!r.navMesh) return;
    const query = new NavMeshQuery(r.navMesh);
    let tris = 0; try { tris = getNavMeshPositionsAndIndices(r.navMesh)[1].length / 3; } catch { /* stats only */ }
    done({ navMesh: r.navMesh, query, buildMs: Math.round(m.ms), importMs: +(performance.now() - t1).toFixed(1), totalMs: Math.round(performance.now() - t0), boxes, tris });
  };
  worker.postMessage({ id, positions, indices, config: CONFIG }, [positions.buffer, indices.buffer]);
  return true;
}
export function disposeRecast(R) { if (!R) return; try { R.query.destroy(); R.navMesh.destroy(); } catch { /* already gone */ } }
