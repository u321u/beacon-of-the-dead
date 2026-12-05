// Map edge check. Usage: node scripts/edges.mjs [port] [maps] [shotsDir]
// Needs a running server (npm run dev -- --port 5179, or vite preview). Opens every gate first, so every zone counts.
//   1. Walk: from points every 2 m along the inside of the boundary, the player sprints and jumps into the edge,
//      head-on and at 50 degrees either way, for 2.5 s each, at 60 fps and at the game's largest frame step (20 fps). Fails if the player's centre ever passes the inner face
//      of the boundary, or if the player stands higher than 3.3 m near the edge (eyes level with the wall tops).
//   2. Sight: from the same points and a ring 10 m further in, at standing eye height, it renders the view outward
//      with every surface that lies outside the boundary (more than `margin` past an inner face, or past the depth of
//      a cliff side) painted magenta, and the sky magenta too. Any magenta below the horizon means the player can
//      see out of the map there; the sightline is cast against the collision boxes to say where the gap is.
//      One-sided scenery is drawn with cyan back faces: a view mostly cyan means the eye is inside a model (a model
//      larger than its collision box), where the real game shows the outside through it. The views come from the
//      edge rings and from a 3 m grid over the whole map (every gate opened).
//      Each such view is saved to shotsDir if given.
// Exits 1 on any failure.
import { chromium } from 'playwright';
import fs from 'node:fs';

// inner faces of each map's boundary (the player's centre must stay inside); `margin`: how thick the boundary is;
// `cliff`: sides whose edge is a rock mass that runs the full width of the map, with its depth in metres.
const AREA = { depot: { minX: -61, maxX: 61, minZ: -62, maxZ: 61, margin: 3, cliff: { minZ: 40 } } };
const port = process.argv[2] || 5179;
const maps = (process.argv[3] || Object.keys(AREA).join(',')).split(',');
const shots = process.argv[4]; if (shots) fs.mkdirSync(shots, { recursive: true });
let fail = 0;
for (const map of maps) {
  const browser = await chromium.launch({ headless: false, args: ['--window-size=900,600', '--use-angle=vulkan', '--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage({ viewport: { width: 800, height: 500 } });
  const errors = []; page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text().slice(0, 160)); });
  await page.goto(`http://localhost:${port}/?map=${map}`);
  await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 300000 });
  const r = await page.evaluate(async (A0) => {
    const g = window.__game, W = g.world;
    // three.js classes taken from the game's own objects (the game does not put THREE on window)
    const THREE = { Vector3: g.player.pos.constructor, Color: g.scene.background.constructor, PerspectiveCamera: g.camera.constructor,
      WebGLRenderTarget: g._ensureComposer().renderTarget1.constructor, ShaderMaterial: W.rainMat.constructor }; g.startMode('zombies'); g.state = 'playing';
    const M = g.zmap; for (const gt of M.gates) if (!gt.opened) M.openGate(gt);
    const P = g.player, start = P.pos.clone(), dist = W.flowField(start.x, start.z), n = W.nav;
    const reachable = (x, z) => { for (let dz = -2; dz <= 2; dz++) for (let dx = -2; dx <= 2; dx++) { const [i, j] = W.cellOf(x + dx * 0.7, z + dz * 0.7); if (i >= 0 && j >= 0 && i < n.w && j < n.h && dist[j * n.w + i] !== 65535) return true; } return false; };
    const B = W.bounds;
    // points on a rectangle inset from the inner faces, each with its outward normal
    const ring = (ins, step) => { const pts = [], a = { minX: A0.minX + ins, maxX: A0.maxX - ins, minZ: A0.minZ + ins, maxZ: A0.maxZ - ins };
      for (let x = a.minX; x <= a.maxX; x += step) { pts.push([x, a.minZ, 0, -1]); pts.push([x, a.maxZ, 0, 1]); }
      for (let z = a.minZ; z <= a.maxZ; z += step) { pts.push([a.minX, z, -1, 0]); pts.push([a.maxX, z, 1, 0]); }
      return pts; };
    // put the player on the floor at (x, z), pushed out of anything it overlaps; null if that spot can't be reached
    const place = (x, z) => { const p = new THREE.Vector3(x, 0, z); let gy = 0; for (let k = 0; k < 4; k++) gy = W.collide(p, P.radius, 1.8, 0.45); p.y = gy; return reachable(p.x, p.z) ? p : null; };
    const IN = { lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, moveX: 0, moveY: -1, fire: false, firePressed: false, aim: false, jump: false, sprint: true, crouch: false, crouchPressed: false, reload: false, use: false, swap: false, slot: -1, cycle: 0, melee: false, grenade: false, tactical: false, overdrive: false };
    const walkFails = []; let walks = 0;
    for (const [x, z, nx, nz] of ring(1.5, 2)) {
      const p0 = place(x, z); if (!p0) continue;
      for (const off of [0, -0.87, 0.87]) for (const dt of [1 / 60, 0.05]) { // 0.05 s: the game's largest frame step
        walks++; P.pos.copy(p0); P.vel.set(0, 0, 0); P.grounded = true; P.yaw = Math.atan2(-nx, -nz) + off; P.pitch = 0;
        let worst = null;
        for (let f = 0; f < 2.5 / dt; f++) {
          P.hp = P.maxHp; const a = { ...IN, jump: f % Math.round(0.33 / dt) === 0 }; P.update(dt, a); P.yaw = Math.atan2(-nx, -nz) + off;
          const q = P.pos, out = Math.max(A0.minX - q.x, q.x - A0.maxX, A0.minZ - q.z, q.z - A0.maxZ);
          if (out > 0 && !worst) worst = `left the map at ${q.x.toFixed(1)},${q.z.toFixed(1)} (${out.toFixed(2)} m past the edge)`;
          if (P.grounded && q.y > 3.3 && !worst) worst = `stood ${q.y.toFixed(1)} m up at ${q.x.toFixed(1)},${q.z.toFixed(1)}`;
        }
        if (worst) walkFails.push(worst);
      }
    }
    // ---- sight ----
    const R = g.renderer, S = g.scene, hidden = [];
    for (const o of S.children) if (o !== W.root && o !== M.root && o.visible && !o.isLight) { o.visible = false; hidden.push(o); }
    W.root.traverse((o) => { if (o.visible && (o.isPoints || o.isLineSegments || (o.material && o.material.isShaderMaterial))) { o.visible = false; hidden.push(o); } });
    const bg = S.background, fog = S.fog, cl = A0.cliff || {};
    S.background = new THREE.Color(1, 0, 1); S.fog = null;
    // every mesh drawn grey (shaded by facing), magenta where the surface lies outside the boundary. One-sided meshes are
    // drawn two-sided with their back faces cyan: a back face nearest the eye means the eye is inside a model and the
    // real game would show whatever lies behind it.
    const mk = (two) => new THREE.ShaderMaterial({ toneMapped: false, side: 2,
      uniforms: { A: { value: [A0.minX, A0.maxX, A0.minZ, A0.maxZ] }, m: { value: A0.margin }, C: { value: [cl.minX || 0, cl.maxX || 0, cl.minZ || 0, cl.maxZ || 0] }, two: { value: two } },
      vertexShader: `varying vec3 vW; void main() { vec4 p = vec4(position, 1.0);
        #ifdef USE_INSTANCING
          p = instanceMatrix * p;
        #endif
        vec4 w = modelMatrix * p; vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: `uniform vec4 A, C; uniform float m, two; varying vec3 vW; void main() {
        bool ins = vW.x > A.x - m && vW.x < A.y + m && vW.z > A.z - m && vW.z < A.w + m;
        if ((C.x > 0. && vW.x < A.x && vW.x > A.x - C.x) || (C.y > 0. && vW.x > A.y && vW.x < A.y + C.y) ||
            (C.z > 0. && vW.z < A.z && vW.z > A.z - C.z) || (C.w > 0. && vW.z > A.w && vW.z < A.w + C.w)) ins = true;
        vec3 n = normalize(cross(dFdx(vW), dFdy(vW)));
        if (!ins) gl_FragColor = vec4(1.0, 0.0, 1.0, 1.0);
        else if (!gl_FrontFacing && two < 0.5) gl_FragColor = vec4(0.0, 1.0, 1.0, 1.0);
        else gl_FragColor = vec4(vec3(0.25 + 0.35 * abs(n.y) + 0.25 * abs(n.x)), 1.0); }` });
    const one = mk(0), both = mk(1), swapped = [];
    // scenery keeps its sidedness; the zombies layer (barriers, gates, machines) is furniture, never the edge: always grey
    for (const root of [W.root, M.root]) root.traverse((o) => { if (o.isMesh && o.visible && o.material && !o.isSkinnedMesh) { swapped.push([o, o.material]); const m0 = Array.isArray(o.material) ? o.material[0] : o.material; o.material = m0.side === 0 && root === W.root ? one : both; } });
    const Wd = 192, Hd = 96, rt = new THREE.WebGLRenderTarget(Wd, Hd), px = new Uint8Array(Wd * Hd * 4);
    const cam = new THREE.PerspectiveCamera(53, 2, 0.05, 1500); cam.rotation.order = 'YXZ';
    const horizon = Math.floor(Hd / 2); // rows counted from the bottom: everything below eye level
    const INSIDE = Wd * horizon / 6; // back faces filling a sixth of the lower half: the eye is inside a model (small one-sided bits stay quiet)
    const tanH = Math.tan(53 / 2 * Math.PI / 180), gaps = new Map();
    const sightFails = []; let views = 0; const frames = [];
    // edge rings face outward (5 headings); the grid over the whole map looks 4 ways (90 degree views overlap)
    const spots = [...ring(1.5, 2).map((q) => [...q, [-1.05, -0.52, 0, 0.52, 1.05]]), ...ring(10, 4).map((q) => [...q, [-1.05, -0.52, 0, 0.52, 1.05]])];
    for (let x = A0.minX + 2; x <= A0.maxX - 2; x += 3) for (let z = A0.minZ + 2; z <= A0.maxZ - 2; z += 3) spots.push([x, z, 0, -1, [0, 1.571, 3.142, -1.571]]);
    for (const [x, z, nx, nz, offs] of spots) {
      const p0 = place(x, z); if (!p0) continue;
      for (const off of offs) {
        views++; cam.position.set(p0.x, p0.y + 1.65, p0.z); cam.rotation.set(0, Math.atan2(-nx, -nz) + off, 0); cam.updateMatrixWorld();
        R.setRenderTarget(rt); R.render(S, cam); R.readRenderTargetPixels(rt, 0, 0, Wd, Hd, px); R.setRenderTarget(null);
        let cnt = 0, gi = -1, gj = -1, inside = 0; for (let j = 0; j < horizon; j++) for (let i = 0; i < Wd; i++) { const k = (j * Wd + i) * 4;
          if (px[k] > 220 && px[k + 1] < 40 && px[k + 2] > 220) { cnt++; if (j > gj) { gj = j; gi = i; } } else if (px[k] < 40 && px[k + 1] > 220 && px[k + 2] > 220) inside++; }
        if (inside >= INSIDE) { const key = 'in' + Math.round(p0.x / 3) * 3 + ',' + Math.round(p0.z / 3) * 3; const gp = gaps.get(key) || { at: [+p0.x.toFixed(1), +(p0.y + 1.65).toFixed(1), +p0.z.toFixed(1)], views: 0, px: 0, from: [+p0.x.toFixed(1), +p0.z.toFixed(1)], inside: true }; gp.views++; gp.px = Math.max(gp.px, inside); gaps.set(key, gp);
          sightFails.push({ x: +p0.x.toFixed(1), z: +p0.z.toFixed(1), yawDeg: Math.round(cam.rotation.y * 57.3), inside }); }
        if (cnt >= 3) {
          // where the gap is: the sightline through the magenta pixel nearest eye level, cast against the collision boxes.
          // It meets the solid boundary at the spot the visible walls fail to cover.
          const sx = ((gi + 0.5) / Wd * 2 - 1) * tanH * 2, sy = ((gj + 0.5) / Hd * 2 - 1) * tanH, cy = Math.cos(cam.rotation.y), sn = Math.sin(cam.rotation.y);
          const d = new THREE.Vector3(sx * cy - sn, sy, -sx * sn - cy).normalize(), hit = W.raycast(cam.position, d, 400);
          const q = hit ? cam.position.clone().addScaledVector(d, hit.t) : cam.position.clone().addScaledVector(d, 80);
          const at = [+q.x.toFixed(1), +q.y.toFixed(1), +q.z.toFixed(1)], key = [Math.round(q.x / 3) * 3, Math.round(q.z / 3) * 3].join(',');
          const gap = gaps.get(key) || { at, views: 0, px: 0, from: [+p0.x.toFixed(1), +p0.z.toFixed(1)] }; gap.views++; gap.px = Math.max(gap.px, cnt); gaps.set(key, gap);
          sightFails.push({ x: +p0.x.toFixed(1), z: +p0.z.toFixed(1), yawDeg: Math.round(cam.rotation.y * 57.3), px: cnt, gapAt: at });
        }
        if ((cnt >= 3 || inside >= INSIDE) && frames.length < 80) { const c = document.createElement('canvas'); c.width = Wd; c.height = Hd; const id = c.getContext('2d').createImageData(Wd, Hd);
            for (let j = 0; j < Hd; j++) for (let i = 0; i < Wd * 4; i++) { const v = px[(Hd - 1 - j) * Wd * 4 + i]; id.data[j * Wd * 4 + i] = i % 4 === 3 ? 255 : v; }
            const cx = c.getContext('2d'); cx.putImageData(id, 0, 0); cx.fillStyle = '#0f0'; cx.fillRect(0, Hd - horizon, Wd, 1); cx.fillText(`${p0.x.toFixed(0)},${p0.z.toFixed(0)} yaw ${Math.round(cam.rotation.y * 57.3)}`, 3, 10); frames.push(c.toDataURL('image/png')); }
      }
    }
    for (const [o, m0] of swapped) o.material = m0; one.dispose(); both.dispose(); S.background = bg; S.fog = fog; for (const o of hidden) o.visible = true; rt.dispose();
    return { walks, walkFails, views, sightFails, frames, gaps: [...gaps.values()] };
  }, AREA[map]);
  if (shots) r.frames.forEach((d, i) => fs.writeFileSync(`${shots}/${map}-sight-${String(i).padStart(2, '0')}.png`, Buffer.from(d.split(',')[1], 'base64')));
  const bad = r.walkFails.length + r.sightFails.length + errors.length;
  console.log(`${map}: ${r.walks} walks into the edge, ${r.walkFails.length} got out; ${r.views} views, ${r.sightFails.length} saw out of the map or through a model; console errors ${errors.length}`);
  for (const w of r.walkFails.slice(0, 20)) console.log('  WALK ', w);
  for (const s of r.gaps) console.log(s.inside ? `  INSIDE a model standing at ${s.from.join(',')} (${s.views} view(s))` : `  GAP at x,y,z ${s.at.join(',')}: seen from ${s.views} view(s), e.g. standing at ${s.from.join(',')}`);
  for (const e of errors.slice(0, 5)) console.log('  ERROR', e);
  console.log(bad ? `${map}: FAIL` : `${map}: PASS`); if (bad) fail = 1;
  await browser.close();
        }
process.exit(fail);
