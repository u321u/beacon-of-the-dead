// Effekseer particle effects (EffekseerForWebGL 1.80.8, MIT; effects from Effekseer's CC0 samples, see CREDITS.txt).
// Extra layers over the code-built FX: a dust shockwave on explosions, a lightning bolt on Arc Caster bursts, and a
// spark cloud around power-up drops. The runtime (a script + wasm in public/effekseer/) loads lazily at the first run;
// until it is ready, or if it fails, play() returns null and the game's own FX carry on alone.
// Effekseer draws with the same WebGL context as three.js, into whatever target is bound (the composer's scene
// buffer on high quality, so the effects get bloom and are hidden behind walls), then three's GL state is reset.
// Only while an effect is live: an idle Effekseer draw still cost 20-35 fps on the integrated GPU.
const LIST = {
  boom: 'effects/boom/boom.efk',          // Pierre01 "SonicBoom"
  thunder: 'effects/thunder/thunder.efk', // NextSoft01 "MagicThunder"
  sparkle: 'effects/sparkle/sparkle.efk', // AndrewFM01 "electric_dust"
};

export class Effects {
  constructor(game) { this.g = game; this.ctx = null; this.fx = {}; this.loading = null; this.live = []; }
  load() {
    if (this.loading) return this.loading;
    const script = () => new Promise((res) => {
      if (window.effekseer) return res(true);
      const s = document.createElement('script'); s.src = 'effekseer/effekseer.min.js'; s.async = true;
      s.onload = () => res(!!window.effekseer); s.onerror = () => res(false); document.head.appendChild(s);
    });
    this.loading = script()
      .then((ok) => ok && new Promise((res) => window.effekseer.initRuntime('effekseer/effekseer.wasm', () => res(true), () => res(false))))
      .then((ok) => {
        if (!ok) { console.warn('Effekseer unavailable: effects run without it'); return false; }
        const ctx = window.effekseer.createContext(); if (!ctx) return false;
        ctx.init(this.g.renderer.getContext(), { instanceMaxCount: 400, squareMaxCount: 6000 });
        ctx.setRestorationOfStatesFlag(false);   // reading GL state back every frame stalls the GPU; three's resetState() covers it
        for (const [k, path] of Object.entries(LIST)) this.fx[k] = ctx.loadEffect(path, 1, null, (e, p) => console.warn('Effekseer effect failed to load', k, e, p));
        this.ctx = ctx; return true;
      })
      .catch((e) => { console.warn('Effekseer unavailable: effects run without it', e); return false; });
    return this.loading;
  }
  // start effect k at pos (world metres), scaled; returns the handle (or null when Effekseer isn't ready)
  play(k, pos, scale = 1) {
    const e = this.fx[k]; if (!this.ctx || !e || !e.isLoaded) return null;
    const h = this.ctx.play(e, pos.x, pos.y, pos.z); if (!h) return null; if (scale !== 1) h.setScale(scale, scale, scale); this.live.push(h); return h;
  }
  stop(h) { if (h && h.exists) h.stop(); }
  // Effekseer counts 60 fps frames. Nothing playing: no update and no draw, so an idle runtime costs nothing
  update(dt) {
    if (!this.ctx || !this.live.length) return;
    this.ctx.update(Math.min(dt, 0.1) * 60); this.live = this.live.filter((h) => h.exists);
  }
  // draw every live effect into target (null: the canvas) with the camera's view; three's GL state is restored after
  draw(camera, target) {
    if (!this.ctx || !this.live.length) return; const r = this.g.renderer;
    r.setRenderTarget(target);
    this.ctx.setProjectionMatrix(camera.projectionMatrix.elements); this.ctx.setCameraMatrix(camera.matrixWorldInverse.elements);
    this.ctx.draw(); r.resetState(); r.setRenderTarget(target);
  }
  // drop everything still playing (a new run, back to the title)
  clear() { if (this.ctx) this.ctx.stopAll(); this.live = []; }
}
