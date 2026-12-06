import * as THREE from 'three';
import { buildHumanoid, buildRobotDog, mats } from './characters.js';
import { warmZombies, zombieRig, Zombie } from './zombies/undead.js';
import { houndReady, buildFleshHound } from './zombies/hound.js';
import { ZombieMap } from './zombies/map.js';
import { LAYOUT } from './maps/layouts.js';
import { unifyScene } from './matnorm.js';

// Staged asset streaming. 'core' = title screen + waves 1-2 (blocking, with progress bar).
// Later stages stream in the background, paused while combat is heavy, and can be
// force-completed on demand if a wave needs them before they finish.
export const STAGE_ORDER = ['core', 'sfx', 'dogs', 'exo'];   // sfx: synthesized sounds, made while the title screen idles
const BOSS = LAYOUT.boss.name.toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
const LABEL = { sfx: 'Sound effects', core: `${LAYOUT.coreLabel} & the Drowned`, robots: 'Android units', dogs: 'Infected hounds', exo: BOSS };

export class Loader {
  // a compile / viewmodel step reached outside loadBlocking: do it synchronously (old behaviour)
  static sync(g, v) { if (!v || typeof v !== 'object') return; if (v.compile) { g.renderer.compile(g.scene, g.camera); g.scene.remove(v.compile); } if (v.vm) g.vm.precompile(g.renderer); }
  constructor(game) {
    this.game = game; this.done = new Set(); this.iters = {}; this.current = null; this.onStage = null;
  }
  _jobs(stage) {
    const g = this.game; const self = this;
    // shaders compile in the background (KHR_parallel_shader_compile via compileAsync) when the stage is loaded with
    // loadBlocking; the synchronous ensure() path still compiles inline
    function* compile(objs) { const grp = new THREE.Group(); grp.position.set(0, -50, 0); for (const o of objs) grp.add(o); g.scene.add(grp); unifyScene(g.scene); yield { compile: grp, label: 'Warming up shaders' }; }
    if (stage === 'core') return (function* () {
      yield* g.world.build();
      mats(); yield 'Materials';
      g.initCombatSystems(); yield 'Weapons & effects';
      g.zmap = new ZombieMap(g); yield 'Terminal defenses';
      yield* warmZombies(); // spawn templates: spawns clone these instead of building mid-round
      yield* compile([0, 1, 2, 3, 4].map((v) => zombieRig(v, { hot: v === 3 })));
      // special Drowned use their own skin materials and the diver's brass helmet: compile them now, not on first sight
      yield* compile(['bloater', 'runt', 'diver'].map((kind) => new Zombie(g, { hp: 100, gait: 'walk', kind }).rig));
      yield { vm: true, label: 'Viewmodel' };
    })();
    if (stage === 'sfx') return (function* () { for (const grp of ['core', 'undead', 'coop']) for (const n of g.audio.synthGroup(grp)) yield `Audio: ${n}`; })();
    if (stage === 'robots') return (function* () { for (const n of g.audio.synthGroup('robots')) yield n; yield* compile([buildHumanoid('robot')]); })();
    if (stage === 'dogs') return (function* () { for (const n of g.audio.synthGroup('dogs')) yield n; yield* compile(houndReady() ? [buildFleshHound(0), buildFleshHound(1)] : [buildRobotDog()]); })();
    if (stage === 'exo') return (function* () { for (const n of g.audio.synthGroup('exo')) yield n; yield* compile([buildHumanoid('exo'), buildHumanoid('boss')]); })();
  }
  // blocking load with progress callback, yielding to the browser between steps
  async loadBlocking(stage, onProgress, estSteps = 80) {
    const it = this._jobs(stage); let n = 0;
    while (true) {
      const t0 = performance.now(); let r;
      do {
        r = it.next(); if (r.done) break; n++; const v = r.value;
        if (v && typeof v === 'object') {   // shader warm-up: compile in parallel off the main thread, the bar keeps moving
          onProgress && onProgress(Math.min(0.98, n / estSteps), v.label);
          if (v.compile) { await this.game.warmShaders(this.game.scene, this.game.camera); this.game.scene.remove(v.compile); }
          if (v.vm) await this.game.vm.precompileAsync(this.game);
        } else onProgress && onProgress(Math.min(0.98, n / estSteps), v);
      } while (performance.now() - t0 < 12);
      if (r.done) break;
      await new Promise((res) => requestAnimationFrame(res));
    }
    this.done.add(stage); onProgress && onProgress(1, 'Ready');
  }
  ensure(stage) {
    for (const s of STAGE_ORDER) {
      if (this.done.has(s)) { if (s === stage) return; continue; }
      const it = this.iters[s] || this._jobs(s); let r; do { r = it.next(); Loader.sync(this.game, r.value); } while (!r.done);
      delete this.iters[s]; this.done.add(s); this.onStage && this.onStage(s, true);
      if (s === stage) return;
    }
  }
  // background tick within a small time budget; skipped during heavy combat
  tick(budgetMs) {
    if (this.game.heavyCombat()) { this.paused = true; return; }
    this.paused = false;
    if (this.pending) return;   // a background shader compile is still running: wait for it, never block the frame
    const next = STAGE_ORDER.find((s) => !this.done.has(s)); if (!next) return;
    const it = this.iters[next] || (this.iters[next] = this._jobs(next));
    const t0 = performance.now(), g = this.game;
    while (performance.now() - t0 < budgetMs) {
      const r = it.next(); if (r.done) { delete this.iters[next]; this.done.add(next); this.onStage && this.onStage(next, false); break; }
      const v = r.value;
      if (v && typeof v === 'object') {
        this.pending = (async () => { if (v.compile) { await g.warmShaders(g.scene, g.camera); g.scene.remove(v.compile); } if (v.vm) await g.vm.precompileAsync(g); })().finally(() => { this.pending = null; });
        break;
      }
    }
  }
  status() { const next = STAGE_ORDER.find((s) => !this.done.has(s)); return next ? `${LABEL[next]}${this.paused ? ' (paused for combat)' : '…'}` : 'All waves ready'; }
}
