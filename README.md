# Duskline: Dead Tide

Browser 3D FPS (Three.js + Vite) set in a sunset container terminal in the rain.

```
npm install
npm run dev        # http://localhost:5173
npm run build      # static build in dist/ (deploy anywhere)
```

## Dead Tide (round-based zombies)
Original round-based zombies game. All names, characters, machines, maps and music are original.
- **Maps** (pick on the title screen, or `?map=harbor` / `?map=depot`):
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
(legacy modes), `node scripts/zombies.mjs <outdir>` (Dead Tide full-loop sim + screenshots), `node scripts/armor.mjs`,
`node scripts/maps.mjs <outdir>` (both maps: reachability of every station, perks, Spudbuster, views),
`node scripts/features.mjs <outdir>` (crawlers, specials, Siren Can, gas, music cues, hidden song),
`node scripts/zclose.mjs <outdir>` (zombie close-up renders),
`node scripts/museum.mjs <outdir>` (museum stairs, railings, a zombie climbing to the gallery, windows, dais),
`node scripts/perf.mjs [maps]` (draw calls / triangles / shadow casters with a full round of zombies),
`node scripts/gamepad.mjs <outdir>` (simulated Xbox controller: detection, menus, settings, sprint, fire, aim assist, pause, unplug).
Map layouts live in `src/maps/layouts.js`; Ashfall Depot scenery in `src/maps/depot.js`.

`concept/concept-keyart.webp` is the AI concept reference (watermarked, not shipped).
