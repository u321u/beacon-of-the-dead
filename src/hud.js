import { WEAPONS, weaponStats, CHARGES } from './weapons.js';
import { PERKS } from './zombies/map.js';

const $ = (id) => document.getElementById(id);
export const RANKS = [
  { t: 0, r: 'D', n: 'DULL', c: '#b9a99c' },
  { t: 150, r: 'C', n: 'COOL', c: '#d8cfc4' },
  { t: 350, r: 'B', n: 'BRUTAL', c: '#9fd8ff' },
  { t: 600, r: 'A', n: 'ATROCIOUS', c: '#7cf0c0' },
  { t: 900, r: 'S', n: 'SAVAGE', c: '#ffcf5a' },
  { t: 1250, r: 'SS', n: 'SADISTIC', c: '#ff9a3c' },
  { t: 1650, r: 'SSS', n: 'SSSENSATIONAL', c: '#ff4a4a' },
];

export class HUD {
  constructor(game) {
    this.game = game; this.el = {};
    for (const id of ['hud', 'hudfx', 'vignette', 'armorflash', 'odflash', 'crosshair', 'hitmarker', 'wavelabel', 'wavesub', 'bossbar', 'bfill', 'bphase', 'killfeed', 'vitals', 'armorfill', 'armorghost', 'armornum', 'healthfill', 'healthnum', 'armorstate', 'wname', 'ammo', 'mag', 'reserve', 'nadecount', 'slots', 'style', 'stylerank', 'stylename', 'stylefill', 'stylepops', 'overdrive', 'odfill', 'score', 'center-msg', 'streammsg', 'scoreboard', 'round', 'roundlab', 'points', 'pointpops', 'prompt', 'perks', 'putimers', 'objective']) this.el[id] = $(id);
    this.cv = this.el.hudfx; this.ctx = this.cv.getContext('2d');
    this.arcs = []; this.parts = []; this.hitT = 0; this.msgT = 0; this.armorFlashT = 0; this.odFlashT = 0; this.dmgPulse = 0;
    this.style = 0; this.rankIdx = 0; this.styleHold = 0; this.score = 0; this.lastVals = {};
    this.resize(); addEventListener('resize', () => this.resize());
  }
  resize() { const d = Math.min(2, devicePixelRatio || 1); this.dpr = d; this.cv.width = innerWidth * d; this.cv.height = innerHeight * d; }
  show(v) { this.el.hud.classList.toggle('hidden', !v); }
  reset() { this.style = 0; this.rankIdx = 0; this.score = 0; this.arcs = []; this.parts = []; this.el.killfeed.innerHTML = ''; this.el.stylepops.innerHTML = ''; this.boss(null); this.setScore(0); this.lastVals = {}; }

  // ---------- style rank ----------
  addStyle(points, label) {
    const g = this.game; const prev = this.rankIdx;
    this.style = Math.min(2000, this.style + points); this.styleHold = 1.6;
    const pl = g.player; if (pl.odActive <= 0) pl.od = Math.min(1, pl.od + points / 1500 * (1 + 0.15 * (g.augs.od || 0)));
    if (label) {
      const d = document.createElement('div'); d.className = 'pop'; d.textContent = `+ ${label}`; this.el.stylepops.prepend(d);
      while (this.el.stylepops.children.length > 5) this.el.stylepops.lastChild.remove();
      setTimeout(() => d.remove(), 1900);
    }
    this._rankFromStyle();
    if (this.rankIdx > prev) { g.audio.ui('rankup', 0.8); this.el.style.classList.remove('bump'); void this.el.style.offsetWidth; this.el.style.classList.add('bump'); this.burst(innerWidth - 90, innerHeight * 0.42 + 30, RANKS[this.rankIdx].c, 26); }
  }
  _rankFromStyle() { let i = 0; for (let k = 0; k < RANKS.length; k++) if (this.style >= RANKS[k].t) i = k; this.rankIdx = i; }
  get styleMult() { return 1 + this.rankIdx * 0.25; }
  addScore(n) { this.score += Math.round(n * this.styleMult); this.setScore(this.score); }
  setScore(n) { this.el.score.textContent = n.toLocaleString('en-US'); }

  // ---------- events ----------
  hit(head, kill) {
    const h = this.el.hitmarker; h.classList.toggle('head', !!head); this.hitT = kill ? 0.35 : 0.18; h.style.transform = `scale(${kill ? 1.4 : 1})`;
  }
  damageFrom(angle, amount, armorHit) { this.arcs.push({ a: angle, t: 1.1, w: Math.min(1, 0.35 + amount / 40), armor: armorHit }); }
  armorBreak() { this.armorFlashT = 0.5; this.el.vitals.classList.remove('recharging'); this.burst(190, innerHeight - 70, '#5fd4d0', 40); }
  armorFull() { this.burst(190, innerHeight - 70, '#a8fff8', 16); }
  overdrive(on) { this.el.overdrive.classList.toggle('active', on); if (on) { this.odFlashT = 1; this.burst(innerWidth / 2, innerHeight - 40, '#ffcf5a', 50); } }
  shotFired(id) { if (Math.random() < 0.5) this.burst(innerWidth - 120, innerHeight - 70, '#ffcf8a', id === 'sg' ? 6 : 2, 0.6); }
  ammoPulse() { this.burst(innerWidth - 110, innerHeight - 80, '#ffffff', 8, 0.6); }
  pickup(kind) { const c = kind === 'health' ? '#ffffff' : kind === 'armor' ? '#5fd4d0' : '#ffb04a'; this.burst(kind === 'ammo' ? innerWidth - 120 : 190, innerHeight - 70, c, 18); }
  killfeed(text, hs) {
    const d = document.createElement('div'); d.className = 'kf' + (hs ? ' hs' : ''); d.innerHTML = text; this.el.killfeed.prepend(d);
    while (this.el.killfeed.children.length > 5) this.el.killfeed.lastChild.remove(); setTimeout(() => d.remove(), 4500);
  }
  // XP: one small line under the points that sums gains landing within 1.5 s, instead of a popup per kill
  xpGain(n) {
    const e = $('xppop'); if (!e) return; const now = performance.now();
    this.xpSum = (now - (this.xpAt || 0) < 1500 ? this.xpSum || 0 : 0) + n; this.xpAt = now;
    e.textContent = `+${this.xpSum.toLocaleString('en-US')} XP`; e.classList.remove('show'); void e.offsetWidth; e.classList.add('show');
  }
  // level-up / challenge toasts at the top of the screen, queued so several at once don't overlap
  progToast(main, sub, kind) {
    (this.toasts ||= []).push([main, sub, kind]); if (this.toastBusy) return;
    const next = () => {
      const e = $('progtoast'), t = this.toasts.shift(); if (!e || !t) { this.toastBusy = false; return; }
      this.toastBusy = true; e.className = t[2] || ''; e.innerHTML = `<b>${t[0]}</b><span>${t[1]}</span>`; void e.offsetWidth; e.classList.add('show');
      setTimeout(() => { e.classList.remove('show'); setTimeout(next, 350); }, 2800);
    };
    next();
  }
  message(main, sub = '', dur = 2.2) { const m = this.el['center-msg']; m.innerHTML = `${main}${sub ? `<small>${sub}</small>` : ''}`; m.classList.add('show'); this.msgT = dur; }
  wave(label, sub) { this.el.wavelabel.textContent = label; this.el.wavesub.textContent = sub; }
  boss(b) {
    if (!b) { this.el.bossbar.classList.add('hidden'); return; }
    this.el.bossbar.classList.remove('hidden'); this.el.bfill.style.width = `${Math.max(0, b.hp / b.maxHp) * 100}%`; this.el.bphase.textContent = `PHASE ${['I', 'II', 'III'][b.boss.phase - 1]}`;
  }
  weapon(p) {
    if (!p.cur) return; const w = p.weapon; const ch = w.up && p.charges && CHARGES[p.charges[p.cur]]; this.el.wname.textContent = ch ? `${w.name} · ${ch.name}` : w.name; this.el.wname.classList.toggle('up', !!w.up); this.el.nadecount.textContent = p.sirens > 0 ? `${p.grenades}  ·  SIREN ${p.sirens} [${this.game.input.lastDevice === 'pad' ? 'D-pad ↓' : 'T'}]` : p.grenades;
    this.el.slots.innerHTML = p.inv.map((id, i) => `<span class="slot${id === p.cur ? ' on' : ''}">${i + 1} ${weaponStats(id, p.up.has(id)).name}</span>`).join('');
  }
  // ---------- zombies HUD ----------
  setRound(n, flash) { const el = this.el.round; el.textContent = n; if (flash) { el.classList.remove('roundflash'); void el.offsetWidth; el.classList.add('roundflash'); } }
  setPoints(n, delta) {
    this.el.points.textContent = n.toLocaleString('en-US');
    if (delta) { const d = document.createElement('div'); d.className = 'pp' + (delta < 0 ? ' neg' : ''); d.textContent = (delta > 0 ? '+' : '') + delta; d.style.left = `${Math.random() * 40}px`; this.el.pointpops.appendChild(d); setTimeout(() => d.remove(), 900); while (this.el.pointpops.children.length > 8) this.el.pointpops.firstChild.remove(); }
  }
  prompt(text) { const el = this.el.prompt; if (this._prompt === text) return; this._prompt = text; el.innerHTML = text || ''; el.classList.toggle('hidden', !text); document.body.classList.toggle('has-prompt', !!text); }
  perks(p) { this.el.perks.innerHTML = [...p.perks].map((id) => `<span class="perk" style="--c:${PERKS[id].color}" title="${PERKS[id].name}">${PERKS[id].name.split(' ').map((w) => w[0]).join('')}</span>`).join(''); }
  powerTimers(list) { const html = list.map((t) => `<span class="pt${t.left < 5 ? ' blink' : ''}">${t.name} ${Math.ceil(t.left)}</span>`).join(''); if (html !== this._pt) { this._pt = html; this.el.putimers.innerHTML = html; } }
  objective(text) { if (this._obj !== text) { this._obj = text; this.el.objective.innerHTML = text ? `<b>OBJECTIVE</b> ${text}` : ''; } }

  burst(x, y, color, n, speed = 1) { for (let i = 0; i < n; i++) { const a = Math.random() * 6.28, s = (60 + Math.random() * 220) * speed; this.parts.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - 40, t: 0.5 + Math.random() * 0.5, life: 1, c: color, sz: 1.5 + Math.random() * 2.5 }); } }
  scoreboard(show, rows) {
    const s = this.el.scoreboard; s.classList.toggle('hidden', !show); if (!show) return;
    s.innerHTML = `<div class="sr sh"><span>OPERATIVE</span><span>K</span><span>D</span></div>` + rows.map((r) => `<div class="sr${r.me ? ' me' : ''}"><span>${r.name}</span><span>${r.k}</span><span>${r.d}</span></div>`).join('');
  }

  update(dt) {
    const g = this.game, p = g.player, E = this.el;
    // spectating after bleeding out: no own crosshair, health tint, vitals or ammo over the teammate's view
    const spec = !!(p.coopDead && g.net); if (this.lastVals.spec !== spec) { this.lastVals.spec = spec; E.hud.classList.toggle('spectating', spec); }
    // vitals
    const set = (k, v, fn) => { if (this.lastVals[k] !== v) { this.lastVals[k] = v; fn(v); } };
    const ap = p.armor / p.maxArmor, hp = p.hp / p.maxHp;
    set('ap', Math.round(ap * 1000), () => { E.armorfill.style.width = `${ap * 100}%`; E.armorghost.style.width = `${ap * 100}%`; E.armornum.textContent = Math.ceil(p.armor); });
    set('hp', Math.round(hp * 1000), () => { E.healthfill.style.width = `${hp * 100}%`; E.healthnum.textContent = Math.ceil(p.hp); E.healthfill.parentElement.classList.toggle('low', hp < 0.35); });
    set('rech', p.recharging, (v) => E.vitals.classList.toggle('recharging', v));
    const astate = p.armor <= 0 ? 'broken' : p.recharging ? 'recharging' : '';
    set('ast', astate, (v) => { E.armorstate.textContent = v === 'broken' ? 'ARMOR BROKEN' : v === 'recharging' ? 'RECHARGING' : ''; E.armorstate.className = v; });
    // ammo
    const am = p.ammo[p.cur] || { mag: 0, reserve: 0 }; const inf = p.odActive > 0;
    set('mag', am.mag + '|' + am.reserve + '|' + inf, () => { E.mag.textContent = am.mag; E.reserve.textContent = inf ? '∞' : am.reserve; E.ammo.classList.toggle('low', am.mag <= Math.ceil(p.magSize(p.cur) * 0.25)); E.ammo.classList.toggle('inf', inf); });
    set('nade', p.grenades, (v) => (E.nadecount.textContent = v));
    // style decay
    this.styleHold -= dt; if (this.styleHold <= 0) this.style = Math.max(0, this.style - dt * (40 + this.rankIdx * 28));
    this._rankFromStyle(); const R = RANKS[this.rankIdx], N = RANKS[this.rankIdx + 1];
    set('rank', this.rankIdx, () => { E.stylerank.textContent = R.r; E.stylename.textContent = R.n; E.stylerank.style.color = R.c; E.stylename.style.color = R.c; });
    E.stylefill.style.width = `${N ? ((this.style - R.t) / (N.t - R.t)) * 100 : 100}%`;
    // overdrive
    const odv = p.odActive > 0 ? p.odActive / (8 + 1.5 * (g.augs.od || 0)) : p.od;
    E.odfill.style.width = `${odv * 100}%`; set('odr', p.od >= 1 && p.odActive <= 0, (v) => E.overdrive.classList.toggle('ready', v));
    // vignette: blood-red screen edge by health (no blur, no chromatic split)
    const low = Math.max(0, 1 - hp / 0.6); const pulse = hp < 0.3 ? 0.12 * Math.sin(performance.now() * 0.008) : 0;
    E.vignette.style.opacity = spec ? '0' : Math.min(1, low * 0.95 + pulse + this.dmgPulse * 0.5).toFixed(3); this.dmgPulse = Math.max(0, (this.dmgPulse || 0) - dt * 2.5);
    this.armorFlashT = Math.max(0, this.armorFlashT - dt); E.armorflash.style.opacity = (this.armorFlashT * 2).toFixed(3);
    this.odFlashT = p.odActive > 0 ? 0.55 + 0.25 * Math.sin(performance.now() * 0.01) : Math.max(0, this.odFlashT - dt * 2); E.odflash.style.opacity = this.odFlashT.toFixed(3);
    // crosshair: hidden while aiming (optic / iron sights do the job)
    const spread = p.weapon.hip * (1 + Math.hypot(p.vel.x, p.vel.z) * 0.06 + (p.airborne ? 0.8 : 0)) * 260;
    E.crosshair.style.setProperty('--gap', `${Math.max(4, spread)}px`); E.crosshair.style.opacity = spec || g.vm.state.ads > 0.3 ? 0 : (1 - g.vm.state.sprint * 0.8).toFixed(2);
    this.hitT = Math.max(0, this.hitT - dt); E.hitmarker.style.opacity = Math.min(1, this.hitT * 6).toFixed(2);
    if (this.msgT > 0) { this.msgT -= dt; if (this.msgT <= 0) E['center-msg'].classList.remove('show'); }
    if (g.boss) this.boss(g.boss);
    this._draw(dt);
  }
  _draw(dt) {
    const c = this.ctx, d = this.dpr, W = this.cv.width, H = this.cv.height; c.clearRect(0, 0, W, H);
    // damage arcs around the screen centre
    const cx = W / 2, cy = H / 2, R = Math.min(W, H) * 0.2;
    for (let i = this.arcs.length - 1; i >= 0; i--) {
      const a = this.arcs[i]; a.t -= dt; if (a.t <= 0) { this.arcs.splice(i, 1); continue; }
      const alpha = Math.min(1, a.t * 1.6) * (0.55 + a.w * 0.45); const ang = a.a - Math.PI / 2;
      c.lineCap = 'round';
      c.strokeStyle = a.armor ? `rgba(95,212,208,${alpha})` : `rgba(255,40,40,${alpha})`; c.lineWidth = (6 + a.w * 8) * d;
      c.beginPath(); c.arc(cx, cy, R, ang - 0.32 - a.w * 0.15, ang + 0.32 + a.w * 0.15); c.stroke();
      c.strokeStyle = `rgba(255,255,255,${alpha * 0.5})`; c.lineWidth = 2 * d; c.beginPath(); c.arc(cx, cy, R - 9 * d, ang - 0.12, ang + 0.12); c.stroke();
    }
    for (let i = this.parts.length - 1; i >= 0; i--) {
      const p = this.parts[i]; p.t -= dt; if (p.t <= 0) { this.parts.splice(i, 1); continue; }
      p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 300 * dt; p.vx *= 0.97;
      c.globalAlpha = Math.min(1, p.t * 2.5); c.fillStyle = p.c; c.fillRect(p.x * d, p.y * d, p.sz * d, p.sz * d);
    }
    c.globalAlpha = 1;
  }
}
