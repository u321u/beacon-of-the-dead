// Co-op screens and HUD pieces: the lobby list, the teammates panel (name, points, down / out, talking),
// the slap-revive progress bar, the "spectating" banner and the push-to-talk mic badge.
import { SLOT_COLORS } from './coop.js';
import { BLEED_OUT } from './sync.js';
import { LAYOUT } from '../maps/layouts.js';
import { SURVIVORS, survivorFor } from './survivor.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[<>&"]/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;' }[c]));

export function renderLobby(g, status) {
  const s = g.net ? g.net.s : null; const inLobby = !!(s && s.roster.length && !s.closed);
  $('coop-start').classList.toggle('hidden', inLobby); $('coop-lobby').classList.toggle('hidden', !inLobby);
  $('coop-hostmap').textContent = `on ${LAYOUT.title}`;
  if (status !== undefined) $('coop-status').innerHTML = status;
  if (!inLobby) return;
  $('coop-codeval').textContent = s.code;
  $('coop-map').textContent = `Map: ${LAYOUT.title}${s.isHost ? ' · pick another map on the title screen before hosting' : ''}`;
  $('coop-roster').innerHTML = s.roster.map((r) => `<div class="lrow"><i style="background:${SLOT_COLORS[r.pid % 4]}"></i><span>${esc(r.name)} <small class="svname">${SURVIVORS[survivorFor(r.pid, r.sv)]}</small></span><em>${r.pid === 0 ? 'HOST' : ''}${r.pid === s.pid ? ' (you)' : ''}</em>${s.isHost && r.pid !== 0 ? `<button class="kick" data-action="coop:kick:${r.pid}" title="Remove">✕</button>` : ''}</div>`).join('')
    + Array.from({ length: Math.max(0, 4 - s.roster.length) }, () => '<div class="lrow empty"><i></i><span>open slot</span></div>').join('');
  const go = $('coop-go'); go.classList.toggle('hidden', !s.isHost);
  go.innerHTML = s.roster.length > 1 ? `START GAME<small>${s.roster.length} players · ${LAYOUT.title}</small>` : 'START GAME<small>waiting for players (you can start alone)</small>';
  if (!s.isHost && status === undefined) $('coop-status').textContent = 'Waiting for the host to start…';
}

export class TeamHud {
  constructor(g) {
    this.g = g; const hud = $('hud');
    this.box = document.createElement('div'); this.box.id = 'team'; hud.appendChild(this.box);
    this.bar = document.createElement('div'); this.bar.id = 'revivebar'; this.bar.innerHTML = '<div class="rl"></div><div class="rt"><i></i></div>'; hud.appendChild(this.bar);
    this.spec = document.createElement('div'); this.spec.id = 'spectate'; hud.appendChild(this.spec);
    this.mic = document.createElement('div'); this.mic.id = 'micbadge'; this.mic.textContent = '🎙'; hud.appendChild(this.mic);
    this.down = document.createElement('div'); this.down.id = 'bleedbar'; this.down.innerHTML = '<div class="rl">DOWN — a teammate can slap you awake</div><div class="rt"><i></i></div>'; hud.appendChild(this.down);
    this.t = 0; this.html = '';
  }
  show(on) { this.box.classList.toggle('hidden', !on); if (!on) { this.bar.classList.remove('show'); this.spec.classList.remove('show'); this.down.classList.remove('show'); this.mic.classList.remove('show'); } }
  revive(name, k) { // k: 0..1 progress, or null to hide
    if (k === null) { this.bar.classList.remove('show'); return; }
    this.bar.classList.add('show'); this.bar.querySelector('.rl').textContent = `SLAPPING ${name.toUpperCase()} AWAKE`; this.bar.querySelector('i').style.width = `${Math.round(k * 100)}%`;
  }
  update(dt) {
    const g = this.g, N = g.net, P = g.player; if (!N) return;
    this.t -= dt; const v = g.voice;
    this.mic.classList.toggle('show', !!(v && v.tx && v.mode !== 'off')); this.mic.classList.toggle('live', !!(v && v.talking));
    // bleed-out timer for the local player
    if (P.coopDown && P.downed > 0) { this.down.classList.add('show'); this.down.querySelector('i').style.width = `${Math.round((P.downed / BLEED_OUT) * 100)}%`; } else this.down.classList.remove('show');
    // spectating a teammate after bleeding out
    if (P.coopDead) { const R = g.specTarget; this.spec.classList.add('show'); this.spec.innerHTML = R ? `SPECTATING <b style="color:${R.color}">${esc(R.name)}</b> · back next round` : 'BLED OUT · back next round'; }
    else this.spec.classList.remove('show');
    if (this.t > 0) return; this.t = 0.2;
    const rows = [...N.remotes.values()].map((R) => {
      const st = R.dead ? '<b class="out">OUT</b>' : R.downed ? `<b class="dn">DOWN ${Math.ceil(R.bleed * BLEED_OUT)}s</b>` : `<span class="hpb"><i style="width:${Math.round(R.hpFrac * 100)}%"></i></span>`;
      return `<div class="trow${R.talkT > 0 ? ' talk' : ''}"><i style="background:${R.color}"></i><span class="tn">${esc(R.name)}</span>${st}<span class="tp">${(R.points || 0).toLocaleString('en-US')}</span></div>`;
    }).join('');
    if (rows !== this.html) { this.html = rows; this.box.innerHTML = rows; }
  }
}
