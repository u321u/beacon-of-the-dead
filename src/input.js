// Unified input: keyboard/mouse (pointer lock), standard gamepad, landscape touch.

// Browsers report most Xbox controllers with mapping 'standard' (17 buttons, 4 axes). Some (Firefox,
// some Linux/macOS drivers) give the raw XInput/xpad layout instead: triggers and D-pad on axes,
// right stick on axes 3/4, Start/Back/sticks on different button numbers. Convert those to the
// standard layout so the rest of the game only ever sees one shape.
const BTN = (pressed, value = pressed ? 1 : 0) => ({ pressed, value });
const TRIG_SEEN = new Map();
export function normalizePad(gp) {
  if (!gp) return null;
  if (gp.mapping === 'standard' || gp.axes.length < 6) return gp;
  const a = gp.axes, b = gp.buttons, raw = (i) => b[i] || BTN(false);
  // raw triggers rest at -1 and reach +1. Some drivers report exactly 0 until the trigger is first
  // touched, which would read as a half press, so a trigger counts as idle until it has moved.
  const seen = TRIG_SEEN.get(gp.index) || TRIG_SEEN.set(gp.index, { 2: false, 5: false }).get(gp.index);
  const trig = (i) => { const v = a[i]; if (v === undefined) return 0; if (v !== 0) seen[i] = true; return seen[i] ? Math.max(0, (v + 1) / 2) : 0; };
  const lt = trig(2), rt = trig(5); const dx = a[6] || 0, dy = a[7] || 0;
  const buttons = [
    raw(0), raw(1), raw(2), raw(3), raw(4), raw(5), // A B X Y LB RB
    BTN(lt > 0.3, lt), BTN(rt > 0.3, rt),            // LT RT
    raw(6), raw(7), raw(9), raw(10),                 // View Start L3 R3
    BTN(dy < -0.5), BTN(dy > 0.5), BTN(dx < -0.5), BTN(dx > 0.5), // D-pad up/down/left/right
    raw(8),                                          // Guide
  ];
  return { id: gp.id, index: gp.index, connected: gp.connected, mapping: 'standard*', axes: [a[0], a[1], a[3], a[4]], buttons, vibrationActuator: gp.vibrationActuator };
}
// ---- key bindings (Settings > Key bindings): action -> KeyboardEvent.code, saved in localStorage ----
export const BIND_DEFAULTS = { forward: 'KeyW', back: 'KeyS', left: 'KeyA', right: 'KeyD', sprint: 'ShiftLeft', crouch: 'KeyC', jump: 'Space',
  reload: 'KeyR', use: 'KeyE', swap: 'KeyQ', grenade: 'KeyG', tactical: 'KeyT', melee: 'KeyV', overdrive: 'KeyF', scoreboard: 'Tab', talk: 'KeyB' };
export const BIND_LABELS = { forward: 'Move forward', back: 'Move back', left: 'Strafe left', right: 'Strafe right', sprint: 'Sprint', crouch: 'Crouch / slide',
  jump: 'Jump', reload: 'Reload', use: 'Use / buy / revive', swap: 'Swap weapon', grenade: 'Grenade', tactical: 'Siren can', melee: 'Melee', overdrive: 'Overdrive', scoreboard: 'Scoreboard', talk: 'Push to talk (co-op)' };
const BIND_KEY = 'beacon.keys';
export const BIND = { ...BIND_DEFAULTS, ...(() => { try { return JSON.parse(localStorage.getItem(BIND_KEY) || '{}'); } catch { return {}; } })() };
export function setBind(action, code) {
  for (const a in BIND) if (a !== action && BIND[a] === code) BIND[a] = BIND[action];   // a key taken elsewhere swaps places
  BIND[action] = code; try { localStorage.setItem(BIND_KEY, JSON.stringify(BIND)); } catch {}
}
export function resetBinds() { Object.assign(BIND, BIND_DEFAULTS); try { localStorage.removeItem(BIND_KEY); } catch {} }
export const keyName = (code) => code.replace(/^Key/, '').replace(/^Digit/, '').replace(/^Arrow/, '').replace('Left', ' L').replace('Right', ' R').replace('Space', 'Space');

export class Input {
  constructor(canvas) {
    this.canvas = canvas; this.keys = new Set(); this.pressed = new Set(); this.mouse = { dx: 0, dy: 0, l: false, r: false };
    this.locked = false; this.wheel = 0; this.touch = { active: false, mx: 0, my: 0, lookDX: 0, lookDY: 0, btn: {} , stickId: null, lookId: null, lx: 0, ly: 0 };
    this.pad = { idx: -1, prev: [], connected: false }; this.lastDevice = 'kbm';
    this.isTouch = matchMedia('(pointer: coarse)').matches || 'ontouchstart' in window;
    addEventListener('pointerdown', (e) => { this.lastPointer = e.pointerType; }, true);
    addEventListener('keydown', (e) => {
      if (e.code === 'Tab') e.preventDefault();
      if (!e.repeat) this.pressed.add(e.code); this.keys.add(e.code); this.lastDevice = 'kbm';
      if (['Space', 'ArrowUp', 'ArrowDown'].includes(e.code) && this.locked) e.preventDefault();
    });
    addEventListener('keyup', (e) => this.keys.delete(e.code));
    addEventListener('blur', () => { this.keys.clear(); this.mouse.l = this.mouse.r = false; });
    canvas.addEventListener('mousedown', (e) => { if (!this.locked) return; if (e.button === 0) { this.mouse.l = true; this.pressed.add('Mouse0'); } if (e.button === 2) this.mouse.r = true; this.lastDevice = 'kbm'; });
    addEventListener('mouseup', (e) => { if (e.button === 0) this.mouse.l = false; if (e.button === 2) this.mouse.r = false; });
    addEventListener('contextmenu', (e) => e.preventDefault());
    addEventListener('mousemove', (e) => { if (this.locked) { this.mouse.dx += e.movementX; this.mouse.dy += e.movementY; } });
    addEventListener('wheel', (e) => { if (this.locked) this.wheel += Math.sign(e.deltaY); }, { passive: true });
    document.addEventListener('pointerlockchange', () => { this.locked = document.pointerLockElement === canvas; this.onLockChange && this.onLockChange(this.locked); });
    this.padEvents = 0; addEventListener('gamepadconnected', () => { this.padEvents++; });
    addEventListener('gamepadconnected', (e) => { this.pad.idx = e.gamepad.index; this.pad.connected = true; this.onPad && this.onPad(true, e.gamepad.id); });
    addEventListener('gamepaddisconnected', (e) => { if (e.gamepad.index !== this.pad.idx) return; this.pad.idx = -1; this.pad.connected = false; this.pad.prev = []; this.onPad && this.onPad(false); });
    this.padSprint = false;
    this._setupTouch();
  }
  // playing by touch: there is no mouse to capture, so nothing may wait for a pointer lock (some phones claim a fine pointer: the last real tap decides)
  get byTouch() { return !this.canvas.requestPointerLock || (this.isTouch && (this.lastPointer ? this.lastPointer === 'touch' : !matchMedia('(pointer: fine)').matches)); }
  get needsLock() { return this.lastDevice === 'kbm' && !this.byTouch; }
  lock() { if (this.byTouch) return; try { const p = this.canvas.requestPointerLock({ unadjustedMovement: true }); if (p && p.catch) p.catch(() => this.canvas.requestPointerLock()); } catch { this.canvas.requestPointerLock(); } }
  unlock() { if (document.pointerLockElement) document.exitPointerLock(); }

  _setupTouch() {
    const T = this.touch; const stick = document.getElementById('tstick'), knob = document.getElementById('tknob'), look = document.getElementById('tlook');
    if (!stick) return;
    const rect = () => stick.getBoundingClientRect();
    stick.addEventListener('touchstart', (e) => { e.preventDefault(); const t = e.changedTouches[0]; T.stickId = t.identifier; this.lastDevice = 'touch'; this._stickMove(t, rect(), knob); }, { passive: false });
    look.addEventListener('touchstart', (e) => { e.preventDefault(); const t = e.changedTouches[0]; T.lookId = t.identifier; T.lx = t.clientX; T.ly = t.clientY; this.lastDevice = 'touch'; }, { passive: false });
    addEventListener('touchmove', (e) => {
      for (const t of e.changedTouches) {
        if (t.identifier === T.stickId) this._stickMove(t, rect(), knob);
        if (t.identifier === T.lookId) { T.lookDX += (t.clientX - T.lx) * 2.2; T.lookDY += (t.clientY - T.ly) * 2.2; T.lx = t.clientX; T.ly = t.clientY; }
        if (t.identifier === T.fireId) { T.lookDX += (t.clientX - T.fx) * 2.2; T.lookDY += (t.clientY - T.fy) * 2.2; T.fx = t.clientX; T.fy = t.clientY; }
      }
    }, { passive: true });
    const end = (e) => { for (const t of e.changedTouches) { if (t.identifier === T.stickId) { T.stickId = null; T.mx = T.my = 0; knob.style.transform = ''; } if (t.identifier === T.lookId) T.lookId = null; if (t.identifier === T.fireId) T.fireId = null; } };
    addEventListener('touchend', end); addEventListener('touchcancel', end);
    for (const b of document.querySelectorAll('.tb')) {
      const act = b.dataset.act;
      b.addEventListener('touchstart', (e) => {
        e.preventDefault(); e.stopPropagation(); this.lastDevice = 'touch';
        if (act === 'aim' || act === 'crouch' || act === 'sprint') { T.btn[act] = !T.btn[act]; b.classList.toggle('on', T.btn[act]); if (act !== 'aim' && act !== 'sprint') this.pressed.add('T_' + act); }
        else { T.btn[act] = true; this.pressed.add('T_' + act); b.classList.add('on'); }
        if (act === 'fire') { const t = e.changedTouches[0]; T.fireId = t.identifier; T.fx = t.clientX; T.fy = t.clientY; }
      }, { passive: false });
      b.addEventListener('touchend', (e) => { e.preventDefault(); if (act !== 'aim' && act !== 'sprint') { T.btn[act] = false; b.classList.remove('on'); } if (act === 'crouch') { T.btn.crouch = false; b.classList.remove('on'); } });
    }
  }
  _stickMove(t, r, knob) {
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2; let dx = (t.clientX - cx) / (r.width / 2), dy = (t.clientY - cy) / (r.height / 2);
    const l = Math.hypot(dx, dy); if (l > 1) { dx /= l; dy /= l; }
    this.touch.mx = dx; this.touch.my = dy; knob.style.transform = `translate(${dx * 45}px, ${dy * 45}px)`;
    if (l > 0.95 && dy < -0.8) this.touch.btn.sprint = true;
  }
  resetTouchToggles() { this.touch.btn = {}; document.querySelectorAll('.tb.on').forEach((b) => b.classList.remove('on')); }

  // Poll everything into an action frame
  poll(sens, adsSens, invert, aiming, pad = {}) {   // pad: the controller settings (padSensX/Y, padAds, padDeadzone, padInvert)
    const k = this.keys, A = {};
    // Xbox / standard-mapping controllers. If one was already plugged in before the page
    // loaded (no connect event yet), pick up the first one that reports in.
    let pads = []; try { pads = navigator.getGamepads ? [...navigator.getGamepads()] : []; } catch { pads = []; } // throws when blocked by permissions policy
    if (this.pad.idx < 0 || !pads[this.pad.idx]) { const f = pads.find((p) => p && p.connected); if (f) { const was = this.pad.idx; this.pad.idx = f.index; this.pad.connected = true; this.pad.prev = []; if (was < 0) this.onPad && this.onPad(true, f.id); } }
    const gp = this.pad.idx >= 0 && pads[this.pad.idx] ? normalizePad(pads[this.pad.idx]) : null; this.padRaw = this.pad.idx >= 0 ? pads[this.pad.idx] : null;
    const pb = (i) => !!(gp && gp.buttons[i] && gp.buttons[i].pressed);
    const pp = (i) => pb(i) && !this.pad.prev[i];
    if (gp && gp.buttons.some((b, i) => b.pressed && !this.pad.prev[i])) this.lastDevice = 'pad'; // any button press = controller mode
    const DZ = Math.min(0.4, Math.max(0.02, pad.padDeadzone ?? 0.15)), dz = (v) => (Math.abs(v) < DZ ? 0 : (v - Math.sign(v) * DZ) / (1 - DZ));
    let mx = (k.has(BIND.right) ? 1 : 0) - (k.has(BIND.left) ? 1 : 0), my = (k.has(BIND.back) ? 1 : 0) - (k.has(BIND.forward) ? 1 : 0);
    if (gp) { const gx = dz(gp.axes[0]), gy = dz(gp.axes[1]); if (gx || gy) { mx = gx; my = gy; this.lastDevice = 'pad'; } }
    if (this.touch.stickId != null) { mx = this.touch.mx; my = this.touch.my; }
    A.moveX = mx; A.moveY = my;
    const sm = sens * (aiming ? adsSens : 1);
    let lx = this.mouse.dx * 0.0022 * sm, ly = this.mouse.dy * 0.0022 * sm;
    this.mouse.dx = this.mouse.dy = 0;
    if (gp) { const rx = dz(gp.axes[2]), ry = dz(gp.axes[3]); const curve = (v) => Math.sign(v) * v * v;
      const ps = 1.6 * (aiming ? pad.padAds ?? adsSens : 1);   // the controller has its own sensitivities, apart from the mouse
      lx += curve(rx) * 0.055 * ps * (pad.padSensX ?? sens); ly += curve(ry) * 0.04 * ps * (pad.padSensY ?? sens) * (pad.padInvert ? -1 : 1); if (rx || ry) this.lastDevice = 'pad'; }
    lx += this.touch.lookDX * 0.0022 * sm; ly += this.touch.lookDY * 0.0022 * sm; this.touch.lookDX = this.touch.lookDY = 0;
    A.lookX = lx; A.lookY = invert ? -ly : ly; A.rawDX = lx * 400; A.rawDY = ly * 400;
    const P = this.pressed, T = this.touch.btn;
    A.fire = this.mouse.l || (gp && gp.buttons[7] && gp.buttons[7].value > 0.3) || !!T.fire;
    A.firePressed = P.has('Mouse0') || pp(7) || P.has('T_fire');
    A.aim = this.mouse.r || (gp && gp.buttons[6] && gp.buttons[6].value > 0.3) || !!T.aim;
    // L3 click toggles sprint (Xbox convention); it drops when the stick returns to centre
    if (pp(10)) this.padSprint = !this.padSprint;
    if (gp && Math.hypot(gp.axes[0] || 0, gp.axes[1] || 0) < 0.3) this.padSprint = false;
    A.sprint = k.has(BIND.sprint) || k.has('ShiftRight') || (this.holdSprint ? pb(10) : this.padSprint) || !!T.sprint;
    A.padActive = !!gp && this.lastDevice === 'pad';
    A.crouch = k.has(BIND.crouch) || k.has('ControlLeft') || pb(1) || !!T.crouch;
    A.crouchPressed = P.has(BIND.crouch) || P.has('ControlLeft') || pp(1) || P.has('T_crouch');
    A.jump = P.has(BIND.jump) || pp(0) || P.has('T_jump');
    A.reload = P.has(BIND.reload) || pp(2) || P.has('T_reload');
    A.use = k.has(BIND.use) || pb(2) || !!T.use;
    A.swap = P.has(BIND.swap) || pp(3) || P.has('T_swap');
    A.grenade = P.has(BIND.grenade) || pp(4) || P.has('T_grenade');
    A.tactical = P.has(BIND.tactical) || pp(13) || P.has('T_tactical');
    A.melee = P.has(BIND.melee) || pp(5) || pp(11) || P.has('T_melee');
    A.overdrive = P.has(BIND.overdrive) || pp(12) || P.has('T_overdrive');
    A.pause = P.has('Escape') || P.has('KeyP') || pp(9) || P.has('T_pause');
    A.slot = P.has('Digit1') ? 0 : P.has('Digit2') ? 1 : P.has('Digit3') ? 2 : -1;
    A.cycle = (this.wheel > 0 ? 1 : this.wheel < 0 ? -1 : 0) + (pp(15) ? 1 : 0) - (pp(14) ? 1 : 0); this.wheel = 0;
    A.scoreboard = k.has(BIND.scoreboard) || pb(8);
    A.talk = k.has(BIND.talk);
    // menu navigation (gamepad / keyboard)
    A.navUp = pp(12) || P.has('ArrowUp'); A.navDown = pp(13) || P.has('ArrowDown'); A.navLeft = pp(14) || P.has('ArrowLeft'); A.navRight = pp(15) || P.has('ArrowRight');
    A.navOk = pp(0) || P.has('Enter'); A.navBack = pp(1); A.esc = P.has('Escape');
    A.padPause = pp(9);
    if (gp) this.pad.prev = gp.buttons.map((b) => b.pressed);
    P.clear();
    if (this.touch.btn.sprint && this.touch.stickId == null) this.touch.btn.sprint = false;
    return A;
  }
  // Why the browser might not hand us a controller, in plain words (shown on the tester screen).
  padBlockers() {
    const out = [];
    if (!('getGamepads' in navigator)) out.push('This browser has no controller support. Use Chrome or Edge.');
    if (!window.isSecureContext) out.push(`Controllers only work on https:// or http://localhost. This page is ${location.origin}. Open http://localhost:${location.port || 80}/ on the PC the controller is plugged into.`);
    if (window.top !== window.self) out.push('The game is running inside an embedded preview, which can block controllers. Open it in its own browser tab.');
    try { navigator.getGamepads(); } catch { out.push('Controller access is blocked on this page (permissions policy).'); }
    if (!document.hasFocus()) out.push('Click the game page once so the browser sends it controller input.');
    return out;
  }
  rumble(strong, weak, ms) {
    let gp = null; try { gp = this.pad.idx >= 0 && navigator.getGamepads ? navigator.getGamepads()[this.pad.idx] : null; } catch {}
    // browsers differ (Firefox has pulse() and no playEffect; some return no promise): rumble is a nicety, it must never throw
    const va = gp && gp.vibrationActuator; if (!va) return;
    try {
      const r = typeof va.playEffect === 'function' ? va.playEffect('dual-rumble', { duration: ms, strongMagnitude: strong, weakMagnitude: weak })
        : typeof va.pulse === 'function' ? va.pulse(Math.max(strong, weak), ms) : null;
      if (r && typeof r.catch === 'function') r.catch(() => {});
    } catch {}
  }
}
