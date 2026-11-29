# Achievements

Generated from `src/steam.js` (`ACHIEVEMENTS`); keep the two in sync. In Steamworks, create each
achievement under *Stats & Achievements > Achievements* with the **API Name exactly as below**, then **Publish**.

## Icon requirements

- Two images per achievement: **unlocked** (colour) and **locked** (usually a greyed version).
- **256 x 256 px**, JPG or PNG (Steam downsizes for its 64 px and 184 px uses). Keep the subject centred and readable at 64 px.
- No transparency on the outer edge required, but avoid tiny text. Original art only.

## List

| API Name | Display name | Description | Hooked in |
|---|---|---|---|
| `ACH_FIRST_BLOOD` | Low Tide | Put down your first Drowned. | mode.js onKill |
| `ACH_ROUND_5` | Holding the Line | Reach round 5. | mode.js beginRound |
| `ACH_ROUND_10` | Floodwall | Reach round 10. | mode.js beginRound |
| `ACH_ROUND_20` | Undertow | Reach round 20. | mode.js beginRound |
| `ACH_ROUND_30` | Dead Calm | Reach round 30. | mode.js beginRound |
| `ACH_POWER_ON` | Lights in the Dark | Restore main power on any map. | mode.js update (map.power) |
| `ACH_ALL_GATES` | Skeleton Key | Open every gate on a single map in one run. | **not yet** (see below) |
| `ACH_REFORGE` | Hammer and Heat | Upgrade a weapon at the Reforge Press. | **not yet** (see below) |
| `ACH_CRATE_LEGENDARY` | Salvage Jackpot | Pull a legendary weapon from the Salvage Crate. | **not yet** (see below) |
| `ACH_BOSS_HARBOR` | Breakwater | Defeat The Tide Warden at The Terminal. | mode.js bossDown |
| `ACH_BOSS_DEPOT` | Banked Embers | Defeat The Ash Foreman at Ashfall Depot. | mode.js bossDown |
| `ACH_BOSS_MUSEUM` | Closing Time | Defeat The Curator at Blackwood Museum. | mode.js bossDown |
| `ACH_BOSS_SALTMARROW` | Last Light | Defeat The Keeper at Saltmarrow Lighthouse. | mode.js bossDown |
| `ACH_HEADSHOTS_100` | Steady Hands | Land 100 headshot kills in a single run. | mode.js onKill (per run) |
| `ACH_PISTOL_ROUND` | Sidearm Only | Survive a full round after round 5 using only your pistol. | **not yet** (see below) |
| `ACH_HIDDEN_SONG` | Something Stirs | Find the hidden song on any map. | mode.js songItem |

## Hooks still to wire

Each is a one-line `achieve('ID')` call (import from `src/steam.js`; it is deduped per session and a no-op in the browser).

- `ACH_ALL_GATES`: zombies/map.js, where a gate opens: `if (every gate open) achieve('ACH_ALL_GATES')` (e.g. compare `this.open.size` to the zone count).
- `ACH_REFORGE`: zombies/map.js, Reforge Press `use()` after a successful upgrade.
- `ACH_CRATE_LEGENDARY`: zombies/map.js (or weapons.js, owned by the weapons work), when the Salvage Crate rolls a legendary-tier weapon.
- `ACH_PISTOL_ROUND`: mode.js: set a flag in beginRound, clear it in onKill when `info.weapon` is not the pistol, check it in endRound when round > 5 (needs the weapon id on the kill info from weapons.js).

## Stats

`setStat(name, value)` (integer) is exposed for cumulative stats such as lifetime kills or headshots. Define the stat
in Steamworks first (*Stats & Achievements > Stats*, type INT). Nothing calls it yet.
