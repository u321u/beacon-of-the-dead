# Changelog

## README screenshots from the current build (2026-12-11)
The four README screenshots were replaced with frames captured from the current public build (rounds 22, 25, 24 and 30 on The Terminal, Ashfall Depot, Blackwood Museum and Saltmarrow Lighthouse). No game code changed.

## Private GitHub repo, README and screenshots (2026-12-11)
README rewritten: overview, four in-game screenshots (`docs/screenshots/`, frames from recorded play sessions), quick start, desktop build, co-op, controls, project layout, Saltmarrow Lighthouse in the map list. `master` pushed to the private repo `u321u/beacon-of-the-dead`. Build check: `npx vite build` passes.

## Co-op on phones (2026-12-08)
- Fixed: joining co-op on a phone stuck on CLICK TO RESUME. It waited for a mouse capture phones do not have; touch play never waits for one now.

## Ammo crate and perk machines rebuilt (2026-12-06)
- New ammo crate and all eight perk machines from Blender (`tools/blender/make_machines_v4.py`, art from `make_perk_art.py`): labelled bottles, lit marquee signs, hinges, locks, hatches, price cards, layered paint, 2K textures.
- The cabinets light their own paint once the power is on (not bare metal or crevices).
- Ironhide's crest is armour chevrons instead of a cross.
- Terminal: Steady Eye moved out of the crane leg it was buried in. Museum: one ammo crate moved from inside the engine hall's raised floor to on top of it (ammo entries take an optional floor height).

## New main menu and loading screens (branch menu-remake, 2026-12-06, Manny: "a whole upgraded main menu, just everything, make it look professional")
- Title: live view of each remade map from its best angle, a lighthouse beam, picture cards for the maps. Works upright on phones; only play asks to rotate.
- Loading: three real shots of the map being loaded. Settings in tabs; new: brightness, frame rate, full screen, screen shake, reduce flashes.
- New How to play and Credits screens (credits name Mixamo). Bloaters no longer poke their hands through your view. `src/menu.css`.

## New first-person hands (branch hands-remake, 2026-12-07, Manny: "remake the hand holding the gun into Blender")
- A real hand (CC0 MakeHuman body) in a worn fingerless leather glove with stitching, knuckle pad, strap and buckle; bare fingertips
  and forearm; rolled canvas sleeve (`tools/blender/make_hands.py`). One baked texture set, bent onto each gun by make_arms.py's solver.
- 5.2k triangles a hand (was 3k). Every gun, the knife, throw, slap and injector use them; their motion is unchanged.

## Zombies no longer glue onto you (branch zombie-glue, 2026-12-07, Manny: "zombies kind of glue onto you")
- A zombie lunges into its swing, then plants its feet until the swing ends. Before, it glided along at full speed while swinging.
- Walking into a zombie shoulders it aside. Before, the keep-off-the-camera push carried it along on your front.
- Standing still is about as dangerous as before; moving away or pushing through a horde costs fewer hits.

## Hillbilly zombie (branch hillbilly-zombie, 2026-12-07, Manny: "Build it in Blender")
- A fifth zombie, our own: CC0 MakeHuman body, torn plaid shirt, denim overalls, feed cap, bloody beard (`tools/blender/make_hillbilly.py`).
  15k triangles, 2 MB, on the zombies' shared skeleton, so every walk, run, attack, crawl and death clip plays on him. One zombie in five.

## Guns remade in Blender, one by one (branch `guns-remake`, from `saltmarrow-remake`, not merged)
Manny: "make sure every gun is remade in Blender". Check: the rocket launcher, .50, Tidecaller, Arc Caster, Hornet parts,
Spudbuster, knife, grenade and fish already were (Siren Can: CC0 scan plus our parts). The other 8 were shaped by
`tools/build_weapons.mjs` and only cleaned and baked in Blender. They move to `tools/blender/model_weapons.py`; sights,
muzzle and grips stay where they were. Old files: `tools/blender/guns_backup_v2/`.
- Sidearm: new model (11.8k triangles). Hornet: uses the new Sidearm, plus a threaded barrel up to its compensator.
- Ironwood .44 (12k), Coach Gun (23k), Assault Rifle (26k), Longshot DMR (29k), SMG-9 (20k), Combat Shotgun (19k), LMG-80 (36k).
  Checked in the game: sights line up, hands fit. One full round played with each on the built game: all pass.
- Fixed: cracking a diver's helmet with a headshot threw an error, so the helmet never came off and the rest of that shot was lost.

## Saltmarrow Lighthouse second pass in Blender (branch `saltmarrow-remake`, from `museum-remake`, 2026-12-06, not merged)
- 53 models from `tools/blender/build_saltmarrow_kit.py` (ours, existing textures): ship's-plank sliding gates, dressed stone
  walls and pillars, hull-roofed sheds and groynes where the Drowned come in, boats, nets, pots, anchor, whale ribs, cannery
  cookers, tins and gutting tables, ice sledges and compressor, cottage fence, garden, graves, well and washing, rock arches,
  pools and a smugglers' cache, signal mast, fog horn, spare lens, signal lantern, boardwalks, lanterns and marram grass.
- `islandYard` in `src/maps/saltmarrow.js` places them; `lampGlow` (lantern halos) is now shared with the Depot.
- Cannery light warmer and brighter. Low logs can be stepped over; wide low tops can't be stood on (`W.climbCap` 1.4).
- Museum rugs, lamps and banners no longer cast shadows.

## Blackwood Museum third pass: more detail (branch `museum-remake`, 2026-12-06, not merged)
- 21 more models in `build_museum_kit.py` (ours): hunter skeleton, hanging flying reptiles, mammoth skull, shark jaw, ammonite
  slab, dig-site nest, steam engine, motor carriage, telescope, workbench, card catalogue, book trolley, book piles, clock, palm,
  statue, floor compass, rugs, hanging lamps and banners. Placed by `SHOW` (solid) and `SOFT` (no collider) in `src/maps/museum.js`.
- Engine Hall floor and all ceilings lifted out of black with material colour and the existing lights; no lights added.
- Hound reach 0 failures of 254; all 48 interactables reachable.

## Blackwood Museum second pass in Blender (branch `museum-remake`, from `depot-remake`, 2026-12-06, not merged)
- 30 models from `tools/blender/build_museum_kit.py` (ours, existing CC0 textures): pocket doors that slide into the walls,
  doorcases, panelled walls with paintings and banners, pilasters, window casings, the Meteorite's stand, busts, urns, armour,
  a horned skull, sarcophagi, display cabinets, desks, ladders, dynamos, diving suits, ropes, benches, crates, floor litter.
  The orrery and flywheel are modelled too. Archive books toned down. Racks, lockers, breaker and panels use the shared kit.
- Hounds and Drowned now path up the Engine Gallery stairs: Recast dropped the short steps, so `W.navRamps` lays a ramp there.
- `W.climbCap` 1.4 (floors exempt); wall display cases are solid to the top of the glass.
- `houndreach.mjs`: 2 unreachable spots before, 0 of 279 after. All 48 interactables reachable.

## Ashfall Depot second pass in Blender (branch `depot-remake`, from `terminal-remake`, 2026-12-06, not merged)
- 31 models from `tools/blender/build_depot_kit.py` (ours, existing CC0 textures): sliding freight doors, brick window
  sheds (solid), wall piers and dressed bays, the Furnace Heart frame, a derelict tank engine, handcar, signals, telegraph
  line, lantern posts, coal, sleepers, rails, barrels, crates, ore tubs, winches, sluices, pit props, forge, ingots, rubble.
  Gun racks, ammo lockers, breaker, trap panel and coil posts now use the Terminal kit's models.
- Lantern glow is two draws, no real lights. Lamp beams fade at their edges (all maps).
- `W.climbCap` 1.4 here too. `houndreach.mjs`: 16 unreachable spots before, 0 of 271 after. All 49 interactables reachable.

## Terminal third pass: hound fix, Siren fix, more detail (branch `terminal-remake`, 2026-12-06, not merged)
- **Hounds:** sight passes chain-link, so they charged straight into fences. They now check for a walkable line
  (`World.walkBlocked`), path to the ground on the player's side of a fence (`standGoal`), hop free when wedged, and reach
  a player on a ledge. Bites and zombie swipes no longer start through fences. Shared code, so all 4 maps get it.
- On The Terminal, tops above 1.4 m can't be climbed (`W.climbCap`): no perches out of reach.
- `scripts/houndreach.mjs`: failed at 174 of 277 sampled spots before, 0 of 258 after.
- **Salvage Crate** skips Siren Cans while the player holds any (0 in 5000 rolls; about 1 in 13 before).
- Painted and galvanised steel walls used diamond tread plate; now plain sheet. Chain-link texture filtered better.
- 15 new Blender models (stacker and crane fittings, litter, weeds, luggage, shrouded bodies, gas cages, hydrants, signs...).
  Small clutter draws only within about 34 m and casts no shadows. Container names, codes and rust are painted in the
  shader; ground decals are one draw.
- Savings: unlit point lights skip the material maths (all maps), far cranes, masts and stackers merged, perk machines
  cast shadows only within 30 m. Frame cost at 4 fixed views, 3 runs each, compressed: 26.7 -> 25.3 ms.
  Round 1 -> 2 on all 4 maps, down/clip tests pass, all 50 interactables reachable.

## Terminal second pass in Blender + compressed-model fix (branch `terminal-remake`, 2026-12-06, not merged)
- 30 models from `tools/blender/build_terminal_kit.py` (ours, existing CC0 textures) replace the code-built boxes on The
  Terminal: chain-link fence with barbed wire, sliding yard gates (they roll open instead of sinking), torn-steel zombie
  windows with loose planks, weapon racks, ammo lockers, checkpoint, gatehouse, jersey barriers, pier barricade, main
  breaker, trap panels, coil posts, reactor frame. New yard dressing with colliders: light towers, pallets, tarped cargo,
  dumpsters, lashing bins, cable reels, tyres, cones, drains. Two point lights in the spawn lot.
- Kit pieces merge to one mesh per material and map band (`kitAdd`/`kitFlush` in `src/maps/terminal.js`).
- **Bug found:** `compress_assets.mjs` merged materials that differed only by name and dropped UVs, so 69 of the 109
  models compared on the live site lost materials or UVs (flat containers, crane, museum, lighthouse...). Fixed with `keepUniqueNames`,
  `keepAttributes`, `keepLeaves`; all 137 models now survive.
- Terminal fps, 3 runs: live 60.7 (textures missing), same map with its textures 51.7 (uncompressed), this branch 51.0.
  Round 1 -> 2 on all 4 maps; down/clip tests pass; all 50 interactables reachable.

## Upgrade 3 of 3: Effekseer particle effects (merged to master and live, 2026-12-06)
- EffekseerForWebGL 1.80.8 (MIT) in `public/effekseer/`, loaded lazily at the first run (`src/effects.js`); if it fails
  to load, the game's own effects carry on alone. It shares three.js's WebGL context and draws into the composer's scene
  buffer (an `EffekseerPass` after the world, before the gun), so the effects bloom and walls hide them; on medium/low
  it draws straight to the canvas.
- Three of Effekseer's free sample effects (CC0, exported to .efk with the 1.80.8 editor; credited in
  `public/CREDITS.txt`), layered on the existing code-built effects: a dust shockwave on every explosion ("SonicBoom",
  scaled to the blast radius), a lightning bolt on Arc Caster bursts ("MagicThunder"), and a spark cloud around power-up
  drops while they lie there ("electric_dust"). Scales were tuned against screenshots so an explosion doesn't white out
  the screen (brightness of the frame: game effect alone 81, with Effekseer 93).
- Cost: the first try cost 15-40 fps even with nothing playing (the runtime's per-frame GL state read-back). Fixed: state
  restore off (three's `resetState()` already covers it), and no update or draw while no effect is live. Now idle cost 0;
  with an explosion every half second, 2-5 fps.
- fps (same method, 3 runs): 53.0 / 66.3 / 73.3 / 60.0 (upgrade 2: 52.3 / 67.3 / 69.3 / 59.0). Round 1 -> 2 on all
  4 maps: no errors.

## Upgrade 2 of 3: Recast nav mesh, built in a worker (merged to master and live, 2026-12-06)
- Enemy pathing from `recast-test` (corner-to-corner Recast paths, the 1 m grid flow field as the fallback), with its
  merge blocker fixed: the nav mesh is now built in a module worker (`src/navworker.js`) and imported on the main
  thread (`src/navmesh.js`), so a rebuild (the first one, every gate opening) never stalls a frame; the previous mesh
  steers until the new one lands. The Recast code is a lazy chunk loaded at the first run, off the title load.
  `vite.config.js`: `worker.format: 'es'` (module workers can't use the default iife format).
- Test (scratchpad `pathtest.mjs`, shipping-style build): opening every gate one by one, the worst frame in the half
  second after each was 14 / 6.8 / 2.7 / 4.1 ms with Recast (Terminal, Depot, Museum, Saltmarrow) against the old
  branch's 230-370 ms hitch; worker builds 0.2-0.7 s, main-thread import 1-12 ms. Twelve walking zombies spawned
  25-50 m away chasing a still player for 75 s: arrived 11/12, 12/12, 12/12, 12/12 (grid: the same), median arrival
  25 / 26 / 22 / 24 s against the grid's 27 / 26 / 27.5 / 30 s.
- fps (same method as upgrade 1, 3 runs): 52.3 / 67.3 / 69.3 / 59.0, unchanged from upgrade 1 (53.7 / 67.0 / 69.3 / 60.0).
  Round 1 -> 2 on all 4 maps: no errors.
- Licence notices for postprocessing (zlib), recast-navigation-js (MIT) and Recast/Detour (zlib) added to
  `public/THIRD_PARTY_LICENSES.txt`.

## Upgrade 1 of 3: pmndrs postprocessing (branch `upgrade` from `deps-test`, 2026-12-06, not merged)
Manny: "Use those repos to upgrade the game" (one at a time, round test and fps after each, drop what costs too much).
- High quality's post chain is now pmndrs `postprocessing`: world, then the gun over a cleared depth, one effect pass
  for bloom (mipmap blur) and ACES tone mapping, one for SMAA anti-aliasing and the film grade (`GradeEffect`, the old
  GRADE shader, graded in sRGB values as before). The three.js chain ran bloom, output and grade as separate passes
  and had no anti-aliasing at all (the composer skips the canvas MSAA).
- Look kept: bloom tuned (intensity 1.9, radius 0.88, threshold 0.85) until the same views matched the old build's
  brightness (Terminal 68.9 -> 68.2, Museum 56.6 -> 54.9, Saltmarrow 65.7 -> 65.2 mean luma).
- fps (shipping-style build, vsync and frame cap off, resolution pinned, 3 alternating runs each, median):
  old chain 52.0 / 61.7 / 66.7 / 54.0, new without SMAA 54.7 / 71.0 / 71.0 / 57.0, new with SMAA 53.7 / 67.0 /
  69.3 / 60.0 (Terminal, Depot, Museum, Saltmarrow). SMAA kept: faster than the old chain on every map.
- Round 1 -> 2 on all 4 maps: no errors.

## Installs for the upgrade: postprocessing, recast-navigation, Effekseer (branch `deps-test`, 2026-12-06, not merged)
Manny: "Yes, install all three" (official sources only, check licences, confirm build and load, nothing live).
- npm on this branch: `postprocessing` 6.39.6 (pmndrs, Zlib; supports three 0.168-0.187, we use 0.170),
  `recast-navigation` 0.44.0 and `@recast-navigation/three` 0.44.0 (isaac-mason, MIT; Recast/Detour inside is zlib).
  `@types/three` came in as a peer of the Recast three helper (types only). Electron's binary survived the install.
- Effekseer 1.80.8 from the official GitHub release, outside the repo at `~/tools/effekseer/1.80.8` (`editor/`,
  `webgl/`, `SOURCE.txt` with the hashes). Both zips match GitHub's recorded SHA-256 (the editor also matches the
  release's SHA256SUMS). MIT; the editor bundles Ms-PL/MIT libraries (tool only, what we make with it is ours); its
  sample effects are CC0 with a credit asked.
- Checks: the editor opens ("Effekseer Version 1.80.8 [NewFile]") and was closed again; the WebGL runtime loads its
  wasm in Chrome and plays the demo laser (no errors besides the test page's missing favicon); postprocessing loads with
  EffectComposer, RenderPass, EffectPass, Bloom, SMAA and ToneMapping; Recast builds a nav mesh and finds a path.
  Game: `vite build` passes, round 1 -> 2 on Saltmarrow and Terminal with no errors. Nothing imports the packages yet,
  so the shipped bundle is unchanged. Rows added to LICENSES.md; the shipped notices go in when the code uses them.

## Stuck at 0 health, zombies in the camera (master, 2026-12-06)
Manny, from a photo of the live game ("Glitched"): round 7 on Saltmarrow, "Restore main power in Ice House", health 0,
armor broken, the whole screen red, zombies (a hound, a striped prisoner, a diver) crowding into and through the camera.
- Cause of the stuck player, reproduced on master: every hit on the player ran its feedback (sound, HUD, screen shake,
  controller rumble) before the "health gone" check. `Input.rumble` called `vibrationActuator.playEffect`, which some
  browsers do not have (Firefox has `pulse`), so with such a controller plugged in every hit threw. A hit that broke the
  armor threw before health was touched (the player could not be hurt); a hit on broken armor took the health below
  zero and threw before the check (standing at 0, never down, never dead).
- Fix (`src/game.js`, `src/input.js`): health and armor change first; the feedback runs inside a try, so it can never
  skip going down; going down is one method, `_playerDown` (Second Wind, co-op down, FFA respawn or game over); a
  per-frame safety net sends anyone standing at 0 health there; a NaN hit counts as 0 health; rumble uses whichever
  API the browser has and never throws.
- Zombies in the camera, reproduced on master: crowding zombies shoved the front rank through the player. With 20 on an
  invulnerable player, a zombie mesh came within 20 cm of the eye in 383 of 750 samples, the closest 6 mm. Fix
  (`Game._keepOffCamera`, after the bots move): every enemy on the player's level is held a body-width out (crawlers
  further, they lie stretched toward you), and any hit sphere that still comes within 0.32 m of the eye (padded for hands
  and for a bloater's stretched belly) pushes its owner back, then wall collision. Attack reach is unchanged (zombies
  strike from 1.3-1.6 m, hounds from 1.75-2 m).
- New test `scripts/downtest.mjs` (`node scripts/downtest.mjs [port] [variants]`, needs a running server): Saltmarrow,
  round 7, Ice House. `pad` (Firefox-style controller), `plain`, `secondwind` and `stuck` (health zeroed outside the hit
  code) must end in game over with no frame spent standing at 0 health; `clip` and `cliphounds` must keep every enemy
  vertex at least 0.15 m from the eye. On master `pad` threw on every hit and never died, and `clip` reached 6 mm.
  On the fix: all pass; closest zombie 0.18-0.25 m over five runs, hounds 0.77 m.
- Full round 1 -> 2 on all 4 maps: no errors.
- Shipping build: `vite build`, with the compressed models, `compressed.json` and the Basis decoder taken from the
  2026-12-05 `build:ship` (no model changed; the compressor writes nothing else). On it: downtest all pass, a round on
  all 4 maps with no errors, median fps 61 / 62 / 63 / 60 (Terminal, Depot, Museum, Saltmarrow).
- **Deployed 2026-12-06** to beacon-of-the-dead.vercel.app (deployment dpl_43RcxAWbBwfbNpiHqj1kGNxVcmWF; the merge
  above went out in the same deploy). Live page checked: serves the new bundle, downtest `pad`, `plain`, `clip` pass
  against it, and a round on all 4 maps with no errors. Rollback: the previous live deployment is
  dpl_CvfFEqc3rteBns3HPJXGeNS1eoq8 (`vercel rollback` to it or promote it in the dashboard); in git, tag
  `pre-merge-2026-12-05`.

## Map edge check, Ashfall Depot (master, 2026-12-05)
Manny: from a photo of round 1 ("Restore main power in Sawmill"), a long alley between a tall pinkish wall and a brick
building with open sky past the building's edge; find every spot where a player can walk or see out of the map, seal
them, and add a test that walks the edge.
- New `scripts/edges.mjs` (`node scripts/edges.mjs [port] [maps] [shotsDir]`, needs a running server). With every gate
  open it (1) sprints and jumps the player into the boundary from a point every 2 m, head-on and at 50 degrees either
  way, at 60 fps and at the game's largest frame step (0.05 s), and fails if the player's centre passes the inner face
  of the boundary or stands higher than 3.3 m by the edge; (2) renders eye-level views outward from two rings along
  the edge and 4 ways from a 3 m grid over the whole map, with every surface beyond the boundary and the sky painted
  magenta and the back faces of one-sided scenery cyan, and fails on magenta below the horizon (seeing out) or a view
  mostly cyan (standing inside a model, where the game shows the outside through it). A leaking sightline is cast
  against the collision boxes to say where the gap is. Inner faces and the cliff on the north side are in `AREA`.
- The test was proven to catch both faults: with the boundary's brick wall hidden it fails 1,438 of 1,690 views; a
  camera put inside the ticket hall fails all 4 views.
- Result on Depot (dev server and the shipping build): 1,404 walks, none got out; 8,066 views, none saw out or through
  a model. Nothing needed sealing. The boundary is closed in collision (2 m walls, the 12 m cliff box, and the position
  clamp at the bounds) and in sight (the 5.2 m brick wall, the cliff rock); the highest thing a player can climb is
  1.9 m, so even a jump keeps the eyes below the wall top. The outside buildings stand 5 m or more beyond the wall.
- The alley in the photo is most likely the pocket behind the station's ticket hall (between the pinkish zone wall at
  z -20 and the hall, x -18..-2), or the alley between the east wall and the smelter: both are closed inside the map.
- Seen on the way, not edge faults: a few log ends in the sawmill and the backs of the rail buffer stops are one-sided
  (you can see through them up close).

## Merged into master (2026-12-05)
- Merged into master: `fix-loading`, `weapons-detail`, `weapons-pro`, `ktx2-test`, `props-test`; `recast-test` left
  out. Rollback tag `pre-merge-2026-12-05` (4f23a90). Conflicts only in CHANGELOG.md and HANDOFF.md (both sides kept);
  no game code conflicts.
- `npm run build:ship`: 21 min (109 models, 125 MB -> 62 MB, none skipped).
- Checks on the shipping build, one window at a time: all 4 maps load to the title with no console errors, 27.9-31.3 s
  on this setup (the live build: Depot 28.0 s, Museum 27.8 s on the same setup); round 1 to 2 played on all 4 maps,
  no errors; median fps Terminal 21, Depot 24, Museum 16, Saltmarrow 27 against the live build's 22, 25, 15, 18 (the
  laptop was slow for both builds).
- Deployed 2026-12-06 together with the 0-health fix (master e62e7b4): see the deploy note at the top.

## Loading screen: clear message when 3D is off, map count (branch `fix-loading`, not merged, 2026-12-05)
- Without WebGL 2 (graphics acceleration off, a blocked driver) the renderer threw before the boot error handler, so
  the bar sat at 0% forever. `main.js` now checks for WebGL 2 first and also catches renderer and boot failures; the
  loading screen swaps the bar for a panel ("3D GRAPHICS ARE OFF", three steps to fix it, TRY AGAIN, focused) or, for
  any other start-up error, "THE GAME COULDN'T START" with the error text.
- The caption counter said "01 / 08 · LOCATION" (it counted the 8 slides); it now numbers the 4 maps (Depot = 02 / 04).
- Tested (one window, dev server): normal load to title, no errors; `--disable-3d-apis` and a renderer that fails after
  the check both show the panel at 1920x1080 and 390x844; `--disable-gpu` still loads (software 3D), no false alarm.
## Pro-made weapon models (branch `weapons-pro` from `weapons-detail`, not merged, not deployed)
Manny: replace the 9 Blender-rebuilt weapons with free, pro-made models whose licence allows a sold game (CC0 or
CC-BY only); keep the Blender one where no good free model exists; CREDITS file; fit, test in a real round, note fps.
### Step 1: fitting tool, loader, Siren Can
- New `tools/blender/fit_pro_weapons.py`: imports a downloaded model, turns and scales it into the game frame, makes
  the moving parts named nodes, removes unused bits, names materials for the upgrade camo, resizes textures, writes
  muzzle / sight / eject points and the aim distance into the GLB. The old Blender GLB is kept in
  `tools/blender/weapons_blender_backup/`.
- `src/weapons.js`: pro models keep their own textures (no baked map), carry their own attach points and aim distance;
  a pro Hornet is a whole gun.
- Siren Can: the can is Poly Haven's scanned "Can Rusted" (CC0); the horn, key, tape and caged lamp are kept.
- `CREDITS.md` and `public/CREDITS.txt` (ships with the game) list each model, author, source and licence.
- Real round (harbour, Blender weapons + new can): no errors, 43.3 fps; the can thrown, lamp blinks.
### Step 2: finished with the Siren Can only
- Manny: skip Sketchfab (no account token), keep the Blender rocket launcher, Hailstorm .50, Hornet, knife and grenade.
  Arc Caster, Tidecaller and Spudbuster were already staying Blender (no clean-licence match). So the Siren Can's can
  is the only third-party model; CREDITS.md, public/CREDITS.txt, LICENSES.md and docs/credits/weapons.md say so.
- Real round again on this commit (harbour, rockets, .50, Tidecaller, Arc Caster, Hornet, Spudbuster fired, grenade and
  Siren Can thrown, lamp blinks, 7,985-triangle can): no page errors, 51.3 fps against the 43.3 baseline (run-to-run
  noise; the can is no heavier than the old one).
- Preview page beacon-weapons.vercel.app: new "Siren Can update" section, old Blender can vs scanned can.

## Weapons rebuild in Blender (branch `weapons-detail`, not merged, not deployed)
Manny: rebuild the 9 weapons that were never modelled "with real detail, textures and wear", then before/after renders.
Branch only; before/after pictures on the preview page beacon-weapons.vercel.app (not the game).
- New `tools/blender/model_weapons.py`: each weapon modelled in Blender in the game frame, materials named by the game's
  material keys, animated parts kept as named nodes (mag, warhead, core, glow, spud, lamp). `upgrade_guns.py` then bakes
  AO, edge wear, a chipped-paint mask (maps alpha: painted parts chip to bare metal in the shader), detail normals.
- Rocket launcher, Hailstorm .50, Tidecaller, Arc Caster (first commit); Hornet add-ons (extended mag, ported comp,
  selector, on the modelled sidearm), Spudbuster, Siren Can (crate shows three, the thrown can is the same model and
  still blinks), knife (same layout, so the melee swing lines up), grenade (viewmodel and thrown).
- Small items (knife, grenade, Hornet parts) use 1K maps instead of 2K to save video memory.
- `upgrade_guns.py` now saves maps with the Standard view transform. Blender's default (AgX) had shifted saved values
  slightly; the 8 guns modelled earlier were baked with AgX and could be rebaked (not done).
- Test, real round on the harbour (player shielded): every rebuilt gun fired at live zombies (rockets, potatoes, ray
  bolts, hitscan), grenade and Siren Can thrown (lamp blinks), knife swung; no page errors, 48 fps.
## KTX2 textures in the shipping build (branch `ktx2-test`, not merged, 2026-12-05)
- `build:ship` passes `--ktx2`: colour and data maps in the GLBs become KTX2 ETC1S (normal maps stay WebP).
- Measured against the live build (same code bundles, one window, 1920x1080, high quality, dynamic resolution off):
  GPU memory in play (Windows GPU counters) Terminal 955 -> 780 MB, Depot 915 -> 775, Museum 1002 -> 824,
  Saltmarrow 1036 -> 829; texture estimate 240-350 -> 166-237 MB. fps 30.4/33.9/21.4/35.5 -> 29.5/33.0/19.8/36.0 (noise).
  Load to title, median of 3: 7.3/7.1/6.3/6.7 s -> 6.5/6.9/6.4/6.9 s; at 25 Mbps about 17 s both. Models 74.9 -> 72.5 MB,
  but each map downloads ~0.5 MB more (the Basis transcoder).
- 28 close-ups (6 props + an overview per map) and 4 guns in hand compared at 1:1 and 2x: no visible ETC1S blocking.
- Costs: `build:ship` takes about 2 hours with KTX2 (Basis encoding). One run lost its browser window once on Saltmarrow;
  three more runs there were clean.

## Ultra-detail pass, spectate, controller settings (branch `characters`, merged into master and deployed 2026-12-03)
- Deployed at Manny's word after the Scout Android build: fast-forward of `characters` (de2c18b) into `master`, shipping
  build (`npm run build:ship`, assets 118 MB -> 62 MB) deployed to beacon-of-the-dead.vercel.app from `~/beacon-deploy`.
  Rollback: `git reset --hard pre-characters-merge-2` (tag on the old master, e2178c5), then rebuild and redeploy.
- Release check on the shipping build (one window, co-op with stand-ins covering all five survivors): all loaded, no
  errors; two runs gave 32.7/49.8 and 48.4/38.5 fps (the slow round swaps between runs: warm-up noise). Live link:
  all loaded, no errors, 39 fps.
## Dock props on The Terminal (branch `props-test`, 2026-12-03, not deployed)
- Forma-modelled dock crate and mooring bollard, Poly Haven CC0 textures baked to one atlas each (`tools/props/texture_props.py`).
  Bollard re-baked at 1024: 6.0 MB -> 1.7 MB, same look.
- Placed by `terminalDockProps` (terminal.js): 4 bollards along the Pier 9 railing (post-only colliders, clear of the lamps
  and barriers), crates at the pier head and against the quay wall. Shipping build: no errors, 2-3 fps on the pier.

## Ultra-detail pass, spectate, controller settings (branch `characters`, 2026-12-03, not deployed)
Manny: "super high ultra detail on everything", the spectate screen glitchy, controller sensitivity settings.
### Step 24: Forma tried against Blender on one prop (nothing from it ships)
- Manny asked for Forma (github.com/wrong-nebula/forma, a code-to-3D modelling CLI) to be installed and tried: give it a
  picture, get a model back. Installed outside the repo at `~/tools/forma` at the reviewed commit 06d7898 (v0.4.3, no
  install scripts, the WebAssembly engine imports nothing from the host); no keys or sign-in. GPL tool, run as a
  separate program, nothing copied into the game (LICENSES.md).
- Test: the navigation buoy, modelled twice from the same reference picture (a render of the Poly Haven CC0 scan already in
  the game), once as Forma code and once as a Blender script on kitlib, one correction pass each, rendered in one studio
  setup next to the scan.
- Forma: shape right after one pass, watertight, 8.6k tris, builds in 0.15 s, but flat colours only (no textures, wear or
  grime), so it would need texturing in Blender anyway. Blender: angle-iron legs, flat braces, plate seams, bolts, a
  chain, waterline fouling and worn paint baked to 1K, 24.3k tris, 229 s. Blender is the better fit for game assets;
  Forma is a fast block-out tool for simple clean shapes. The in-game buoy stays the scan (1.2k tris).
### Step 23: survivors: eyes, baked-normal repair, Mara's brows (5d552a2)
- Eye pass for all five (`eye_tone`): ivory sclera instead of grey-white, richer iris.
- The normal bake repairs texels that point into the surface or are near zero length before saving (the cause of the
  step 20 black screen). Near-zero texels Hank 100, Fenwick 581, Tully 354 to 0; inward texels from 119k-253k to
  367-1557 (WebP noise). The shader guard stays as a backstop.
- Mara's brows combed into finer, lighter strokes (direction jitter halved, longer strands) instead of a heavy dark strip.
- All five rebuilt and checked in game on High: no errors, no black frames in 96 frames after turns.
### Step 22: recheck of earlier Blender work
- In game on High, two sides each: the zombies (pinned in their rest pose), Salvage Crate, Reforge Press and all eight
  perk machines. No defects found, nothing rebuilt.
### Step 21: the hounds in extreme detail (a5b0be4)
- `make_hounds_hq.py` bakes at 2048 (was 1024) and adds strand fur cards along the spine, neck and flanks (13.8k and
  15.6k tris, skinned with the body, alpha-tested in game), sculpted skin creases and scars, and WEBP colour and normal maps.
- Drool thinned to fine strands. The fangs are tapered to a point and hooked back, ivory with dirty roots: the first
  2K build's fangs were one even capsule each and read as bent copper pipes in the close-up render.
- In game: 35.8k body tris per hound (was 23.4k). Ten hounds loose, Blender idle: 48.4 fps against 48.1 for the old
  hounds, so the extra detail costs nothing measurable. Old outputs kept in `tools/blender/hound_backup_v2/`.
### Step 20: black screen near the rebuilt scientist on High quality fixed
- Found in the in-game check of today's rebuild: on High, close to Doc Halloran, the whole frame went black (side-on every
  frame, facing the camera in flickers). Cause: his new normal bake has texels pointing into the surface at seams;
  texture filtering between two opposite texels averages to a zero vector, three.js normalizes it to NaN, and the
  bloom blur spreads one NaN pixel over the screen. Medium and Low (no bloom) were fine; hiding the normal map fixed it.
- `matnorm.js` patches three's normal-map shader chunk on import: a zero vector keeps the surface normal. Every
  material gets the guard. Checked: 24 frames after turns and all six shots normal.
- The live build's scientist (deployed 2026-12-02) does not black out with the old shader: this came in with today's bake.
- The survivor bake now repairs such texels (z at least 0.2, renormalized) before saving the normal map.

### Step 19: every gun gets a 2K detail normal map
- `upgrade_guns.py` now bakes a tangent-space detail normal map per gun on its atlas UVs, from procedural bump per
  material: fine scratches in patches, machining marks and corrosion pits on steel, scuffs on brass, stippling, grain
  and scuffs on polymer. All eight guns at 2048 (the small guns were 1K). The game loads `<gun>_nrm.webp` next to the
  baked AO/roughness/metal map and puts it on that gun's own material copies (y flipped for glTF-style UVs, strength 1.8).
  Camo still replaces the whole material, as before. High quality only (eight 2K maps are ~180 MB of video memory);
  medium and low keep the shared tiling detail normals.
- In game (all eight equipped): no errors; the maps break up the flat glare on slides and receivers and show wear on the
  rifle receivers. Previous GLBs and maps kept in `tools/blender/guns_backup_v1/` (not committed).
### Step 18: revive smoothed again (Manny, after playing step 6: "make the animations a little smoother for the revive")
- The hauled body jumped from propped-on-an-arm to the haul pose in one frame when the revive started (a joint moved
  78 cm in one frame). The revive pose now blends in over the downed pose across the first 0.3 s: 4 mm.
- It also snapped round to face the reviver; it now turns to them, and back afterwards, eased.
- The limp arms set the forearms and hands on every axis, so they no longer jump when the base pose switches at 0.35 s.
- The slapped player's own view: the 10 Hz pitch buzz on each slap is gone (a single dip that eases back), the head-turn
  is softer (0.42 to 0.3 rad) and the shake lighter (0.45 to 0.3). View angular acceleration over the sequence: mean 35
  to 20 rad/s^2, 95th percentile 214 to 87, peak 333 to 212. The reviver's motion is unchanged (peak 587 m/s^2).
### Step 17: the five survivors re-baked in ultra detail
- Shared skin layer (`skin_micro` in `make_hank_mh.py`): Voronoi pores, blotch and sallow tints kept off the hair, an
  oily T-zone (lower roughness), and forehead lines and crow's feet scaled by age (Tully 0.15, Mara 0.35, Hank 0.5,
  Doc Halloran 0.95, Fenwick 1.0). Bump strength 0.35 at 0.6 mm.
- Cloth folds (`cloth_folds`): bump rings at elbows and knees on every clothing material.
- Strand-card eyebrows for all five (`hairlib.brow_cards`), laid on the skin, flat arch, feathered roots. Mara's use the
  lighter strand colours (her first pass read near black in game). Scalp and beard cards as before.
- Hair cards: feathered root edge (no sawtooth hairline), specular tinted by the strand colour (no white rim).
- Bakes at 2048. In game: Hank 39.9k tris, Mara 41.6k, Fenwick 41.1k, Tully 42.0k, Doc Halloran 45.0k; no errors.
- GLB export goes to a temp file then `os.replace`, with retries (Windows Errno 22 when the game had the file open).
### Step 16: controller sensitivity settings (dcaf6de)
- Settings rows: stick look X and Y, aiming multiplier, deadzone, invert Y. Mouse sensitivity no longer changes stick
  speed. Defaults keep the old stick speed.
### Step 15: spectate camera steadied (3d5b42d)
- The downed player's view of a teammate is eased (eye height, yaw, pitch), the camera pulls in fast at walls and
  eases back out slowly, and the remote position is dead-reckoned between network packets. Measured shake: camera
  acceleration mean 317 to 22 m/s^2, view angular acceleration 45 to 5 rad/s^2. The HUD hides vitals and the weapon box
  while spectating. Revive unchanged (rechecked).

## Co-op survivors and the pick-up-and-slap revive (branch `characters`, merged into master 2026-12-02)
- Merged on Manny's word ("add everything so far that you've upgraded, and put it onto the Vercel link"): fast-forward of
  `characters` into `master`, deployed to beacon-of-the-dead.vercel.app. Rollback: `git reset --hard pre-characters-merge`
  (tag on the old master, 579133b), then rebuild and redeploy.
- Release check on the shipping build (`npm run build:ship`, one window): co-op with stand-ins picking every survivor
  (Hank, Mara, the scientist; then Fenwick, Tully): all models loaded, no errors, 48 and 51 fps.
### Step 14: the scientist's game hair and coat fixed (2026-12-02, same check)
- His game hair (the remeshed hair volume) looked like crumpled paper, with a blocky smear by his left cheek, and spread over his
  cheeks; the lengthened coat flared out behind like a tutu (6 mm per row over 22 rows). Fixes in `make_scientist.py`:
  - the volume is remeshed coarser and smoothed harder (voxel 11 mm, 20 passes) and slimmed beside the face;
  - `game_mesh` (make_hank_mh.py) takes optional `more_detail` and `more_fine`, so the mane keeps triangles (the 12 mm bake
    rays reach it: no facets) and gets the face's texel boost; and `angle` for the unwrap (charlib `unwrap(..., angle)`),
    78 degrees for him, as the mane and tatters split into specks at 62. Other survivors are unchanged (defaults);
  - the coat hangs nearly straight (`flare=0.0015`) with shorter tatters (`ragged=0.6`).
- `--game 1` with `--stage look` previews the game's hair. `public/models/characters/survivor_4.glb`: 45.0k triangles,
  5.8 MB. In game (animtest, slot 4): every pose fine, no errors.

### Step 13: Hank weathered to match the others (2026-12-02, Manny: check the other Blender work and upgrade where warranted)
- Next to the rebuilt three, Hank looked brand new. `make_hank_mh.py`: the overalls get denim faded at the knees, grime,
  grease smears (glossier) and mud up the cuffs, and the reflective tape is dulled; the helmet (`hat_mat`) gets dirt and
  faint scuffs and scratches through the gloss; the boots get dried mud at the welt. Shader-only: the mesh is unchanged.
- `public/models/characters/survivor_0.glb` rebaked: 39.9k triangles, 3.9 MB. In game (animtest, slot 0): fine, no errors.

### Step 12: Tully rebuilt on the MakeHuman body (2026-12-02, same request)
- `tools/blender/make_tully_mh.py` (~2.5 min full, ~15 s `--stage look`; `--game 1` hides the strands to preview the game's
  hair). A young man (1.79 m) with a tanned, wind-burnt face, stubble, blue-green eyes and short dark-brown hair: strands at
  the sides and back for close renders, painted on the scalp under one hairline for the game.
- A cream Aran sweater (the long-sleeved casualsuit03 shirt, thickened) with rope cables laid out by its own `knit` UVs in
  metres (round the body and round each arm, seams at the back and under the arms), ribbed crew neck and rolled cuffs.
- Green rubber chest waders (the work suit's bib overalls), kept over the sweater, with braces and buckles, mud and dried
  spray low down, running into green rubber boots with dark soles. An olive waxed-canvas bucket hat fitted by rays round
  the skull (crown, flat top, sloped brim, band, stitch rings).
- `public/models/characters/survivor_3.glb`: 42.0k triangles, 4.4 MB. In game (animtest, slot 3): every pose fine, no errors.
  Before/after sheets: `tools/blender/survivors/compare/tully_before_after_{body,back,face,face34}.jpg` (old | high | game).

### Step 11: Old Fenwick rebuilt on the MakeHuman body (2026-12-02, same request)
- `tools/blender/make_fenwick_mh.py` (~3 min full, ~25 s `--stage look`; `--game 1` previews the game's hair). Still half man,
  half swamp: an old MakeHuman body with grey-green, algae-mottled skin and barnacles at his temple, yellowed eyes, white brows.
- A big matted white beard (380 locks, ~7,000 strands) going green and muddy toward the tips, with weed through it, over a
  dense volume that is also the game's beard. White hair hangs from under a knitted red watch cap (ribbed, rotted brown and
  green, rolled cuff, weed hanging from it, a reed with a cattail stuck through it); the game gets separate hair locks there.
- A navy pea coat to mid-thigh (`lengthen_coat` now takes `ragged` as a strength; his hem is torn short) with brass buttons
  gone green, one lost; moss on the shoulders; barnacles on the left shoulder and right sleeve; soaked dark below a tide line
  with mud and green silt; a dull shirt; trousers caked in dried silt, tucked into muddy boots.
- `public/models/characters/survivor_2.glb`: 41.1k triangles, 4.9 MB. In game (animtest, slot 2): every pose fine, no errors.
  Before/after sheets: `tools/blender/survivors/compare/fenwick_before_after_{body,back,face,face34}.jpg` (old | high | game).
- Tried and dropped: rot holes cut in the cap and moss tufts cut from the coat (both cut along quads and showed stair-step
  edges); a remeshed volume for the under-cap hair (merged into one plank).

### Step 10: Mara rebuilt on the MakeHuman body (2026-12-02, Manny: upgrade all four bodies, "extremely detailed")
- `tools/blender/make_mara_mh.py` (~4 min full, ~25 s `--stage look`), using Hank's pipeline and the scientist's garment
  helpers: the CC0 MakeHuman body morphed young female (`mhlib.morph(..., sex='female')`, female macro targets added),
  shoulders brought in from Hank's docker build, green eyes, lashes, freckles and wind-reddened cheeks.
- She wears casualsuit05's jacket grown into a teal oilskin coat to below the knee (`lengthen_coat` now takes length, flare and
  a plain hem), with a double row of brass buttons, a leather belt with a brass buckle, a cream undershirt, charcoal trousers
  tucked into laced brown boots with brass eyelets, and a red knit scarf: two soft rolls round the neck (kept clear of the coat
  collar, raised at the back) and two fringed tails that hang straight off her chest.
- Hair: ~5,200 strands combed back along the head into a bun wound as a twisted rope coil (~700 strands) over a domed core.
  The game shows the same hair painted on the scalp, streaked along each strand's path to the bun, plus the coil-textured
  bun core (a separate hair shell fought the scalp in the bake and was dropped).
- `public/models/characters/survivor_1.glb`: 41.6k triangles, 4.5 MB. In game (animtest, slot 1): every pose fine, no errors.
  Before/after sheets: `tools/blender/survivors/compare/mara_before_after_{body,back,face,face34}.jpg` (old | new high | new game).

### Step 9: a new survivor, the mad scientist (2026-12-02, Manny: "make a remake of him in Blender ... to add to the game")
- Built from Manny's reference on the CC0 MakeHuman body (`tools/blender/make_scientist.py`): an old, lean man with wild grey-white
  frizzy hair, brass goggles with green lenses on his forehead, a cord necklace, a filthy open lab coat to below the knee (ragged
  strip hem, burn holes, stitched brown shoulder patch, green slime), dark olive shirt, patched olive cargo trousers tucked into
  bandage-wrapped boots, two belts with five glowing vials and three pouches, and long green rubber gloves. Exported as
  `public/models/characters/survivor_4.glb` (42k triangles); his vials glow in game.
- Co-op lobby: a new **Survivor** list (saved with your settings). "By slot" keeps today's mapping (slot 0-3 -> Hank, Mara,
  Old Fenwick, Tully); picking a name, including the new "Doc Halloran" (placeholder name), dresses you as them for everyone.
  The lobby roster shows who each player is wearing. Older clients that send no pick get their slot's survivor.

### Step 8: Hank rebuilt on a real human body (2026-12-02, Manny: "make it ultra realistic", "high quality")
- New `tools/blender/make_hank_mh.py` + `mhlib.py`: the CC0 MakeHuman body (sculpted face, hands, anatomy) and MakeHuman's CC0
  clothes, eyes and brows fitted to it, warped onto the game's joints, baked to 2048 maps, 39.9k triangles (old Hank 36k).
- Hank now wears navy bib overalls over a hi-vis amber shirt with reflective tape, leather work gloves, rubber boots and his
  hard hat; real skin texture with stubble and a buzz cut; brown eyes.
- Checked in game (walk, run, crouch, aim, downed, revive): hands stay on the rifle, revive motion numbers unchanged
  (peak 587 m/s², at the slap swing reversals), no console errors.
### Step 7: teammates hold their rifles and walk like people (2026-12-02)
- Frame-by-frame review of a teammate's poses (idle, walk, run, crouch, aim, downed; side and front) found the hands floating beside the rifle in every pose, and the rifle hanging in the air at 45° above a downed teammate. Both hands are now placed on the rifle by IK (`remote.js` `gripGun`): trigger hand on the pistol grip, the other under the handguard, following recoil. Downed, the rifle is levelled and held one-handed while the other arm props them up.
- New walk and run for teammates (`gait`; the NPCs keep the shared one): the knee folds through each swing and straightens to plant, the planted foot stays flat, the pelvis turns with the stride and the shoulders against it, and a run leans in with a longer, higher stride and sinks a little at each footfall.
- Checked in one test window; the revive is unchanged (same smoothness numbers), no console errors.

### Step 6: a smoother, more physical revive (2026-12-02, Manny: "animations that feel smooth, especially reviving and slapping")
- **Hands on real points.** The reviver's arms are now placed by two-bone IK (`remote.js` `solveArm`) on the other player's body: both fists in the collar while squatting and hauling, then the left hand sweeps across in front of the face and lands on the cheek on each slap. Before, the arms were fixed angles that waved at arm's length and never touched. Reach is softened near full extension (plain IK snaps the elbow straight there).
- **Timing.** The downed player used to rise before the reviver had grabbed them; the haul now starts when the fists reach the collar (0.3 s) and eases in and out with zero acceleration at both ends. After the last slap the slapping hand drops away, the collar hand lets go, and the revived player stumbles back 0.3 m (in first person too, colliding with the world), so the two rifles no longer come up crossed.
- **Easing.** Keyed motion (the slap swing, also used by the first-person hand) is a monotone cubic through its keys instead of smoothstep per segment, which stopped dead at every key. The slapped head snaps round in ~40 ms and swings back like a damped spring, a little past centre; the chest and hips follow ~0.1 s behind. The reviver squats with a hip hinge so the knees stay clear of the downed player's legs.
- Measured on the third-person bodies (hands, elbows, head, hips and chest sampled at 240 Hz), plain IK vs the final pass: the reviver's peak fell from ~2,900 to ~590 m/s² (the elbow pop is gone; what is left is the slapping hand turning round at the ends of each swing), the summed jerk by about 70 %, and the slapped player's body jerk by about 40 %. Checked in one test window, side view frame by frame and first person as the one being revived (hauled up, three slaps, back on your feet with 60 HP, 0.3 m back); no console errors.
- `RV.DIST` (where the reviver steps to) 0.75 → 0.65 m, so a slap can reach the face.
### Step 5: two menu fixes Manny approved (2026-12-02)
- **Test Controller**: Esc now closes the screen like Back, and focus returns to the TEST CONTROLLER button (Back does the same). Before, Esc did nothing there on the title screen, and from a paused game it resumed play behind the screen.
- **Settings**: a brief "Saved" fades in beside a dropdown or toggle (Quality, Invert look Y, Voice chat…) when it changes, then fades out after 1.5 s. Sliders already show their value in that spot, so they don't get it. No fade with reduced motion.
- Checked in one test window on the shipping build: Esc closes the test, the title shows, focus is on TEST CONTROLLER; changing Quality shows "Saved", gone 2 s later; no console errors.

### Step 4: Tully built (2026-12-02)
- `survivor_3.glb` (Tully Roe) committed: 36k tris, 4.2 MB (2.9 MB compressed). Full build 13 min, Blender peak ~4 GB. Skinning: 2 arm pieces, 0 arm-body joins. Renders in `tools/blender/survivors/renders/tully_*.png`. In the game all four survivors stand together, Tully lifts his arms cleanly; no console errors.
- The first build showed his cream sweater through the front of the waders (cable-knit diamonds across the belly, a cream patch at the hips). The sweater's torso now starts at z 1.12, under the bib; the waders hide everything below. Probed: below the bib only the sleeves show sweater.
- His bucket-hat brim had holes torn in its edge: a 3 mm noise displacement on a 2.6 mm brim. The noise now bends the brim instead of thinning it.

### Step 3: Mara and Old Fenwick built (2026-12-02)
- Mara's first build showed her chin sunk into the coat (the cape and coat, offset from a body form that climbs the neck, covered the chin and the scarf turns) and a melting look round the mouth. Fixed: coat and cape keep off the neck, the collar is low in front, the scarf sits under the chin, fuller cheeks, the muzzle-to-jaw hollow filled, the nasolabial fold faint on young faces (Hank and Fenwick unchanged). Her belt and coat skirt no longer weld the cuffs to the waist. A second build lost the coat below the chest (a region's bounding box clipped it); fixed and probed. The third build was stopped by Claude Code's low-memory guard during the bake (Windows Defender was scanning); the fourth ran clean.
- `survivor_1.glb` (Mara) committed: 36k tris, 4.2 MB (2.8 MB compressed). Full build 12.6 min, Blender peak 4.0 GB, lowest free RAM 4.9 GB. Skinning: 2 arm pieces below the waist, 0 arm-body joins. Renders in `tools/blender/survivors/renders/mara_*.png`: coat to the knees front and back, scarf under the chin. In the game she loads dressed, raises her arms with no strands and walks; no console errors. Her face reads a little heavy in the jaw in close-ups; left as is for now.
- Old Fenwick, at Manny's request: half man, half swamp. Grey-green algae-mottled skin, webbed fingers (new `hand(webs=)` option), barnacles on shoulder, forearm and temple, bark-like growths on the left arm and hand, weeds hanging from his rotted red cap and through his matted beard, a reed and a cattail in the cap, moss on the shoulders, a mud-caked pea coat with a ragged hem, a lost button and a waterline, yellowed eyes. Name unchanged.
- `survivor_2.glb` (Old Fenwick) committed: 36k tris, 5.0 MB (3.3 MB compressed). Full build 12.4 min, Blender peak ~4 GB. Skinning: 2 arm pieces, 0 arm-body joins. Moss toned from bright lime to deep olive, mud a wet dark brown with green-grey silt, the soaked cloth below the waterline darker. In the game he loads dressed, lifts his arms cleanly and walks; no console errors.
- **Shared sculpt fix** (`charlib.py` `Clay.eval`): a garment looked up its form only within the mesher's small margin (~3 mm) of the form's box, so anything built up further than that (Fenwick's 16.5 mm cap brim) was cut flat at the box edge and left a hole in the game mesh (a black square on his cap). It now looks out by the garment's offset too. Hank and Mara were built before the fix; their renders show no such fault, so they were not rebuilt.

### Step 2: Hank rebuilt with his fixes (2026-12-01)
- `survivor_0.glb` (Hank) rebuilt and committed: 36k tris, 3.8 MB (2.5 MB compressed). Full build 11.4 min, Blender peak 3.6 GB. Renders in `tools/blender/survivors/renders/hank_*.png`; in the game he loads dressed with no errors. Fixes, most of them shared so Mara, Fenwick and Tully get them:
  - **Eyes** (shared face code): they read hollow, too big and goggle-like. Smaller eyeball (radius 12.2 → 11.4 mm), a soft shallow socket no wider than the lids instead of a deep carve that left a trench round a proud eyeball dome, lids blended into the face, an orbital fill round the lids, and a skin-coloured shell over the lid fillet (the eyeball material had crept onto it as glossy crescents at the inner corners). A faint bright arc along the upper lid remains in close-ups; it comes from the normal map.
  - **Face detail** (shared): decimation now keeps about 2.5 times as many vertices on the face (Hank: 496 → 1224). The weight that does it is searched per build, since Blender's collapse decimation is very sensitive to it.
  - **Jacket hem notch**: the trousers were 1-2 cm wider than the jacket at the hips and showed through its sides. Jacket hips now 1.14; probed: no poke-through.
  - **Dark spots on the collar** (looked like holes): bake rays at the collar rim dipped into an 8 mm groove between collar and neck and baked neck skin onto the collar. A lining fills the groove (found by casting camera rays at the spots). The braces also moved clear of the collar.
  - **Bake cage** (shared): rays now cast from 5 mm outside the game mesh (was 12 mm), searching 12 mm, so nearby parts don't bake onto thin shells. The game mesh sits at most 2.8 mm inside the sculpt.
  - **Strands from the hands to the hips when the arms lift** (shared skinning fix): nearest-part weighting gave the jacket hem hand weight (bat wings) and then gave the inner cuff hip weight. Below the waist (z 1.2) the sculpt leaves air between arm and body, so each connected piece of the game mesh there now follows one arm or the body, never both. The hands also hang 8° out from the hips (they touched the jacket).
  - Cuffs on Mara, Fenwick and Tully: each side gets its own cuff (`XSide`); before, both cuffs landed on each side.
  - `render_survivor.py` makes its paths absolute (relative paths rendered nowhere without an error).
- New build modes: `--rebake` (bake and export again from the saved .blend, ~5 min) and `--reskin` (weights and export only, seconds).
- The first rebuild was stopped by Claude Code's low-memory guard while other apps were open; with Discord, ChatGPT, Epic and Edge closed it ran with 3.8 GB to spare.

### Step 1: survivor pipeline, game hookup, revive (2026-12-01)
- **New Blender pipeline** (`tools/blender/charlib.py`, `make_survivors.py`): each survivor is sculpted as signed-distance "clay" (head and hands at 1 mm, body at 2 mm), meshed with OpenVDB, baked onto a ~36k-triangle game mesh (colour, roughness/metal, normal, AO), skinned to the game's humanoid joints and exported to `public/models/characters/survivor_<slot>.glb`. `render_survivor.py` renders a built GLB for review.
  - Mesher fix: the coarse pass could skip a cell that held surface, which left rectangular holes with fin-like edges (seen on Hank's sleeves and collar). The search margin now covers the whole keep distance.
  - Skin weights: the torso tag no longer includes the part of a jacket that hangs below the hips, so thighs move with the legs; coat skirts blend from hips to the thigh on their side.
- **In the game** (`src/net/survivor.js`, `remote.js`): a teammate's body is their slot's survivor (slot 0 Hank, 1 Mara, 2 Old Fenwick, 3 Tully), loaded only when co-op starts and bound to the same joints, so every existing animation drives it. The rifle stays; the slot-colour bands are hidden once the survivor loads. A missing model falls back to the old operator body.
- **Revive** (`src/net/revive.js`, `zombies/mode.js`, `weapons.js`, `game.js`, `player.js`): hold Use for 0.5 s on a downed teammate. One fixed 2.7 s timeline plays on every machine from the same message: the reviver steps to arm's length, hauls them up by the collar (0-0.9 s), lands three slaps (forehand, backhand, forehand at 1.0 / 1.38 / 1.76 s) and lets go; they stagger and are back at 60 % health with their perks.
  - Reviver, first person: controls locked, camera follows the teammate's head up, gun lowered, free hand grabs, hauls and slaps.
  - Revived player, first person: bleed-out timer frozen, camera rises off the floor to the reviver's face, each slap snaps the view aside with a shake, red flash and rumble.
  - Both are untouchable for the 2.7 s. Watching teammates see the full third-person version with positional slaps. A teammate already being revived can't be grabbed by a second player.
- Tested (shipping build, one window, stand-in teammates): hold-E starts the revive, the reviver ends 0.75 m away, the revived player ends at 60/100, not downed, controls back; third-person sequence plays; no errors.

## Merged into master (2026-12-01)
- `extras` merged into `master` (merge 34fcc64). It carries every finished branch: release-candidate (legal audit, gun upgrade, perk detail, load time), lighting, feel, coop, crate, guns, critters, extras. Not merged: `gun-detail` and `crate-rebuild` (old WIP, superseded by `guns` and `crate`) and `hound-knife-wip` (unfinished).
- Rollback: `git reset --hard pre-coop-merge` (tag on the old master, 84ef412).
- After the merge (production build, real GPU): a full round 1 → 2 solo on The Terminal, Ashfall Depot, Blackwood Museum and Saltmarrow Lighthouse, 6 kills each, no errors. 2-player co-op test on Ashfall Depot: 30 / 30.
  - An earlier co-op run failed 3 checks while three preview servers and extra windows were running; the slap revive passed once the machine was quieter, and a focused probe showed the 30 s bleed-out timer is exact. The test now waits for the bleed-out instead of a fixed 31.5 s.
- Testing changed afterwards on request: one test window at a time, light checks while the computer is in use.

## Hornet machine pistol, the ghost ship, one name (branch `extras`, built on `critters`)
- **HORNET** (original name and design): a full-auto machine pistol from the Salvage Crate (2 in 23 pulls). 24-round magazine, about 18 rounds a second, 27 damage, a snappier sidearm report. Reforges into **MURDER HORNET** (×2.2 damage, 36-round mag).
  - Model: the modelled sidearm with a long magazine banded in yellow, a ported compensator past the muzzle and a fire-selector switch. A dedicated Blender model would be a later polish item.
  - Tested: 13 rounds in the first second of holding the trigger, reload back to 24, reforge to MURDER HORNET with 36, shows in the crate.
- **The Mourning Star (ghost ship), Saltmarrow only:** on round 25 and every 10th round after (35, 45, ...) a pale, see-through three-master with tattered sails rises out of the sea off Wreck Beach, glides across the southern horizon (turning back at either end), sounds a low horn now and then, and sinks away when the round is won. No lights, no collision, nothing to shoot; code-built. The Keeper has a line about his old ship.
  - Tested: appears at round 25 (fully risen), sinks and is gone after the round ends, absent on 26, back on 35; frame time 16.6 ms with it, 16.7 ms without; never on the other maps (it is keyed to Saltmarrow).
- **One name:** the build now says Beacon of the Dead everywhere it said Duskline Dead Tide: `package.json` product name, author (Scout Goat), app id `com.scoutgoat.beaconofthedead`, `BeaconOfTheDead.exe`, README, Steam build and store docs, credits, code comments.
  - Kept on purpose: hidden save keys (`duskline.settings`, `duskline.profile.v1`, `deadtide.best…`, `deadtide.map`), so existing players keep settings, progress and records; and the in-world "DUSKLINE MARITIME" checkpoint sign (a fictional harbor company).
  - The desktop app keeps using its old save folder (`%APPDATA%\Duskline Dead Tide`) if one exists, so a renamed install doesn't start over.
  - Tested: `npm run desktop:build` → `release/win-unpacked/BeaconOfTheDead.exe`; the desktop app reports its name and window title as "Beacon of the Dead" and plays co-op with a browser both ways (host and join, round 2, voice).
- Regression on this build: solo round 1 → 2 on all 4 maps (6 kills each, no errors); 2-player co-op test 30 / 30 on The Terminal.

## Soggy Steve and the ammo-stealing gull (branch `critters`, built on `guns`)
- **Soggy Steve (the fish):** a new Salvage Crate pull (1 in 22). Built in Blender (`tools/blender/make_fish.py`): fat orange harbor fish with a pale belly, huge googly eyes with droopy lids, and even bigger glossy pink lips; 8.4k triangles, 321 KB.
  - He is useless on purpose: takes a weapon slot (swaps a gun out like any pull), never needs ammo, can't be reforged, and "fires" a limp overhand slap with a wet squelch: 0 damage, 0 points, a zombie in reach barely flinches.
  - Held one-handed by the tail, side-on so his face looks at you; idle wiggle, and the slap is a big floppy swing that wobbles out.
  - The Keeper heckles you for taking him and, now and then, for using him.
- **The gull (read "Stiegel that steals your ammo" as a seagull):** from round 2, every 75-150 s (first one 35-75 s in), a gull circles in and dives at your head, snatches half the reserve of the gun in your hands (you see the ammo box in its feet) and flaps off. Shoot it within about 9 s and every stolen round comes back in a burst of feathers ("AMMO BACK"); let it go and it's gone ("IT GOT AWAY"). Never in hound rounds or the boss fight, never while you're down. Squawks, wing flaps, Keeper lines.
  - It's a code-built gull (white body, grey wings with black tips, yellow beak with the red spot), not a Blender model.
  - Co-op: each player has their own gull stealing their own ammo; teammates don't see each other's gull.
- Tested on all 4 maps (production build, real GPU): a gull stole 90 of 180 rounds, a real shot through the crosshair hit it and all 90 came back; a second gull escaped with 50; the crate rolled Steve, he went into the slot, 4 slaps on a zombie did 0 damage and 0 points, the press would not reforge him, no errors. Solo round 1 → 2 on all 4 maps still passes (6 kills each).

## Gun detail pass v3 (branch `guns`, built on `crate`)
- `tools/build_weapons.mjs` micro-detail pass on all 8 guns: receiver seams, rail index marks, selector dots, stippled grips, handguard and carry-handle screws, trigger / hammer pins, butt-pad ribs, rivet rows (LMG), vent-rib cuts and checkered grip (revolver), checkering and engraved scroll (coach gun), pistol slide plate, loaded-chamber indicator, mag release and backstrap grooves.
- Then the Blender pass per gun, one process at a time (`tools/blender/upgrade_guns.py`: clean geometry, weighted normals, baked AO / roughness / metal map), 26-86 s each, free memory steady at 6.6-6.8 GB. Arms re-posed onto the new guns (`make_arms.py --export`).
  - Triangles: pistol 7.9k, revolver 9.0k, coach 7.7k, SMG 13.9k, shotgun 17.4k, rifle 19.9k, DMR 26.7k, LMG 27.8k.
- Honest note: at normal first-person distance the change is subtle (it is small detail); it shows up close and in ADS.
- Tested every gun in a round (production build, real GPU): loads with baked maps, fires (ammo, damage, sound), reloads (magazine / pump animate), upgraded camo glows and animates with its own shot sound. No errors. (Upgraded DMR / LMG sometimes read 0 damage in this test: recoil drifts the 3 test shots off the target; the build before this pass does the same.)
- Load time, fresh browser, empty cache, title + playable, before → after: Terminal 15.5 → 13.8 s, Ashfall 14.3 → 14.0 s, Museum 13.6 → 15.3 s, Saltmarrow 15.5 → 14.9 s (run-to-run noise); download +1.2 MB per map.
  - These runs were on a busy laptop (two other preview servers up); both columns were measured the same way.

## Sea-chest Salvage Crate (branch `crate`, built on `coop`)
- New mystery box model: a barnacled sea chest dredged out of the harbor (`tools/blender/make_crate_v3.py`, shared `kitlib.py`; built following the installed hard-surface / materials / export-pipeline skills: primary forms first, plank seams and iron bands as panel breaks, bevelled edges, one baked colour / normal / ORM set).
  - Oak planks with plank seams, iron wrap straps and rim bands, brass corner caps with green patina, rope handles through iron eyes, a draped length of anchor chain, kelp and barnacles on the lower corners, a domed lid with iron bands and rivets, a hasp and padlock with a glowing keyhole, a glowing anchor in the lid.
  - 19,580 triangles, `public/models/props/crate_v3.glb` 1.1 MB (one Blender process, 1 min 48 s, 6.8 GB free).
- Hookup: the lid parts are modelled about the hinge, so the existing open / roll / reveal / sink animations run unchanged. The SALVAGE label sits on the chest's front nameboard. The old code-built crate stays as the fallback if the model is missing.
  - The green locator beam now starts above the lid (it swallowed the chest up close), and the inner glow sits just under the rim so the open chest glows from inside.
- Tested in a round (production build, real GPU), 3 pulls each on The Terminal, Ashfall Depot, Blackwood Museum and Saltmarrow Lighthouse: pays 950, lid opens, 13 guns roll through, reveal, take, fire; legendary pull turns gold. No errors.
- Shipped download: 37.7 → 38.4 MB total.

## Co-op, 2 to 4 players (branch `coop`)
- **Menu:** the title has SOLO (offline, unchanged) and CO-OP. CO-OP: type a name, then HOST A GAME (gives a 5-letter join code) or type a code and JOIN. Lobby shows up to 4 players; the host can remove someone and presses START GAME.
  - A friend on a different map is reloaded onto the host's map and rejoins by itself.
  - Free: PeerJS's public matchmaking server only introduces the players; play is peer to peer (PeerJS's free relay if a direct path is blocked).
- **How it runs:** the host runs the world (zombies, hounds, boss, rounds, power-ups) and sends snapshots 15 times a second. Joiners show copies and send their hits to the host, which pays the points.
  - Shared: doors, power, traps, beacons, reactor, barriers, the crate (the opener's roll is shown to everyone; only the opener can take the gun), the hidden song, power-ups (any player grabs; everyone gets the effect).
  - Personal: perks, wall guns, ammo lockers, the reforge press.
  - Gas, traps and the boss shockwave hurt whoever stands in them.
- **Scaling (co-op only):** zombies +50% count and +20% health per extra player, up to +25% more on the field at once per extra player; boss +50% health per extra player. Solo numbers unchanged.
- **Downed:** in co-op you are not out at 0 health. You go down with your sidearm and a 30-second bleed-out bar. A teammate holds Use next to you for 1.5 s: a **slap revive** (open-hand swing in first person, the teammate's arm swings in third person, a slap sound, your camera jolts) gets you up with 60% health and your perks. Bleed out: watch a teammate (fire switches who) and come back next round, perks lost, guns kept. Everyone down = game over for everyone. Second Wind still works and can also be slapped.
- **The Keeper:** subtitled roast lines over a crackly radio (synthesized grumble voice, no recordings) when you or a teammate go down, get slapped up, bleed out, blow yourself up, every 5th round and at game over. Solo too. Settings > Keeper roasts turns him off.
- **Proximity voice chat:** free WebRTC calls between every pair of players. Full volume within 4 m, fading out by 30 m, panned left/right; the lobby and bled-out players sound like a radio. Settings: Push to talk (B, rebindable), Open mic, Off; voice volume. Talking teammates get a speaker icon by their name.
- **HUD:** teammate panel (name, health, points, DOWN timer, OUT), name tags over teammates, a DOWN · REVIVE marker, revive progress bar.
- **Pause in co-op** opens the menu but the game keeps running; QUIT becomes LEAVE GAME. After game over the host can PLAY AGAIN with the same crew. A host leaving sends everyone back to the co-op screen with the reason. Co-op best scores are kept apart from solo.
- **Desktop (Steam) build:** microphone allowed (audio only) for voice chat.
- **Tests (production build, real GPU):**
  - Solo round 1 → 2 on all 4 maps: 6 kills each as before, no errors.
  - 2-player test, 30 checks each, all pass on The Terminal, Ashfall Depot, Blackwood Museum and Saltmarrow Lighthouse: join code, lobby, round sync, joiner kills and points, voice call, down + slap revive, power-up grab, shared gate, power, crate roll/take, 30 s bleed-out, respawn next round, game over for both.
  - 4-player test, 12 checks each, all pass on all 4 maps: joiner on another map auto-switches and rejoins, scaling (15 zombies at 160 health vs solo 6 at 100), hound round seen by all, boss bar and victory for all, a player dropping out, the host leaving.
  - Desktop build hosting a browser player and the reverse: both reach round 2 with kills, points and voice.
  - Fixed during testing: name tags were too small to read; a player whose machine froze compiling hound models was dropped (now the timeout is 20 s and a machine that froze itself does not drop the others).
- **Noticed, not changed:** on The Terminal a plain white box and white scraps lie by the Checkpoint 3 sign (also in solo; a map prop).

## Co-op plan (written 2026-12-01, before the build)
- Work was stopped on request at a safe point.
- **Done on this branch so far:** PeerJS 1.5.5 (MIT) added as the peer-to-peer library. Its free public signaling server answered from here. No game code has changed yet.
- **Next: co-op milestone 1.**
  - New module `src/net/coop.js`.
  - **Joining:**
    - The host gets a 5-letter join code; peer ids look like `beacon-dead-v1-<code>`.
    - A joining player on a different map reloads onto the host's map.
    - Menu: Solo (unchanged, fully offline) and Co-op (Host / Join).
  - **Host-authoritative world:**
    - The host owns zombies and sends snapshots about 15 times a second. Clients show copies of the zombies driven by those snapshots (a networked flag on `Zombie` plus a `_netUpdate`).
    - Client hits go to the host as hit messages, and the host awards each player's points.
    - Zombies target the nearest alive player (`g.targetFor`). Zombie hits on a remote player are sent to that player.
  - **Interactions:**
    - Shared ones (doors, power, traps) run on the host and are broadcast to everyone.
    - Personal ones (perks, wall guns, ammo) stay local to the buyer.
    - Crate: the host sends the open event with the rolled weapon; only the opener can take it.
    - Power-ups: the host spawns them; any player can grab one, and the effect applies on everyone's game.
  - **Downed:** a downed co-op player sits out until the next round. Game over when every player is down. The slap revive comes in a later step.
  - **Scaling:** zombie count and health scale with player count, for example count ×(1 + 0.5 per extra player) and health ×(1 + 0.2 per extra player).
- **After co-op:**
  - Slap revive and the keeper's roast lines.
  - Proximity voice chat over the same connection, if it can be done free.
  - Then the mystery box rebuild, the gun detail pass, the code-built Blender rebuilds, the new pistol and the ghost ship.
- **Other branches:**
  - Finished: `legal-audit`, `perk-detail`, `load-time`, `release-candidate`, `lighting`, `feel`. The `coop` branch is built on `feel`.
  - Work in progress: `gun-detail` (worktree `~/harbor-fps-guns`) and `crate-rebuild` (worktree `~/harbor-fps-crate`).
  - `master` is untouched.


## Feel: key rebinding and effects volume (branch `feel`, 2026-12-01)
- **Already in the game and kept as they were:** hit markers, headshot feedback, zombie flinch, screen shake, the pause menu, gamepad play with menu navigation, and settings for sensitivity, FOV, quality presets and master/music volume.
- **Added: key rebinding.**
  - Settings > Key bindings: click an action, press a key; Escape cancels.
  - A key already in use swaps places with it.
  - "Reset keys to default" restores the originals.
  - Bindings are saved in local storage.
  - The alternate right-Shift sprint and left-Ctrl crouch still work.
- **Added: effects volume slider.** World and UI sounds now go through their own bus, under the master volume.
- **Tested in the browser:**
  - Jump rebound to J jumps the player; Space no longer does.
  - The effects slider sets the bus level.
  - No errors.


## Lighting, piece 1: Blackwood Museum readable (branch `lighting`, 2026-12-01)
- The museum was close to pitch black. Its spawn view averaged 32/255 brightness against 63–73 on the other maps, and 73% of the perk machine view was near-black.
- Real-time lighting raised, keeping the moonlit night look; no Blender bake needed:

  | Light | Before | After |
  |---|---|---|
  | Moonlight | 1.7 | 2.6 |
  | Sky / ambient fill | 0.85 | 2.7, slightly warmer |
  | Warm lamp fill | 0.35 | 1.0 |
  | Reflections | 0.35 | 0.55 |
- Same-spot screenshots afterwards: average brightness 56–68 (spawn, title, perk machine, crate). Near-black area is down to 8–33%.


## Release candidate (branch `release-candidate`, 2026-12-01)

Built from `master` (which already contains `game-fixes`), with these finished branches merged in:

| Branch | What it brings |
|---|---|
| `legal-audit` | LICENSES.md, original names and look |
| `gun-upgrade` | Blender gun pass, upgrade glow and upgraded shot sounds |
| `perk-detail` | Includes `perk-machines`: eight separate, detailed perk machines |
| `load-time` | Faster loading and compressed shipped assets |

- **Conflicts:** one, in the weapon loader. It now uses the shared meshopt/KTX2-aware loader and keeps the gun-upgrade per-gun maps.
- **Not merged yet:** `gun-detail` and `crate-rebuild` are still work in progress.
- **Tested on the compressed production build, real GPU:**
  - A full round 1 to round 2 on all 4 maps: 6 kills each, no errors.
  - All 8 perks buy and apply.
  - The crate opens and gives working weapons.
  - The frame rate matches `master`: Blackwood Museum 48–49 vs 48–53 FPS, The Terminal 47 vs 46.


## Load time (branch `load-time`, 2026-12-01)

Goal: title screen and any map playable in about 10 s on the test laptop (AMD Radeon integrated graphics, Windows 11),
measured on a production build, not the dev server, with an empty cache on every run. Quality must stay the same.

### Before and after

Title = page start to title screen. Playable = title plus time to the first frame of a round.

| Map | Before: Chrome title / playable | After: Chrome title / playable | After: Steam build title / playable | Download before → after |
|---|---|---|---|---|
| The Terminal | 42.4 s / 44.8 s | 11.1 s / 13.1 s | 7.9–9.7 s / 9.8–11.6 s | 59.7 → 24.7 MB |
| Ashfall Depot | 34.5 s / 35.6 s | 9.1 s / 11.1 s | 4.8 s / 6.5–6.7 s | 65.8 → 32.0 MB |
| Blackwood Museum | 37.2 s / 38.3 s | 9.8 s / 12.1 s | 4.6–4.7 s / 6.4–6.6 s | 60.9 → 23.6 MB |
| Saltmarrow Lighthouse | 46.2 s / 47.3 s | 11.0 s / 13.2 s | 5.5–8.6 s / 7.4–10.7 s | 70.2 → 35.7 MB |

- **"Chrome"** is the web build in Chrome on its default Direct3D 11 backend.
- **"Steam build"** is the Electron desktop build, which now runs on Vulkan. It was not timed separately before these changes; it used the same backend as Chrome.
- Ranges cover several runs. Timings on this laptop vary by a few seconds between runs because of background apps.
- Repeat launches are faster again, because Chromium caches compiled shaders.

### What changed
- **Shaders were most of the wait.** About 28 of the 37 seconds were spent compiling GPU programs on the main thread. Now:
  - They compile in parallel off the main thread (`compileAsync` with KHR_parallel_shader_compile).
  - They compile for the path frames actually use. With bloom on, materials render into a linear target with tone mapping at the end, which is a different shader variant; the old warm-up compiled the wrong one.
  - The render loop no longer draws the hidden scene behind the loading screen. Those hidden draws forced synchronous compiles.
  - Material variants are unified (`src/matnorm.js`, no visual change):
    - Every standard material gets the same set of maps, using shared 1×1 neutral textures where it had none.
    - glTF materials that use no physical-only feature are converted from physical to standard.
- **The Steam build runs on Vulkan.** Electron starts ANGLE on Vulkan, which compiles shaders in parallel far better than Direct3D 11 on this laptop. If WebGL can't start on Vulkan, the choice is remembered and the game relaunches on the default backend. `--angle=` overrides it.
- **Background loading.** Synthesized sound effects, the hounds and the boss load after the title screen appears; they finish about 3 s later. A dog round or boss that comes first still forces them in.
- **Off-thread decoding.** The tiling surface textures decode off the main thread (ImageBitmap).
- **Smaller files.** After `vite build`, `tools/compress_assets.mjs` (run by `npm run build:ship` and the desktop build scripts) compresses the shipped copies only; source files are untouched. Models drop from 61 MB to 31.5 MB:
  - Model geometry uses meshopt in FILTER mode, so code that reads mesh data still gets floats.
  - Embedded textures become WebP: normal maps near-lossless, the rest at quality 92.
- **Already in place:** only the chosen map's props and textures load, and the loading bar reports every stage, including shader warm-up.

### Quality check
- Each map was screenshotted from the same 4 spots (title view, spawn with the gun, a perk machine, the crate) on the uncompressed and the compressed build.
- I diffed them against the noise floor of shooting the uncompressed build twice.
- The remaining differences are camera drift and animation, not texture or model quality.
- KTX2/Basis (`--ktx2`) is available but off. It cut GPU memory, but UASTC normal maps were larger to download than the JPGs, and ETC1S colour risks visible blocking.

### Still to do
- The Terminal on Chrome's Direct3D backend is still 11 s to the title. Its remaining cost is shader compilation, which only fewer distinct materials would cut further.
