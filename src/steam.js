// Steam achievements/stats. In the desktop build the Electron preload exposes window.duskSteam; in the browser
// (or Electron without a Steam App ID) every call is a no-op. IDs must match the Steamworks "API Name" exactly.
// docs/steam/ACHIEVEMENTS.md is generated from this list.
export const ACHIEVEMENTS = [
  { id: 'ACH_FIRST_BLOOD', name: 'Low Tide', description: 'Put down your first Drowned.' },
  { id: 'ACH_ROUND_5', name: 'Holding the Line', description: 'Reach round 5.' },
  { id: 'ACH_ROUND_10', name: 'Floodwall', description: 'Reach round 10.' },
  { id: 'ACH_ROUND_20', name: 'Undertow', description: 'Reach round 20.' },
  { id: 'ACH_ROUND_30', name: 'Dead Calm', description: 'Reach round 30.' },
  { id: 'ACH_POWER_ON', name: 'Lights in the Dark', description: 'Restore main power on any map.' },
  { id: 'ACH_ALL_GATES', name: 'Skeleton Key', description: 'Open every gate on a single map in one run.' },
  { id: 'ACH_REFORGE', name: 'Hammer and Heat', description: 'Upgrade a weapon at the Reforge Press.' },
  { id: 'ACH_CRATE_LEGENDARY', name: 'Salvage Jackpot', description: 'Pull a legendary weapon from the Salvage Crate.' },
  { id: 'ACH_BOSS_HARBOR', name: 'Breakwater', description: 'Defeat The Tide Warden at The Terminal.' },
  { id: 'ACH_BOSS_DEPOT', name: 'Banked Embers', description: 'Defeat The Ash Foreman at Ashfall Depot.' },
  { id: 'ACH_BOSS_MUSEUM', name: 'Closing Time', description: 'Defeat The Curator at Blackwood Museum.' },
  { id: 'ACH_BOSS_SALTMARROW', name: 'Last Light', description: 'Defeat The Keeper at Saltmarrow Lighthouse.' },
  { id: 'ACH_HEADSHOTS_100', name: 'Steady Hands', description: 'Land 100 headshot kills in a single run.' },
  { id: 'ACH_PISTOL_ROUND', name: 'Sidearm Only', description: 'Survive a full round after round 5 using only your pistol.' },
  { id: 'ACH_HIDDEN_SONG', name: 'Something Stirs', description: 'Find the hidden song on any map.' },
];

const bridge = typeof window !== 'undefined' ? window.duskSteam : undefined;
const done = new Set(); // per session: cheap enough to call every frame

export const isSteam = !!bridge?.isSteam;

export function achieve(id) {
  if (done.has(id)) return; done.add(id);
  if (bridge) bridge.unlockAchievement(id).catch(() => {});
}

// Round thresholds in one call so mode.js needs a single line.
export function achieveRound(r) { for (const n of [5, 10, 20, 30]) if (r >= n) achieve(`ACH_ROUND_${n}`); }

export function setStat(name, value) { if (bridge) bridge.setStat(name, value).catch(() => {}); }
