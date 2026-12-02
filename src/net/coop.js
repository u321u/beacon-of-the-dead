// Co-op session for 2-4 players over WebRTC (PeerJS 1.5.5, MIT). Star topology: every joiner connects to the host.
// The host's peer id comes from a 5-letter join code. PeerJS's free public server only introduces the peers; game
// traffic then goes peer to peer (or through PeerJS's free TURN relay when a direct path is blocked).
// This file is transport and lobby only. Game sync is in sync.js.
import { Peer } from 'peerjs';

export const PROTO = 1;                 // bump when messages change: old and new builds refuse each other
export const MAX_PLAYERS = 4;
const PREFIX = 'beacon-dead-v1-';
const CODE_CHARS = 'ABCDEFGHJKMNPQRSTUVWXYZ';   // no I, L or O: they read as 1 and 0
export const SLOT_COLORS = ['#ffb04a', '#5fd4d0', '#ff7a9a', '#a8e86a'];

export function makeCode() { let s = ''; for (let i = 0; i < 5; i++) s += CODE_CHARS[Math.floor(Math.random() * CODE_CHARS.length)]; return s; }
export function cleanCode(s) { return String(s || '').toUpperCase().replace(/[^A-Z]/g, '').slice(0, 5); }
export function cleanName(s) { return String(s || '').replace(/[<>&"'`\\]/g, '').replace(/\s+/g, ' ').trim().slice(0, 16); }

// ?peerhost=localhost&peerport=9000 points at a self-hosted PeerJS server (LAN play, offline tests)
function peerOptions() {
  const q = new URLSearchParams(location.search); const o = { debug: 0 };
  if (q.get('peerhost')) { o.host = q.get('peerhost'); o.port = +(q.get('peerport') || 9000); o.path = q.get('peerpath') || '/'; o.secure = q.get('peersecure') === '1'; }
  return o;
}

// a lobby survivor pick from the wire: a small whole number, or -1 (wear the slot's survivor)
const cleanPick = (v) => (Number.isInteger(v) && v >= 0 && v < 16 ? v : -1);

export class CoopSession {
  constructor() {
    this.role = null; this.pid = 0; this.code = ''; this.peer = null; this.hostConn = null;
    this.conns = new Map();       // host: pid -> DataConnection
    this.roster = [];             // [{ pid, name, sv }], host first (sv: the survivor picked in the lobby, -1 for the slot's)
    this.phase = 'lobby';         // 'lobby' | 'playing'
    this.lastHeard = new Map();   // pid -> performance.now() of the last message
    this.onMessage = null; this.onRoster = null; this.onLeave = null; this.onEnd = null;
    this.closed = false; this.map = null;
  }
  get isHost() { return this.role === 'host'; }

  // ---------- host ----------
  hostGame(name, map, sv = -1) {
    this.role = 'host'; this.pid = 0; this.map = map; this.roster = [{ pid: 0, name: cleanName(name) || 'Host', sv: cleanPick(sv) }];
    return new Promise((resolve, reject) => {
      let tries = 0;
      const attempt = () => {
        this.code = makeCode(); const peer = new Peer(PREFIX + this.code, peerOptions()); this.peer = peer;
        peer.on('open', (id) => { this.roster[0].peer = id; resolve(this.code); });
        peer.on('connection', (c) => this._incoming(c));
        peer.on('disconnected', () => { if (!this.closed) setTimeout(() => { try { if (!this.closed && peer.disconnected) peer.reconnect(); } catch {} }, 1500); }); // keep the code reachable for new joiners
        peer.on('error', (e) => {
          if (e.type === 'unavailable-id' && tries++ < 4) { peer.destroy(); attempt(); return; }   // code already taken: roll another
          if (!this.code || !peer.open) reject(friendlyError(e));
          else console.warn('[coop] host peer error', e.type, e);
        });
      };
      attempt();
    });
  }
  _incoming(conn) {
    conn.on('open', () => {
      const meta = conn.metadata || {};
      const refuse = (why) => { try { conn.send({ t: 'refuse', why }); } catch {} setTimeout(() => conn.close(), 400); };
      if (meta.v !== PROTO) return refuse('That game is running a different version of Beacon of the Dead.');
      if (this.phase !== 'lobby') return refuse('That game has already started.');
      if (this.roster.length >= MAX_PLAYERS) return refuse('That game is full (4 players).');
      let pid = 1; while (this.roster.some((r) => r.pid === pid)) pid++;
      conn.pid = pid; this.conns.set(pid, conn); this.lastHeard.set(pid, performance.now());
      let name = cleanName(meta.name) || `Player ${pid + 1}`; if (this.roster.some((r) => r.name === name)) name = `${name} ${pid + 1}`;
      this.roster.push({ pid, name, peer: conn.peer, sv: cleanPick(meta.sv) });
      conn.send({ t: 'welcome', pid, map: this.map, roster: this.roster, code: this.code });
      this._rosterChanged();
    });
    conn.on('data', (m) => { if (conn.pid === undefined || !m || typeof m !== 'object') return; this.lastHeard.set(conn.pid, performance.now()); this.onMessage && this.onMessage(m, conn.pid); });
    conn.on('close', () => this._dropClient(conn.pid));
    conn.on('error', () => this._dropClient(conn.pid));
  }
  _dropClient(pid) {
    if (pid === undefined || !this.conns.has(pid)) return;
    console.warn('[coop] dropping player', pid); const c = this.conns.get(pid); this.conns.delete(pid); this.lastHeard.delete(pid); try { c.close(); } catch {}
    const r = this.roster.find((x) => x.pid === pid); this.roster = this.roster.filter((x) => x.pid !== pid);
    this.broadcast({ t: 'left', pid }); this._rosterChanged();
    this.onLeave && this.onLeave(pid, r ? r.name : 'A player');
  }
  _rosterChanged() { this.broadcast({ t: 'roster', roster: this.roster }); this.onRoster && this.onRoster(this.roster); }
  kick(pid) { const c = this.conns.get(pid); if (c) { try { c.send({ t: 'refuse', why: 'The host removed you from the game.' }); } catch {} setTimeout(() => this._dropClient(pid), 300); } }

  // ---------- joiner ----------
  joinGame(code, name, sv = -1) {
    this.role = 'client'; this.code = cleanCode(code);
    return new Promise((resolve, reject) => {
      if (this.code.length !== 5) { reject(new Error('A join code is 5 letters.')); return; }
      const peer = new Peer(peerOptions()); this.peer = peer; let settled = false;
      const fail = (err) => { if (settled) return; settled = true; clearTimeout(timer); reject(err); this.leave(); };
      const timer = setTimeout(() => fail(new Error(`No game answered on code ${this.code}. Check the code and that the host is on the co-op screen.`)), 15000);
      peer.on('error', (e) => { if (!settled) fail(e.type === 'peer-unavailable' ? new Error(`No game found with code ${this.code}.`) : friendlyError(e)); else console.warn('[coop] peer error', e.type, e); });
      peer.on('open', () => {
        const conn = peer.connect(PREFIX + this.code, { reliable: true, serialization: 'json', metadata: { v: PROTO, name: cleanName(name), sv: cleanPick(sv) } });
        this.hostConn = conn;
        conn.on('data', (m) => {
          if (!m || typeof m !== 'object') return; this.lastHeard.set(0, performance.now());
          if (!settled) {
            if (m.t === 'refuse') { fail(new Error(m.why)); return; }
            if (m.t === 'welcome') { settled = true; clearTimeout(timer); this.pid = m.pid; this.roster = m.roster; this.map = m.map; resolve(m); return; }
          }
          if (m.t === 'roster') { this.roster = m.roster; this.onRoster && this.onRoster(this.roster); return; }
          if (m.t === 'refuse') { this._ended(m.why); return; }
          this.onMessage && this.onMessage(m, 0);
        });
        conn.on('close', () => { if (settled) this._ended('The host left the game.'); else fail(new Error('The host closed the connection.')); });
        conn.on('error', () => { if (settled) this._ended('Lost the connection to the host.'); });
      });
    });
  }
  _ended(why) { if (this.closed) return; const cb = this.onEnd; this.leave(); cb && cb(why); }

  // ---------- messages ----------
  send(m) { if (this.isHost) return; const c = this.hostConn; if (c && c.open) try { c.send(m); } catch (e) { console.warn('[coop] send failed', e); } }
  sendTo(pid, m) { const c = this.conns.get(pid); if (c && c.open) try { c.send(m); } catch (e) { console.warn('[coop] send failed', e); } }
  broadcast(m, except = -1) { if (!this.isHost) return; for (const [pid, c] of this.conns) if (pid !== except && c.open) try { c.send(m); } catch (e) { console.warn('[coop] send failed', e); } }
  // silence check: a peer that went quiet for this long is treated as gone (state messages flow 20 times a second)
  checkTimeouts(ms = 20000) {
    const now = performance.now();
    // this machine just froze (a shader compile, a hidden tab): the others' messages are queued, not missing
    if (this._lastCheck && now - this._lastCheck > 2500) for (const k of this.lastHeard.keys()) this.lastHeard.set(k, now);
    this._lastCheck = now;
    if (this.isHost) { for (const [pid, t] of [...this.lastHeard]) if (now - t > ms) this._dropClient(pid); }
    else if (this.lastHeard.has(0) && now - this.lastHeard.get(0) > ms) this._ended('Lost the connection to the host.');
  }
  name(pid) { const r = this.roster.find((x) => x.pid === pid); return r ? r.name : `Player ${pid + 1}`; }
  leave() {
    if (this.closed) return; this.closed = true;
    if (this.isHost) { this.broadcast({ t: 'refuse', why: 'The host left the game.' }); for (const c of this.conns.values()) setTimeout(() => { try { c.close(); } catch {} }, 200); }
    else if (this.hostConn) try { this.hostConn.close(); } catch {}
    const p = this.peer; setTimeout(() => { try { p && p.destroy(); } catch {} }, 300);
    this.conns.clear(); this.onMessage = this.onRoster = this.onLeave = this.onEnd = null;
  }
}

function friendlyError(e) {
  const t = e && e.type;
  if (t === 'browser-incompatible') return new Error('This browser cannot do peer-to-peer play.');
  if (t === 'network' || t === 'server-error' || t === 'socket-error' || t === 'socket-closed') return new Error('Could not reach the co-op matchmaking server. Check the internet connection.');
  return new Error(e && e.message ? e.message : 'Co-op connection failed.');
}
