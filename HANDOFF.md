# Handoff: co-op survivors (branch `characters`)

**2026-12-03: `characters` (de2c18b) merged into `master` and deployed to beacon-of-the-dead.vercel.app; rollback tag
`pre-characters-merge-2` (e2178c5). Props work is on branch `props-test` (see its HANDOFF).**

Branch `characters` is off `master` (579133b). The revive and the game hookup
(`src/net/survivor.js`, `remote.js`, `revive.js`) are done and committed (b397a24); what is left is building the four models.

## Rules
- Master and the live game (beacon-of-the-dead.vercel.app) stay untouched until Manny OKs it. Nothing paid; ask Manny before installing anything.
- Add a CHANGELOG.md entry for each step.
- Tests stay light: one test window at a time. Extra windows froze his computer; close servers and windows afterwards.
- **One Blender process at a time, and nothing else heavy while it runs** (no vite build, no browser). Files stay LF.
  `tools/` is in `.git/info/exclude`, so use `git add -f`.

## Props (branch `props-test`, 2026-12-03): placed on The Terminal, checked, merged into master 2026-12-05
- Dock crate and mooring bollard from Forma sources (tools/props: `gen_crate.py` -> `crate.forma`, `bollard.forma`), textured and baked by
  `tools/props/texture_props.py` (Poly Haven CC0: rough_wood, rusty_metal_02, rust_coarse_01; one atlas, one mesh, one material each).
- `dock_crate.glb`: 2,986 tris, 2048 atlas, 2.6 MB (1.6 MB shipped). `dock_bollard.glb`: 11,714 tris, re-baked at 1024
  (`texture_props.py ... bollard 1024`): 6.0 MB -> 1.7 MB (3.9 -> 1.1 MB shipped), no visible difference in the studio viewer.
- Placed by `terminalDockProps` (`src/maps/terminal.js`, called after `_pier()`): 4 bollards on clear Pier 9 railing (clear of
  the lamps and the zombie barriers at z -72 / -86; collider on the post only), 3 crates at the pier head, 4 against the
  quay wall (x -52 and 51.5). Listed in the Terminal's `props`, so loaded once and cloned.
- Checked on the shipping build: no errors; nothing overlaps barriers, kiosks, the press or the reactor; on the pier the
  11 props (67.8k tris) cost 2-3 fps (about 55 -> 52, props on/off A/B in the same view); release check 31/44 fps (same
  noise band as master). Merged into master 2026-12-05 (rollback tag pre-merge-2026-12-05).
- Not done: the optional "BEACON ISL." stencil.

## Status (2026-12-03): ultra-detail pass on `characters`, merged and deployed
Manny's queue, in order: spectate fix, smoother revive, controller sensitivity, then the ultra-detail pass. Commits:
- 3d5b42d spectate camera steadied (CHANGELOG step 15); dcaf6de controller settings (16); c050891 revive smoothed (18).
- 34390b5 survivors: skin pores/tints/wrinkles, cloth folds, strand-card brows (17). Then an eye pass (`eye_tone`:
  ivory sclera, richer iris) and lighter brows on Mara, rebuilt for all five.
- 0434b7e + f099cb2 guns: a 2K detail normal map per gun, loaded on High quality only (19).
- a5b0be4 hounds (`make_hounds_hq.py`, `src/zombies/hound.js`): fur cards (alpha-tested, skinned with the body), creases,
  scars, thin drool, tapered ivory fangs, 2K bakes (21). Build: `blender -b --factory-startup --python
  tools/blender/make_hounds_hq.py -- public/models tools/blender/hound_preview 2048` (~40 min, ~3 GB). Previous outputs in
  `tools/blender/hound_backup_v2/`.
- 5d552a2 survivors: eye pass, baked-normal repair (no more inward / zero normals), Mara's combed brows (23).
- Forma (Manny asked for it): installed at `~/tools/forma` (commit 06d7898), tried on the buoy against Blender (24).
  Verdict: Blender for game assets; Forma only gives flat colours. Its test files are in the session scratchpad, not the repo.
- Memory: Blender character and hound builds peak at 2.5-3 GB. On 2026-12-03 the session's background jobs were stopped
  once for low memory while a hound build ran, so run one Blender job at a time and keep other heavy apps closed.
- Recheck of earlier Blender work (zombies, Salvage Crate, Reforge Press, all eight perk machines) in game: no defects.
- Test scripts live in the session scratchpad (`guntest`, `houndtest`, `revivetest` with FP=1, `spectest`, `padtest`,
  `audittest`, `modeltest`). Revive test: bring the game tab to the front after the contact sheet, or it runs at 1 fps.
- Open for Manny: the scientist's real name ("Doc Halloran" is a placeholder).

## Status (2026-12-02)
| Slot | Survivor | State |
|---|---|---|
| 0 | Hank Duarte | **Rebuilt on the CC0 MakeHuman body** (`make_hank_mh.py`, step 8). The old build script stays for reference. |
| 1 | Mara Quill | **Rebuilt on the CC0 MakeHuman body** (`make_mara_mh.py`, step 10). |
| 2 | Old Fenwick | **Rebuilt on the CC0 MakeHuman body** (`make_fenwick_mh.py`, step 11), still half man, half swamp. |
| 3 | Tully Roe | **Rebuilt on the CC0 MakeHuman body** (`make_tully_mh.py`, step 12). |
| 4 | Doc Halloran (placeholder name) | **New: the mad scientist**, on the MakeHuman body (`make_scientist.py`, step 9). Worn by lobby pick only. |

All four survivors are built and committed, and the two menu fixes Manny approved are done (CHANGELOG step 5).
The revive was reworked for smoothness (IK hands on collar and cheek, CHANGELOG step 6).
Merged into master and deployed to beacon-of-the-dead.vercel.app on 2026-12-02 at Manny's word (fast-forward to 239e164;
rollback tag `pre-characters-merge` = 579133b). New work continues on `characters`.

**Hank rebuilt on the MakeHuman body (2026-12-02, CHANGELOG step 8).** `tools/blender/make_hank_mh.py` (~80 s, ~1.5 GB):
the CC0 MakeHuman body morphed, its CC0 clothes fitted through their .mhclo bindings (bib overalls dyed navy with the shirt
dyed hi-vis amber and taped, boots, eyes, brows), gloves and hard hat made in the script, everything warped by linear-blend
skinning from MakeHuman's A-pose onto the game's joints (`targets()`), baked, skinned from the MakeHuman heat weights mapped
to game joints (`game_joint()`), exported to survivor_0.glb. `--stage look` renders the high-detail model only (~15 s).
Assets and licence: `tools/assets_src/makehuman/SOURCES.md` (the 281 MB CC0 asset pack is not committed).
Before/after renders: `tools/blender/survivors/compare/`. In game: walk/run/crouch/aim/downed and the revive checked, no errors.
Game joints vs anatomy: the game's shoulder pivots (x 0.25, z 1.56) sit higher and wider than a real shoulder, so the
shoulders are pulled most of the way there (x 0.212, z 1.505); further gives shoulder pads, less moves the arm root when aiming.

**The mad scientist (2026-12-02, CHANGELOG step 9).** `tools/blender/make_scientist.py` imports make_hank_mh.py's pipeline
(~5 min full, ~35 s `--stage look`; `--views` and `--hide obj,obj` for checks). Reference: `refs/scientist-reference.jpg` (the copy
received is damaged below the chest: Chromium decodes the top, Blender and ffmpeg refuse it; his written description fills in).
Built from: old lean morph (extra CC0 targets `universal-*-minmuscle/minweight`), casualsuit03 shirt + trousers, casualsuit05's
jacket grown into a knee-length coat (`lengthen_coat`: extruded hem rows with folds and a ragged strip hem, then opened down the
front), burn holes, patches and cargo pockets (`patch()`), trousers tucked into bandaged shoes03 boots (`tuck`), belts with five
glowing vials and three pouches, goggles, necklace, gloves, and hair: 400 guide clumps x 22 crimped strands (~290k faces) kept off
the face, plus a remeshed hair volume that is the game's hair (strands are kept out of the bake: thin ones bake as specks).
The vials glow in game through a baked emission map (`bake_all(..., glow=)`, `survivor_N_emi.webp`, used by survivor.js).
No flask on his belt: his rest-pose hand hangs by the hip and baked its glow onto the glove; the showcase render puts it in hand.
Compare sheets: `tools/blender/survivors/compare/scientist_*.jpg`. In game (animtest, survivor 4): all poses fine, no errors.
In co-op he is worn only by picking him in the lobby's new Survivor list ("By slot" keeps the old slot -> survivor mapping).

**Mara rebuilt (2026-12-02, CHANGELOG step 10).** `tools/blender/make_mara_mh.py` imports make_hank_mh.py and make_scientist.py
(whose `main()` is now guarded so it can be imported). Female morph via `mhlib.morph(..., sex='female')`. Her hair: strands for
close renders; for the game it is painted into the skin shader (`cphi`/`pol` comb coordinates round the bun's axis, `hedge`
mask), since a lifted shell z-fought the scalp in the bake. `--shell 1` with `--stage look` previews the game's hair.
Extra views for head checks: `--views headside,headback`. Compare sheets: `compare/mara_before_after_*.jpg`.

**Old Fenwick rebuilt (2026-12-02, CHANGELOG step 11).** `tools/blender/make_fenwick_mh.py` imports make_hank_mh, make_scientist
and make_mara_mh. New helpers there: `grow_clumps` (locks of strands round guide paths, `matted` gathers them at the tips,
plus fat guide tubes for a volume), `volume`, `barnacle_cluster`, `ribbon` (weed blades), `watch_cap` (knit cap fitted by
rays round the skull; its grid closes at the back so the bake seam is hidden). Compare sheets: `compare/fenwick_before_after_*.jpg`.

**Tully rebuilt (2026-12-02, CHANGELOG step 12).** `tools/blender/make_tully_mh.py` imports make_hank_mh, make_scientist,
make_mara_mh and make_fenwick_mh. New there: `knit_uv` (a pattern UV layer in metres, cylindrical round the torso and each arm,
for knits whose garment UVs are stretched), `cable_knit`, `rib_mat`, `bucket_hat`. Compare sheets: `compare/tully_before_after_*.jpg`.

**Next:** a check of the other Blender work (all four survivor bodies are now on the MakeHuman body). Done so far: Hank
weathered (step 13); the scientist's game hair and coat fixed (step 14). Open for Manny: the
scientist's name ("Doc Halloran" is a placeholder) and whether he should replace a slot default instead of being pick-only. MPFB2 still waits for Manny's yes.
Blender MCP (`ahujasid/mcp-for-blender` 2.4.1) is installed: add-on in Blender's user add-ons (auto-starts its server on port
9876 when Blender's window opens; headless builds use `--factory-startup` and are unaffected), registered in Claude Code's user
config as `blender` with `DISABLE_TELEMETRY=true`; its paid and third-party integrations are off.
## Build one survivor
```
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/make_survivors.py -- <0-3>
```
- About 11 min. Blender peaks at ~3.6 GB (meshing 1 mm head + hands, 2 mm body, then the bake; the AO bake alone is ~3 min).
  It needs roughly 4.5 GB free; close Discord/ChatGPT/Epic/browser windows first. A run was once killed by Claude Code's
  low-memory reaper during the bake while other apps were open.
- A memory-watching wrapper was used: refuse to start below 4.5 GB free, stop Blender below 1.0 GB free, log Blender's peak.
  It lives in the session scratchpad, so rewrite it if needed: Start-Process blender, poll `WorkingSet64` and
  `Win32_OperatingSystem.FreePhysicalMemory` every 2 s.
- `--rebake`: bake + export again from the saved .blend (~5 min, no remeshing). `--reskin`: skin weights + export only (seconds).
- Output: `public/models/characters/survivor_<n>.glb` plus `tools/blender/survivors/survivor_<n>.blend` and the baked webp maps.
- **Fast face check** (~1.7 min, head only, no bake): add `--quick head --out <dir>`; `--quick body` for a 4 mm body preview.

## Review renders
```
blender -b --factory-startup --python tools/blender/render_survivor.py -- public/models/characters/survivor_<n>.glb tools/blender/survivors/renders/<name>
```
Writes `<name>_body/back/face/face34.png` (~20 s). (Paths are made absolute now; before, relative paths silently went nowhere.)

## Known pitfalls (found on Hank, check them on every survivor)
1. **Inner layers poking through.** At the hips, Hank's trousers were 1-2 cm wider than the jacket, which showed as a notch at the
   jacket's sides. Fixed with `upper_form(..., hips=1.14)`. Coats (Mara, Fenwick) and Tully's sweater under the waders can do the same.
   Check before building: rays from outside round the middle report the outermost material per height (probe below).
2. **Bake picks up nearby parts and grooves.** `bake()` now casts from 5 mm outside the game mesh (`BAKE_CAGE`, was 12 mm) over
   12 mm (`BAKE_RAY`). Hank's collar showed dark spots like holes: rays at the rim dipped into an 8 mm collar-neck groove and baked
   neck skin. Fixed by a lining that fills the groove. To find such faults, cast rays from the render camera at the bad pixels and
   list the surfaces hit (probe idea below). Watch Mara's scarf, Fenwick's beard and lapels, Tully's bib edge and braces.
3. **Eyes** (shared `head()`, fixed for everyone): eyeball radius 0.0114 (was 0.0122); the socket carve is a soft shallow hollow no
   wider than the lids (the old one left a trench round a proud eyeball dome = goggle look); lids blend with k 0.0038; an orbital
   fill ellipsoid smooths the lids into brow and cheek.
   A shell of skin paint 0.7-4 mm off the eyeball stops the eye material creeping onto the lid fillet. Face detail: decimation
   keeps ~2.5x the face vertices, with its weight bisected per build (log line `face detail: ...`).
4. Cuff patches use `XSide(sx, 0.2)` per side (the old `XOut` put both cuffs on each side).
5. **Arms tearing strands off the body.** Below z 1.2 each connected piece of the game mesh follows one arm or the body
   (`skin_weights`, log line `skin split below z 1.2: N pieces, 2 on the arms`). This needs air between a hanging forearm and
   the body in the sculpt; Hank has >= 11 mm. If a survivor's log shows fewer than 2 arm pieces, the arm is fused to the body:
   splay the hands (`hand(..., splay=)`) or slim the coat there. In the game, check the front shot (arms raised) for strands.

6. **A region's bounding box clips its garment.** `Garment` keeps only the region's box: an `Fn` region with a small box
   (Mara's neck cut, box from z 1.3) deleted the whole coat below it. Give `Fn` regions the whole body's box, and after any
   region change run the layer probe over the full height, not just where you changed it.
7. **Mara's neck**: the body form's yoke climbs the neck to z 1.63, so a thick layer offset from it (coat, cape) covers the
   chin and any scarf. Above z 1.52 her coat keeps 82 mm off the neck axis and the cape 108 mm; the collar is cut low in front.
8. Faces: the nasolabial fold fades below age 0.5, and `fill` > 0 also fills the hollow between muzzle and jaw (Mara's lower
   face read as melting). Check a new face with `--quick head` (3 min) before a full build.
9. **Garments far off their form** were cut flat (fixed in `Clay.eval`, see CHANGELOG step 3). A flat, axis-aligned patch on a
   garment or a black square in the bake means a lookup box is too small: cast rays at it (`closest_point_on_mesh` on the hi meshes).
10. **Displacement thinner than the layer** tears holes (Tully's 2.6 mm brim had a 3 mm noise). Keep a thin part's displacement
   well under its thickness; bend its shape instead.

Probes (rewrite into scratch files if gone). Pitfall 1 (rewrite into a scratch file if gone): with `SURV_NOMAIN=1`, import `make_survivors as M`,
`S, eyes, P = M.SURV[slot][0]()`, cast rays inward at each height, `S.eval(Q)` for the first hit, `S.eval(hit, mats=True)` for its
material, and print the counts per height (`M.MAT.names`).

## Game check (one window)
1. `npm run build:ship` once, then after each new GLB: copy it to `dist/models/characters/` and run
   `node tools/compress_assets.mjs dist --only survivor_<n>`.
2. One `npx vite preview` (port 4173) and one headful Chromium (`--use-angle=vulkan`, Playwright from `C:/Users/manue/node_modules`).
3. Host co-op alone, push roster pids 4, 1, 2, 3 (= slots 0-3), `net.startMatch()`, drive stand-ins with `RemotePlayer.applyState`
   every 50 ms (kill enemy bots in the same tick), check `rig.userData.survivor` is set, and screenshot line-up, front, side, back,
   face and a walk. Log `console` errors. Close the server and window afterwards.

## Rig facts
- The game humanoid (`src/characters.js` `buildHumanoid`) is joint Groups; rest world positions (rig root at 0): hips (0, 0.98, 0);
  spine 1.08; chest 1.34; neck 1.61; head 1.71; shoulders (∓0.25, 1.56, 0), fore 1.28, hand 1.02; thighs (∓0.1, 0.92, 0), shin 0.48,
  foot 0.05. `l` is at -x; front is +z (Blender -Y).

## The four survivors (one per co-op slot, slot colour in the outfit)
0. **Hank Duarte** (amber): stevedore. Amber hi-vis rain jacket with reflective tape, hard hat, navy work trousers, rubber boots, stubble, work gloves.
1. **Mara Quill** (teal): keeper's apprentice. Long teal oilskin, red knit scarf, hair in a bun, leather boots.
2. **Old Fenwick** (red): bosun. Navy double-breasted pea coat with brass buttons, red watch cap, big white beard.
3. **Tully Roe** (green): young fisherman. Green chest waders over a cream cable-knit sweater, bucket hat, stubble.
