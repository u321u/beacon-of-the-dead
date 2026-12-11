# Beacon of the Dead

A round-based co-op zombie shooter for 1 to 4 players. It runs in the browser (desktop, phone and tablet) and as a
Windows desktop app. Built with Three.js, Vite, PeerJS (WebRTC) and Electron. Four original maps, an original score,
wonder weapons, perks, a power-and-beacons quest and a boss on every map.

| | |
|---|---|
| ![The Terminal: rainy sunset container port](docs/screenshots/terminal.webp) | ![Ashfall Depot, round 25](docs/screenshots/ashfall-depot.webp) |
| **The Terminal**: rainy sunset container port | **Ashfall Depot**: moonlit mining town, round 25 |
| ![Blackwood Museum, round 24](docs/screenshots/blackwood-museum.webp) | ![Saltmarrow Lighthouse, round 30](docs/screenshots/saltmarrow.webp) |
| **Blackwood Museum**: the museum at night, round 24 | **Saltmarrow Lighthouse**: storm island, round 30 |

*Screenshots are frames from recorded play sessions of the game (December 2026 builds).*

## Quick start
Developed with Node.js 24 (any current LTS should work).

```
npm install
npm run dev              # http://localhost:5173
npm run build            # static web build in dist/ (deploy anywhere)
npm run preview          # serve dist/ locally
```

Desktop (Electron, Windows):

```
npm run desktop:dev      # Electron window against the dev server (run `npm run dev` first)
npm run desktop:start    # build the web game, then open it in Electron
npm run desktop:build    # shipping build: compressed assets + unpacked Windows app in release/
```

`npm run build:ship` compresses textures to KTX2 and takes hours; use `npm run build` for everyday checks.

## Co-op
2 to 4 players. The host gets a 5-letter join code; others enter it to join. PeerJS's public server only introduces
the players, then game traffic goes peer to peer (or through a TURN relay when a direct path is blocked). Downed players
are revived by a teammate. `?peerhost=localhost&peerport=9000` points at a self-hosted PeerJS server for LAN play.
Code: `src/net/`.

## Controls
| Keyboard and mouse | | Gamepad | |
|---|---|---|---|
| WASD / mouse | Move / look | LS / RS | Move / look |
| LMB / RMB | Fire / aim | RT / LT | Fire / aim (with aim assist) |
| Shift / Space | Sprint / jump | L3 / A | Sprint toggle / jump |
| C (hold), C or Ctrl while sprinting | Crouch, slide | B | Crouch / slide |
| R / G / V | Reload / grenade / melee | X / LB / RB | Reload / grenade / melee |
| Q, 1-3, wheel | Switch weapons | Y | Quick-switch |
| T | Throw Siren Can (lure) | D-pad down | Siren Can |
| F | Overdrive | D-pad up | Overdrive |
| E (hold) | Buy / use / rebuild | X (hold) | Buy / use |
| Tab / Esc | Stats / pause | View / Start | Stats / pause |

On phones and tablets: left thumb moves, right thumb looks, and the other buttons are labelled on screen. Hold the
device sideways. Keys can be rebound in Settings.

## Project layout
| Path | What it holds |
|---|---|
| `src/game.js`, `src/main.js` | Game loop, renderer, post-processing, dynamic resolution |
| `src/zombies/` | Round logic and economy (`mode.js`), zombies, hounds, the gull, map buyables (`map.js`) |
| `src/maps/` | Map layouts (`layouts.js`) and scenery for each map |
| `src/net/` | Co-op: connection, sync, revive, voice |
| `src/weapons.js`, `src/player.js` | Weapon stats, player movement, armor and health |
| `src/navmesh.js`, `src/navworker.js` | Recast nav mesh, built in a worker |
| `desktop/` | Electron main process, preload and Steam hooks |
| `public/` | Models, textures, audio and fonts shipped with the game |
| `tools/` | Blender and asset build scripts, asset compression (`compress_assets.mjs`) |
| `scripts/` | Playwright test and capture scripts (see Tests below) |
| `docs/` | Credits notes, Steam store checklist, screenshots |

Licences and credits for third-party assets: `CREDITS.md`, `LICENSES.md`, `docs/credits/`. Change history: `CHANGELOG.md`.

## Zombies (round-based)
Original round-based zombies game. All names, characters, machines, maps and music are original.
- **Maps** (pick on the title screen, or `?map=harbor` / `?map=depot` / `?map=museum` / `?map=saltmarrow`):
  - **Saltmarrow Lighthouse** (`?map=saltmarrow`): storm-cut island with a rising tide. Wreck Beach → Cannery / Ice House / Keeper's Cottage → Tidal Caves / Lighthouse. Quest: power the ice-house generator, repair the radio, foghorn and lamp lens, then signal the passing ship. Scenery in `src/maps/saltmarrow.js`.
  - **The Terminal**: rainy sunset container port. Gatehouse Lot → Crane Plaza / West & East Stacks → Harbor Docks → Pier 9. Boss: the Tide Warden.
  - **Ashfall Depot**: moonlit mining town under falling ash. Rail Yard → Depot Station / Sawmill / Smeltworks → Mine Mouth. Boss: the Ash Foreman.
  - **Blackwood Museum** (`?map=museum`): indoor natural history museum at night. Entrance Hall → Rotunda (skylight, raised dais) / Fossil Hall / Hall of Engines (raised Engine Gallery with stairs) → Archives (the Meteorite vault). Zombies climb in through boarded windows. Boss: the Curator. Scenery in `src/maps/museum.js`; raised floors use `floor` colliders, window openings use `noNav` colliders.
- **Rounds** never end: zombie count, health, speed and hit damage scale every round. Hound rounds every 5–6 rounds. The last 1–2 zombies speed up, and lost ones resurface nearby.
- **Enemies**: the Drowned, plus runts (fast, from round 4), bloaters (burst into gas, from 6) and divers (helmet soaks headshots, from 9). Explosions can leave zombies as **crawlers**.
- **Points**: +10 per hit, +60 kill, +100 headshot, +130 melee, +10 per board rebuilt.
- **Buy**: wall racks (SMG, rifle, shotgun, LMG), the Salvage Crate (950: random weapon incl. the Tidecaller and Spudbuster, or 3 Siren Cans; it sinks and moves), Reforge Press upgrade (5000).
- **Wonder weapons**: Tidecaller (chain lightning) → Maelstrom; Spudbuster (lobbed exploding potatoes) → Mash Mortar (each splits into 3).
- **Siren Can** (T / D-pad ↓): lure grenade; every zombie in range goes for it, then it explodes.
- **Perks** (8): Ironhide, Quickhands, Hammerfall, Second Wind, Steady Eye, Longstride, Blastproof, Pack Mule.
- **Traps**: crane container swing (Terminal), electrified gate (both maps).
- **Power-ups**: Resupply, Payday ×2, Deadline (one-hit kills), Firestorm, Rebuild.
- **Quest**: restore power → activate and charge 3 signal beacons → reactor / Furnace Heart → boss.
- **Secrets**: three hidden bells (Terminal) or lanterns (Depot) start the hidden song.
- **Music**: original synthesized score with a per-map ambience, a last-zombie tension cue and a boss track.
- High scores saved locally per map.

## Tuning reference
- Player damage ×1.25 (`src/player.js` `PLAYER_DAMAGE_MULT`, applied in `Game.damage`); enemy damage and self-inflicted explosive damage are not multiplied.
- Armor 150, recharges 55/s after 1.0s without damage (`Player.update`).
- Weapon stats: `src/weapons.js` `WEAPONS`. Rounds/economy: `src/zombies/mode.js`. Map & buyables: `src/zombies/map.js`. Zombies: `src/zombies/undead.js`.

## Performance
- Dynamic resolution (`Game._dynRes`): render scale drops in 10% steps (to 55%) when frames run over ~21 ms, recovers under ~13.5 ms.
- Station props are merged per material at load (`ZombieMap._bakeStatic`); set dressing (`src/maps/detail.js`) is merged too.
- Zombies: low-segment geometry; only torso/head/legs cast shadows, and only within 22 m. Shadow map 2048 (high) / 1024, PCF.

## Asset streaming
`src/loader.js` loads the title screen and waves 1-2 up front, then streams android / dog / exo+boss
stages in the background (paused while 3+ enemies are alive or you took damage in the last 3s).
A wave that needs an unfinished stage completes it on demand.

## Tests
With the dev server on port 5179 (`npx vite --port 5179`):
`node scripts/smoke.mjs <outdir>` (screenshots + audio bus checks), `node scripts/gameplay.mjs <outdir>`
(legacy modes), `node scripts/zombies.mjs <outdir>` (zombies full-loop sim + screenshots), `node scripts/armor.mjs`,
`node scripts/maps.mjs <outdir>` (both maps: reachability of every station, perks, Spudbuster, views),
`node scripts/features.mjs <outdir>` (crawlers, specials, Siren Can, gas, music cues, hidden song),
`node scripts/zclose.mjs <outdir>` (zombie close-up renders),
`node scripts/museum.mjs <outdir>` (museum stairs, railings, a zombie climbing to the gallery, windows, dais),
`node scripts/perf.mjs [maps]` (draw calls / triangles / shadow casters with a full round of zombies),
`node scripts/gamepad.mjs <outdir>` (simulated Xbox controller: detection, menus, settings, sprint, fire, aim assist, pause, unplug).
Map layouts live in `src/maps/layouts.js`; Ashfall Depot scenery in `src/maps/depot.js`.

`concept/concept-keyart.webp` is the AI concept reference (watermarked, not shipped).
