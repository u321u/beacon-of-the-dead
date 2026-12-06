import * as THREE from 'three';
import { AudioEngine } from './audio.js';
import { EffectComposer, RenderPass, ClearPass, EffectPass, Effect, Pass, BloomEffect, ToneMappingEffect, ToneMappingMode, SMAAEffect, SMAAPreset } from 'postprocessing';
// Cinematic grade after tone mapping (high quality only): a touch of contrast, cooler shadows / warmer highlights,
// a soft vignette and fine animated film grain. Cheap: one full-screen pass.
// The film look (saturation, contrast, split tone, vignette, grain), graded in display (sRGB) values as before the
// pmndrs composer; the effect pass hands it linear colour after tone mapping, so it converts there and back.
// draws the Effekseer effects (effects.js) into the composer's scene buffer, between the world and the gun
class EffekseerPass extends Pass {
  constructor(game) { super('EffekseerPass'); this.game = game; this.needsSwap = false; }
  render(renderer, inputBuffer) { this.game.efk.draw(this.game.camera, inputBuffer); }
}
class GradeEffect extends Effect {
  constructor() {
    super('Grade', `uniform float time;
      float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
      vec3 toS(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c)); }
      vec3 toL(vec3 c) { return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c)); }
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        vec3 c = toS(clamp(inputColor.rgb, 0.0, 1.0));
        float l = dot(c, vec3(0.299, 0.587, 0.114));
        c = mix(vec3(l), c, 1.08);                                     // a little more saturation
        c = (c - 0.5) * 1.06 + 0.5;                                    // and contrast
        c += mix(vec3(-0.012, 0.0, 0.018), vec3(0.018, 0.008, -0.012), smoothstep(0.15, 0.75, l)); // split tone
        vec2 d = uv - 0.5; c *= 1.0 - smoothstep(0.42, 0.95, length(d * vec2(1.1, 1.0))) * 0.45; // vignette
        c += (h(uv * 913.0 + fract(time) * 37.0) - 0.5) * 0.035;       // film grain
        outputColor = vec4(toL(clamp(c, 0.0, 1.0)), inputColor.a);
      }`, { uniforms: new Map([['time', new THREE.Uniform(0)]]) });
  }
}
import { World, FOG_COLOR } from './world.js';
import { FX } from './fx.js';
import { Effects } from './effects.js';
import { Viewmodel, WEAPONS, CHARGES, grenadeMesh, rocketMesh, sirenMesh, potatoGeo, potatoMat, preloadWeapons } from './weapons.js';
import { Input, normalizePad, BIND, BIND_LABELS, setBind, resetBinds, keyName } from './input.js';
import { HUD } from './hud.js';
import { Player, PLAYER_DAMAGE_MULT } from './player.js';
import { Loader } from './loader.js';
import { AUGMENTS } from './modes.js';
import { ZombiesMode, loadBest } from './zombies/mode.js';
import { prog, renderBarracks, renderResults, renderTitleCard } from './progression.js';
import { ZombieMap } from './zombies/map.js';
import { buildZombie, animateZombie, loadZombieModels } from './zombies/undead.js';
import { loadHoundModels } from './zombies/hound.js';
import { LAYOUT, MAP_ID, selectMap } from './maps/layouts.js';
import { preloadProps } from './maps/props.js';
import { Keeper } from './keeper.js';
import { CoopSession, cleanCode, cleanName } from './net/coop.js';
import { SURVIVORS } from './net/survivor.js';
import { CoopSync } from './net/sync.js';
import { VoiceChat } from './net/voice.js';
import { renderLobby, TeamHud } from './net/ui.js';

const $ = (id) => document.getElementById(id);
const _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _v3 = new THREE.Vector3();
// no buttons held: co-op keeps the world running under the pause menu and in a hidden tab
const neutral = () => ({ moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 });

function loadSettings() {
  const def = { sens: 1, adssens: 0.7, master: 0.8, music: 0.6, sfx: 1, fov: 78, quality: 'high', invert: false, aimAssist: true, holdSprint: false, keeper: true, voice: 'ptt', voiceVol: 1, coopName: '', coopSurvivor: -1,
    padSensX: 1, padSensY: 1, padAds: 0.7, padDeadzone: 0.15, padInvert: false, bright: 1, shake: 1, calm: false, showFps: false };   // controller look (1 = the feel before these settings)
  try { return { ...def, ...JSON.parse(localStorage.getItem('duskline.settings') || '{}') }; } catch { return def; }
}

// the controls a co-op revive leaves dead for its 2.7 s (net/revive.js); menus and the scoreboard still work
const LOCKED_INPUT = { lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, moveX: 0, moveY: 0, fire: false, firePressed: false, aim: false, jump: false, sprint: false, crouch: false, crouchPressed: false, reload: false, use: false, swap: false, slot: -1, cycle: 0, melee: false, grenade: false, tactical: false, overdrive: false };
export class Game {
  constructor() {
    this.efk = new Effects(this);   // Effekseer particle layers; the runtime loads at the first run
    this.settings = loadSettings();
    if (matchMedia('(pointer: coarse)').matches && !localStorage.getItem?.('duskline.settings')) this.settings.quality = 'medium';
    this.canvas = $('game');
    this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, antialias: true, powerPreference: 'high-performance', stencil: false });
    this.renderer.outputColorSpace = THREE.SRGBColorSpace; this.renderer.toneMapping = THREE.ACESFilmicToneMapping; this.renderer.toneMappingExposure = 0.95 * this.settings.bright;
    this.renderer.shadowMap.enabled = true; this.renderer.shadowMap.type = THREE.PCFShadowMap; this.renderer.autoClear = false;
    this.scene = new THREE.Scene(); this.scene.background = FOG_COLOR.clone();
    this.camera = new THREE.PerspectiveCamera(this.settings.fov, innerWidth / innerHeight, 0.05, 1500); this.camera.rotation.order = 'YXZ';
    this.audio = new AudioEngine(); this.audio.setVolumes(this.settings.master, this.settings.music, this.settings.sfx);
    this.input = new Input(this.canvas); this.vm = new Viewmodel(); this.hud = new HUD(this);
    this.world = new World(this.scene, this.renderer, this.settings.quality);
    this.loader = new Loader(this); this.augs = {}; this.keeper = new Keeper(this); this.net = null; this.voice = null; this.team = new TeamHud(this); this.team.show(false);
    this.state = 'loading'; this.bots = []; this.critters = []; this.entities = []; this.projectiles = []; this.pickups = []; this.hazards = []; this.timers = [];
    this.fields = new Map(); this.frame = 0; this.gameTime = 0; this.trauma = 0; this.stopT = 0; this.lastKillT = -9; this.multi = 0;
    this.applyQuality(); this.resize(); addEventListener('resize', () => this.resize());
    this._bindMenus(); this._bindSettings(); this._initComfort = true;
    this.input.onLockChange = (locked) => this._onLock(locked);
    this.input.holdSprint = !!this.settings.holdSprint;
    this.input.onPad = (on) => this._padToast(on);
    document.addEventListener('pointerlockerror', () => { if (this.state === 'resuming' || this.state === 'starting') this._show('clicktoplay'); });
    document.addEventListener('visibilitychange', () => { if (document.hidden && this.state === 'playing') this.pause(); this._bgTick(); });
    const unlockAudio = () => { this.audio.init(); if (this.state === 'title') this.audio.playMusic('ztitle'); };
    addEventListener('pointerdown', unlockAudio); addEventListener('keydown', unlockAudio); addEventListener('touchstart', unlockAudio);
    $('clicktoplay').addEventListener('click', () => { this.audio.ui('ui_click'); this.input.lock(); });
    // if pointer lock was refused (e.g. browser cooldown), a click on the canvas re-acquires it
    this.canvas.addEventListener('mousedown', () => { if ((this.state === 'playing' || this.state === 'resuming') && !this.input.locked) this.input.lock(); });
    this.clock = new THREE.Clock(); this._loop = this._loop.bind(this);
  }

  async boot() {
    requestAnimationFrame(this._loop);
    const fill = $('lfill'), txt = $('ltext'), pct = $('lpct');
    // one bar for the whole boot: models 0-15%, core 15-85%, hounds 85-93%, boss 93-100% (never moves backwards)
    let shown = 0; const bar = (p, label) => { shown = Math.max(shown, p); fill.style.width = `${shown * 100}%`; if (pct) pct.textContent = `${Math.round(shown * 100)}%`; if (label) txt.textContent = friendly(label); };
    // the loader's step names are for developers; players see what is actually happening
    const friendly = (l) => /^Audio:/.test(l) ? 'Loading audio' : /^Voices of the Drowned/.test(l) ? 'Waking the Drowned' : /shader/i.test(l) ? 'Warming up shaders'
      : /^(Materials|Viewmodel|Weapons)/.test(l) ? 'Loading weapons & materials' : l === 'Ready' ? 'Ready' : /hound/i.test(l) ? 'Unleashing the hounds' : l.length > 40 ? 'Building the map' : l;
    const { setLoaderRenderer, loadManifest } = await import('./gltf.js'); setLoaderRenderer(this.renderer); await loadManifest(); // compressed assets (shipped builds)
    bar(0.02, 'Loading models');
    await Promise.all([loadZombieModels(), loadHoundModels(), preloadProps(), preloadWeapons(this.vm, this.settings.quality)]); // zombie bodies + this map's scanned props + gun models (each falls back if missing)
    bar(0.15, 'Building the map');
    await this.loader.loadBlocking('core', (p, label) => bar(0.15 + p * 0.7, label), 36);
    // hounds + boss load behind the bar too: streaming them mid-round caused hitches when a dog round or the boss started
    // hounds, boss and synthesized sounds now finish in the background on the title screen (loader.tick; shader
    // compiles there are parallel, so nothing stalls); a dog round or the boss that arrives first still forces them in
    bar(0.97, 'Warming up shaders');
    this.loader.onStage = () => this._bgStatus();
    this._setupTitleScene(); this.resize();
    await (await import('./maps/pbr.js')).pbrReady(this.scene);   // KTX2 surfaces in place before the shaders warm up
    bar(1, 'Warming up shaders'); (await import('./matnorm.js')).unifyScene(this.scene); await this.warmShaders(this.scene, this.camera); // the title view's own materials, in parallel
    $('loading').classList.add('hidden'); this.toTitle();
  }
  initCombatSystems() {
    this.fx = new FX(this.scene, this.audio); this.player = new Player(this); this.scene.add(this.player.shadowBody); this.player.shadowBody.visible = false;
    this.vm.scene.environment = this.world.envMap; this.vm.scene.environmentIntensity = 0.75;
    this.pickupMats = {
      health: new THREE.MeshStandardMaterial({ color: '#e8e4dc', roughness: 0.5 }), healthMark: new THREE.MeshStandardMaterial({ color: '#2a8a3a', emissive: '#2aff6a', emissiveIntensity: 0.35 }),
      armor: new THREE.MeshStandardMaterial({ color: '#2c5a5c', metalness: 0.5, roughness: 0.35, emissive: '#5fd4d0', emissiveIntensity: 0.25 }),
      ammo: new THREE.MeshStandardMaterial({ color: '#4a4a30', metalness: 0.4, roughness: 0.5 }), ammoMark: new THREE.MeshStandardMaterial({ color: '#c8a030', emissive: '#ffb04a', emissiveIntensity: 0.3 }),
      bolt: new THREE.MeshBasicMaterial({ color: '#8fe8ff', toneMapped: true }),
      ring: new THREE.MeshBasicMaterial({ color: '#ff8a40', transparent: true, opacity: 0.75, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }),
    };
  }
  applyQuality() {
    const q = this.settings.quality; const pr = Math.min(devicePixelRatio || 1, q === 'high' ? 2 : q === 'medium' ? 1.5 : 1);
    this.prMax = pr; this.prScale = 1; this.renderer.setPixelRatio(pr); this.renderer.shadowMap.enabled = q !== 'low'; if (this.world.sun) this.world.sun.castShadow = q !== 'low';
    this.renderer.shadowMap.needsUpdate = true;
  }
  resize() {
    const w = innerWidth, h = innerHeight; this.renderer.setSize(w, h, false);
    if (this.composer) this.composer.setSize(w, h); this.camera.aspect = w / h; this.camera.updateProjectionMatrix(); this.vm.resize(w / h);
    if (this.fx) { const s = h * this.renderer.getPixelRatio() / (2 * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2))); this.fx.add.mat.uniforms.scale.value = s; this.fx.smoke.mat.uniforms.scale.value = s; }
    this._rotateHint();
  }

  // ---------- menus ----------
  _show(id) { for (const s of ['title', 'pause', 'settings', 'controls', 'howto', 'credits', 'augments', 'gameover', 'clicktoplay', 'padtest', 'barracks', 'coop']) $(s).classList.toggle('hidden', s !== id); this.menuId = id; this.menuFocus = 0; this._focusables(); this._rotateHint(); }
  // menus work upright on a phone; only play needs landscape
  _rotateHint() { $('rotate').classList.toggle('hidden', !(this.input.isTouch && innerHeight > innerWidth && this.menuId === null)); }
  _hideMenus() { this._show(null); }
  _focusAction(action) {   // move menu focus (pad highlight and keyboard focus) to a visible button by its action
    const list = this._focusables(); const i = list.findIndex((b) => b.dataset.action === action); if (i < 0) return;
    this.menuFocus = i; this._focusables(); list[i].focus({ preventScroll: true });
  }
  _focusables() { const vis = [...document.querySelectorAll('.screen:not(.hidden) .mbtn, .screen:not(.hidden) .aug, .screen:not(.hidden) .srow input, .screen:not(.hidden) .srow select')].filter((b) => !b.closest('.spane.hidden')); vis.forEach((b, i) => b.classList.toggle('focus', i === this.menuFocus && this.input.lastDevice === 'pad')); if (this.input.lastDevice === 'pad' && vis[this.menuFocus]) vis[this.menuFocus].scrollIntoView({ block: 'nearest' }); return vis; }
  _bindMenus() {
    document.body.addEventListener('click', (e) => {
      const b = e.target.closest('[data-action]'); if (!b) return; this.audio.init(); this.audio.ui('ui_click'); this._action(b.dataset.action);
    });
    document.body.addEventListener('mouseover', (e) => { if (e.target.closest('.mbtn, .aug')) this.audio.ui('ui_hover', 0.7); });
  }
  _action(a) {
    if (a === 'zombies' || a === 'survival') { this.leaveCoop(); this.startMode('zombies'); }
    else if (a === 'coop') { this.menuReturn = 'title'; this._coopScreen(); }
    else if (a.startsWith('coop:')) this._coopAction(a.slice(5));
    else if (a.startsWith('map:')) { const id = a.slice(4); if (id !== MAP_ID) { this.leaveCoop(); selectMap(id); } }
    else if (a === 'padtest') { this.menuReturn = 'settings'; this.padFrom = this.state === 'paused' ? 'pause' : 'title'; this._show('padtest'); }
    else if (a === 'howto' || a === 'credits') { this.menuReturn = 'title'; this._show(a); }
    else if (a.startsWith('set:')) { const id = a.slice(4); for (const p of document.querySelectorAll('.spane')) p.classList.toggle('hidden', p.id !== 'sp-' + id); for (const b of document.querySelectorAll('.stabs .mbtn')) b.classList.toggle('on', b.dataset.action === a); this._focusables(); }
    else if (a === 'fullscreen') { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen?.().catch(() => {}); }
    else if (a === 'controls') { this.menuReturn = this.state === 'paused' ? 'pause' : 'title'; this._show('controls'); }
    else if (a === 'settings') { this.menuReturn = this.state === 'paused' ? 'pause' : 'title'; this._syncSettingsUI(); this._show('settings'); }
    else if (a === 'barracks') { this.menuReturn = 'title'; this.bkTab = 'stats'; renderBarracks($('bk-root'), this.bkTab); this._show('barracks'); }
    else if (a.startsWith('bk:')) { // Barracks: switch tab or pick a loadout option; re-rendering keeps the focused index
      const [, kind, id] = a.split(':'); const f = this.menuFocus;
      if (kind === 'tab') this.bkTab = id; else if (!prog.select(kind, id)) this.audio.ui('denied');
      renderBarracks($('bk-root'), this.bkTab); this.menuFocus = f; this._focusables();
    }
    else if (a === 'back') {
      const fromPadTest = !$('padtest').classList.contains('hidden');
      this._show(this.menuReturn || 'title'); if (this.state === 'title') renderTitleCard($('pcard'));
      if (fromPadTest) { this._focusAction('padtest'); this.menuReturn = this.padFrom || 'title'; }   // back on the button that opened it
    }
    else if (a === 'resume' || a === 'continue') this.resume();
    else if (a === 'restart') { if (!this.net) this.startMode('zombies'); else if (this.net.isHost) this.net.startMatch(); }
    else if (a === 'quit') { this.leaveCoop(); this.toTitle(); }
  }

  // ---------- co-op ----------
  _coopScreen(status) {
    const nm = $('coop-name'); if (!nm.value) nm.value = this.settings.coopName || '';
    const sv = $('coop-survivor'); if (!sv.options.length) sv.innerHTML = ['<option value="-1">By slot</option>', ...SURVIVORS.map((n, i) => `<option value="${i}">${n}</option>`)].join('');
    sv.value = String(this.settings.coopSurvivor ?? -1);
    renderLobby(this, status ?? ''); this._show('coop');
  }
  async _coopAction(a) {
    const status = (t) => renderLobby(this, t);
    const name = cleanName($('coop-name').value) || this.settings.coopName || ''; if (name !== this.settings.coopName) { this.settings.coopName = name; this._applySettings('coopName'); }
    const pick = parseInt($('coop-survivor').value, 10); const sv = Number.isInteger(pick) && pick >= 0 ? pick : -1; if (sv !== this.settings.coopSurvivor) { this.settings.coopSurvivor = sv; this._applySettings('coopSurvivor'); }
    if (a === 'leave') { this.leaveCoop(); this._show('title'); return; }
    if (a === 'copy') { try { await navigator.clipboard.writeText(this.net.s.code); status('Code copied.'); } catch { status('Copy failed: read the code out to your friends.'); } return; }
    if (a === 'go') { if (this.net && this.net.isHost) this.net.startMatch(); return; }
    if (a.startsWith('kick:')) { if (this.net && this.net.isHost) this.net.s.kick(+a.slice(5)); return; }
    if (this.net || this._coopBusy) return; this._coopBusy = true;
    const s = new CoopSession();
    try {
      if (a === 'host') { status('Opening a game…'); await s.hostGame(name || 'Host', MAP_ID, sv); }
      else if (a === 'join') {
        const code = cleanCode($('coop-code').value); $('coop-code').value = code; status(`Looking for game ${code}…`);
        const w = await s.joinGame(code, name, sv);
        if (w.map !== MAP_ID) { // the host is on another map: reload onto it and rejoin automatically
          status('Loading the host\'s map…'); s.leave(); const u = new URL(location.href); u.searchParams.set('map', w.map); u.searchParams.set('join', code);
          try { localStorage.setItem('deadtide.map', w.map); } catch {} setTimeout(() => { location.href = u.toString(); }, 350); return;
        }
      } else return;
      this._attachSession(s); status(a === 'host' ? 'Share the code. Friends pick CO-OP, type it and press JOIN.' : undefined);
    } catch (e) { s.leave(); status(`<span class="bad">${(e && e.message) || 'Could not connect.'}</span>`); }
    finally { this._coopBusy = false; }
  }
  _attachSession(s) {
    this.net = new CoopSync(this, s);
    s.onRoster = () => { this.lobbyRefresh(); if (this.voice) this.voice.connectAll(); };
    this.voice = new VoiceChat(this, s); this.voice.start(this.settings.voice);
    this.lobbyRefresh();
  }
  lobbyRefresh() { if (!$('coop').classList.contains('hidden')) renderLobby(this); }
  leaveCoop() {
    if (this.voice) { this.voice.stop(); this.voice = null; }
    if (this.net) { const n = this.net; this.net = null; n.leave(); }
    this.team.show(false); this.specTarget = null;
  }
  // the session ended from the other side (host left, connection lost, removed)
  coopEnded(why) {
    console.warn('[coop] session ended:', why, 'state', this.state);
    const playing = this.state !== 'title'; this.leaveCoop();
    if (playing) this.toTitle();
    this.menuReturn = 'title'; this._coopScreen(`<span class="bad">${why}</span>`);
  }
  // nearest player standing (not down, not out) for a zombie to chase; solo: always the player
  targetFor(z) {
    const P = this.player; if (!this.net) return P;
    let best = null, bd = 1e9; const cur = z.tgt;
    const look = (p) => { if (!p.alive || p.downed > 0 || p.dead) return; let d = (p.pos.x - z.pos.x) ** 2 + (p.pos.z - z.pos.z) ** 2; if (p === cur) d *= 0.6; if (d < bd) { bd = d; best = p; } };
    look(P); for (const r of this.net.remotes.values()) if (r.got) look(r);
    return best || P;
  }
  get live() { return this.state === 'playing' || (!!this.net && (this.state === 'paused' || this.state === 'resuming')); }
  // a hidden tab gets no animation frames: in co-op the world must keep running for the others
  _bgTick() {
    clearInterval(this._bgT); this._bgT = null;
    if (!document.hidden || !this.net) return;
    let last = performance.now();
    this._bgT = setInterval(() => { if (!this.net || !document.hidden) { clearInterval(this._bgT); this._bgT = null; return; } const now = performance.now(); const dt = Math.min(0.1, (now - last) / 1000); last = now; if (this.live) this._play(dt, dt, neutral()); else if (this.net) this.net.s.checkTimeouts(); }, 33);
  }
  _bindSettings() {
    const bind = (id, key, fmt = (v) => v) => { const el = $(id); const out = el.parentElement.querySelector('output'); el.addEventListener('input', () => { const v = el.type === 'checkbox' ? el.checked : el.tagName === 'SELECT' ? el.value : parseFloat(el.value); this.settings[key] = v; if (out) out.textContent = fmt(v); this._applySettings(key); this._flashSaved(el); }); };
    bind('s-sens', 'sens', (v) => v.toFixed(2)); bind('s-adssens', 'adssens', (v) => v.toFixed(2)); bind('s-master', 'master', (v) => Math.round(v * 100)); bind('s-music', 'music', (v) => Math.round(v * 100)); bind('s-sfx', 'sfx', (v) => Math.round(v * 100)); bind('s-fov', 'fov'); bind('s-quality', 'quality'); bind('s-invert', 'invert'); bind('s-assist', 'aimAssist'); bind('s-holdsprint', 'holdSprint');
    const pct = (v) => Math.round(v * 100) + '%';
    bind('s-padx', 'padSensX', (v) => v.toFixed(2)); bind('s-pady', 'padSensY', (v) => v.toFixed(2)); bind('s-padads', 'padAds', (v) => v.toFixed(2)); bind('s-paddz', 'padDeadzone', pct); bind('s-padinvert', 'padInvert');
    bind('s-bright', 'bright', pct); bind('s-shake', 'shake', pct); bind('s-calm', 'calm'); bind('s-showfps', 'showFps');
    bind('s-keeper', 'keeper'); bind('s-voice', 'voice'); bind('s-voicevol', 'voiceVol', (v) => Math.round(v * 100));
  }
  // A brief "Saved" beside a dropdown or toggle when it changes (sliders already show their value there)
  _flashSaved(el) {
    const row = el.closest('.srow'); if (!row || row.querySelector('output')) return;
    let tag = row.querySelector('.saved');
    if (!tag) { tag = document.createElement('span'); tag.className = 'saved'; tag.setAttribute('role', 'status'); tag.textContent = 'Saved'; row.appendChild(tag); }
    tag.classList.add('on'); clearTimeout(tag._t); tag._t = setTimeout(() => tag.classList.remove('on'), 1500);
  }
  // Settings > Key bindings: click an action, press the new key (Escape cancels); a key already in use swaps places
  _keyBindingsUI() {
    const host = $('settings'); if (!host || $('keybinds')) return;
    const box = document.createElement('div'); box.id = 'keybinds'; box.className = 'keybinds';
    box.innerHTML = '<div class="kbhead">Key bindings</div>'; const rows = document.createElement('div'); rows.className = 'kbrows'; box.appendChild(rows);
    const draw = () => { rows.innerHTML = ''; for (const a in BIND_LABELS) { const b = document.createElement('button'); b.className = 'kbrow'; b.dataset.act = a;
      b.innerHTML = `<span>${BIND_LABELS[a]}</span><kbd>${keyName(BIND[a])}</kbd>`; b.onclick = () => listen(a, b); rows.appendChild(b); } };
    const listen = (a, b) => { b.querySelector('kbd').textContent = 'press a key…'; b.classList.add('listening');
      const on = (e) => { e.preventDefault(); e.stopPropagation(); removeEventListener('keydown', on, true); if (e.code !== 'Escape') setBind(a, e.code); draw(); };
      addEventListener('keydown', on, true); };
    const reset = document.createElement('button'); reset.className = 'kbreset'; reset.textContent = 'Reset keys to default'; reset.onclick = () => { resetBinds(); draw(); };
    box.appendChild(reset); draw();
    $('sp-mouse').appendChild(box);
  }
  _syncSettingsUI() {
    this._keyBindingsUI();
    const s = this.settings; const set = (id, v, f) => { const el = $(id); if (el.type === 'checkbox') el.checked = v; else el.value = v; const o = el.parentElement.querySelector('output'); if (o) o.textContent = f ? f(v) : v; };
    set('s-sens', s.sens, (v) => (+v).toFixed(2)); set('s-adssens', s.adssens, (v) => (+v).toFixed(2)); set('s-master', s.master, (v) => Math.round(v * 100)); set('s-music', s.music, (v) => Math.round(v * 100)); set('s-sfx', s.sfx, (v) => Math.round(v * 100)); set('s-fov', s.fov); set('s-quality', s.quality); set('s-invert', s.invert); set('s-assist', s.aimAssist); set('s-holdsprint', s.holdSprint);
    set('s-padx', s.padSensX ?? 1, (v) => (+v).toFixed(2)); set('s-pady', s.padSensY ?? 1, (v) => (+v).toFixed(2)); set('s-padads', s.padAds ?? 0.7, (v) => (+v).toFixed(2));
    set('s-paddz', s.padDeadzone ?? 0.15, (v) => Math.round(v * 100) + '%'); set('s-padinvert', !!s.padInvert);
    set('s-bright', s.bright, (v) => Math.round(v * 100) + '%'); set('s-shake', s.shake, (v) => Math.round(v * 100) + '%'); set('s-calm', s.calm); set('s-showfps', s.showFps);
    set('s-keeper', s.keeper !== false); set('s-voice', s.voice || 'ptt'); set('s-voicevol', s.voiceVol ?? 1, (v) => Math.round(v * 100));
  }
  _applySettings(key) {
    try { localStorage.setItem('duskline.settings', JSON.stringify(this.settings)); } catch {}
    if (key === 'master' || key === 'music' || key === 'sfx') this.audio.setVolumes(this.settings.master, this.settings.music, this.settings.sfx);
    if (key === 'bright') this.renderer.toneMappingExposure = 0.95 * this.settings.bright;
    if (key === 'calm') { this.fx.calm = this.settings.calm; document.body.classList.toggle('calm', this.settings.calm); }
    if (key === 'showFps') $('fps').classList.toggle('hidden', !this.settings.showFps);
    if (key === 'quality') this.applyQuality();
    if (key === 'holdSprint') this.input.holdSprint = this.settings.holdSprint;
    if (key === 'keeper' && !this.settings.keeper) this.keeper.clear();
    if (key === 'voiceVol' && this.voice) this.voice.setVolume(this.settings.voiceVol);
    if (key === 'voice' && this.net) {
      const v = this.settings.voice; if (this.voice && this.voice.mode !== 'off' && v !== 'off') { this.voice.mode = v; this.voice._setTx(v === 'open'); return; }   // push-to-talk <-> open mic: same calls
      if (this.voice) this.voice.stop(); this.voice = new VoiceChat(this, this.net.s); this.voice.start(v);
    }
  }
  _bgStatus() { const el = $('bgstage'); if (el) el.textContent = this.loader.status(); }

  _setupTitleScene() {
    // showcase squad standing in the plaza for the title camera
    this.showcase = [];
    const spots = LAYOUT.showcase.spots;
    const [sx, sz] = LAYOUT.showcase.shift || [0, 0];
    for (const [x0, z0, ry, v] of spots) { const x = x0 + sx, z = z0 + sz, r = buildZombie(v); r.position.set(x, 0, z); r.rotation.y = ry; this.scene.add(r); this.showcase.push({ r, x, z, ry, a: { phase: Math.random() * 6, speed: 0.6, gait: 'walk', limp: Math.random() * 0.6, tilt: (Math.random() - 0.5) * 0.4, t: Math.random() * 9, attack: 0, climb: 0, rise: 0 } }); }
  }
  _clearShowcase() { for (const s of this.showcase || []) this.scene.remove(s.r); this.showcase = []; }

  toTitle() {
    if (this._initComfort) { this._initComfort = false; this._applySettings('calm'); this._applySettings('showFps'); }
    this.state = 'title'; prog.endRun(); renderTitleCard($('pcard')); this._cleanupRound(); this.input.unlock(); this.hud.show(false); $('touch').classList.add('hidden');
    if (this.player) this.player.shadowBody.visible = false;
    $('title').classList.remove('hidden'); this._show('title'); this.audio.restoreWorld(); this.audio.stopLoops(); this.audio.playMusic('ztitle');
    const best = loadBest(); const bossName = LAYOUT.boss.name.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase()).replace(/^The /, '');
    $('best').textContent = best ? `${LAYOUT.title} best: round ${best.round} · ${best.points.toLocaleString('en-US')} points · ${best.kills} kills${best.wins ? ` · ${bossName} defeated ×${best.wins}` : ''}` : LAYOUT.tagline;
    for (const b of document.querySelectorAll('[data-map]')) b.classList.toggle('sel', b.dataset.map === MAP_ID);
    // pages the browser won't give controllers to (plain-http LAN address, embedded preview): say so up front
    const hard = this.input.padBlockers().filter((m) => !m.startsWith('Click'));
    if (hard.length) $('best').innerHTML += `<br><span style="color:#ffd56a">Controller: ${hard[0]}</span>`;
    if (/[?&]padtest\b/.test(location.search) && !this._ptShown) { this._ptShown = true; this.menuReturn = this.padFrom = 'title'; this._show('padtest'); }
    if (!this.showcase || !this.showcase.length) this._setupTitleScene();
    this._bgStatus(); this.keeper.clear(); this.team.show(false);
    // joined a host on another map: the page reloaded onto it, carry on joining
    const q = new URLSearchParams(location.search), jc = cleanCode(q.get('join'));
    if (jc && !this._autoJoined) { this._autoJoined = true; q.delete('join'); history.replaceState(null, '', `${location.pathname}?${q}`); this._coopScreen(); $('coop-code').value = jc; this._coopAction('join'); }
  }
  _cleanupRound() {
    for (const b of this.bots) b.remove(); this.bots = []; this.entities = []; this.boss = null;
    for (const c of this.critters) c.remove(); this.critters = [];
    if (this.ghostShip) { this.ghostShip.dispose(); this.ghostShip = null; }
    for (const p of this.projectiles) this.scene.remove(p.mesh); this.projectiles = []; this.lure = null;
    for (const p of this.pickups) this.scene.remove(p.mesh); this.pickups = [];
    for (const h of this.hazards) this.scene.remove(h.mesh); this.hazards = [];
    this.timers = []; this.fields.clear(); if (this.fx) this.fx.clear();
  }
  startMode(kind) {
    // Recast pathing (navmesh.js + its worker) loads on the first run, not on the title load; the grid steers until then
    this.efk.load(); this.efk.clear();
    if (!this.navmod && !this._navLoading) this._navLoading = import('./navmesh.js').then((m) => m.initRecast().then(() => { this.navmod = m; }), (e) => console.warn('Recast module failed to load, enemies keep the grid pathing', e));
    this.audio.init(); this.loader.ensure('sfx'); prog.endRun(); this._cleanupRound(); this._clearShowcase(); // sounds normally finish synthesizing on the title screen
    this.augs = {}; this.hud.reset(); this.mode = new ZombiesMode(this); this.prog = prog; // debug handle: __game.prog
    const P = this.player; P.reset(true); P.pos.set(LAYOUT.start[0], 0, LAYOUT.start[1]); P.yaw = 0; P.pitch = 0; P.shadowBody.visible = true; this.hud.perks(P);
    this.entities = [P]; this.gameTime = 0; this.stats = { shots: 0, kills: 0, heads: 0, maxRank: 0, start: 0 };
    if (this.net) { const o = this.net.spawnOffset(this.net.pid); P.pos.x += o[0]; P.pos.z += o[1]; this.net.begin(); this.keeper.clear(); }
    this.team.show(!!this.net); $('pause-restart').classList.toggle('hidden', !!this.net); $('pause-coop').classList.toggle('hidden', !this.net);
    $('pause-quit').textContent = this.net ? 'LEAVE GAME' : 'QUIT TO TITLE';
    this.hud.show(true); this.hud.weapon(P); this._hideMenus();
    $('touch').classList.toggle('hidden', !this.input.isTouch);
    this.audio.restoreWorld(); for (const [id, v] of LAYOUT.loops) this.audio.loop(id, v);
    this.mode.start();
    // a joiner's match starts from a network message, not a click: the browser may refuse the pointer lock, so ask for a click
    if (this.net && !this.net.isHost && this.input.lastDevice === 'kbm') { this.state = 'resuming'; this.input.lock(); setTimeout(() => { if (this.state === 'resuming' && !this.input.locked) this._show('clicktoplay'); }, 600); }
    else { this.state = 'playing'; this.input.lock(); }
  }
  addBot(b) { this.bots.push(b); this.entities.push(b); if (this.net && this.net.isHost) this.net.botAdded(b); }
  replaceBot(old, nb) { const i = this.bots.indexOf(old); if (i >= 0) this.bots[i] = nb; else this.bots.push(nb); const j = this.entities.indexOf(old); if (j >= 0) this.entities[j] = nb; else this.entities.push(nb); }
  respawnPlayer(p) { const P = this.player; P.reset(false); P.pos.copy(p); P.alive = true; P.refillAll(); }
  pickSpawn(minDist) {
    const P = this.player; const cands = this.world.spawns; let best = null, bs = -1e9;
    for (let i = 0; i < 24; i++) {
      const c = cands[Math.floor(Math.random() * cands.length)]; const d = c.distanceTo(P.pos);
      let s = d >= minDist ? 100 - Math.abs(d - minDist - 12) : -1000 + d;
      for (const b of this.bots) if (b.alive) { const bd = c.distanceTo(b.pos); if (bd < 4) s -= 50; }
      if (this.mode && this.mode.kind === 'ffa') for (const b of this.bots) if (b.alive) s += Math.min(20, c.distanceTo(b.pos)) * 0.5;
      if (s > bs) { bs = s; best = c; }
    }
    return best.clone();
  }

  // ---------- pause / resume ----------
  _onLock(locked) {
    if (!locked && this.state === 'playing') this.pause();
    if (locked && (this.state === 'resuming' || this.state === 'paused')) this._resumeNow();
  }
  pause() {
    if (this.state !== 'playing') return; this.state = 'paused'; if (!this.net) this.audio.pauseWorld(); this._show('pause'); this.input.unlock(); this.audio.ui('ui_click');
    this.hud.scoreboard(false);
  }
  resume() {
    if (this.input.lastDevice === 'pad' || this.input.isTouch && !matchMedia('(pointer: fine)').matches) return this._resumeNow();
    this.state = 'resuming'; this.input.lock();
    setTimeout(() => { if (this.state === 'resuming' && !this.input.locked) this._show('clicktoplay'); }, 600);
  }
  _resumeNow() { this.state = 'playing'; this._hideMenus(); this.audio.resumeWorld(); this.input.resetTouchToggles(); this.clock.getDelta(); }

  showAugments(wave) {
    if (this.state !== 'playing') return;
    this.state = 'augment'; this.input.unlock();
    const pool = AUGMENTS.slice().sort(() => Math.random() - 0.5).slice(0, 3);
    $('aug-title').textContent = `WAVE ${wave} CLEARED`;
    $('augcards').innerHTML = pool.map((a) => `<button class="aug" data-aug="${a.id}"><div class="an">${a.name}</div><div class="ad">${a.desc}</div><div class="ak">STACKS: ${this.augs[a.id] || 0} → ${(this.augs[a.id] || 0) + 1}</div></button>`).join('');
    const owned = Object.entries(this.augs).map(([k, n]) => `${AUGMENTS.find((a) => a.id === k).name} ×${n}`);
    $('auglist').textContent = owned.length ? `Active: ${owned.join(' · ')}` : 'No augments yet.';
    for (const b of document.querySelectorAll('.aug')) b.addEventListener('click', () => this.chooseAugment(b.dataset.aug));
    this._show('augments'); this.audio.ui('ui_confirm');
  }
  chooseAugment(id) {
    this.audio.ui('ui_confirm'); this.augs[id] = (this.augs[id] || 0) + 1; const P = this.player;
    if (id === 'hp') { P.maxHp = 100 + 20 * this.augs.hp; P.hp = P.maxHp; }
    if (id === 'armor') { P.maxArmor = 150 + 25 * this.augs.armor; P.armor = P.maxArmor; }
    if (id === 'nade') P.grenades = Math.min(P.maxGrenades(), P.grenades + 1);
    if (id === 'mag') for (const k of P.inv) P.ammo[k].mag = P.magSize(k);
    P.hp = Math.min(P.maxHp, P.hp + 30); this.hud.weapon(P);
    this._hideMenus(); this.state = 'playing';
    if (this.input.lastDevice === 'kbm') { this.state = 'resuming'; this.input.lock(); setTimeout(() => { if (this.state === 'resuming' && !this.input.locked) this._show('clicktoplay'); }, 600); }
    this.mode.nextWave();
  }

  // ---------- endings ----------
  gameOver() {
    this.state = 'gameover'; this.input.unlock();
    this.audio.hardStopWorld(); // music, ambience and world SFX stop immediately
    this.audio.ui('sting_death', 1);
    $('go-title').textContent = LAYOUT.lossTitle; prog.endRun();
    this._zstats(`${this.net ? 'Your crew' : 'You'} survived <b>${this.mode.round}</b> round${this.mode.round === 1 ? '' : 's'}`);
    $('go-continue').classList.add('hidden'); this._show('gameover'); $('touch').classList.add('hidden');
    // co-op: the host can start another run with the same crew; joiners wait for it or leave
    $('go-retry').classList.toggle('hidden', !!this.net && !this.net.isHost); $('go-retry').textContent = this.net ? 'PLAY AGAIN (EVERYONE)' : 'RETRY';
    $('go-quit').textContent = this.net ? 'LEAVE GAME' : 'QUIT TO TITLE';
    this.team.show(false); this.keeper.say('gameover', null, true);
  }
  victory() {
    // zombies: a win pauses (not ends) the run, so CONTINUE can pick up exactly where it was (co-op: the world keeps going meanwhile)
    const keep = !!(this.mode && this.mode.won); $('go-continue').classList.toggle('hidden', !keep);
    if (keep) { this.state = 'paused'; if (!this.net) this.audio.pauseWorld(); } else { this.state = 'gameover'; this.audio.hardStopWorld(); }
    $('go-retry').classList.toggle('hidden', !!this.net); $('go-quit').textContent = this.net ? 'LEAVE GAME' : 'QUIT TO TITLE';
    this.input.unlock(); this.audio.ui('sting_victory', 1);
    $('go-title').textContent = LAYOUT.boss.win; this._zstats(`${LAYOUT.boss.name.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())} destroyed on round <b>${this.mode.round}</b>`); this._show('gameover'); $('touch').classList.add('hidden');
  }
  ffaEnd(rows) {
    this.state = 'gameover'; this.input.unlock(); this.audio.hardStopWorld();
    const won = rows[0].me; this.audio.ui(won ? 'sting_victory' : 'sting_death', 1);
    $('go-title').textContent = won ? 'MATCH WON' : `${rows[0].name} WINS`;
    $('go-stats').innerHTML = rows.map((r, i) => `<span>${i + 1}. ${r.me ? '<b>YOU</b>' : r.name}</span><span>${r.k} K / ${r.d} D</span>`).join('');
    this._show('gameover'); $('touch').classList.add('hidden');
  }
  _zstats(headline) {
    const s = this.mode.summary(); const b = s.best;
    renderResults($('go-xp'), !prog.run || !prog.run.active); $('go-stats').classList.add('z4');
    $('go-stats').innerHTML = `<span class="gh">${headline}</span><span>Points</span><b>${s.points.toLocaleString('en-US')}</b><span>Kills</span><b>${s.kills}</b><span>Headshots</span><b>${s.heads}</b><span>Best style rank</span><b>${['D', 'C', 'B', 'A', 'S', 'SS', 'SSS'][this.stats.maxRank]}</b><span>Personal best</span><b>Round ${b.round} · ${b.points.toLocaleString('en-US')} pts</b>`;
  }
  _stats(headline) {
    const s = this.stats; const acc = s.shots ? Math.round((s.hits / s.shots) * 100) : 0;
    $('go-stats').innerHTML = `${headline ? `<span>${headline}</span><span></span>` : ''}<span>Score</span><b>${this.hud.score.toLocaleString('en-US')}</b><span>Eliminations</span><b>${s.kills}</b><span>Headshots / weak points</span><b>${s.heads}</b><span>Best style rank</span><b>${['D', 'C', 'B', 'A', 'S', 'SS', 'SSS'][s.maxRank]}</b><span>Augments</span><b>${Object.values(this.augs).reduce((a, b) => a + b, 0)}</b>`;
  }

  onBossPhase(phase) { if (this.mode && this.mode.onBossPhase) this.mode.onBossPhase(phase); }

  // ---------- timing helpers ----------
  after(t, fn) { this.timers.push({ t, fn }); }
  shake(a) { this.trauma = Math.min(1.2, this.trauma + a * this.settings.shake); }
  // at most one hit-stop per 0.6 s (real time): chained kills in a horde used to stack into repeated freezes
  hitStop(d) { const now = performance.now(); if (now - (this._lastStop || -1e9) < 600) return; this._lastStop = now; this.stopT = Math.max(this.stopT, d); }
  heavyCombat() { if (this.state !== 'playing') return false; let n = 0; for (const b of this.bots) if (b.alive && b.team === 'enemy') n++; return n >= 3 || (this.player && this.player.sinceDamage < 3); }

  fieldFor(T) {
    const key = T.fieldKey || (T.isPlayer ? 'P' : T.id); let f = this.fields.get(key);
    const [ci, cj] = this.world.cellOf(T.pos.x, T.pos.z);
    if (!f) { f = { dist: null, ci: -1, cj: -1, t: -9 }; this.fields.set(key, f); }
    if ((f.ci !== ci || f.cj !== cj) && this.gameTime - f.t > 0.3) { f.goal = this.world.standGoal(T.pos); const q = f.goal || T.pos; f.dist = this.world.flowField(q.x, q.z, f.dist || undefined); f.ci = ci; f.cj = cj; f.t = this.gameTime; }
    return f.dist;
  }

  // ---------- combat core ----------
  // Ray against world + bot hit spheres. Returns nearest hit.
  traceShot(o, d, maxT, worldOnlyForAim = false) {
    const wh = this.world.raycast(o, d, maxT); let best = wh ? { ...wh } : null; let bt = wh ? wh.t : maxT;
    for (const b of this.critters.length ? this.bots.concat(this.critters) : this.bots) {   // critters (the gull) can be shot too
      if (!b.alive) continue; const c = b.center(_v); const toC = _v2.subVectors(c, o); const along = toC.dot(d);
      if (along < 0 || along > bt + 3) continue; const perp2 = toC.lengthSq() - along * along; if (perp2 > (b.height * b.S + 1) ** 2) continue;
      for (const s of b.hitSpheres()) {
        const L = _v3.subVectors(s.c, o); const tca = L.dot(d); if (tca < 0) continue; const d2 = L.lengthSq() - tca * tca; if (d2 > s.r * s.r) continue;
        const t = tca - Math.sqrt(s.r * s.r - d2);
        // prefer weak/head when overlapping spheres are hit at nearly the same depth
        const bias = s.part === 'weak' ? 0.08 : s.part === 'head' ? 0.05 : 0;
        if (t - bias < bt) { bt = t; best = { t, bot: b, part: s.part, mult: b.partMultiplier(s.part) }; }
      }
    }
    return best;
  }
  damage(target, amount, info) {
    if (!target.alive || amount <= 0) return;
    if (target.critter) { if (info.source === this.player) target.hit(info); return; }   // the gull: any hit from you brings it down
    const P = this.player, N = this.net; const fromPlayer = info.source === P, anyPlayer = !!(info.source && info.source.isPlayer);
    // co-op: a teammate is hurt on their own machine (no friendly fire); a joiner's hit on a host-owned enemy goes to the host
    if (target.isRemote) { if (!anyPlayer && N && N.isHost) N.hurt(target, amount, info); return; }
    if (N && !N.isHost && target.net) return this._netHit(target, amount, info);
    // Player attacks deal 1.25x; enemy damage and self-inflicted explosive damage are untouched.
    if (anyPlayer && target !== P) amount *= PLAYER_DAMAGE_MULT;
    if (target === P) return this._damagePlayer(amount, info);
    if (target.type === 'boss' && target.boss.trans > 0) amount *= 0.15;
    if (anyPlayer && this.mode.instaKill && target.type === 'zombie') amount = target.hp + 1;
    target.hp -= amount; if (this.mode.onHit) this.mode.onHit(target, amount, info); target.lastHitBy = info.source; target.onHit(amount, info);
    // Tide Charge on a reforged gun: a chance per hit to shock / burn / drag down the target
    const ch = fromPlayer && info.weapon && P.up.has(info.weapon) && P.charges[info.weapon];
    if (ch && target.applyCharge && Math.random() < CHARGES[ch].chance) target.applyCharge(ch, amount);
    if (fromPlayer) {
      const head = info.part === 'head' || info.part === 'weak'; const kill = target.hp <= 0;
      this.hud.hit(head, kill); this.stats.hits = (this.stats.hits || 0) + 1;
      this.audio.play(head ? (info.part === 'weak' ? 'weakpoint' : 'headshot') : (target.type === 'merc' ? 'hit_flesh' : 'hit_metal'), { bus: 'ui', vol: head ? 0.7 : 0.45, max: 4 });
      if (!kill) this.hud.addStyle(head ? 10 : 2, null);
      if (head && !kill) this.hitStop(0.025);
    }
    if (target.hp <= 0) this._kill(target, info);
  }
  // co-op joiner: our own shot on an enemy the host simulates. Send it, and show the hit here right away
  // (predicted health, flinch, hit marker, sound); the host's kill message does the rest.
  _netHit(target, amount, info) {
    const P = this.player; if (info.source !== P) return;   // traps, firestorm, burns: the host already counts those
    const cid = info.weapon && P.up.has(info.weapon) && P.charges[info.weapon];
    this.net.hit(target, amount, info, cid && Math.random() < CHARGES[cid].chance ? cid : null);
    let a = amount * PLAYER_DAMAGE_MULT; if (this.mode.instaKill && target.type === 'zombie') a = target.hp + 1; if (target.type === 'boss' && target.boss.trans > 0) a *= 0.15;
    target.hp -= a; target.predT = performance.now(); target.onHit(a, info);
    const head = info.part === 'head' || info.part === 'weak', kill = target.hp <= 0;
    this.hud.hit(head, kill); this.stats.hits = (this.stats.hits || 0) + 1;
    this.audio.play(head ? (info.part === 'weak' ? 'weakpoint' : 'headshot') : 'hit_metal', { bus: 'ui', vol: head ? 0.7 : 0.45, max: 4 });
    if (!kill) this.hud.addStyle(head ? 10 : 2, null); if (head && !kill) this.hitStop(0.025);
  }
  _damagePlayer(amount, info) {
    const P = this.player; const g = this; if (!this.live) return;
    if (P.invuln > 0) return;   // mid-revive (net/revive.js)
    // Blastproof: your own explosions (rockets, grenades, Spudbuster) can't hurt you
    if (P.perks && P.perks.has('blastproof') && info.kind === 'explosion' && (info.source === P || !info.source)) return;
    if (info.selfBlast && amount >= 12 && Math.random() < 0.5) this.keeper.say('selfblast');
    let a = amount; const hadArmor = P.armor > 0;
    // health and armor first, then the feedback: a sound, HUD or controller call that throws must never skip going down
    if (P.armor > 0) { const take = Math.min(P.armor, a); P.armor -= take; a -= take; }
    const broke = hadArmor && P.armor <= 0; if (broke) P.armorBroken = true;
    if (a > 0) P.hp -= a;
    if (Number.isNaN(P.hp)) P.hp = 0;   // a bad damage number counts as zero health, never as "still alive"
    P.sinceDamage = 0; P.recharging = false;
    if (info.knock && info.dir) { P.vel.x += info.dir.x * info.knock; P.vel.z += info.dir.z * info.knock; P.vel.y += info.knock * 0.3; P.grounded = false; }
    try {
      if (broke) { this.audio.play('armor_break', { bus: 'ui', vol: 1 }); this.hud.armorBreak(); this.shake(0.3); this.input.rumble(0.8, 0.8, 200); }
      else if (hadArmor) this.audio.play('armor_hit', { bus: 'ui', vol: 0.5, max: 3 });
      if (a > 0) { this.audio.play('flesh_hurt', { bus: 'ui', vol: 0.7, max: 3 }); this.hud.dmgPulse = Math.min(1, this.hud.dmgPulse + a / 30); }
      // directional damage arc
      const src = info.source && info.source.pos ? info.source.pos : info.from;
      if (src) { const dx = src.x - P.pos.x, dz = src.z - P.pos.z; const fx = -Math.sin(P.yaw), fz = -Math.cos(P.yaw), rx = Math.cos(P.yaw), rz = -Math.sin(P.yaw); this.hud.damageFrom(Math.atan2(dx * rx + dz * rz, dx * fx + dz * fz), amount, a <= 0); }
      this.shake(Math.min(0.25, amount / 80)); this.input.rumble(0.3, 0.5, 90);
    } catch (e) { console.warn('hit feedback failed', e); }
    if (P.hp <= 0) this._playerDown(info);
  }
  // Health is gone: Second Wind or a co-op down if the mode has one, otherwise dead (FFA respawn, or game over).
  // Also the per-frame safety net in _play: a player standing at zero health is always resolved here.
  _playerDown(info = {}) {
    const P = this.player;
    if (P.downed > 0) { P.hp = 1; return; }
    if (this.mode.onPlayerDown && this.mode.onPlayerDown()) return;
    P.hp = 0; P.alive = false; P.deaths++;
    if (this.mode.kind === 'ffa') { if (info.source && info.source !== P && info.source.kills !== undefined) { info.source.kills++; this.hud.killfeed(`<em>${info.source.name}</em> eliminated <em>YOU</em>`); } this.mode.onDeath(P, info.source); }
    else this.gameOver();
  }
  // Enemies may crowd you but never stand in your face: separation between them could shove the front rank
  // through the player and into the camera. Each enemy on your level is held a body-width out (crawlers further,
  // they lie stretched toward you), then any part (a reaching arm, a bloater's belly) that still comes within 0.32 m of the eye pushes its owner back.
  _keepOffCamera(P) {
    if (!P.alive || P.coopDead) return;
    const W = this.world, ex = P.pos.x, ez = P.pos.z, ey = P.pos.y + P.eye;
    for (const b of this.bots) {
      if (!b.alive || b.isRemote || b.dead || Math.abs(b.pos.y - P.pos.y) > 1.6) continue;
      let dx = b.pos.x - ex, dz = b.pos.z - ez, d = Math.hypot(dx, dz); if (d > 3) continue;
      if (d < 1e-3) { dx = Math.sin(b.yaw || 0); dz = Math.cos(b.yaw || 0); d = 1; }
      const nx = dx / d, nz = dz / d, ring = (P.radius || 0.38) + (b.radius || 0.4) + (b.crawler ? 0.7 : 0.25);
      let push = Math.max(0, ring - d);
      if (b.hitSpheres && d < ring + 0.9) {   // spheres are padded for the hands and the skin outside them
        for (const sp of b.hitSpheres()) { const gap = Math.hypot(sp.c.x - ex, sp.c.y - ey, sp.c.z - ez) - sp.r - (sp.part === 'limb' ? (b.kind === 'bloater' ? 0.5 : 0.26) : b.kind === 'bloater' ? 0.24 : 0.1); if (gap < 0.32) push = Math.max(push, 0.32 - gap); }
      }
      if (push <= 0) continue;
      b.pos.x += nx * push; b.pos.z += nz * push;
      // walking into one shoulders it aside, so it can't ride along stuck to your front (a dead-centre one goes left or right by id)
      const into = P.vel.x * nx + P.vel.z * nz, side = P.vel.x * nz - P.vel.z * nx;
      if (into > 1) { const k = push * 0.8 * (Math.abs(side) > 0.3 ? -Math.sign(side) : b.id % 2 ? 1 : -1); b.pos.x += nz * k; b.pos.z -= nx * k; }
      const vin = b.vel.x * nx + b.vel.z * nz; if (vin < 0) { b.vel.x -= vin * nx; b.vel.z -= vin * nz; }
      if (W.collide) W.collide(b.pos, b.radius || 0.4, b.height || 1.8, 0.4);
      if (b.rig) { b.rig.position.x += b.pos.x - b.rig.position.x; b.rig.position.z += b.pos.z - b.rig.position.z; b.rig.updateMatrixWorld(true); }
      b.sphereFrame = -1;
    }
  }
  // Where an enemy should head to reach T: along a Recast path (corner to corner) when the nav mesh is ready,
  // otherwise along the grid flow field. Paths are re-planned every ~0.6 s, when the target moves 1.5 m, or after a
  // rebuild. Rebuilds run in a worker (navmesh.js): until the new mesh lands, the previous one keeps steering.
  steer(a, T, out) {
    const W = this.world, NM = this.navmod;
    if (NM && W.recastDirty && NM.recastReady()) {
      const req = NM.requestRecast(W, (R) => {
        if (this.world !== W) return NM.disposeRecast(R);
        NM.disposeRecast(W.recast); W.recast = R; W.recastV = (W.recastV || 0) + 1;
        W.navInfo = { buildMs: R.buildMs, importMs: R.importMs, totalMs: R.totalMs, boxes: R.boxes, tris: R.tris, builds: W.recastV };
      });
      if (req) W.recastDirty = false;
    }
    const N = W.recast;
    if (N) {
      let p = a.navPath; const now = this.gameTime;
      if (!p || now > p.t || p.v !== W.recastV || Math.hypot(T.pos.x - p.tx, T.pos.z - p.tz) > 1.5) {
        this.fieldFor(T); const fg = this.fields.get(T.fieldKey || (T.isPlayer ? 'P' : T.id)).goal, G = T.pos.y > 0.3 && fg ? fg : T.pos;   // up on a ledge: path to the ground beside it
        const r = N.query.computePath({ x: a.pos.x, y: a.pos.y, z: a.pos.z }, { x: G.x, y: Math.max(0, G.y), z: G.z }, { halfExtents: { x: 2, y: 1, z: 2 } });   // y 1 m: never snap onto a beam or container top overhead
        // a path that stops short of the target (no route on the mesh) is no use: leave that one to the grid
        const e = r.success && r.path.length > 1 ? r.path[r.path.length - 1] : null; const full = e && Math.hypot(e.x - G.x, e.z - G.z) < 2;
        p = a.navPath = { t: now + 0.5 + Math.random() * 0.2, tx: T.pos.x, tz: T.pos.z, v: W.recastV, pts: full ? r.path : null, i: 1 };
      }
      if (p.pts) {
        const q = p.pts; while (p.i < q.length - 1 && Math.hypot(q[p.i].x - a.pos.x, q[p.i].z - a.pos.z) < 0.7) p.i++;
        out.set(q[p.i].x - a.pos.x, 0, q[p.i].z - a.pos.z); const l = out.length();
        if (l > 0.05) return out.divideScalar(l);
      }
    }
    return W.flowDir(this.fieldFor(T), a.pos.x, a.pos.z, out);
  }
  // true when the nav-mesh route to T still bends round something (a fence, a container corner): don't charge straight
  pathBends(a) { const p = a.navPath; return !!(this.world.recast && p && p.pts && p.pts.length - p.i > 1); }
  _kill(bot, info) {
    const P = this.player; bot.die(info); const killer = info.source; const Z = this.mode.kind === 'zombies';
    if (this.net && this.net.isHost) this.net.killed(bot, info);
    if (this.mode.onKill) this.mode.onKill(bot, info);
    if (this.boss === bot) this.boss = null;
    if (this.mode.kind === 'ffa') { bot.deaths++; if (killer && killer !== bot) killer.kills++; this.mode.onDeath(bot, killer); }
    if (killer === P) {
      this.stats.kills++; const ev = []; let pts = 60 + ({ robot: 30, dog: 20, exo: 150, boss: 600 }[bot.type] || 0);
      const head = info.part === 'head', weak = info.part === 'weak';
      if (head) { ev.push(['HEADSHOT', 60]); this.stats.heads++; }
      if (weak) { ev.push(['WEAK POINT', 60]); this.stats.heads++; }
      if (P.sliding > 0) ev.push(['SLIDE KILL', 110]);
      if (P.airborne) ev.push(['AIRBORNE', 110]);
      if (P.swapKillWindow > 0) ev.push(['QUICK SWAP', 90]);
      if (info.kind === 'melee') ev.push(['EXECUTION', 100]);
      if (P.odActive > 0) ev.push(['OVERDRIVE', 20]);
      const now = this.gameTime; this.multi = now - this.lastKillT < 1.3 ? this.multi + 1 : 0; this.lastKillT = now;
      if (this.multi > 0) ev.push([['DOUBLE KILL', 'TRIPLE KILL', 'MULTI KILL', 'MASSACRE'][Math.min(3, this.multi - 1)], 80 * this.multi]);
      this.hud.addStyle(pts, bot.type === 'boss' ? 'JUGGERNAUT' : 'KILL');
      for (const [l, p] of ev) { this.hud.addStyle(p, l); pts += p; }
      this.hud.addScore(bot.cfg.score + pts); this.stats.maxRank = Math.max(this.stats.maxRank, this.hud.rankIdx);
      if ((head || weak) && this.augs.leech) P.hp = Math.min(P.maxHp, P.hp + 12 * this.augs.leech);
      this.hitStop(head || weak ? 0.075 : 0.05); this.audio.play('kill', { bus: 'ui', vol: 0.8 }); this.shake(0.08);
      if (!Z || bot.isBoss) this.hud.killfeed(`<em>YOU</em> ${info.kind === 'melee' ? 'executed' : info.kind === 'explosion' ? 'blew up' : 'eliminated'} ${bot.name}${head ? ' — HEADSHOT' : weak ? ' — WEAK POINT' : ''}`, head || weak);
    } else if (killer && killer.name && this.mode.kind === 'ffa') this.hud.killfeed(`<em>${killer.name}</em> eliminated ${bot.name}`);
    if (!Z) this._drops(bot, killer === P);
  }
  _drops(bot, byPlayer) {
    const big = bot.type === 'exo' || bot.type === 'boss'; const sc = this.augs.magnet || 0;
    const kinds = [];
    if (Math.random() < 0.5 + sc * 0.1 || big) kinds.push('health');
    if (Math.random() < 0.4 + sc * 0.1 || big) kinds.push('armor');
    if (Math.random() < 0.6 + sc * 0.1 || big) kinds.push('ammo');
    if (!kinds.length) kinds.push(Math.random() < 0.5 ? 'ammo' : 'health');
    if (big) kinds.push('ammo', 'health');
    const c = bot.center(new THREE.Vector3());
    kinds.forEach((k, i) => { const a = (i / kinds.length) * Math.PI * 2 + Math.random(); this.spawnPickup(k, c.x + Math.cos(a) * 0.6, c.z + Math.sin(a) * 0.6, Math.cos(a) * 2.5, Math.sin(a) * 2.5); });
  }
  spawnPickup(kind, x, z, vx, vz) {
    const M = this.pickupMats; const g = new THREE.Group();
    if (kind === 'health') { const b = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.2, 0.24), M.health); g.add(b); const c1 = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.04, 0.05), M.healthMark); c1.position.y = 0.11; g.add(c1); const c2 = c1.clone(); c2.rotation.y = Math.PI / 2; g.add(c2); }
    else if (kind === 'armor') { const b = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.38, 0.06), M.armor); g.add(b); }
    else { const b = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.2, 0.18), M.ammo); g.add(b); const s = new THREE.Mesh(new THREE.BoxGeometry(0.37, 0.04, 0.19), M.ammoMark); s.position.y = 0.06; g.add(s); }
    g.traverse((o) => { if (o.isMesh) o.castShadow = true; }); g.position.set(x, 1, z); this.scene.add(g);
    this.pickups.push({ kind, mesh: g, vel: new THREE.Vector3(vx, 3.5, vz), t: 0, life: 28 });
  }
  _applyPickup(p) {
    const P = this.player;
    if (p.kind === 'health') { if (P.hp >= P.maxHp) return false; P.hp = Math.min(P.maxHp, P.hp + 25); this.audio.play('pickup_health', { bus: 'ui', vol: 0.8 }); }
    else if (p.kind === 'armor') { if (P.armor >= P.maxArmor) return false; P.armor = Math.min(P.maxArmor, P.armor + 50); this.audio.play('pickup_armor', { bus: 'ui', vol: 0.8 }); }
    else { const add = { ar: 30, sg: 8, rl: 1, pistol: 16, smg: 32, lmg: 50, tide: 2, spud: 4 }; let any = false; for (const id of P.inv) { const a = P.ammo[id]; const nr = Math.min(WEAPONS[id].maxReserve, a.reserve + (add[id] ?? Math.ceil(WEAPONS[id].mag / 2))); if (nr > a.reserve) any = true; a.reserve = nr; } if (Math.random() < 0.3 && P.grenades < P.maxGrenades()) { P.grenades++; any = true; } if (!any) return false; this.audio.play('pickup_ammo', { bus: 'ui', vol: 0.8 }); this.hud.weapon(P); }
    this.hud.pickup(p.kind); return true;
  }

  // cosmetic: someone else's projectile shown here (a teammate's grenade, an enemy rocket on a joiner): it flies and
  // bursts but deals no damage, because the machine that owns it already applied that
  spawnProjectile(type, pos, vel, owner, cosmetic = false) {
    if (this.net && !cosmetic && type !== 'spudlet') this.net.projectile(type, pos, vel, owner);
    if (this.net && !this.net.isHost && owner === this.player && type === 'siren') cosmetic = true;   // the host runs our Siren Can: its zombies live there
    let mesh;
    if (type === 'grenade') mesh = grenadeMesh();
    else if (type === 'siren' && (mesh = sirenMesh())) { /* the modelled can (weapons.js) */ }
    else if (type === 'siren') { // tin can with a wind-up siren horn and a red beacon light
      mesh = new THREE.Group(); const tin = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.16, 12), new THREE.MeshStandardMaterial({ color: '#9aa0a4', metalness: 0.8, roughness: 0.35 })); mesh.add(tin);
      const horn = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.1, 10, 1, true), new THREE.MeshStandardMaterial({ color: '#c8a020', metalness: 0.6, roughness: 0.4, side: THREE.DoubleSide })); horn.position.y = 0.12; mesh.add(horn);
      const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.035, 8, 6), new THREE.MeshStandardMaterial({ color: '#300', emissive: '#ff2a1a', emissiveIntensity: 3 })); lamp.position.set(0.075, 0.03, 0); mesh.add(lamp); mesh.userData.lamp = lamp;
      mesh.traverse((o) => { if (o.isMesh) o.castShadow = true; });
    }
    else if (type === 'bolt') { mesh = new THREE.Mesh(new THREE.SphereGeometry(0.09, 8, 6), this.pickupMats.bolt); mesh.scale.set(1, 1, 3.5); }
    else if (type === 'ray') { // plasma bolt: white-hot core inside a blue additive shell
      mesh = new THREE.Group();
      const shell = this._rayShell || (this._rayShell = new THREE.MeshBasicMaterial({ color: '#4ab8ff', transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
      const core = this._rayCore || (this._rayCore = new THREE.MeshBasicMaterial({ color: '#e6f4ff', toneMapped: false }));
      const G = this._rayGeo || (this._rayGeo = [new THREE.SphereGeometry(0.16, 12, 8), new THREE.SphereGeometry(0.06, 8, 6)]); // shared: projectiles are removed, never disposed
      const s = new THREE.Mesh(G[0], shell); s.scale.set(1, 1, 2.6); mesh.add(s); mesh.add(new THREE.Mesh(G[1], core));
    }
    else if (type === 'potato' || type === 'spudlet') { mesh = new THREE.Mesh(potatoGeo(), potatoMat()); mesh.scale.setScalar(type === 'spudlet' ? 0.7 : 1.15); mesh.castShadow = true; }
    else { mesh = rocketMesh(); if (type === 'erocket') mesh.scale.setScalar(0.85); }
    mesh.position.copy(pos); this.scene.add(mesh);
    this.projectiles.push({ type, pos: pos.clone(), vel: vel.clone(), owner, mesh, life: type === 'grenade' ? 2.2 : type === 'siren' ? 7.5 : 6, bounces: 0, trailT: 0, cosmetic });
  }
  _updateProjectiles(dt) {
    const P = this.player;
    for (let i = this.projectiles.length - 1; i >= 0; i--) {
      const p = this.projectiles[i]; p.life -= dt; const prev = p.pos.clone();
      if (p.type === 'grenade' || p.type === 'siren') {
        p.vel.y -= 18 * dt; const step = p.vel.clone().multiplyScalar(dt); const len = step.length();
        const h = len > 0 ? this.world.raycast(prev, step.clone().divideScalar(len), len + 0.06) : null;
        if (h) { const n = new THREE.Vector3(h.nx, h.ny, h.nz); p.pos.copy(prev).addScaledVector(step, Math.max(0, (h.t - 0.06) / len)); p.vel.reflect(n).multiplyScalar(0.45); if (p.bounces++ < 5 && p.vel.length() > 1.5) this.audio.play('nade_bounce', { pos: p.pos, vol: 0.7, max: 3 }); }
        else p.pos.add(step);
        p.mesh.position.copy(p.pos);
        if (p.type === 'siren') {
          // once it settles it wails and flashes; every Drowned in range turns toward it instead of you
          const settled = p.vel.lengthSq() < 4 || p.pos.y < 0.15; if (settled) { p.mesh.rotation.set(0, p.mesh.rotation.y + dt * 6, 0); } else p.mesh.rotation.x += dt * 8;
          this.lure = { id: 'lure', pos: p.pos, isPlayer: false, until: this.gameTime + p.life }; p.beepT = (p.beepT || 0) - dt;
          if (p.beepT <= 0) { p.beepT = Math.max(0.12, p.life / 14); this.audio.play('beacon', { pos: p.pos, vol: 0.9, ref: 14, max: 3, rate: 1.8 + (7.5 - p.life) * 0.08 }); this.fx.flash(p.pos.clone().setY(p.pos.y + 0.3), 4, 6, 0.12, '#ff3a2a'); }
          p.mesh.userData.lamp.material.emissiveIntensity = Math.sin(this.gameTime * 18) > 0 ? 4 : 0.3;
          if (p.life <= 0) { this.lure = null; this.explode(p.pos, p.cosmetic ? 0 : 900, 8 * (1 + 0.2 * (this.augs.blast || 0)), p.owner); this._removeProj(i); }
          continue;
        }
        p.mesh.rotation.x += dt * 8;
        if (p.life <= 0) { this.explode(p.pos, p.cosmetic ? 0 : 160, 7 * (1 + 0.2 * (this.augs.blast || 0)), p.owner); this._removeProj(i); }
        continue;
      }
      if (p.type === 'potato' || p.type === 'spudlet') { this._updatePotato(p, i, prev, dt); continue; }
      p.pos.addScaledVector(p.vel, dt); p.mesh.position.copy(p.pos); p.mesh.lookAt(_v.copy(p.pos).add(p.vel));
      if (p.type === 'ray') { for (let k = 0; k < 2; k++) this.fx.add.spawn(prev.x, prev.y, prev.z, (Math.random() - 0.5) * 1.2, (Math.random() - 0.5) * 1.2, (Math.random() - 0.5) * 1.2, 0.22, 0.14, 0.3, 0.7, 1, 0.9); }
      else if (p.type !== 'bolt') { p.mesh.rotateY(Math.PI); this.fx.smoke.spawn(prev.x, prev.y, prev.z, (Math.random() - 0.5) * 0.4, 0.3, (Math.random() - 0.5) * 0.4, 1.4, 0.25, 0.5, 0.48, 0.46, 0.45, { grow: 4, drag: 1 }); this.fx.add.spawn(prev.x, prev.y, prev.z, 0, 0, 0, 0.08, 0.35, 1, 0.6, 0.25, 0.8); }
      else this.fx.add.spawn(prev.x, prev.y, prev.z, 0, 0, 0, 0.12, 0.25, 0.4, 0.85, 1, 0.7);
      // collision along segment
      const seg = _v2.subVectors(p.pos, prev); const L = seg.length(); seg.divideScalar(L || 1);
      const wh = this.world.raycast(prev, seg, L);
      let hitT = wh ? wh.t : L, hitEnt = null, part = 'body';
      for (const b of this.bots) { if (!b.alive || b === p.owner || (b.team === p.owner.team && b.team === 'enemy' && p.owner !== P && p.type !== 'rocket')) continue; for (const s of b.hitSpheres()) { const Lc = _v3.subVectors(s.c, prev); const tca = Lc.dot(seg); if (tca < 0 || tca > hitT + s.r) continue; const d2 = Lc.lengthSq() - tca * tca; if (d2 < (s.r + 0.1) ** 2) { const t = Math.max(0, tca - Math.sqrt(Math.max(0, (s.r + 0.1) ** 2 - d2))); if (t < hitT) { hitT = t; hitEnt = b; part = s.part; } } } }
      if (p.owner !== P && P.alive) { const pc = P.center(_v3); const Lc = pc.clone().sub(prev); const tca = Lc.dot(seg); if (tca > -0.5 && tca < hitT + 0.5) { const d2 = Lc.lengthSq() - tca * tca; if (d2 < 0.55 * 0.55) { hitT = Math.max(0, tca); hitEnt = P; } } }
      if (hitEnt || wh || p.life <= 0) {
        const at = prev.clone().addScaledVector(seg, hitT);
        if (p.type === 'bolt') {
          if (hitEnt && !p.cosmetic) this.damage(hitEnt, 13, { source: p.owner, kind: 'bullet', dir: seg.clone(), from: p.owner.pos });
          this.fx.impact(at, wh && !hitEnt ? { x: wh.nx, y: wh.ny, z: wh.nz } : { x: -seg.x, y: -seg.y, z: -seg.z }, 'robot'); this.fx.flash(at, 3, 4, 0.1, '#6fe0ff');
        } else {
          const own = p.owner; const isP = own === P;
          const RW = p.w || WEAPONS.rl; if (hitEnt && hitEnt !== P && !p.cosmetic) this.damage(hitEnt, isP ? RW.dmg : 20, { source: own, kind: 'explosion', part, dir: seg.clone() });
          else if (hitEnt === P && !p.cosmetic) this.damage(P, 20, { source: own, kind: 'explosion', dir: seg.clone() });
          const back = at.clone().addScaledVector(seg, -0.25);
          if (isP) this.explode(back, RW.splash, RW.radius * (1 + 0.2 * (this.augs.blast || 0)), own, hitEnt, RW.energy);
          else this.explode(back, p.cosmetic ? 0 : 45, 4.5, own, hitEnt, p.type === 'ray' ? '#4ab8ff' : undefined);
        }
        this._removeProj(i);
      }
    }
  }
  // Spudbuster rounds: ballistic arc, burst on the first thing they touch.
  _updatePotato(p, i, prev, dt) {
    p.vel.y -= 14 * dt; p.pos.addScaledVector(p.vel, dt); p.mesh.position.copy(p.pos); p.mesh.rotation.x += dt * 11; p.mesh.rotation.z += dt * 7;
    const seg = _v2.subVectors(p.pos, prev); const L = seg.length(); seg.divideScalar(L || 1);
    const wh = L > 0 ? this.world.raycast(prev, seg, L + 0.08) : null; let hitT = wh ? wh.t : L, hitEnt = null, part = 'body';
    for (const b of this.bots) { if (!b.alive || b.team !== 'enemy') continue; for (const s of b.hitSpheres()) { const Lc = _v3.subVectors(s.c, prev); const tca = Lc.dot(seg); if (tca < 0 || tca > hitT + s.r) continue; const d2 = Lc.lengthSq() - tca * tca; if (d2 < (s.r + 0.12) ** 2 && tca < hitT) { hitT = tca; hitEnt = b; part = s.part; } } }
    if (!hitEnt && !wh && p.pos.y > 0.05 && p.life > 0) return;
    const at = prev.clone().addScaledVector(seg, Math.min(hitT, L)); at.y = Math.max(0.15, at.y);
    const W = p.w || WEAPONS.spud; const small = p.type === 'spudlet'; const own = p.owner;
    if (hitEnt && !p.cosmetic) this.damage(hitEnt, small ? W.dmg * 0.4 : W.dmg, { source: own, kind: 'explosion', part, dir: seg.clone() });
    // starchy burst: chunks of potato and a puff of steam on top of the regular blast
    for (let k = 0; k < (small ? 10 : 22); k++) this.fx.add.spawn(at.x, at.y + 0.2, at.z, (Math.random() - 0.5) * 9, 2 + Math.random() * 6, (Math.random() - 0.5) * 9, 0.6, 0.08, 0.85, 0.75, 0.45, 0.6, { grav: 14 });
    this.fx.smoke.spawn(at.x, at.y + 0.3, at.z, 0, 1.2, 0, 1.6, 0.6, 0.9, 0.86, 0.78, 0.7, { grow: 5, drag: 1.5 });
    this.explode(at, p.cosmetic ? 0 : small ? W.splash * 0.35 : W.splash, (small ? 3 : W.radius) * (1 + 0.2 * (this.augs.blast || 0)), own, hitEnt);
    if (!small && W.cluster) for (let k = 0; k < W.cluster; k++) { const a = (k / W.cluster) * Math.PI * 2 + Math.random(); this.spawnProjectile('spudlet', at.clone().setY(at.y + 0.6), new THREE.Vector3(Math.cos(a) * 6, 7 + Math.random() * 2, Math.sin(a) * 6), own, p.cosmetic); this.projectiles[this.projectiles.length - 1].w = W; }
    this._removeProj(this.projectiles.indexOf(p));
  }
  _removeProj(i) { this.scene.remove(this.projectiles[i].mesh); this.projectiles.splice(i, 1); }
  explode(pos, dmg, radius, source, skip, energy) {
    const P = this.player;
    if (energy) { // arc-caster burst: plasma pop instead of fire and smoke
      this.fx.flash(pos, 14, radius * 3, 0.18, energy); this.fx.shockwave(pos, radius, 0.3, energy); this.audio.play('zap', { pos, vol: 1, ref: 12, max: 6, rate: 1.4 });
      this.efk.play('thunder', pos, 0.3);
      for (let k = 0; k < 18; k++) this.fx.add.spawn(pos.x, pos.y, pos.z, (Math.random() - 0.5) * 9, Math.random() * 6, (Math.random() - 0.5) * 9, 0.5, 0.06, 0.55, 1, 0.45, 1, { grav: 6 });
    } else { this.fx.explosion(pos, radius, radius > 5 ? 1 : 0.6); this.efk.play('boom', pos, radius * 0.09); this.audio.play('explosion', { pos, vol: 1.2, ref: 14, max: 5 }); }
    const dist = pos.distanceTo(P.pos); this.shake(Math.max(0, 0.9 - dist / 30)); this.input.rumble(0.9, 0.6, 250);
    if (dist < radius * 2) this.hitStop(0.04);
    let killsBefore = this.stats ? this.stats.kills : 0;
    for (const e of [...this.entities]) {
      if (!e.alive || e === skip) continue;
      const c = e.center(_v); const d = c.distanceTo(pos); if (d > radius + e.radius) continue;
      const lifted = _v2.copy(pos); lifted.y += 0.4; if (!this.world.lineOfSight(lifted, c)) continue;
      const fall = Math.pow(Math.max(0, 1 - Math.max(0, d - e.radius) / radius), 0.75);
      const dir = c.clone().sub(pos).normalize();
      if (e === P) {
        // self-inflicted explosive damage is never multiplied (half splash, base values)
        const self = source === P ? 0.5 : 1;
        this.damage(P, dmg * fall * self, { source: source === P ? null : source, from: pos, kind: 'explosion', dir, knock: 9 * fall, selfBlast: source === P });
        if (source === P) { P.vel.addScaledVector(dir, 7 * fall); P.vel.y += 5 * fall; P.grounded = false; } // rocket-jump
      } else this.damage(e, dmg * fall, { source, kind: 'explosion', part: 'body', dir });
    }
    if (source === P && this.stats && this.stats.kills - killsBefore >= 2) this.hud.addStyle(80, `SPLASH ×${this.stats.kills - killsBefore}`);
  }
  addHazardRing(center, maxR, speed, dmg, source) {
    if (this.net && this.net.isHost) this.net.ring(center, maxR, speed, dmg);   // each player dodges (or eats) the shockwave on their own machine
    const mesh = new THREE.Mesh(new THREE.RingGeometry(0.9, 1, 64), this.pickupMats.ring.clone()); mesh.rotation.x = -Math.PI / 2; mesh.position.set(center.x, 0.12, center.z); this.scene.add(mesh);
    this.hazards.push({ c: center, r: 0.5, maxR, speed, dmg, source, mesh, hit: false });
  }
  _updateHazards(dt) {
    const P = this.player;
    for (let i = this.hazards.length - 1; i >= 0; i--) {
      const h = this.hazards[i]; h.r += h.speed * dt; const s = h.r; h.mesh.scale.set(s, s, 1); h.mesh.material.opacity = 0.8 * (1 - h.r / h.maxR);
      for (let k = 0; k < 3; k++) { const a = Math.random() * 6.28; this.fx.smoke.spawn(h.c.x + Math.cos(a) * h.r, 0.2, h.c.z + Math.sin(a) * h.r, 0, 0.6, 0, 0.6, 0.5, 0.45, 0.35, 0.3, 0.5, { grow: 2 }); }
      const d = Math.hypot(P.pos.x - h.c.x, P.pos.z - h.c.z);
      if (!h.hit && P.alive && Math.abs(d - h.r) < 0.9 && P.pos.y < 0.35) { h.hit = true; this.damage(P, h.dmg, { source: h.source, kind: 'explosion', dir: _v.set(P.pos.x - h.c.x, 0, P.pos.z - h.c.z).normalize().clone(), knock: 8 }); }
      if (h.r >= h.maxR) { this.scene.remove(h.mesh); this.hazards.splice(i, 1); }
    }
  }
  _updatePickups(dt) {
    const P = this.player; const pull = 3.2 * (1 + 0.6 * (this.augs.magnet || 0));
    for (let i = this.pickups.length - 1; i >= 0; i--) {
      const p = this.pickups[i]; p.t += dt; p.life -= dt; const m = p.mesh;
      if (p.vel) { p.vel.y -= 14 * dt; m.position.addScaledVector(p.vel, dt); if (m.position.y < 0.45) { m.position.y = 0.45; p.vel = null; } }
      else m.position.y = 0.45 + Math.sin(p.t * 3) * 0.08;
      m.rotation.y += dt * 2;
      if (this.frame % 3 === 0) this.fx.add.spawn(m.position.x, m.position.y, m.position.z, 0, 0.4, 0, 0.5, 0.5, p.kind === 'health' ? 0.3 : p.kind === 'armor' ? 0.2 : 0.8, p.kind === 'health' ? 0.9 : p.kind === 'armor' ? 0.7 : 0.55, p.kind === 'health' ? 0.4 : p.kind === 'armor' ? 0.7 : 0.2, 0.14);
      const d = m.position.distanceTo(_v.set(P.pos.x, P.pos.y + 0.6, P.pos.z));
      if (P.alive && d < pull && !p.vel) { m.position.lerp(_v, Math.min(1, dt * 9 * (1.2 - d / pull))); }
      if (P.alive && d < 1.1 && this._applyPickup(p)) { this.scene.remove(m); this.pickups.splice(i, 1); continue; }
      if (p.life <= 0) { this.scene.remove(m); this.pickups.splice(i, 1); }
    }
  }

  // ---------- main loop ----------
  _loop() {
    requestAnimationFrame(this._loop);
    const rawDt = Math.min(0.05, this.clock.getDelta()); this.frame++;
    const A = this.input.poll(this.settings.sens, this.settings.adssens, this.settings.invert, this.vm.state.ads > 0.5, this.settings);
    this._menuNav(A);
    const padTest = !$('padtest').classList.contains('hidden');
    if (padTest) { this._padTestUpdate(); if (A.esc) this._action('back'); }   // Esc leaves the controller test like Back
    if (this.state === 'loading') return;   // the opaque loading screen covers the canvas: rendering here forced synchronous shader compiles and texture uploads mid-load
    if (this.settings.showFps) { this.fpsN = (this.fpsN || 0) + 1; this.fpsT = (this.fpsT || 0) + rawDt; if (this.fpsT > 0.5) { $('fps').textContent = Math.round(this.fpsN / this.fpsT) + ' FPS'; this.fpsN = this.fpsT = 0; } }
    if (this.state === 'title') this._titleUpdate(rawDt);
    if (this.state === 'playing' && (A.pause || A.padPause)) this.pause();
    else if (this.state === 'paused' && A.pause && this.input.lastDevice === 'kbm' && !padTest) this.resume();
    if (this.state === 'playing') {
      let dt = rawDt; if (this.stopT > 0) { this.stopT -= rawDt; dt = rawDt * (this.net ? 0.35 : 0.06); }   // co-op: no near-freeze hit-stop, the others keep moving
      this._play(dt, rawDt, A);
    } else if (this.live) {
      this._play(rawDt, rawDt, neutral());   // co-op: the menu is open but the world (and the others) keep going
    } else if (this.state === 'paused' || this.state === 'resuming' || this.state === 'augment' || this.state === 'gameover') {
      // world frozen; keep rendering
    }
    this.keeper.update(rawDt);
    if (this.voice) this.voice.update(this.state === 'playing' ? A : null, this.net ? this.net.remotes : null);
    if (this.net && !this.live) this.net.idle(rawDt);   // lobby / game over: heartbeat and drop-outs
    // background streaming (small budget, paused during heavy combat)
    if (this.frame % 2 === 0) { this.loader.tick(this.state === 'title' ? 10 : 4); if (this.frame % 30 === 0) this._bgStatus(); }
    const sm = $('streammsg'); if (sm) sm.classList.toggle('hidden', !(this.state === 'playing' && this.loader.iters && Object.keys(this.loader.iters).length && !this.loader.paused));
    this.world.update(this.state === 'playing' || this.state === 'title' ? rawDt : 0, this.camera);
    if (this.fx && this.state === 'gameover') this.fx.update(rawDt * 0.25, this.world);
    this._dynRes(rawDt);
    this._render();
  }
  _menuNav(A) {
    if (this.state === 'playing' || this.state === 'loading') return;
    const list = this._focusables(); if (!list.length) return;
    const cur = list[this.menuFocus]; const isCtl = cur && (cur.tagName === 'INPUT' || cur.tagName === 'SELECT');
    // D-pad left/right adjusts a focused slider / dropdown / toggle; otherwise it moves focus like up/down
    if (isCtl && (A.navLeft || A.navRight)) { this._adjustControl(cur, A.navRight ? 1 : -1); return; }
    if (A.navDown || A.navRight) { this.menuFocus = (this.menuFocus + 1) % list.length; this.input.lastDevice = 'pad'; this._focusables(); this.audio.ui('ui_hover'); }
    if (A.navUp || A.navLeft) { this.menuFocus = (this.menuFocus - 1 + list.length) % list.length; this.input.lastDevice = 'pad'; this._focusables(); this.audio.ui('ui_hover'); }
    if (A.navOk && this.input.lastDevice === 'pad' && cur) { if (isCtl) this._adjustControl(cur, 1); else cur.click(); }
    // B: leave Settings/Controls, or resume from the pause menu
    const sub = !$('settings').classList.contains('hidden') || !$('controls').classList.contains('hidden') || !$('barracks').classList.contains('hidden') || !$('howto').classList.contains('hidden') || !$('credits').classList.contains('hidden');
    if (A.navBack) { if (sub) this._action('back'); else if (this.state === 'paused') this._action('resume'); }
    else if (A.padPause && this.state === 'paused' && !$('pause').classList.contains('hidden')) this._action('resume');
  }
  // Live controller tester: what the browser reports, after our layout conversion, plus any blockers.
  _padTestUpdate() {
    const I = this.input, raw = I.padRaw, gp = normalizePad(raw); const st = $('pt-status');
    const blockers = I.padBlockers(); const bl = blockers.map((b) => `<li>${b}</li>`).join('');
    if ($('pt-block').innerHTML !== bl) $('pt-block').innerHTML = bl;
    if (!gp) { st.textContent = blockers.length ? 'No controller: see below' : 'No controller detected yet. Press any button on it (A is fine).'; st.className = 'pt-status bad'; $('pt-id').textContent = ''; }
    else { st.textContent = 'Controller detected and working'; st.className = 'pt-status ok'; $('pt-id').textContent = `${raw.id} · layout: ${raw.mapping || 'raw (converted)'} · ${raw.buttons.length} buttons, ${raw.axes.length} axes`; }
    const names = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'VIEW', 'START', 'L3', 'R3', 'D↑', 'D↓', 'D◀', 'D▶'];
    const html = names.map((n, i) => `<span class="${gp && gp.buttons[i] && (gp.buttons[i].pressed || gp.buttons[i].value > 0.3) ? 'on' : ''}">${n}</span>`).join('');
    if (this._ptHtml !== html) { this._ptHtml = html; $('pt-btns').innerHTML = html; }
    // raw browser report, independent of the game's own handling
    let slots = []; try { slots = [...navigator.getGamepads()]; } catch (e) { slots = null; }
    const ua = navigator.userAgent; const browser = /Edg\//.test(ua) ? `Edge ${ua.match(/Edg\/(\d+)/)[1]}` : /OPR\//.test(ua) ? 'Opera' : /Chrome\//.test(ua) ? `Chrome ${ua.match(/Chrome\/(\d+)/)[1]}` : /Firefox\//.test(ua) ? `Firefox ${ua.match(/Firefox\/(\d+)/)[1]}` : 'other';
    const rawTxt = [`Browser: ${browser} · page focused: ${document.hasFocus() ? 'yes' : 'NO'} · secure: ${window.isSecureContext ? 'yes' : 'NO'}`,
      `Connect events seen: ${I.padEvents}`,
      slots === null ? 'getGamepads(): BLOCKED' : `getGamepads(): ${slots.length} slots, ${slots.filter(Boolean).length} filled`,
      ...(slots || []).map((p, i) => p ? `  [${i}] ${p.connected ? 'connected' : 'disconnected'} · ${p.mapping || 'raw'} · ${p.buttons.length}b/${p.axes.length}a · ${p.id}` : null).filter(Boolean)].join('\n');
    if ($('pt-raw').textContent !== rawTxt) $('pt-raw').textContent = rawTxt;
    const f = (v) => (v || 0).toFixed(2); $('pt-ls').textContent = gp ? `${f(gp.axes[0])}, ${f(gp.axes[1])}` : '—'; $('pt-rs').textContent = gp ? `${f(gp.axes[2])}, ${f(gp.axes[3])}` : '—';
  }
  // small corner notice when a controller connects or drops; a dropped controller mid-game pauses
  _padToast(on) {
    const el = $('padtoast'); if (!el) return; el.textContent = on ? 'Controller connected — press A to select, Start to pause' : 'Controller disconnected';
    el.classList.add('show'); clearTimeout(this._padT); this._padT = setTimeout(() => el.classList.remove('show'), 2800);
    if (on) { this.input.lastDevice = 'pad'; this._focusables(); } else if (this.state === 'playing' && this.input.lastDevice === 'pad') this.pause();
  }
  _adjustControl(el, dir) {
    if (el.type === 'checkbox') el.checked = !el.checked;
    else if (el.tagName === 'SELECT') el.selectedIndex = (el.selectedIndex + dir + el.options.length) % el.options.length;
    else { const st = parseFloat(el.step) || 1; el.value = Math.min(parseFloat(el.max), Math.max(parseFloat(el.min), parseFloat(el.value) + dir * st * (st < 0.1 ? 5 : 1))); }
    el.dispatchEvent(new Event('input', { bubbles: true })); this.audio.ui('ui_hover');
  }
  _titleUpdate(dt) {
    // a slow drift around each map's best view; the subject sits right of the menu
    const t = performance.now() * 0.00016, [p, l] = LAYOUT.showcase.title;
    this.camera.position.set(p[0] + Math.sin(t) * 1.2, p[1] + Math.sin(t * 0.7) * 0.4, p[2] + Math.cos(t * 0.8) * 1.2);
    this.camera.lookAt(...l); this.camera.fov = 62; this.camera.updateProjectionMatrix();
    for (const s of this.showcase || []) { s.a.phase += dt * 3; s.a.t += dt; const k = (performance.now() * 0.00006 + s.x) % 1; s.r.position.z = s.z + 10 - k * 14; animateZombie(s.r, s.a, dt); }
  }
  _play(dt, rawDt, A) {
    const P = this.player; this.gameTime += dt;
    for (let i = this.timers.length - 1; i >= 0; i--) { const t = this.timers[i]; t.t -= dt; if (t.t <= 0) { this.timers.splice(i, 1); t.fn(); } }
    if (P.lockT > 0) { P.lockT -= dt; A = Object.assign({}, A, LOCKED_INPUT); }   // a co-op revive holds both players still
    this.lastA = A; if (A.use && this.zmap && this.zmap.nearest(P)) A.reload = false;
    if (P.alive) P.update(dt, A);
    if (this.stats && A.firePressed) this.stats.shots++;
    else if (this.stats && A.fire && this.frame % 6 === 0 && P.ammo[P.cur].mag > 0) this.stats.shots++;
    for (const b of this.bots) b.update(dt);
    this._keepOffCamera(P);
    for (let i = this.critters.length - 1; i >= 0; i--) { const c = this.critters[i]; c.update(dt); if (c.gone) this.critters.splice(i, 1); }
    for (let i = this.bots.length - 1; i >= 0; i--) if (this.bots[i].gone) { const b = this.bots[i]; this.bots.splice(i, 1); const j = this.entities.indexOf(b); if (j >= 0) this.entities.splice(j, 1); }
    this._updateProjectiles(dt); this._updateHazards(dt); this._updatePickups(dt);
    this.mode.update(dt);
    // safety net: nobody stays standing at zero health (whatever skipped the check when the hit landed)
    if (this.state === 'playing' && P.alive && !(P.downed > 0) && !P.coopDead && !(P.hp > 0)) this._playerDown();
    if (this.net) { this.net.update(dt); this.team.update(rawDt); }
    this.fx.update(dt, this.world); this.efk.update(dt); this.hud.update(rawDt);
    if (this.mode.kind === 'ffa') this.hud.scoreboard(A.scoreboard, this.mode.standings());
    // camera
    const cam = this.camera; this.trauma = Math.max(0, this.trauma - rawDt * 1.6); const sh = this.trauma * this.trauma; const tt = performance.now() * 0.001;
    cam.position.set(P.pos.x, P.pos.y + P.eye, P.pos.z);
    if (P.coopDead && this.net) return this._spectate(rawDt);
    const bob = P.grounded && !P.sliding ? Math.sin(this.vm.state.bobT) * 0.025 * Math.min(1, Math.hypot(P.vel.x, P.vel.z) / 6) * (1 - this.vm.state.ads * 0.8) : 0;
    cam.position.y += bob - P.landT * 0.06; P.landT *= Math.exp(-rawDt * 8);
    cam.rotation.set(P.pitch + sh * 0.05 * Math.sin(tt * 37), P.yaw + sh * 0.05 * Math.sin(tt * 41 + 1), sh * 0.06 * Math.sin(tt * 29 + 2) + (P.sliding > 0 ? 0.06 : 0));
    const fovBase = this.settings.fov * (P.sliding > 0 ? 1.06 : 1) * (this.vm.state.sprint > 0.5 ? 1.04 : 1) * (P.odActive > 0 ? 1.04 : 1);
    const target = fovBase * (1 - (1 - P.weapon.adsFov) * this.vm.state.ads);
    cam.fov += (target - cam.fov) * Math.min(1, rawDt * 14); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    this.vm.update(rawDt, { ads: A.aim && P.alive && P.sliding <= 0 && this.vm.state.sprint < 0.5, moving: Math.hypot(P.vel.x, P.vel.z) > 0.5, speed: Math.hypot(P.vel.x, P.vel.z) / 6, sprint: A.sprint && A.moveY < -0.3 && !A.aim && P.grounded && !P.sliding && P.crouchAmt < 0.5, lookDX: A.rawDX, lookDY: A.rawDY, grounded: P.grounded, sliding: P.sliding > 0, reloadT: P.reloadT, reloadDur: P.reloadDur, swapT: P.swapT, swapDur: P.swapDur, loaded: !P.ammo.rl || P.ammo.rl.mag > 0 });
    this.world.followShadow(P.pos); this.audio.setListener(cam.position, P.yaw);
  }
  // Bled out in co-op: watch a teammate who is still standing, from just behind their shoulder, until the next round.
  _spectate(dt) {
    const cam = this.camera, R0 = this.specTarget, ok = (r) => r && r.got && !r.dead;
    let R = ok(R0) ? R0 : [...this.net.remotes.values()].find(ok) || null;
    if (this.lastA && this.lastA.firePressed) { const list = [...this.net.remotes.values()].filter(ok); if (list.length) R = list[(list.indexOf(R) + 1) % list.length]; }
    this.specTarget = R; if (!R) return;
    // Follow the target's smoothed body (vis, visYaw) only: its raw network position and pitch step at the packet rate,
    // which shook the view. The eye height, pitch and wall-clip distance are eased too; a new target (or a new death) cuts.
    const now = performance.now(), S = this._spec || (this._spec = { R: null, t: 0, eye: new THREE.Vector3(), pitch: 0, dist: 0, h: 0, yaw: 0 });
    const fresh = S.R !== R || now - S.t > 500; S.R = R; S.t = now;
    const k = (rate) => 1 - Math.exp(-dt * rate), down = R.downed > 0;
    let dy = R.visYaw - S.yaw; while (dy > Math.PI) dy -= Math.PI * 2; while (dy < -Math.PI) dy += Math.PI * 2;
    S.yaw = fresh ? R.visYaw : S.yaw + dy * k(5); const yaw = S.yaw;   // a camera turns slower than the body (no network yaw noise)
    const eyeH = down ? 0.55 : 1.65 - (R.crouchAmt || 0) * 0.6;
    if (fresh) { S.h = eyeH; S.pitch = R.pitch || 0; } else { S.h += (eyeH - S.h) * k(5); S.pitch += ((R.pitch || 0) - S.pitch) * k(6); }
    S.eye.set(R.vis.x, R.vis.y + S.h, R.vis.z);
    const off = new THREE.Vector3(Math.sin(yaw) * 2.6 + Math.cos(yaw) * 0.6, down ? 0.85 : 0.45, Math.cos(yaw) * 2.6 - Math.sin(yaw) * 0.6);
    const full = off.length(), dir = off.divideScalar(full);
    const hit = this.world.raycast(S.eye, dir, full + 0.3), want = hit ? Math.max(0.3, hit.t - 0.3) : full;   // keep the camera out of walls
    S.dist = fresh ? want : S.dist + (want - S.dist) * (want < S.dist ? k(30) : k(3));                        // in fast, back out gently
    cam.position.copy(S.eye).addScaledVector(dir, S.dist);
    cam.lookAt(S.eye.x - Math.sin(yaw) * 6, S.eye.y - 0.4 + Math.sin(S.pitch) * 3, S.eye.z - Math.cos(yaw) * 6);
    cam.fov += (this.settings.fov - cam.fov) * Math.min(1, dt * 6); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    this.world.followShadow(R.vis); this.audio.setListener(cam.position, yaw);
  }
  // Dynamic resolution: drop render scale when frames run long, recover when there's headroom.
  // Only steps every ~1.5 s so it never pumps; never goes below 55% of the quality cap.
  _dynRes(dt) {
    if (this.state !== 'playing' || !this.prMax) return;
    this.frameAvg = this.frameAvg ? this.frameAvg * 0.95 + dt * 0.05 : dt; this.dynT = (this.dynT || 0) + dt; if (this.dynT < 1.5) return; this.dynT = 0;
    const ms = this.frameAvg * 1000, s = this.prScale;
    const ns = ms > 21 ? Math.max(0.55, s - 0.1) : ms < 13.5 ? Math.min(1, s + 0.05) : s;
    if (ns !== s) { this.prScale = ns; this.renderer.setPixelRatio(this.prMax * ns); this.resize(); }
  }
  // High quality post (pmndrs postprocessing): world, then the gun over a cleared depth, then one pass for bloom and
  // ACES tone mapping and one for SMAA anti-aliasing and the grade. The three.js chain it replaced ran bloom, output
  // and grade as separate full-screen passes and had no anti-aliasing at all (the composer skips the canvas MSAA).
  _ensureComposer() {
    if (this.composer) return this.composer;
    const c = this.composer = new EffectComposer(this.renderer, { frameBufferType: THREE.HalfFloatType });
    c.addPass(new RenderPass(this.scene, this.camera));
    c.addPass(new EffekseerPass(this));   // particle effects into the scene buffer: depth-tested, and they bloom
    this.vmClear = new ClearPass(false, true, false); c.addPass(this.vmClear);
    this.vmPass = new RenderPass(this.vm.scene, this.vm.camera); this.vmPass.clear = false; c.addPass(this.vmPass);
    this.bloom = new BloomEffect({ mipmapBlur: true, intensity: 1.9, radius: 0.88, luminanceThreshold: 0.85, luminanceSmoothing: 0.05 });
    c.addPass(new EffectPass(this.camera, this.bloom, new ToneMappingEffect({ mode: ToneMappingMode.ACES_FILMIC })));
    this.grade = new GradeEffect();
    c.addPass(new EffectPass(this.camera, new SMAAEffect({ preset: SMAAPreset.MEDIUM }), this.grade));
    this.resize(); return c;
  }
  // Compile a scene's shaders in parallel (KHR_parallel_shader_compile) for the path frames really take: with the
  // composer (high quality) materials render into a linear target with tone mapping left to the OutputPass, which is a
  // different shader variant from drawing straight to the screen. Compiling for the wrong one wasted the warm-up.
  warmShaders(scene, camera) {
    const r = this.renderer, prev = r.getRenderTarget();
    if (this.settings.quality === 'high') r.setRenderTarget(this._ensureComposer().inputBuffer);
    const par = r.extensions.has('KHR_parallel_shader_compile');   // without it compileAsync only warns and compiles inline anyway
    const p = par ? r.compileAsync(scene, camera) : (r.compile(scene, camera), Promise.resolve()); r.setRenderTarget(prev); return p;
  }
  _render() {
    if (this.debugRender) return this.debugRender();
    const r = this.renderer;
    const vm = (this.state === 'playing' || this.state === 'paused' || this.state === 'resuming' || this.state === 'augment') && this.player && this.player.alive;
    // High quality: world + gun go through bloom so neon, plasma and muzzle flashes glow; tone mapping moves into the composer
    if (this.settings.quality === 'high') {
      this._ensureComposer();
      this.grade.uniforms.get('time').value = performance.now() * 0.001;
      this.vmPass.enabled = this.vmClear.enabled = vm; this.composer.render(); return;
    }
    r.clear(); r.render(this.scene, this.camera); this.efk.draw(this.camera, null);
    if (vm) { r.clearDepth(); r.render(this.vm.scene, this.vm.camera); }
  }
}
