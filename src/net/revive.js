// Co-op pick-up-and-slap revive. Holding Use on a downed teammate for half a second starts one fixed timeline that
// every machine plays from the same 'rv' message: the reviver hauls them up by the collar (0 - 0.9 s), lands three
// slaps (forehand, backhand, forehand), lets go, and the revived one staggers back into the fight.
// Directions are in the reviver's frame: their free (left) hand starts out on their left; a forehand sweeps it to their
// right, which snaps the revived player's head toward the revived player's own left.
export const RV = { LEN: 2.7, LIFT: 0.9, SLAPS: [1.0, 1.38, 1.76], DIR: [1, -1, 1], DIST: 0.65, RELEASE: 1.95 };

export const clamp01 = (x) => Math.min(1, Math.max(0, x));
export const smooth = (a, b, x) => { const t = clamp01((x - a) / (b - a)); return t * t * (3 - 2 * t); };
// smootherstep: like smooth, but the acceleration is zero at both ends too, so a move starts and settles without a jolt
export const smoother = (a, b, x) => { const t = clamp01((x - a) / (b - a)); return t * t * t * (t * (6 * t - 15) + 10); };
export const lerp = (a, b, t) => a + (b - a) * t;
// 0 lying on the floor .. 1 hauled upright. The haul starts once the reviver's fists are in the collar (they reach it at
// ~0.3 s), so the downed body never leaves the floor before it is held.
export const liftK = (t) => smoother(0.3, RV.LIFT + 0.05, t);
// how hard the slapped head is turned: + toward the revived player's left (a forehand), - toward their right.
// Each slap snaps the head round in ~40 ms, then it swings back like a damped spring, a little past centre, and settles.
export function headJolt(t) {
  let j = 0;
  for (let i = 0; i < RV.SLAPS.length; i++) { const s = t - RV.SLAPS[i]; if (s > 0) j += RV.DIR[i] * (1 - Math.exp(-s * 40)) * Math.exp(-s * 6) * Math.cos(s * 7.5); }
  return j;
}
// the slapped body's slower follow-through: the chest and hips give a little with each slap, ~0.1 s behind the head
export function bodyJolt(t) {
  let j = 0;
  for (let i = 0; i < RV.SLAPS.length; i++) { const s = t - RV.SLAPS[i]; if (s > 0) j += RV.DIR[i] * (1 - Math.exp(-s * 14)) * Math.exp(-s * 4.5); }
  return j;
}
// slaps landing between two timeline readings (to fire the sound, shake and flash once each)
export function slapsBetween(t0, t1) { const out = []; for (let i = 0; i < RV.SLAPS.length; i++) if (t0 < RV.SLAPS[i] && t1 >= RV.SLAPS[i]) out.push(i); return out; }
// after the third slap: let go, a wobble on the feet that settles by the end
export const stagger = (t) => smooth(RV.RELEASE - 0.1, RV.RELEASE + 0.05, t) * (1 - smooth(2.2, RV.LEN, t)) * Math.sin((t - RV.RELEASE) * 11);
// yaw that faces `to` from `from` (the game's look convention: forward is (-sin yaw, 0, -cos yaw))
export const yawTo = (from, to) => Math.atan2(-(to.x - from.x), -(to.z - from.z));

// track through keyed values: keys [[time, value], ...]. A monotone cubic (Fritsch-Carlson): the motion keeps its speed
// through a key instead of stopping dead at every one (smoothstep segments did that), yet never overshoots a key, so a
// held pose (two equal keys) stays held and a swing still crosses each key's value at its time.
const SLOPES = new WeakMap();
function slopes(keys) {
  let m = SLOPES.get(keys); if (m) return m;
  const n = keys.length, d = [];
  for (let i = 0; i < n - 1; i++) d.push((keys[i + 1][1] - keys[i][1]) / (keys[i + 1][0] - keys[i][0]));
  m = [0];
  for (let i = 1; i < n - 1; i++) m.push(d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2);
  m.push(0);
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) { m[i] = 0; m[i + 1] = 0; continue; }
    const a = m[i] / d[i], b = m[i + 1] / d[i], s = a * a + b * b;
    if (s > 9) { const k = 3 / Math.sqrt(s); m[i] = k * a * d[i]; m[i + 1] = k * b * d[i]; }
  }
  SLOPES.set(keys, m); return m;
}
export function track(keys, t) {
  if (t <= keys[0][0]) return keys[0][1];
  const m = slopes(keys);
  for (let i = 1; i < keys.length; i++) if (t < keys[i][0]) {
    const [t0, a] = keys[i - 1], [t1, b] = keys[i], h = t1 - t0, u = (t - t0) / h, u2 = u * u, u3 = u2 * u;
    return (2 * u3 - 3 * u2 + 1) * a + (u3 - 2 * u2 + u) * h * m[i - 1] + (-2 * u3 + 3 * u2) * b + (u3 - u2) * h * m[i];
  }
  return keys[keys.length - 1][1];
}
// the slapping arm's swing, shared by the first-person hand and the third-person body: -1 cocked out on the reviver's
// left, +1 swept through to their right. Each slap crosses 0 (the cheek) at its landing time.
export const SWING = [[0.0, -0.2], [0.62, -0.25], [0.86, -1.0], [0.95, -1.0], [1.05, 1.1], [1.27, 1.1], [1.33, 1.12], [1.43, -1.0], [1.62, -1.0], [1.71, -1.05], [1.81, 1.1], [2.0, 1.0], [2.4, 0.0]];
export const swing = (t) => track(SWING, t);
