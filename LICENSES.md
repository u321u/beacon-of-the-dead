# Beacon of the Dead: asset and dependency licenses

Audit date: 2026-12-01 (branch `legal-audit`). Every file the game ships (`public/`, the bundled code, the desktop
wrapper) is listed here with its source, license and whether that license allows selling the game.
"Ours" means made from scratch in this project, by code in `src/` or a build script in `tools/`.
Per-file detail lives in `docs/credits/` (audio.md, environment.md, fonts.md, weapons.md).

## Summary

| Asset group | Source | License | Commercial OK |
|---|---|---|---|
| Recorded sound effects (88 Freesound sounds) | freesound.org, authors listed in docs/credits/audio.md | CC0 1.0 (each page re-checked 2026-12-01) | Yes |
| Recorded sound effects (43 Kenney sounds) | kenney.nl: Impact Sounds, Interface Sounds, RPG Audio, Sci-fi Sounds | CC0 1.0 | Yes |
| All music, jingles, stings, synthesized SFX (`src/audio.js`) | Ours (synthesized at runtime) | Ours | Yes |
| PBR textures (19 sets, `public/textures/pbr/`) | Poly Haven | CC0 1.0 | Yes |
| Scanned props (11, `public/models/props/` without a map prefix) | Poly Haven | CC0 1.0 | Yes |
| Siren Can's can (`public/models/weapons/siren.glb`, branch `weapons-pro`) | Poly Haven "Can Rusted", see CREDITS.md | CC0 1.0 | Yes |
| Map hero pieces (`hb_*`, `ad_*`, `mu_*`, `sm_*`), Salvage Crate, Reforge Press, perk machines | Ours (`tools/blender/build_*.py`, `make_perk_kiosk.py`) | Ours | Yes |
| First-person guns and arms (`public/models/weapons/`) | Ours (`tools/build_weapons.mjs`, `tools/blender/make_arms.py`) | Ours | Yes |
| Code-built weapons, pickups, power-ups, effects | Ours (`src/weapons.js`, `src/zombies/map.js`, `src/game.js`) | Ours | Yes |
| Zombie characters and animations (`public/models/mixamo/`) | Adobe Mixamo (characters "Girl Scout", "Parasite", "Prisoner", "White Clown" + 10 animation clips) | Adobe General Terms / Mixamo FAQ: royalty-free in games | Yes, see notes |
| Fallback zombies and hounds (`public/models/zombies*.glb`, `hounds.glb`, `hound_turret.glb`, `*_ao.jpg`) | Ours (`tools/blender/make_zombies*.py`, `make_hounds_hq.py`, `make_hound_turret.py`) | Ours | Yes |
| Fonts: Chakra Petch, Barlow Condensed (`public/fonts/`) | Google Fonts | SIL OFL 1.1 (license text shipped in `public/fonts/OFL.txt`) | Yes (not sold on their own) |
| HDRIs | None used (sky and lighting are procedural) | n/a | n/a |
| Loading-screen images (`public/loading/shot*.jpg`) | Ours (in-game screenshots) | Ours | Yes |
| Title art, favicon, desktop icon (`loading-bg.svg`, `favicon.svg`, `desktop/icon.png`) | Ours | Ours | Yes |
| Studio logo (`public/scout-goat-logo*.webp`) | Scout Goat (the owner's own brand) | Owner's own | Yes, if the owner holds the artwork rights (see open items) |
| three.js r170 | npm | MIT (notice shipped in `public/THIRD_PARTY_LICENSES.txt`) | Yes |
| postprocessing 6.39.6 (pmndrs; high-quality post chain, branch `upgrade`) | npm, github.com/pmndrs/postprocessing | Zlib (notice shipped in `public/THIRD_PARTY_LICENSES.txt`) | Yes |
| recast-navigation 0.44.0 (enemy nav mesh, branch `upgrade`; @recast-navigation/three installed, unused) | npm, github.com/isaac-mason/recast-navigation-js | MIT; the bundled Recast/Detour is zlib (both notices shipped) | Yes |
| Effekseer 1.80.8 editor and WebGL runtime | github.com/effekseer/Effekseer release 1808, outside the repo at `~/tools/effekseer/1.80.8` (sources and hashes in `SOURCE.txt` there) | MIT (editor also bundles Ms-PL/MIT libraries; tool only, effects made with it are ours). Its sample effects are CC0, credit asked | Yes. Runtime shipped in `public/effekseer/` (MIT notice in `public/THIRD_PARTY_LICENSES.txt`); 3 samples in `public/effects/` (SonicBoom, MagicThunder, electric_dust), credited in `public/CREDITS.txt` |
| steamworks.js 0.4.0 (desktop only) | npm | MIT (notice shipped) + Valve Steamworks SDK agreement for the bundled Steam DLL | Yes, on Steam |
| Electron 45 (desktop only) | npm | MIT; Chromium licenses shipped by electron-builder | Yes |
| Vite, electron-builder, Playwright | npm | MIT / Apache-2.0 | Build and test tools only, not shipped |
| Blender 5.3 | blender.org | GPL (tool only; output files are ours) | Yes |
| Forma 0.4.3 (`forma-3d`, code-to-3D modelling CLI) | github.com/wrong-nebula/forma, commit 06d7898, installed outside the repo at `~/tools/forma` | GPL-3.0-or-later (tool only, run as a separate program; none of its code is copied into the game; the models it writes are ours) | Yes; evaluated 2026-12-03 for simple props, nothing it made ships yet |
| Blender skills pack (`.claude/skills/`, 94 skills) | github.com/arjun988/blender-skills (commit 904f095) | MIT (text in `.claude/skills/BLENDER_SKILLS_LICENSE.txt`) | Dev guidance only, not shipped |

Not shipped: `tools/assets_src/` (raw downloads), `concept/` (key art draft), `docs/`, `scripts/`, `tools/`.

## Detail

### Poly Haven (CC0)
Textures: bark_brown_02, brick_wall_02, brown_mud_dry, brown_planks_04, castle_wall_slates, coast_land_rocks_01,
concrete_floor_worn_001, concrete_wall_001, container_side, damp_beach_sand, herringbone_parquet, marble_01,
marble_tiles, metal_plate, mossy_rock, painted_plaster_wall, roof_slates_02, rusty_corrugated_iron, rusty_metal_02.
Models: coast_rocks_01, coast_rocks_02, coastal_cliff_01, lifebuoy, modular_wooden_pier, ocean_buoy, rock_moss_set_01,
ship_pinnace (also cut down into `sm_wreck`), wooden_barrels_01, wooden_crate_01, wooden_lantern_01.
Source pages: https://polyhaven.com/a/<name>. License: https://polyhaven.com/license (CC0).

### Mixamo
Used under Adobe's terms, which allow Mixamo characters and animations in commercial games royalty-free.
Two conditions: the files must have been downloaded under an Adobe account whose holder accepted those terms, and the
raw files must not be redistributed or sold on their own (shipping them inside the game is fine). If you want zero
third-party characters, the game already falls back to our own baked zombies when `public/models/mixamo/` is removed.

### Sounds
`docs/credits/audio.md` lists every shipped `.ogg` with its Freesound or Kenney source, author and URL
(regenerate with `node tools/audio/credits.mjs`). All 88 Freesound pages were re-checked on 2026-12-01 and every one
shows CC0 1.0. Attribution is not required for CC0; the credits are kept as thanks.

## Names and look: changes made so nothing copies Call of Duty Zombies or another game

| Was | Now | Why |
|---|---|---|
| NOVA-9 RAY GUN (green energy, pink upgrade) | NOVA-9 ARC CASTER (blue energy, gold upgrade) | "Ray Gun" with a green glass cell and green bolts is Call of Duty Zombies' signature wonder weapon |
| PACK MULE perk ("carry a third weapon") | LOADBEARER | Same idea and wording as CoD's "Mule Kick" |
| WIDOWMAKER .44 | IRONWOOD .44 | "Widowmaker" is a Blizzard (Overwatch) character name |
| STORMBREAKER (upgraded rifle) | STORMFRONT | "Stormbreaker" is a Marvel name |
| Red round number that flashes white and red | Amber round number with an amber bar and a brief white-hot flash | The red flashing round counter is CoD Zombies' signature HUD |
| Power-ups: one shared glowing green, spinning icons | Each drop its own colour inside a ring token | The shared green glowing drops are CoD's look |
| Salvage Crate music-box jingle | Original winch-ratchet and marimba motif | A music-box tune while the box rolls is CoD's mystery box signature |

Kept (original or generic): perk names Ironhide, Quickhands, Hammerfall, Second Wind, Steady Eye, Longstride,
Blastproof; Salvage Crate; Reforge Press; power-ups Resupply, Payday, Deadline, Firestorm, Rebuild; map names
The Terminal, Ashfall Depot, Blackwood Museum, Saltmarrow Lighthouse; wonder weapons Tidecaller, Spudbuster,
Hailstorm .50. The mechanics themselves (rounds, perks, a random weapon box, an upgrade machine, wall buys, power-ups,
dog rounds) are genre conventions and are not protected.

Internal ids stay unchanged (for example `packmule`, `ray`) so saves and code keep working; they are never shown
to players.

## Open items (could not be resolved in code)

1. **Mixamo account.** Confirm the Mixamo zombie files were downloaded with your own Adobe account. If they were not,
   re-download them under yours, or delete `public/models/mixamo/` to use our own zombies.
2. **Trademark search on the title and studio names.** "Beacon of the Dead", "Duskline: Dead Tide" and "Dead Tide"
   should be searched (USPTO, EUIPO, Steam and itch.io) before a store page goes up. "... of the Dead" titles are
   common, but Sega owns "The House of the Dead" and Call of Duty has maps named "Call of the Dead" and "Mob of the Dead".
   The build files now also say "Beacon of the Dead" (package.json, the desktop exe and installer, docs); only hidden save keys keep the old
   names (`duskline.settings`, `deadtide.best…`) so existing players keep their settings and records.
   Pick one name before release.
3. **Scout Goat logo.** Confirm you own the logo artwork (if a designer made it, get the rights in writing).
4. **Minor word overlaps, judged low risk and left alone:** "the Drowned" (also a Minecraft mob name, and an ordinary
   word), "Juggernaut" (the wave-mode boss; an ordinary word, also used for a CoD killstreak and a Marvel character),
   "Second Wind" (ordinary phrase). Rename any of them if you want to be extra safe.
5. **This is not legal advice.** A short review by a lawyer before a paid release is worth it.
