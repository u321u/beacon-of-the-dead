// Proximity voice chat for co-op: a WebRTC audio call between every pair of players (PeerJS media connections over
// the same free signaling as the game, so it costs nothing). In a match each teammate's voice comes from where they
// stand: full volume within 4 m, fading out by 30 m, panned left and right. In the lobby, and for anyone who bled
// out, voices play at a flat level, like a radio. Settings: Off, Push to talk (B by default), or Open mic.
function level(an) {
  const d = an._buf || (an._buf = new Float32Array(an.fftSize)); an.getFloatTimeDomainData(d);
  let s = 0; for (let i = 0; i < d.length; i++) s += d[i] * d[i]; return Math.sqrt(s / d.length);
}

export class VoiceChat {
  constructor(game, session) {
    this.g = game; this.s = session; this.calls = new Map(); this.stream = null; this.mode = 'off'; this.micOk = false; this.tx = false; this.talking = false; this.out = null;
  }
  async start(mode) {
    this.mode = mode || 'off'; if (this.mode === 'off' || !this.s.peer) return;
    const a = this.g.audio; a.init(); const ctx = a.ctx; if (!ctx) { this.mode = 'off'; return; }
    this.out = ctx.createGain(); this.out.gain.value = this.g.settings.voiceVol ?? 1; this.out.connect(a.master);
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }, video: false });
      this.micOk = true; const src = ctx.createMediaStreamSource(this.stream); this.micAn = ctx.createAnalyser(); this.micAn.fftSize = 512; src.connect(this.micAn);
    } catch (e) { // no microphone (or permission refused): still listen, send silence
      console.warn('[voice] microphone unavailable', e && e.name); this.stream = ctx.createMediaStreamDestination().stream; this.micOk = false;
    }
    if (this.s.closed) { this.stop(); return; }
    this._setTx(this.mode === 'open');
    this.s.peer.on('call', (call) => {
      if (this.dead) return; const pid = this._pidOf(call.peer); if (pid === undefined || this.calls.has(pid) || this.mode === 'off') { try { call.close(); } catch {} return; }
      call.answer(this.stream); this._attach(pid, call);
    });
    this.connectAll();
  }
  // the newer player calls the older ones, so every pair connects exactly once
  connectAll() {
    if (this.mode === 'off' || !this.stream || this.s.closed) return;
    for (const r of this.s.roster) if (r.pid < this.s.pid && r.peer && !this.calls.has(r.pid)) { const call = this.s.peer.call(r.peer, this.stream); if (call) this._attach(r.pid, call); }
  }
  setVolume(v) { if (this.out) this.out.gain.value = v; }
  _pidOf(peerId) { const r = this.s.roster.find((x) => x.peer === peerId); return r ? r.pid : undefined; }
  _attach(pid, call) {
    const e = { call, el: null, src: null, gain: null, pan: null, an: null }; this.calls.set(pid, e);
    call.on('stream', (st) => {
      if (e.src) return; const ctx = this.g.audio.ctx;
      const el = new Audio(); el.muted = true; el.srcObject = st; el.play().catch(() => {}); e.el = el;   // Chrome only feeds a remote stream to Web Audio while an element holds it
      e.src = ctx.createMediaStreamSource(st); e.gain = ctx.createGain(); e.gain.gain.value = 0; e.pan = ctx.createStereoPanner();
      e.an = ctx.createAnalyser(); e.an.fftSize = 512; e.src.connect(e.an); e.src.connect(e.gain).connect(e.pan).connect(this.out);
    });
    call.on('close', () => this._drop(pid, call)); call.on('error', () => this._drop(pid, call));
  }
  _drop(pid, call) {
    const e = this.calls.get(pid); if (!e || (call && e.call !== call)) return; this.calls.delete(pid);
    try { e.src && e.src.disconnect(); e.gain && e.gain.disconnect(); e.pan && e.pan.disconnect(); } catch {}
    if (e.el) { e.el.srcObject = null; } try { e.call.close(); } catch {}
    if (!this.dead) setTimeout(() => this.connectAll(), 1500);   // the caller side redials a dropped call
  }
  _setTx(on) { this.tx = on; if (this.stream) for (const t of this.stream.getAudioTracks()) t.enabled = on; }
  update(A, remotes) {
    if (this.mode === 'off' || !this.stream) { this.talking = false; return; }
    if (this.mode === 'ptt') { const want = !!(A && A.talk); if (want !== this.tx) this._setTx(want); }
    const g = this.g, ctx = g.audio.ctx, L = g.audio.listener, inMatch = g.state !== 'title' && g.state !== 'loading', me = g.player;
    for (const [pid, e] of this.calls) {
      if (!e.gain) continue; const R = remotes && remotes.get(pid); let vol = 1, pan = 0;
      if (inMatch && R && R.got && !R.dead && me && me.alive) {
        const dx = R.vis.x - L.x, dz = R.vis.z - L.z, d = Math.hypot(dx, dz);
        vol = Math.max(0, Math.min(1, 1 - (d - 4) / 26)); const rx = -L.fz, rz = L.fx; pan = d > 0.1 ? Math.max(-0.8, Math.min(0.8, ((dx * rx + dz * rz) / d) * 0.8)) : 0;
      } else if (inMatch) vol = 0.6;
      e.gain.gain.setTargetAtTime(vol, ctx.currentTime, 0.08); e.pan.pan.setTargetAtTime(pan, ctx.currentTime, 0.08);
      if (R && vol > 0.05 && level(e.an) > 0.035) R.talkT = 0.3;
    }
    this.talking = this.tx && this.micOk && this.micAn && level(this.micAn) > 0.025;
  }
  stop() {
    this.dead = true; for (const pid of [...this.calls.keys()]) this._drop(pid);
    if (this.stream) for (const t of this.stream.getTracks()) t.stop(); this.stream = null;
    if (this.out) try { this.out.disconnect(); } catch {} this.out = null; this.mode = 'off'; this.talking = false;
  }
}
