// Audio engine: recorded SFX (public/audio) with layered synthesized fallbacks, music sequencer, and buses
// (music / world / ui) so pause and game-over can silence the right things.
const SR = 44100;

function rnd(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

class Buf {
  constructor(dur) { this.n = Math.floor(dur * SR); this.d = new Float32Array(this.n); }
  add(fn, start = 0, dur = null) {
    const s0 = Math.floor(start * SR); const n = dur == null ? this.n - s0 : Math.min(this.n - s0, Math.floor(dur * SR));
    for (let i = 0; i < n; i++) this.d[s0 + i] += fn(i / SR, i, n);
    return this;
  }
  lp(cut) { // one-pole lowpass
    const a = Math.exp(-2 * Math.PI * cut / SR); let y = 0;
    for (let i = 0; i < this.n; i++) { y = (1 - a) * this.d[i] + a * y; this.d[i] = y; } return this;
  }
  hp(cut) {
    const a = Math.exp(-2 * Math.PI * cut / SR); let y = 0, px = 0;
    for (let i = 0; i < this.n; i++) { const x = this.d[i]; y = a * (y + x - px); px = x; this.d[i] = y; } return this;
  }
  drive(k) { for (let i = 0; i < this.n; i++) this.d[i] = Math.tanh(this.d[i] * k) / Math.tanh(k); return this; }
  norm(peak = 0.9) { let m = 0; for (let i = 0; i < this.n; i++) m = Math.max(m, Math.abs(this.d[i])); if (m > 0) { const g = peak / m; for (let i = 0; i < this.n; i++) this.d[i] *= g; } return this; }
  fade(t = 0.01) { const n = Math.floor(t * SR); for (let i = 0; i < n && i < this.n; i++) { this.d[this.n - 1 - i] *= i / n; } return this; }
  mix(other, g = 1, start = 0) { const s0 = Math.floor(start * SR); for (let i = 0; i < other.n && s0 + i < this.n; i++) this.d[s0 + i] += other.d[i] * g; return this; }
  toAudio() { const b = new AudioBuffer({ length: this.n, sampleRate: SR, numberOfChannels: 1 }); b.copyToChannel(this.d, 0); return b; }
}

const env = (t, a, d) => (t < a ? t / a : Math.exp(-(t - a) / d));
function bandpass(src, f, q) {
  const w = 2 * Math.PI * f / SR, al = Math.sin(w) / (2 * q), b0 = al, b2 = -al, a0 = 1 + al, a1 = -2 * Math.cos(w), a2 = 1 - al;
  const out = new Buf(src.n / SR); let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  for (let i = 0; i < src.n; i++) { const x = src.d[i]; const y = (b0 * x + b2 * x2 - a1 * y1 - a2 * y2) / a0; out.d[i] = y; x2 = x1; x1 = x; y2 = y1; y1 = y; }
  return out;
}
// formant "voice": rasping glottal saw through vowel resonators
function voice(dur, seed, f0, f0end, formants, shape, rasp = 0.4) {
  const r = rnd(seed); let ph = 0;
  const src = new Buf(dur).add((t) => { const f = f0 + (f0end - f0) * (t / dur) + Math.sin(t * 31) * 6 + (r() - 0.5) * 8; ph += f / SR; return ((ph % 1) * 2 - 1) * (1 - rasp) + (r() * 2 - 1) * rasp; });
  const out = new Buf(dur); for (const [f, q, g] of formants) out.mix(bandpass(src, f, q), g);
  for (let i = 0; i < out.n; i++) out.d[i] *= shape(i / SR);
  return out;
}
function noiseBuf(dur, seed, shape) { const r = rnd(seed); return new Buf(dur).add((t) => (r() * 2 - 1) * shape(t)); }
function sweep(dur, f0, f1, decay, k = 6) {
  let ph = 0; return new Buf(dur).add((t) => { const f = f1 + (f0 - f1) * Math.exp(-t * k); ph += 2 * Math.PI * f / SR; return Math.sin(ph) * env(t, 0.002, decay); });
}
function metal(dur, base, seed, decay) {
  const r = rnd(seed); const parts = [1, 2.76, 5.4, 8.93, 13.3].map((m) => [base * m * (0.97 + r() * 0.06), r() * 6]);
  return new Buf(dur).add((t) => { let s = 0; for (let k = 0; k < parts.length; k++) s += Math.sin(2 * Math.PI * parts[k][0] * t + parts[k][1]) / (k + 1); return s * env(t, 0.001, decay); });
}
function upShot(dur, seed, o) {
  const [z0, z1] = o.zing, [t0, t1] = o.thump; let ph = 0, ph2 = 0;
  const zing = new Buf(dur).add((t) => { const f = z1 + (z0 - z1) * Math.exp(-t * 22); ph += 2 * Math.PI * f * (1 + 0.035 * Math.sin(t * 2 * Math.PI * 38)) / SR; ph2 += 2 * Math.PI * f * 1.503 / SR;
    return (Math.sin(ph) + 0.45 * Math.sign(Math.sin(ph2)) * 0.5) * env(t, 0.0015, 0.09); });
  const r = rnd(seed * 97 + 5); let hold = 0, k = 0;   // crackle: sample-and-hold bursts, like arcing electricity
  const crackle = new Buf(dur).add((t, i) => { if (i % Math.floor(SR / 2600) === 0) { hold = r() * 2 - 1; k = r() < 0.35 ? 1 : 0.15; } return hold * k * env(t, 0.002, 0.05); }).hp(900);
  const snap = noiseBuf(dur, seed + 40, (t) => env(t, 0.0004, 0.01)).hp(2400);
  return new Buf(dur).mix(sweep(dur, t0, t1, 0.11, 24), 1.3).mix(zing, 0.75).mix(bandpass(crackle, 3200, 1.2), o.crackle).mix(snap, 0.6)
    .mix(metal(dur, 1730, seed + 50, 0.16), 0.22).mix(noiseBuf(dur, seed + 60, (t) => env(t, 0.03, 0.2) * 0.25).lp(900), 0.6)
    .drive(1.8).norm(0.95).fade(0.06);
}

// ---------- SFX recipes, grouped by loading stage ----------
const RECIPES = {
  core: {
    ar_shot: () => {
      const crack = noiseBuf(0.5, 1, (t) => env(t, 0.0005, 0.018)).hp(1800);
      const body = noiseBuf(0.5, 2, (t) => env(t, 0.001, 0.07)).lp(1400);
      const thump = sweep(0.5, 180, 48, 0.07, 30);
      const tail = noiseBuf(0.5, 3, (t) => env(t, 0.02, 0.18) * 0.35).lp(700);
      const click = sweep(0.05, 3200, 2400, 0.006);
      return new Buf(0.5).mix(crack, 0.9).mix(body, 0.8).mix(thump, 1.1).mix(tail, 0.6).mix(click, 0.2).drive(2.2).norm(0.95).fade(0.05);
    },
    sg_shot: () => {
      const crack = noiseBuf(0.9, 4, (t) => env(t, 0.0005, 0.03)).hp(1200);
      const body = noiseBuf(0.9, 5, (t) => env(t, 0.001, 0.16)).lp(900);
      const thump = sweep(0.9, 140, 36, 0.16, 18);
      const tail = noiseBuf(0.9, 6, (t) => env(t, 0.03, 0.35) * 0.4).lp(500);
      return new Buf(0.9).mix(crack, 0.8).mix(body, 1).mix(thump, 1.3).mix(tail, 0.7).drive(2.6).norm(0.98).fade(0.1);
    },
    sg_pump: () => new Buf(0.32).mix(noiseBuf(0.1, 7, (t) => env(t, 0.001, 0.02)).hp(900), 0.8).mix(metal(0.12, 900, 8, 0.03), 0.5, 0.0).mix(noiseBuf(0.1, 9, (t) => env(t, 0.001, 0.02)).hp(700), 0.9, 0.17).mix(metal(0.12, 700, 10, 0.03), 0.6, 0.17).norm(0.6),
    rl_shot: () => {
      const thump = sweep(1.4, 120, 30, 0.25, 10);
      const whoosh = noiseBuf(1.4, 11, (t) => env(t, 0.05, 0.5)).lp(1600).hp(200);
      const crack = noiseBuf(1.4, 12, (t) => env(t, 0.001, 0.04)).hp(1500);
      return new Buf(1.4).mix(thump, 1.2).mix(whoosh, 0.7).mix(crack, 0.6).drive(1.8).norm(0.95).fade(0.2);
    },
    explosion: () => {
      const boom = sweep(2.2, 90, 22, 0.6, 4);
      const roar = noiseBuf(2.2, 13, (t) => env(t, 0.005, 0.55)).lp(600);
      const crack = noiseBuf(2.2, 14, (t) => env(t, 0.0008, 0.05)).hp(900);
      const r = rnd(15);
      const debris = new Buf(2.2).add((t) => (r() < 0.004 * Math.exp(-t * 2) ? (r() * 2 - 1) : 0)).lp(4000);
      return new Buf(2.2).mix(boom, 1.4).mix(roar, 1.1).mix(crack, 0.7).mix(debris, 2.5).drive(2).norm(1).fade(0.4);
    },
    shell0: () => metal(0.25, 2900, 16, 0.05).norm(0.35),
    shell1: () => metal(0.25, 3400, 17, 0.04).norm(0.3),
    shellsg: () => new Buf(0.3).mix(metal(0.3, 1100, 18, 0.05), 0.6).mix(noiseBuf(0.3, 19, (t) => env(t, 0.001, 0.01)).lp(1500), 0.5).norm(0.35),
    hit_flesh: () => new Buf(0.2).mix(sweep(0.2, 220, 70, 0.04, 25), 1).mix(noiseBuf(0.2, 20, (t) => env(t, 0.001, 0.03)).lp(1200), 0.8).norm(0.7),
    hit_metal: () => new Buf(0.3).mix(metal(0.3, 1500, 21, 0.06), 0.8).mix(noiseBuf(0.3, 22, (t) => env(t, 0.001, 0.02)).hp(2000), 0.6).norm(0.6),
    headshot: () => new Buf(0.45).mix(metal(0.45, 2400, 23, 0.12), 0.6).mix(sweep(0.45, 300, 80, 0.05, 20), 0.9).mix(noiseBuf(0.45, 24, (t) => env(t, 0.001, 0.025)).hp(2500), 0.5).norm(0.75),
    weakpoint: () => new Buf(0.5).mix(metal(0.5, 1800, 25, 0.15), 0.7).mix(sweep(0.5, 900, 300, 0.12, 8), 0.4).norm(0.7),
    kill: () => new Buf(0.55).mix(sweep(0.55, 160, 40, 0.18, 12), 1.2).mix(metal(0.55, 1300, 26, 0.1), 0.25).mix(noiseBuf(0.55, 27, (t) => env(t, 0.002, 0.05)).lp(2500), 0.4).drive(1.5).norm(0.8),
    impact_concrete: () => new Buf(0.25).mix(noiseBuf(0.25, 28, (t) => env(t, 0.0005, 0.03)).hp(800), 1).mix(sweep(0.25, 400, 150, 0.02, 30), 0.4).norm(0.45),
    impact_metal: () => new Buf(0.35).mix(metal(0.35, 1900, 29, 0.07), 0.7).mix(noiseBuf(0.35, 30, (t) => env(t, 0.0005, 0.015)).hp(2000), 0.6).norm(0.4),
    ricochet: () => { let ph = 0; return new Buf(0.4).add((t) => { const f = 3400 - t * 4000; ph += 2 * Math.PI * f / SR; return Math.sin(ph) * env(t, 0.005, 0.12) * 0.5; }).norm(0.25); },
    armor_hit: () => new Buf(0.25).mix(metal(0.25, 2600, 31, 0.05), 0.6).mix(noiseBuf(0.25, 32, (t) => env(t, 0.0005, 0.03)).hp(3000), 0.6).norm(0.5),
    flesh_hurt: () => new Buf(0.3).mix(sweep(0.3, 120, 50, 0.08, 15), 1).mix(noiseBuf(0.3, 33, (t) => env(t, 0.001, 0.05)).lp(500), 0.8).norm(0.7),
    armor_break: () => {
      const r = rnd(34); const shards = new Buf(0.9);
      for (let k = 0; k < 14; k++) shards.mix(metal(0.3, 2000 + r() * 5000, 35 + k, 0.04 + r() * 0.05), 0.3, r() * 0.25);
      return shards.mix(noiseBuf(0.9, 60, (t) => env(t, 0.001, 0.08)).hp(1500), 0.8).mix(sweep(0.9, 200, 50, 0.2, 8), 0.8).norm(0.85).fade(0.1);
    },
    armor_charge: () => { let ph = 0; return new Buf(0.7).add((t) => { const f = 300 + t * 900; ph += 2 * Math.PI * f / SR; return (Math.sin(ph) * 0.6 + Math.sin(ph * 2.01) * 0.25) * Math.min(1, t * 8) * (1 - t / 0.7); }).norm(0.25); },
    armor_full: () => new Buf(0.6).mix(metal(0.6, 1320, 61, 0.2), 0.5).mix(metal(0.6, 1980, 62, 0.2), 0.4, 0.06).norm(0.3),
    reload_out: () => new Buf(0.2).mix(metal(0.2, 800, 63, 0.03), 0.7).mix(noiseBuf(0.2, 64, (t) => env(t, 0.001, 0.02)).hp(600), 0.8).norm(0.45),
    reload_in: () => new Buf(0.25).mix(metal(0.25, 650, 65, 0.04), 0.8).mix(noiseBuf(0.25, 66, (t) => env(t, 0.001, 0.015)).hp(500), 1).mix(sweep(0.25, 300, 90, 0.02, 30), 0.5).norm(0.55),
    bolt: () => new Buf(0.3).mix(noiseBuf(0.3, 67, (t) => env(t, 0.001, 0.015)).hp(1000), 0.9).mix(metal(0.3, 1100, 68, 0.04), 0.6, 0.0).mix(metal(0.3, 1400, 69, 0.03), 0.6, 0.11).norm(0.5),
    shell_in: () => new Buf(0.18).mix(metal(0.18, 950, 70, 0.03), 0.6).mix(noiseBuf(0.18, 71, (t) => env(t, 0.001, 0.012)).lp(2000), 0.8).norm(0.45),
    swap: () => new Buf(0.3).mix(noiseBuf(0.3, 72, (t) => env(t, 0.03, 0.06)).lp(1800), 0.6).mix(metal(0.3, 1200, 73, 0.03), 0.4, 0.12).norm(0.4),
    dry: () => metal(0.12, 2100, 74, 0.015).norm(0.4),
    // upgraded ("reforged") rounds: their own shot, an energy weapon rather than a louder gun. A deep pressure thump,
    // a falling plasma zing with a vibrato wobble, an electric crackle, a metallic shimmer and a short ringing tail.
    up_shot: () => upShot(0.55, 1, { zing: [2600, 320], thump: [150, 42], crackle: 0.7 }),
    up_shot_light: () => upShot(0.42, 2, { zing: [3400, 520], thump: [190, 60], crackle: 0.5 }),
    up_shot_heavy: () => upShot(0.85, 3, { zing: [1900, 180], thump: [120, 32], crackle: 1 }),
    step0: () => new Buf(0.25).mix(noiseBuf(0.25, 75, (t) => env(t, 0.004, 0.04)).lp(1600).hp(150), 1).mix(noiseBuf(0.25, 76, (t) => env(t, 0.03, 0.05) * 0.4).hp(2500), 1).norm(0.35),
    step1: () => new Buf(0.25).mix(noiseBuf(0.25, 77, (t) => env(t, 0.004, 0.045)).lp(1400).hp(150), 1).mix(noiseBuf(0.25, 78, (t) => env(t, 0.025, 0.05) * 0.4).hp(2500), 1).norm(0.35),
    land: () => new Buf(0.4).mix(sweep(0.4, 120, 45, 0.08, 15), 1).mix(noiseBuf(0.4, 79, (t) => env(t, 0.003, 0.08)).lp(1200), 0.9).norm(0.6),
    slide: () => new Buf(0.9).mix(noiseBuf(0.9, 80, (t) => Math.min(1, t * 20) * (1 - t / 0.9)).lp(2200).hp(300), 1).norm(0.4),
    jump: () => new Buf(0.2).mix(noiseBuf(0.2, 81, (t) => env(t, 0.01, 0.04)).lp(1500), 1).norm(0.3),
    whoosh: () => new Buf(0.35).mix(noiseBuf(0.35, 82, (t) => Math.sin(Math.PI * t / 0.35) ** 2).lp(2500).hp(400), 1).norm(0.45),
    melee_hit: () => new Buf(0.3).mix(sweep(0.3, 200, 60, 0.06, 20), 1).mix(noiseBuf(0.3, 83, (t) => env(t, 0.001, 0.04)).lp(1800), 0.9).drive(2).norm(0.8),
    nade_throw: () => new Buf(0.4).mix(metal(0.1, 2600, 84, 0.02), 0.4).mix(noiseBuf(0.4, 85, (t) => Math.sin(Math.PI * t / 0.4) ** 2 * 0.8).lp(2000).hp(300), 1, 0.05).norm(0.4),
    nade_bounce: () => metal(0.2, 700, 86, 0.04).norm(0.35),
    merc_shot: () => new Buf(0.45).mix(noiseBuf(0.45, 87, (t) => env(t, 0.001, 0.05)).lp(2200), 1).mix(sweep(0.45, 150, 50, 0.06, 25), 0.8).mix(noiseBuf(0.45, 88, (t) => env(t, 0.02, 0.15) * 0.3).lp(600), 1).drive(1.6).norm(0.7).fade(0.05),
    flyby: () => { const r = rnd(89); return new Buf(0.25).add((t) => (r() * 2 - 1) * Math.sin(Math.PI * t / 0.25) ** 3).hp(1500).lp(5000).norm(0.3); },
    pickup_health: () => new Buf(0.4).mix(metal(0.4, 880, 90, 0.12), 0.5).mix(metal(0.4, 1320, 91, 0.12), 0.5, 0.07).norm(0.35),
    pickup_armor: () => new Buf(0.45).mix(metal(0.45, 1046, 92, 0.12), 0.5).mix(metal(0.45, 1568, 93, 0.14), 0.5, 0.06).norm(0.35),
    pickup_ammo: () => new Buf(0.3).mix(metal(0.3, 700, 94, 0.04), 0.6).mix(metal(0.3, 900, 95, 0.04), 0.6, 0.08).norm(0.4),
    od_on: () => { let ph = 0; return new Buf(1.6).add((t) => { const f = 60 + t * t * 500; ph += 2 * Math.PI * f / SR; return Math.tanh(Math.sin(ph) * 3) * Math.min(1, t * 3) * Math.exp(-Math.max(0, t - 1.1) * 6); }).mix(noiseBuf(1.6, 96, (t) => env(t, 1.0, 0.2) * (t > 1.05 ? 1 : 0)).lp(3000), 0.6).norm(0.75).fade(0.1); },
    od_off: () => { let ph = 0; return new Buf(0.8).add((t) => { const f = 500 - t * 500; ph += 2 * Math.PI * f / SR; return Math.sin(ph) * (1 - t / 0.8); }).norm(0.35); },
    rankup: () => new Buf(0.5).mix(metal(0.5, 1568, 97, 0.1), 0.5).mix(metal(0.5, 2093, 98, 0.12), 0.5, 0.05).mix(sweep(0.5, 120, 60, 0.1, 10), 0.5).norm(0.4),
    ui_click: () => new Buf(0.08).mix(metal(0.08, 2400, 99, 0.012), 1).norm(0.3),
    ui_hover: () => new Buf(0.05).mix(metal(0.05, 3200, 100, 0.006), 1).norm(0.12),
    ui_confirm: () => new Buf(0.4).mix(metal(0.4, 1046, 101, 0.08), 0.6).mix(metal(0.4, 1568, 102, 0.1), 0.6, 0.07).norm(0.35),
    wave_start: () => { let ph = 0, ph2 = 0; return new Buf(2.2).add((t) => { ph += 2 * Math.PI * 110 / SR; ph2 += 2 * Math.PI * 110.6 / SR; return (Math.tanh(Math.sin(ph) * 2) + Math.tanh(Math.sin(ph2 * 1.5) * 2) * 0.5) * Math.min(1, t * 6) * Math.max(0, 1 - t / 2.2); }).lp(1400).norm(0.55).fade(0.2); },
    wave_clear: () => new Buf(1.4).mix(metal(1.4, 523, 103, 0.4), 0.5).mix(metal(1.4, 659, 104, 0.4), 0.5, 0.12).mix(metal(1.4, 784, 105, 0.5), 0.5, 0.24).norm(0.45),
    sting_death: () => { let ph = 0; return new Buf(3.2).add((t) => { const f = 110 * Math.pow(0.5, t / 3); ph += 2 * Math.PI * f / SR; return (Math.sin(ph) + 0.5 * Math.sin(ph * 1.5)) * env(t, 0.02, 1.2); }).mix(sweep(3.2, 80, 25, 0.8, 3), 1).mix(noiseBuf(3.2, 106, (t) => env(t, 0.01, 1)).lp(300), 0.5).norm(0.8).fade(0.3); },
    sting_victory: () => new Buf(3.5).mix(metal(3.5, 392, 107, 1), 0.5).mix(metal(3.5, 494, 108, 1), 0.5, 0.15).mix(metal(3.5, 587, 109, 1.1), 0.5, 0.3).mix(metal(3.5, 784, 110, 1.3), 0.6, 0.45).mix(sweep(3.5, 100, 50, 0.6, 5), 0.6).norm(0.7).fade(0.3),
    rain_loop: () => { const r = rnd(111); const b = new Buf(4).add(() => r() * 2 - 1).lp(5000).hp(500); const dr = rnd(112); b.add(() => (dr() < 0.002 ? (dr() * 2 - 1) * 3 : 0)); b.lp(7000); const n = b.n; const x = Math.floor(0.1 * SR); for (let i = 0; i < x; i++) { const k = i / x; b.d[i] = b.d[i] * k + b.d[n - x + i] * (1 - k); } return b.norm(0.25); },
    harbor_loop: () => { const r = rnd(113); const b = new Buf(6); let ph = 0; b.add((t) => { ph += 2 * Math.PI * 42 / SR; return Math.sin(ph) * 0.3 * (0.7 + 0.3 * Math.sin(t * 2 * Math.PI / 6)) + (r() * 2 - 1) * 0.6; }).lp(240); return b.norm(0.3); },
    horn: () => { let p1 = 0, p2 = 0; return new Buf(3).add((t) => { p1 += 2 * Math.PI * 73 / SR; p2 += 2 * Math.PI * 110 / SR; return (Math.tanh(Math.sin(p1) * 3) + 0.6 * Math.tanh(Math.sin(p2) * 3)) * Math.min(1, t * 2) * Math.min(1, (3 - t) * 2); }).lp(600).norm(0.5); },
  },
  undead: {
    zgroan0: () => voice(1.4, 201, 95, 70, [[520, 4, 1], [900, 6, 0.6], [2400, 8, 0.2]], (t) => Math.sin(Math.PI * Math.min(1, t / 1.4)) ** 0.7).drive(2).norm(0.6).fade(0.1),
    zgroan1: () => voice(1.1, 202, 120, 85, [[650, 4, 1], [1100, 6, 0.5], [2600, 8, 0.2]], (t) => Math.sin(Math.PI * Math.min(1, t / 1.1)) * (0.7 + 0.3 * Math.sin(t * 22))).drive(2).norm(0.6).fade(0.1),
    zgroan2: () => voice(1.7, 203, 80, 110, [[450, 3, 1], [800, 5, 0.6], [2300, 8, 0.25]], (t) => Math.sin(Math.PI * Math.min(1, t / 1.7)) ** 0.5).drive(2.5).norm(0.6).fade(0.15),
    zgroan3: () => voice(0.9, 204, 140, 90, [[700, 4, 1], [1200, 6, 0.5], [2800, 8, 0.25]], (t) => env(t, 0.05, 0.35)).drive(2.2).norm(0.6).fade(0.1),
    zscream: () => voice(1.0, 205, 260, 180, [[800, 3, 1], [1400, 5, 0.7], [3000, 6, 0.4]], (t) => env(t, 0.04, 0.4), 0.55).drive(3).norm(0.7).fade(0.1),
    zattack: () => voice(0.5, 206, 170, 120, [[700, 3, 1], [1300, 5, 0.5]], (t) => env(t, 0.02, 0.15), 0.6).drive(3).norm(0.7).mix(noiseBuf(0.5, 207, (t) => Math.sin(Math.PI * Math.min(1, t / 0.3)) * (t < 0.3 ? 1 : 0)).lp(2500).hp(400), 0.5, 0.15).norm(0.7),
    zdie: () => voice(1.0, 208, 110, 55, [[500, 3, 1], [850, 5, 0.6]], (t) => env(t, 0.02, 0.4), 0.5).drive(2).mix(sweep(1, 140, 50, 0.08, 20), 0.6).norm(0.7).fade(0.1),
    pistol_shot: () => new Buf(0.45).mix(noiseBuf(0.45, 209, (t) => env(t, 0.0005, 0.02)).hp(1600), 0.9).mix(noiseBuf(0.45, 210, (t) => env(t, 0.001, 0.05)).lp(1800), 0.8).mix(sweep(0.45, 220, 70, 0.05, 30), 0.9).mix(noiseBuf(0.45, 211, (t) => env(t, 0.02, 0.15) * 0.3).lp(800), 0.6).drive(2).norm(0.9).fade(0.05),
    smg_shot: () => new Buf(0.35).mix(noiseBuf(0.35, 212, (t) => env(t, 0.0005, 0.015)).hp(2000), 0.9).mix(noiseBuf(0.35, 213, (t) => env(t, 0.001, 0.04)).lp(1700), 0.8).mix(sweep(0.35, 200, 60, 0.04, 30), 0.8).drive(2).norm(0.85).fade(0.05),
    zap: () => { const r = rnd(214); let ph = 0; return new Buf(0.7).add((t) => { ph += (2000 + r() * 6000) / SR; return (r() < 0.3 ? (r() * 2 - 1) : Math.sin(ph * 6.28) * 0.4) * env(t, 0.002, 0.18); }).mix(sweep(0.7, 600, 80, 0.2, 6), 0.6).hp(150).drive(1.5).norm(0.8).fade(0.1); },
    board_tear: () => new Buf(0.5).mix(noiseBuf(0.5, 215, (t) => env(t, 0.005, 0.08)).lp(1800), 1).mix(sweep(0.5, 180, 60, 0.06, 20), 0.6).mix(metal(0.3, 900, 216, 0.05), 0.3, 0.05).norm(0.7),
    board_repair: () => new Buf(0.4).mix(sweep(0.4, 260, 90, 0.04, 30), 1).mix(noiseBuf(0.4, 217, (t) => env(t, 0.001, 0.03)).lp(1500), 0.8).mix(sweep(0.2, 300, 120, 0.03, 30), 0.7, 0.15).norm(0.7),
    buy: () => new Buf(0.6).mix(metal(0.6, 1568, 218, 0.12), 0.5).mix(metal(0.6, 2093, 219, 0.15), 0.5, 0.08).mix(noiseBuf(0.1, 220, (t) => env(t, 0.001, 0.01)).hp(3000), 0.4).norm(0.45),
    denied: () => { let ph = 0; return new Buf(0.35).add((t) => { ph += (t < 0.15 ? 220 : 180) / SR; return ((ph % 1) < 0.5 ? 0.5 : -0.5) * (t < 0.15 || t > 0.18 ? 1 : 0) * env(t, 0.005, 0.25); }).lp(1600).norm(0.35); },
    door_open: () => new Buf(2).mix(noiseBuf(2, 221, (t) => Math.sin(Math.PI * Math.min(1, t / 1.6)) * 0.6).lp(700), 1).mix(metal(2, 140, 222, 0.6), 0.5).mix(sweep(2, 90, 35, 0.4, 3), 0.8, 1.2).norm(0.8).fade(0.2),
    crate_jingle: () => { // original salvage-winch motif: ratchet clicks under a low wooden marimba figure (no music box)
      const b = new Buf(4.4); const rc = rnd(233);
      for (let t = 0.05; t < 4.1; t += 0.11 + 0.02 * Math.sin(t * 3)) b.mix(noiseBuf(0.03, 234 + Math.floor(t * 100), (u) => env(u, 0.001, 0.02)).hp(1800), 0.25 + 0.1 * rc(), t);
      const mar = (f) => { let p1 = 0, p4 = 0; return new Buf(0.7).add((t) => { p1 += f / SR; p4 += f * 3.98 / SR; return (Math.sin(p1 * 6.283) + 0.35 * Math.sin(p4 * 6.283) * Math.exp(-t * 30)) * Math.exp(-t * 7); }); };
      [45, 52, 50, 57, 55, 52, 50, 45, 48, 50, 52, 57].forEach((n, i) => b.mix(mar(NOTE(n)), 0.5, 0.1 + i * 0.33));
      return b.mix(sweep(4.4, 60, 40, 3, 0.2), 0.1).norm(0.55).fade(0.3); },
    crate_move: () => { let p1 = 0; return new Buf(3).add((t) => { p1 += (60 - t * 8) / SR; return Math.tanh(Math.sin(p1 * 6.28) * 3) * Math.min(1, t * 2) * Math.min(1, (3 - t)); }).lp(500).mix(metal(3, 220, 231, 1.2), 0.3).norm(0.7); },
    perk_inject: () => new Buf(1.6).mix(noiseBuf(0.3, 232, (t) => env(t, 0.005, 0.05)).hp(2500), 0.6, 0.55).mix(metal(0.3, 2600, 233, 0.05), 0.5, 0.6).mix(sweep(1.0, 80, 160, 0.5, -2), 0.5, 0.7).mix(metal(1.6, 784, 234, 0.4), 0.3, 0.9).mix(metal(1.6, 1175, 235, 0.4), 0.3, 1.0).norm(0.6).fade(0.2),
    power_on: () => new Buf(3.5).mix(sweep(3.5, 50, 25, 0.6, 2), 1.4).mix(noiseBuf(3.5, 236, (t) => env(t, 0.002, 0.2)).lp(900), 0.8).mix((() => { let ph = 0; return new Buf(3.5).add((t) => { ph += (60 + Math.min(1, t) * 60) / SR; return (Math.sin(ph * 6.28) + 0.5 * Math.sin(ph * 12.56)) * Math.min(1, t * 1.5) * Math.max(0, 1 - (t - 1.5) / 2); }); })(), 0.5, 0.3).drive(1.5).norm(0.85).fade(0.3),
    round_start: () => { let p1 = 0, p2 = 0, p3 = 0; return new Buf(3.6).add((t) => { p1 += 55 / SR; p2 += 82.4 / SR; p3 += 110 * (1 + t * 0.01) / SR; const e = Math.min(1, t * 1.2) * Math.max(0, 1 - (t - 2.4) / 1.2); return (Math.tanh(Math.sin(p1 * 6.28) * 2) + Math.sin(p2 * 6.28) * 0.6 + Math.sin(p3 * 6.28) * 0.3 * Math.sin(t * 9)) * e; }).lp(1200).mix(metal(3.6, 330, 237, 1.2), 0.25, 0.1).mix(metal(3.6, 311, 238, 1.2), 0.2, 0.9).norm(0.75).fade(0.3); },
    round_end: () => { const b = new Buf(3.2); [64, 62, 59, 57].forEach((n, i) => b.mix(metal(1.6, 440 * Math.pow(2, (n - 69) / 12), 240 + i, 0.6), 0.4, i * 0.35)); return b.mix(sweep(3.2, 70, 40, 1.2, 2), 0.5).norm(0.6).fade(0.3); },
    powerup_spawn: () => new Buf(1).mix(metal(1, 1046, 244, 0.25), 0.5).mix(metal(1, 1568, 245, 0.25), 0.4, 0.1).mix(metal(1, 2093, 246, 0.3), 0.3, 0.2).norm(0.45),
    powerup_grab: () => new Buf(1.4).mix(sweep(1.4, 200, 600, 0.3, -1.5), 0.6).mix(metal(1.4, 1318, 247, 0.4), 0.5, 0.1).mix(metal(1.4, 1976, 248, 0.4), 0.5, 0.2).mix(noiseBuf(1.4, 249, (t) => env(t, 0.01, 0.3)).hp(2000), 0.3).norm(0.7),
    elec: () => { const r = rnd(250); let ph = 0; return new Buf(2.5).add((t) => { ph += 120 / SR; return (Math.sin(ph * 6.28) * 0.5 + (r() < 0.05 ? (r() * 2 - 1) : 0)) * Math.min(1, t * 4) * Math.min(1, (2.5 - t) * 2); }).hp(80).drive(2).norm(0.6); },
    crane: () => new Buf(3).mix(metal(3, 90, 251, 1.5), 0.6).mix(noiseBuf(3, 252, (t) => Math.sin(Math.PI * t / 3) * 0.5).lp(500), 1).mix((() => { let ph = 0; return new Buf(3).add((t) => { ph += (300 + Math.sin(t * 3) * 80) / SR; return Math.sin(ph * 6.28) * 0.15 * Math.sin(Math.PI * t / 3); }); })(), 1).norm(0.7),
    press: () => { const b = new Buf(3.4); for (let i = 0; i < 3; i++) b.mix(sweep(1, 90, 30, 0.2, 10), 1, 0.4 + i * 1.07).mix(metal(0.5, 400, 253 + i, 0.15), 0.4, 0.4 + i * 1.07); return b.mix(noiseBuf(3.4, 257, (t) => 0.2).hp(3000).lp(6000), 0.3).norm(0.85).fade(0.2); },
    beacon: () => new Buf(2).mix(metal(2, 523, 258, 0.6), 0.5).mix(metal(2, 784, 259, 0.7), 0.5, 0.2).mix(metal(2, 1046, 260, 0.8), 0.4, 0.4).mix(sweep(2, 120, 60, 0.6, 3), 0.5).norm(0.6).fade(0.2),
  },
  robots: {
    robot_bolt: () => { let ph = 0; return new Buf(0.35).add((t) => { const f = 1400 - t * 3000; ph += 2 * Math.PI * Math.max(200, f) / SR; return (Math.sin(ph) > 0 ? 1 : -1) * env(t, 0.001, 0.08) * 0.5; }).lp(4000).mix(noiseBuf(0.35, 114, (t) => env(t, 0.001, 0.03)).hp(3000), 0.4).norm(0.55); },
    robot_die: () => new Buf(1.2).mix(metal(1.2, 400, 115, 0.3), 0.6).mix(noiseBuf(1.2, 116, (t) => env(t, 0.001, 0.15)).hp(1200), 0.6).mix((() => { let ph = 0; return new Buf(1.2).add((t) => { ph += 2 * Math.PI * (900 * Math.exp(-t * 3) + 60) / SR; return Math.sin(ph) * (1 - t / 1.2) * 0.5; }); })(), 1).norm(0.7),
    servo: () => { let ph = 0; return new Buf(0.4).add((t) => { ph += 2 * Math.PI * (600 + 300 * Math.sin(t * 20)) / SR; return Math.sin(ph) * Math.sin(Math.PI * t / 0.4) * 0.3; }).norm(0.2); },
  },
  dogs: {
    dog_turret: () => new Buf(0.25).mix(noiseBuf(0.25, 117, (t) => env(t, 0.0005, 0.02)).hp(1500), 1).mix(sweep(0.25, 300, 120, 0.02, 30), 0.6).norm(0.5),
    dog_step: () => metal(0.12, 1200, 118, 0.02).norm(0.2),
  },
  exo: {
    minigun: () => new Buf(0.2).mix(noiseBuf(0.2, 119, (t) => env(t, 0.0005, 0.025)).lp(3000), 1).mix(sweep(0.2, 160, 60, 0.03, 30), 0.9).drive(1.8).norm(0.6),
    exo_step: () => new Buf(0.6).mix(sweep(0.6, 70, 28, 0.2, 8), 1.2).mix(metal(0.6, 300, 120, 0.1), 0.4).mix(noiseBuf(0.6, 121, (t) => env(t, 0.002, 0.05)).lp(800), 0.6).norm(0.7),
    hydraulic: () => new Buf(0.6).mix(noiseBuf(0.6, 122, (t) => Math.sin(Math.PI * t / 0.6) * 0.8).hp(2000).lp(6000), 1).mix((() => { let ph = 0; return new Buf(0.6).add((t) => { ph += 2 * Math.PI * (180 + t * 120) / SR; return Math.sin(ph) * 0.3 * Math.sin(Math.PI * t / 0.6); }); })(), 1).norm(0.4),
    boss_roar: () => { let ph = 0, ph2 = 0; return new Buf(2.4).add((t) => { ph += 2 * Math.PI * (55 + 20 * Math.sin(t * 7)) / SR; ph2 += 2 * Math.PI * (880 + 300 * Math.sin(t * 3)) / SR; return Math.tanh(Math.sin(ph) * 4) * 0.7 + Math.sin(ph2) * 0.15; }).mix(noiseBuf(2.4, 123, () => 0.5).lp(900), 0.6).add((t) => 0, 0).norm(0.8).fade(0.4); },
    stomp: () => new Buf(1.5).mix(sweep(1.5, 70, 20, 0.5, 4), 1.5).mix(noiseBuf(1.5, 124, (t) => env(t, 0.002, 0.3)).lp(500), 1).mix(noiseBuf(1.5, 125, (t) => env(t, 0.001, 0.04)).hp(1000), 0.5).drive(2).norm(1).fade(0.3),
  },
  // co-op and the Keeper: an open-hand slap, the radio squelch, and eight grumbled syllables the Keeper talks in
  coop: {
    ghost_horn: () => { let a = 0, b = 0, c = 0; return new Buf(4.2).add((t) => { a += 55 / SR; b += 55.8 / SR; c += 82.2 / SR; const e = Math.min(1, t / 0.9) * Math.min(1, (4.2 - t) / 1.6); return (((a % 1) * 2 - 1) + ((b % 1) * 2 - 1) * 0.8 + ((c % 1) * 2 - 1) * 0.45) * e * 0.3; }).lp(420).lp(900).drive(1.4).norm(0.7).fade(0.3); },
    fish_slap: () => new Buf(0.42).mix(bandpass(noiseBuf(0.42, 340, (t) => env(t, 0.002, 0.06)), 700, 1.2), 2.2).mix(sweep(0.42, 230, 85, 0.08, 18), 0.8)
      .mix(bandpass(noiseBuf(0.42, 341, (t) => env(Math.max(0, t - 0.05), 0.002, 0.05)), 1300, 2), 1.0).lp(3500).drive(1.6).norm(0.85).fade(0.05),
    gull_squawk: () => voice(0.55, 350, 1000, 640, [[1500, 5, 1], [2500, 7, 0.7], [3600, 9, 0.3]], (t) => Math.sin(Math.PI * Math.min(1, t / 0.55)) ** 0.6 * (1 - 0.55 * Math.max(0, Math.sin(t * 38))), 0.45).hp(500).drive(1.8).norm(0.75).fade(0.05),
    gull_flap: () => new Buf(0.3).mix(noiseBuf(0.3, 352, (t) => env(t, 0.01, 0.05) + env(Math.max(0, t - 0.14), 0.01, 0.05)), 1).lp(1800).hp(200).norm(0.5),
    slap: () => new Buf(0.32).mix(noiseBuf(0.32, 301, (t) => env(t, 0.0004, 0.012)).hp(1400), 1.4).mix(bandpass(noiseBuf(0.32, 302, (t) => env(t, 0.001, 0.035)), 1900, 2.2), 2.2)
      .mix(sweep(0.32, 180, 70, 0.05, 25), 0.7).drive(2.2).norm(0.95).fade(0.05),
    radio_on: () => new Buf(0.14).mix(bandpass(noiseBuf(0.14, 303, (t) => env(t, 0.002, 0.04)), 2200, 1.5), 1.5).add((t) => Math.sin(2 * Math.PI * 1150 * t) * env(t, 0.002, 0.03) * 0.25).hp(400).drive(1.8).norm(0.5),
    ...Object.fromEntries([[730, 1090, 2440], [570, 840, 2410], [300, 870, 2240], [530, 1840, 2480], [640, 1190, 2390], [450, 1030, 2380], [390, 1990, 2550], [600, 950, 2300]].map((F, i) => [`kp${i}`, () => {
      const d = 0.13 + (i % 3) * 0.025; const f0 = 96 - (i % 4) * 5;
      const v = voice(d, 310 + i, f0, f0 - 12, [[F[0], 5, 1], [F[1], 7, 0.7], [F[2], 9, 0.25]], (t) => env(t, 0.012, d * 0.55) * Math.min(1, (d - t) / 0.02), 0.55);
      if (i % 2) v.mix(noiseBuf(d, 330 + i, (t) => env(t, 0.001, 0.012)).hp(2500), 0.35);   // a consonant click on some syllables
      return v.hp(320).lp(3100).drive(2.6).norm(0.62);
    }])),
  },
};

// ---------- Music ----------
const NOTE = (n) => 440 * Math.pow(2, (n - 69) / 12);
const TRACKS = {
  title: { bpm: 76, prog: [[50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64], [45, 52, 57, 60]], drums: 'soft', arp: [0, 2, 3, 2], bass: true, pad: 0.9 },
  combat: { bpm: 128, prog: [[45, 52, 57, 60], [41, 48, 53, 57], [43, 50, 55, 59], [40, 47, 52, 56]], drums: 'drive', arp: [0, 3, 2, 3, 1, 3, 2, 3], bass: true, pad: 0.45 },
  ztitle: { bpm: 66, prog: [[45, 52, 57, 60], [41, 48, 53, 57], [44, 51, 56, 59], [40, 47, 52, 55]], drums: 'soft', arp: [3, 2, 0, 2], bass: true, pad: 1.1 },
  zambient: { bpm: 84, prog: [[40, 47, 52, 55], [41, 48, 53, 56], [40, 47, 52, 55], [38, 45, 50, 53]], drums: 'soft', arp: [0, 3, 1, 3], bass: true, pad: 0.7 },
  // Original cues: the depot's slower, colder ambience; the last-zombie tension bed; the hidden song.
  zdepot: { bpm: 72, prog: [[38, 45, 50, 53], [36, 43, 48, 51], [34, 41, 46, 50], [37, 44, 49, 52]], drums: 'soft', arp: [0, 2, 1, 3], bass: true, pad: 0.85 },
  zmuseum: { bpm: 63, prog: [[45, 52, 57, 60], [44, 51, 56, 59], [43, 50, 55, 58], [41, 48, 53, 57], [45, 52, 57, 60], [47, 54, 59, 62], [48, 55, 60, 63], [40, 47, 52, 56]], drums: 'soft', arp: [0, 2, 3, 2, 1, 2], bass: true, pad: 0.9 },
  zlast: { bpm: 58, prog: [[40, 46, 52, 55], [39, 45, 51, 54], [40, 46, 52, 55], [41, 47, 53, 56]], drums: 'soft', arp: [3, 0, 3, 1], bass: true, pad: 1.25 },
  zsecret: { bpm: 138, prog: [[40, 47, 52, 55], [43, 50, 55, 59], [38, 45, 50, 54], [45, 52, 57, 60], [40, 47, 52, 55], [36, 43, 48, 52], [38, 45, 50, 54], [35, 42, 47, 51]], drums: 'drive', arp: [0, 3, 2, 3, 1, 3, 2, 3], bass: true, pad: 0.6, dist: true },
  zboss: { bpm: 150, prog: [[38, 45, 50, 53], [39, 46, 51, 54], [36, 43, 48, 51], [41, 48, 53, 56]], drums: 'heavy', arp: [0, 3, 2, 3, 1, 3, 2, 1], bass: true, pad: 0.5, dist: true },
  boss: { bpm: 142, prog: [[40, 47, 52, 55], [41, 48, 53, 56], [38, 45, 50, 53], [39, 46, 51, 54]], drums: 'heavy', arp: [0, 1, 2, 3, 2, 1, 3, 1], bass: true, pad: 0.4, dist: true },
};

// recorded-only weapon ids fall back to the synth gun they were tuned against
const ALIAS = { revolver_shot: 'pistol_shot', lmg_shot: 'ar_shot', dmr_shot: 'ar_shot' };

export class AudioEngine {
  constructor() {
    this.ctx = null; this.buffers = {}; this.voices = {}; this.loops = {};
    this.listener = { x: 0, y: 0, z: 0, fx: 0, fz: -1 };
    this.vol = { master: 0.8, music: 0.6, sfx: 1 };
    this.track = null; this.seqTimer = null; this.step = 0; this.nextTime = 0; this.musicHalted = false;
    this.pendingRaw = {}; // generated Float32 buffers before context exists
    this.variants = {}; this.lastVar = {};
    this.recorded = this._loadRecorded();
  }
  // Recorded SFX (public/audio, built by tools/audio/process.mjs) replace the synth version of an id once
  // decoded; until then, or if a file fails, the synthesized buffer plays. An offline context decodes
  // without waiting for the user-gesture AudioContext.
  async _loadRecorded() {
    try {
      const man = await (await fetch('/audio/manifest.json')).json();
      const dec = new OfflineAudioContext(1, 1, SR); const cache = {};
      const get = (f) => (cache[f] ||= fetch('/audio/' + f).then((r) => r.arrayBuffer()).then((a) => dec.decodeAudioData(a)));
      await Promise.all(Object.entries(man).map(async ([id, files]) => {
        const bufs = (await Promise.allSettled(files.map(get))).filter((r) => r.status === 'fulfilled').map((r) => r.value);
        if (bufs.length) { this.variants[id] = bufs; this.buffers[id] = bufs[0]; }
      }));
    } catch (e) { console.warn('recorded audio unavailable, using synth', e); }
    return Object.keys(this.variants).length;
  }
  // Synthesize a recipe group in small slices (used by the staged loader)
  *synthGroup(group) {
    const rec = RECIPES[group]; if (!rec) return;
    for (const name of Object.keys(rec)) {
      if (this.buffers[name]) continue;
      this.buffers[name] = rec[name]().toAudio();
      yield name;
    }
  }
  hasGroup(group) { return Object.keys(RECIPES[group] || {}).every((n) => this.buffers[n]); }
  init() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const C = window.AudioContext || window.webkitAudioContext; if (!C) return;
    this.ctx = new C({ latencyHint: 'interactive' });
    const c = this.ctx;
    this.master = c.createGain(); this.master.gain.value = this.vol.master;
    const comp = c.createDynamicsCompressor(); comp.threshold.value = -14; comp.knee.value = 10; comp.ratio.value = 5; comp.attack.value = 0.002; comp.release.value = 0.18;
    this.master.connect(comp).connect(c.destination);
    this.musicBus = c.createGain(); this.musicBus.gain.value = this.vol.music; this.musicBus.connect(this.master);
    this.musicGate = c.createGain(); this.musicGate.connect(this.musicBus);
    this.sfxBus = c.createGain(); this.sfxBus.gain.value = this.vol.sfx; this.sfxBus.connect(this.master);   // effects volume (world + UI sounds)
    this.worldBus = c.createGain(); this.worldBus.connect(this.sfxBus);
    this.uiBus = c.createGain(); this.uiBus.connect(this.sfxBus);
    // Reverb on world for space
    this.reverb = c.createConvolver(); this.reverb.buffer = this._impulse(2.2);
    this.revSend = c.createGain(); this.revSend.gain.value = 0.22; this.revSend.connect(this.reverb).connect(this.worldBus);
    this.musicRev = c.createGain(); this.musicRev.gain.value = 0.3; const mr = c.createConvolver(); mr.buffer = this._impulse(3); this.musicRev.connect(mr).connect(this.musicGate);
    this.noise = this._noise();
    this.distCurve = new Float32Array(1024).map((_, i) => { const x = i / 512 - 1; return Math.tanh(x * 4); });
  }
  _impulse(dur) {
    const c = this.ctx; const n = Math.floor(dur * c.sampleRate); const b = c.createBuffer(2, n, c.sampleRate);
    for (let ch = 0; ch < 2; ch++) { const d = b.getChannelData(ch); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3); }
    return b;
  }
  _noise() { const c = this.ctx; const b = c.createBuffer(1, c.sampleRate, c.sampleRate); const d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; return b; }
  setVolumes(master, music, sfx = this.vol.sfx) { this.vol.master = master; this.vol.music = music; this.vol.sfx = sfx; if (this.ctx) { this.master.gain.value = master; this.musicBus.gain.value = music; this.sfxBus.gain.value = sfx; } }
  setListener(pos, yaw) { this.listener.x = pos.x; this.listener.y = pos.y; this.listener.z = pos.z; this.listener.fx = -Math.sin(yaw); this.listener.fz = -Math.cos(yaw); }

  // play a buffer. opts: vol, rate, pos {x,y,z}, bus ('world'|'ui'), max voices, rev
  play(name, opts = {}) {
    const c = this.ctx; if (!c || c.state !== 'running') return null;
    const vs = this.variants[name]; let buf = this.buffers[name] || this.buffers[ALIAS[name]];
    if (vs && vs.length > 1) { let k = (Math.random() * vs.length) | 0; if (k === this.lastVar[name]) k = (k + 1) % vs.length; this.lastVar[name] = k; buf = vs[k]; } // never the same take twice in a row
    if (!buf) return null;
    const bus = opts.bus === 'ui' ? this.uiBus : this.worldBus;
    const list = (this.voices[name] ||= []);
    const max = opts.max || 8;
    while (list.length >= max) { const v = list.shift(); try { v.stop(); } catch {} }
    const src = c.createBufferSource(); src.buffer = buf;
    src.playbackRate.value = (opts.rate || 1) * (opts.jitter === false ? 1 : 0.96 + Math.random() * 0.08);
    let gainV = opts.vol ?? 1; let node = src;
    const g = c.createGain();
    if (opts.pos) {
      const L = this.listener; const dx = opts.pos.x - L.x, dz = opts.pos.z - L.z, dy = (opts.pos.y || 0) - L.y;
      const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
      const ref = opts.ref || 6;
      gainV *= 1 / (1 + Math.pow(Math.max(0, d - 1) / ref, 1.3));
      if (gainV < 0.004) return null;
      const rx = -L.fz, rz = L.fx; // right vector
      const pan = d > 0.01 ? (dx * rx + dz * rz) / d : 0;
      const p = c.createStereoPanner(); p.pan.value = Math.max(-1, Math.min(1, pan * 0.85));
      if (d > 22) { const f = c.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = Math.max(900, 14000 - d * 160); node.connect(f); node = f; }
      node.connect(p); node = p;
    }
    g.gain.value = gainV; node.connect(g); g.connect(bus);
    if (opts.rev !== 0 && bus === this.worldBus) { const s = c.createGain(); s.gain.value = opts.rev ?? 1; g.connect(s); s.connect(this.revSend); }
    src.start(c.currentTime + (opts.delay || 0));
    list.push(src); src.onended = () => { const i = list.indexOf(src); if (i >= 0) list.splice(i, 1); };
    return src;
  }
  ui(name, vol = 1) { this.play(name, { bus: 'ui', vol, rev: 0, jitter: false, max: 4 }); }
  loop(name, vol) {
    const c = this.ctx; if (!c || this.loops[name] || !this.buffers[name]) return;
    const src = c.createBufferSource(); src.buffer = this.buffers[name]; src.loop = true;
    const g = c.createGain(); g.gain.value = 0; g.gain.linearRampToValueAtTime(vol, c.currentTime + 1.5);
    src.connect(g).connect(this.worldBus); src.start(); this.loops[name] = { src, g };
  }
  stopLoops() { for (const k in this.loops) { try { this.loops[k].src.stop(); } catch {} } this.loops = {}; }
  stopWorldVoices() { for (const k in this.voices) { for (const v of this.voices[k]) { try { v.stop(); } catch {} } this.voices[k] = []; } }
  // Pause: silence music & world, keep UI bus live
  pauseWorld() {
    if (!this.ctx) return; const t = this.ctx.currentTime;
    this.worldBus.gain.cancelScheduledValues(t); this.worldBus.gain.setTargetAtTime(0, t, 0.03);
    this.musicGate.gain.cancelScheduledValues(t); this.musicGate.gain.setTargetAtTime(0, t, 0.03);
    this.musicHalted = true;
  }
  resumeWorld() {
    if (!this.ctx) return; const t = this.ctx.currentTime;
    this.worldBus.gain.cancelScheduledValues(t); this.worldBus.gain.setTargetAtTime(1, t, 0.05);
    this.musicGate.gain.cancelScheduledValues(t); this.musicGate.gain.setTargetAtTime(1, t, 0.08);
    this.musicHalted = false; this.nextTime = Math.max(this.nextTime, t + 0.05);
  }
  // Game over: stop music, ambience, world SFX immediately; stings on UI bus
  hardStopWorld() {
    if (!this.ctx) return; const t = this.ctx.currentTime;
    this.stopMusic(); this.stopLoops(); this.stopWorldVoices();
    this.worldBus.gain.cancelScheduledValues(t); this.worldBus.gain.setValueAtTime(0, t);
    this.musicGate.gain.cancelScheduledValues(t); this.musicGate.gain.setValueAtTime(0, t);
  }
  restoreWorld() { if (!this.ctx) return; const t = this.ctx.currentTime; this.worldBus.gain.cancelScheduledValues(t); this.worldBus.gain.setValueAtTime(1, t); this.musicGate.gain.cancelScheduledValues(t); this.musicGate.gain.setValueAtTime(1, t); this.musicHalted = false; }

  // ---------- music ----------
  playMusic(name) {
    if (!this.ctx) return; if (this.track && this.track.name === name) return;
    this.stopMusic(true);
    this.track = { name, ...TRACKS[name] }; this.step = 0; this.nextTime = this.ctx.currentTime + 0.1;
    const t = this.ctx.currentTime; this.musicGate.gain.cancelScheduledValues(t); this.musicGate.gain.setValueAtTime(0, t); this.musicGate.gain.linearRampToValueAtTime(this.musicHalted ? 0 : 1, t + 1.2);
    this.seqTimer = setInterval(() => this._schedule(), 25);
  }
  stopMusic(fade) {
    if (this.seqTimer) clearInterval(this.seqTimer); this.seqTimer = null; this.track = null;
    if (this.ctx && this.activeNotes) { const t = this.ctx.currentTime; for (const n of this.activeNotes) { try { if (fade) n.stop(t + 0.4); else n.stop(); } catch {} } }
    this.activeNotes = [];
  }
  _schedule() {
    const c = this.ctx; const tr = this.track; if (!tr || this.musicHalted) return;
    const spb = 60 / tr.bpm / 4; // 16th
    if (this.nextTime < c.currentTime - 0.2) this.nextTime = c.currentTime + 0.05;
    while (this.nextTime < c.currentTime + 0.12) { this._playStep(this.step, this.nextTime, spb); this.step++; this.nextTime += spb; }
    if (this.activeNotes.length > 200) this.activeNotes.splice(0, 100);
  }
  _osc(type, freq, t, dur, vol, dest, { a = 0.005, rel = 0.1, cut = null, q = 1, det = 0 } = {}) {
    const c = this.ctx; const o = c.createOscillator(); o.type = type; o.frequency.value = freq; o.detune.value = det;
    const g = c.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + a); g.gain.setTargetAtTime(0, t + dur, rel);
    let n = o; if (cut) { const f = c.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = cut; f.Q.value = q; o.connect(f); n = f; }
    n.connect(g).connect(dest); o.start(t); o.stop(t + dur + rel * 6); this.activeNotes.push(o); return { o, g };
  }
  _noiseHit(t, dur, vol, hp, dest, lp) {
    const c = this.ctx; const s = c.createBufferSource(); s.buffer = this.noise; s.playbackRate.value = 1;
    const f = c.createBiquadFilter(); f.type = 'highpass'; f.frequency.value = hp; let n = f;
    if (lp) { const l = c.createBiquadFilter(); l.type = 'lowpass'; l.frequency.value = lp; f.connect(l); n = l; }
    const g = c.createGain(); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    s.connect(f); n.connect(g).connect(dest); s.start(t, Math.random() * 0.5); s.stop(t + dur + 0.05); this.activeNotes.push(s);
  }
  _kick(t, vol, dest) { const c = this.ctx; const o = c.createOscillator(); const g = c.createGain(); o.frequency.setValueAtTime(150, t); o.frequency.exponentialRampToValueAtTime(42, t + 0.12); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.35); o.connect(g).connect(dest); o.start(t); o.stop(t + 0.4); this.activeNotes.push(o); }
  _playStep(step, t, spb) {
    const tr = this.track; const dest = this.musicGate; const s16 = step % 16; const bar = Math.floor(step / 16); const chord = tr.prog[bar % tr.prog.length];
    const intro = bar < 2;
    // Pad, once per bar
    if (s16 === 0) {
      for (const n of chord) { for (const det of [-9, 9]) { this._osc('sawtooth', NOTE(n + 12), t, spb * 15, 0.018 * tr.pad, dest, { a: 0.6, rel: 0.6, cut: tr.dist ? 1400 : 1000, det }); } }
      const n = this._osc('triangle', NOTE(chord[0] + 24), t, spb * 15, 0.02 * tr.pad, this.musicRev, { a: 0.8, rel: 0.8 });
    }
    // Drums
    if (tr.drums === 'soft') {
      if (s16 === 0 || s16 === 10) this._kick(t, 0.35, dest);
      if (s16 === 8) this._noiseHit(t, 0.25, 0.06, 1500, this.musicRev, 6000);
      if (s16 % 4 === 2) this._noiseHit(t, 0.04, 0.025, 7000, dest);
    } else if (!intro || tr.drums === 'heavy') {
      const heavy = tr.drums === 'heavy';
      if (heavy ? (s16 === 0 || s16 === 3 || s16 === 6 || s16 === 10 || s16 === 11) : (s16 % 4 === 0 || s16 === 14)) this._kick(t, 0.6, dest);
      if (heavy ? s16 === 8 : (s16 === 4 || s16 === 12)) { this._noiseHit(t, 0.18, 0.22, 900, dest, 7000); this._osc('triangle', 190, t, 0.04, 0.12, dest, { rel: 0.03 }); this._noiseHit(t, 0.3, 0.06, 1200, this.musicRev); }
      if (s16 % 2 === 0 || heavy) this._noiseHit(t, s16 % 4 === 2 ? 0.08 : 0.03, s16 % 4 === 2 ? 0.05 : 0.03, 8000, dest);
      if (heavy && s16 === 15 && bar % 2 === 1) for (let k = 0; k < 4; k++) this._noiseHit(t + k * spb / 4, 0.1, 0.12, 800, dest, 5000);
    }
    // Bass
    if (tr.bass) {
      const root = NOTE(chord[0] - 12);
      if (tr.drums === 'soft') { if (s16 === 0) this._osc('sine', root, t, spb * 12, 0.2, dest, { a: 0.05, rel: 0.4 }); }
      else if (!intro || tr.drums === 'heavy') {
        const pat = tr.drums === 'heavy' ? [1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 1] : [1, 0, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 0, 1, 1];
        if (pat[s16]) {
          const oct = s16 === 7 || s16 === 15 ? 2 : 1;
          const o = this._osc('sawtooth', root * oct, t, spb * 0.8, tr.dist ? 0.09 : 0.11, dest, { a: 0.003, rel: 0.05, cut: tr.dist ? 900 : 600, q: 4 });
        }
      }
    }
    // Arp
    const arpRate = tr.drums === 'soft' ? 4 : 2;
    if (s16 % arpRate === 0 && !(intro && tr.drums === 'drive')) {
      const idx = tr.arp[(s16 / arpRate) % tr.arp.length]; const n = chord[idx] + 12 + (bar % 4 === 3 && s16 > 8 ? 12 : 0);
      this._osc(tr.drums === 'soft' ? 'triangle' : 'square', NOTE(n), t, spb * 0.9, tr.drums === 'soft' ? 0.05 : 0.022, tr.drums === 'soft' ? this.musicRev : dest, { a: 0.004, rel: 0.12, cut: 2600 });
      if (tr.drums === 'soft') this._osc('sine', NOTE(n + 12), t, spb * 0.5, 0.02, this.musicRev, { rel: 0.3 });
    }
  }
}
