import * as THREE from 'three';

function canvas(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return [c, c.getContext('2d')]; }
function rand(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
// value noise
function makeNoise(seed) {
  const r = rand(seed); const P = 256; const g = new Float32Array(P * P); for (let i = 0; i < g.length; i++) g[i] = r();
  const at = (x, y) => g[((y & (P - 1)) * P) + (x & (P - 1))];
  const sm = (t) => t * t * (3 - 2 * t);
  const n = (x, y) => { const xi = Math.floor(x), yi = Math.floor(y); const xf = sm(x - xi), yf = sm(y - yi); const a = at(xi, yi), b = at(xi + 1, yi), c = at(xi, yi + 1), d = at(xi + 1, yi + 1); return a + (b - a) * xf + (c - a) * yf + (a - b - c + d) * xf * yf; };
  return (x, y, oct = 4) => { let v = 0, amp = 0.5, f = 1; for (let o = 0; o < oct; o++) { v += n(x * f, y * f) * amp; amp *= 0.5; f *= 2; } return v; };
}

function tex(c, { repeat = 1, srgb = true, aniso = 8 } = {}) {
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat, repeat);
  t.anisotropy = aniso; if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.needsUpdate = true; return t;
}
function heightToNormal(hc, strength = 2) {
  const w = hc.width, h = hc.height; const src = hc.getContext('2d').getImageData(0, 0, w, h).data;
  const [c, x] = canvas(w, h); const img = x.createImageData(w, h); const o = img.data;
  const H = (i, j) => src[(((j + h) % h) * w + ((i + w) % w)) * 4] / 255;
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const dx = (H(i + 1, j) - H(i - 1, j)) * strength, dy = (H(i, j + 1) - H(i, j - 1)) * strength;
    const l = Math.hypot(dx, dy, 1); const k = (j * w + i) * 4;
    o[k] = (-dx / l * 0.5 + 0.5) * 255; o[k + 1] = (dy / l * 0.5 + 0.5) * 255; o[k + 2] = (1 / l * 0.5 + 0.5) * 255; o[k + 3] = 255;
  }
  x.putImageData(img, 0, 0); return c;
}

// Fine surface detail for the first-person guns, as tiling normal maps on the guns' box-projected UVs (1 UV unit =
// 12.5 cm): polymer stippling, brushed / bead-blasted metal, wood grain. Read up close, invisible at a distance.
let GUN_DN;
export function gunDetailNormals() {
  if (GUN_DN) return GUN_DN;
  const S = 256, N = makeNoise(31), r = rand(77);
  const make = (fn, strength) => { const [c, x] = canvas(S, S); const img = x.createImageData(S, S);
    for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const v = Math.max(0, Math.min(1, fn(i, j))) * 255, k = (j * S + i) * 4; img.data[k] = img.data[k + 1] = img.data[k + 2] = v; img.data[k + 3] = 255; }
    x.putImageData(img, 0, 0); const t = tex(heightToNormal(c, strength), { srgb: false }); return t; };
  // stippling: dense round bumps (~1 mm) laid on a jittered grid so it reads like moulded texture, not noise
  const bumps = new Float32Array(S * S);
  for (let gy = 0; gy < S; gy += 5) for (let gx = 0; gx < S; gx += 5) {
    const cx = gx + r() * 4, cy = gy + r() * 4, rad = 1.6 + r() * 0.9;
    for (let y = Math.floor(cy - 3); y <= cy + 3; y++) for (let x = Math.floor(cx - 3); x <= cx + 3; x++) { const d = Math.hypot(x - cx, y - cy) / rad; if (d < 1) { const k = ((y + S) % S) * S + ((x + S) % S); bumps[k] = Math.max(bumps[k], Math.sqrt(1 - d * d)); } }
  }
  GUN_DN = {
    stipple: make((i, j) => 0.3 + bumps[j * S + i] * 0.6, 2.2),
    brushed: make((i, j) => 0.5 + (N(i * 0.02, j * 1.2, 3) - 0.5) * 0.5 + (N(i * 0.5, j * 0.5, 2) - 0.5) * 0.12, 1.4),   // long streaks along u
    grain: make((i, j) => 0.5 + Math.sin(i * 0.09 + N(i * 0.01, j * 0.06, 4) * 9) * 0.25 + (N(i * 0.2, j * 0.02, 2) - 0.5) * 0.3, 1.6),
  };
  return GUN_DN;
}

export function concreteTextures(quality) {
  const S = quality === 'low' ? 512 : 1024; const N = makeNoise(7);
  const [ca, a] = canvas(S, S); const [cr, r] = canvas(S, S); const [ch, hh] = canvas(S, S);
  const ia = a.createImageData(S, S), ir = r.createImageData(S, S), ih = hh.createImageData(S, S);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    const u = x / S * 8, v = y / S * 8;
    const n1 = N(u, v, 5), n2 = N(u * 4 + 9, v * 4 + 3, 3), grit = Math.random();
    const puddle = N(u * 0.35 + 40, v * 0.35 + 11, 3); // wet patches
    const wet = Math.min(1, Math.max(0, (puddle - 0.42) * 4));
    const stain = Math.max(0, N(u * 0.8 + 7, v * 0.8 + 3, 4) - 0.55) * 60;
    let base = 92 + n1 * 26 + n2 * 9 + grit * 5 - wet * 26 - stain;
    const k = (y * S + x) * 4;
    ia.data[k] = base * 0.97; ia.data[k + 1] = base * 0.95; ia.data[k + 2] = base * 0.94; ia.data[k + 3] = 255;
    const rough = 0.7 - wet * 0.55 - n2 * 0.08 + grit * 0.04;
    ir.data[k] = ir.data[k + 1] = ir.data[k + 2] = Math.max(0.05, Math.min(1, rough)) * 255; ir.data[k + 3] = 255;
    const hgt = n2 * 0.6 + grit * 0.4 - wet * 0.5;
    ih.data[k] = ih.data[k + 1] = ih.data[k + 2] = Math.max(0, hgt) * 255; ih.data[k + 3] = 255;
  }
  a.putImageData(ia, 0, 0); r.putImageData(ir, 0, 0); hh.putImageData(ih, 0, 0);
  // slab joints
  for (const ctx of [a]) { ctx.strokeStyle = 'rgba(25,20,20,0.7)'; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(0, 1); ctx.lineTo(S, 1); ctx.moveTo(1, 0); ctx.lineTo(1, S); ctx.stroke(); }
  r.fillStyle = 'rgb(240,240,240)'; r.fillRect(0, 0, S, 3); r.fillRect(0, 0, 3, S);
  return { map: tex(ca), roughnessMap: tex(cr, { srgb: false }), normalMap: tex(heightToNormal(ch, 3), { srgb: false }) };
}

export function containerTextures() {
  const W = 512, H = 256; const N = makeNoise(21);
  // albedo: white base (tinted per instance), corrugation shading, rust streaks, grime
  const [ca, a] = canvas(W, H); const img = a.createImageData(W, H);
  const [ch, hctx] = canvas(W, H); const himg = hctx.createImageData(W, H);
  const [cr, rctx] = canvas(W, H); const rimg = rctx.createImageData(W, H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const rib = Math.sin(x / W * Math.PI * 2 * 24); const ribH = rib > 0.3 ? 1 : rib < -0.3 ? 0 : (rib + 0.3) / 0.6;
    const n = N(x / 40, y / 40, 4); const streak = N(x / 6, y / 120, 3);
    const rust = Math.max(0, (N(x / 30 + 50, y / 30, 4) - 0.55) * 3) + Math.max(0, streak - 0.62) * 2 * (y / H);
    const grime = (y / H) * 0.35 + n * 0.25;
    const k = (y * W + x) * 4;
    const shade = 0.8 + ribH * 0.2;
    let cR = 225 * shade * (1 - grime * 0.6), cG = 225 * shade * (1 - grime * 0.6), cB = 225 * shade * (1 - grime * 0.65);
    const rr = Math.min(1, rust);
    cR = cR * (1 - rr) + 120 * rr; cG = cG * (1 - rr) + 62 * rr; cB = cB * (1 - rr) + 38 * rr;
    img.data[k] = cR; img.data[k + 1] = cG; img.data[k + 2] = cB; img.data[k + 3] = 255;
    const h = ribH * 0.85 + n * 0.1; himg.data[k] = himg.data[k + 1] = himg.data[k + 2] = h * 255; himg.data[k + 3] = 255;
    const ro = 0.55 + rr * 0.35 + n * 0.1 - (y < H * 0.15 ? 0.15 : 0); // wet tops slightly glossier
    rimg.data[k] = ro * 255; rimg.data[k + 1] = ro * 255; rimg.data[k + 2] = ro * 255; rimg.data[k + 3] = 255;
  }
  a.putImageData(img, 0, 0); hctx.putImageData(himg, 0, 0); rctx.putImageData(rimg, 0, 0);
  // frame rails & corner castings
  a.fillStyle = 'rgba(40,30,28,0.55)'; a.fillRect(0, 0, W, 10); a.fillRect(0, H - 12, W, 12); a.fillRect(0, 0, 8, H); a.fillRect(W - 8, 0, 8, H);
  // unbranded stencil block (generic ID plate, no logos)
  a.fillStyle = 'rgba(30,25,25,0.55)'; a.font = 'bold 18px monospace'; a.fillText('DLTU 40 1294 7', 24, 40); a.font = 'bold 12px monospace'; a.fillText('MAX GROSS 30480 KG', 24, 60);
  return { map: tex(ca), normalMap: tex(heightToNormal(ch, 4), { srgb: false }), roughnessMap: tex(cr, { srgb: false }) };
}

export function metalTexture(seed = 3, base = [180, 180, 180]) {
  const S = 256; const N = makeNoise(seed); const [c, x] = canvas(S, S); const img = x.createImageData(S, S);
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
    const n = N(i / 20, j / 20, 4); const k = (j * S + i) * 4; const f = 0.75 + n * 0.35;
    img.data[k] = base[0] * f; img.data[k + 1] = base[1] * f; img.data[k + 2] = base[2] * f; img.data[k + 3] = 255;
  }
  x.putImageData(img, 0, 0); return tex(c);
}

export function fabricTexture(seed, col) {
  const S = 128; const N = makeNoise(seed); const [c, x] = canvas(S, S); const img = x.createImageData(S, S);
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
    const weave = ((i + j) % 4 < 2 ? 0.92 : 1) * ((i - j + 400) % 6 < 3 ? 0.95 : 1);
    const n = N(i / 10, j / 10, 3); const f = weave * (0.8 + n * 0.35); const k = (j * S + i) * 4;
    img.data[k] = col[0] * f; img.data[k + 1] = col[1] * f; img.data[k + 2] = col[2] * f; img.data[k + 3] = 255;
  }
  x.putImageData(img, 0, 0); const t = tex(c); t.repeat.set(3, 3); return t;
}

export function laneMarkingTexture() {
  const [c, x] = canvas(64, 512); x.clearRect(0, 0, 64, 512);
  const N = makeNoise(5);
  const img = x.createImageData(64, 512);
  for (let j = 0; j < 512; j++) for (let i = 0; i < 64; i++) {
    const n = N(i / 6, j / 6, 3); const k = (j * 64 + i) * 4; const dash = (j % 256) < 170;
    const a = dash ? Math.max(0, Math.min(1, (n - 0.25) * 2.2)) : 0;
    img.data[k] = 225; img.data[k + 1] = 170; img.data[k + 2] = 40; img.data[k + 3] = a * 200;
  }
  x.putImageData(img, 0, 0); const t = tex(c); return t;
}

export function softDot() {
  const [c, x] = canvas(64, 64); const g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.35, 'rgba(255,255,255,0.6)'); g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g; x.fillRect(0, 0, 64, 64); const t = new THREE.CanvasTexture(c); return t;
}
export function smokePuff() {
  const [c, x] = canvas(128, 128); const N = makeNoise(77); const img = x.createImageData(128, 128);
  for (let j = 0; j < 128; j++) for (let i = 0; i < 128; i++) {
    const d = Math.hypot(i - 64, j - 64) / 64; const n = N(i / 14, j / 14, 4);
    const a = Math.max(0, 1 - d) ** 1.5 * (0.5 + n * 0.8); const k = (j * 128 + i) * 4;
    img.data[k] = img.data[k + 1] = img.data[k + 2] = 255; img.data[k + 3] = Math.min(255, a * 255);
  }
  x.putImageData(img, 0, 0); return new THREE.CanvasTexture(c);
}
export function bulletHole() {
  const [c, x] = canvas(64, 64);
  let g = x.createRadialGradient(32, 32, 0, 32, 32, 30); g.addColorStop(0, 'rgba(10,8,8,1)'); g.addColorStop(0.18, 'rgba(15,12,12,0.95)'); g.addColorStop(0.3, 'rgba(60,55,50,0.6)'); g.addColorStop(1, 'rgba(40,35,30,0)');
  x.fillStyle = g; x.fillRect(0, 0, 64, 64);
  x.strokeStyle = 'rgba(20,16,14,0.5)'; x.lineWidth = 1.2;
  for (let k = 0; k < 7; k++) { const a = Math.random() * 6.28; x.beginPath(); x.moveTo(32, 32); x.lineTo(32 + Math.cos(a) * (10 + Math.random() * 16), 32 + Math.sin(a) * (10 + Math.random() * 16)); x.stroke(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
export function scorch() {
  const [c, x] = canvas(256, 256); const N = makeNoise(31); const img = x.createImageData(256, 256);
  for (let j = 0; j < 256; j++) for (let i = 0; i < 256; i++) {
    const d = Math.hypot(i - 128, j - 128) / 128; const n = N(i / 18, j / 18, 4);
    const a = Math.max(0, 1 - d * (0.8 + n * 0.5)); const k = (j * 256 + i) * 4;
    img.data[k] = 12; img.data[k + 1] = 9; img.data[k + 2] = 8; img.data[k + 3] = Math.min(255, a * 1.6 * 255);
  }
  x.putImageData(img, 0, 0); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
export function redDotReticle() {
  const [c, x] = canvas(128, 128); x.clearRect(0, 0, 128, 128);
  const g = x.createRadialGradient(64, 64, 0, 64, 64, 10); g.addColorStop(0, 'rgba(255,60,40,1)'); g.addColorStop(0.45, 'rgba(255,30,20,0.9)'); g.addColorStop(1, 'rgba(255,0,0,0)');
  x.fillStyle = g; x.beginPath(); x.arc(64, 64, 10, 0, 7); x.fill();
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
export function skyTexture() { return null; }
export function ringTexture() {
  const [c, x] = canvas(128, 128); const g = x.createRadialGradient(64, 64, 40, 64, 64, 64);
  g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(0.7, 'rgba(255,255,255,0.9)'); g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g; x.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c);
}
export function hazardTexture() {
  const [c, x] = canvas(128, 32); x.fillStyle = '#d9a21e'; x.fillRect(0, 0, 128, 32); x.fillStyle = '#1a1612';
  for (let i = -32; i < 160; i += 32) { x.beginPath(); x.moveTo(i, 32); x.lineTo(i + 16, 32); x.lineTo(i + 32, 0); x.lineTo(i + 16, 0); x.fill(); }
  return tex(c);
}
