# Handoff: co-op survivors (branch `characters`)

Branch `characters` is off `master` (579133b). Nothing from it is merged or deployed. The revive and the game hookup
(`src/net/survivor.js`, `remote.js`, `revive.js`) are done and committed (b397a24); what is left is building the four models.

## Rules
- Master and the live game (beacon-of-the-dead.vercel.app) stay untouched until Manny OKs it. Nothing paid; ask Manny before installing anything.
- Add a CHANGELOG.md entry for each step.
- Tests stay light: one test window at a time. Extra windows froze his computer; close servers and windows afterwards.
- **One Blender process at a time, and nothing else heavy while it runs** (no vite build, no browser). Files stay LF.
  `tools/` is in `.git/info/exclude`, so use `git add -f`.

## Status (2026-12-01, late)
| Slot | Survivor | State |
|---|---|---|
| 0 | Hank Duarte | Script fixed (eyes, hem, collar). **Full rebuild not finished**: it was stopped twice for low system memory. `public/models/characters/survivor_0.glb` on disk is the build from before these fixes (uncommitted). |
| 1 | Mara Quill | Not built. Cuff fix in the script. |
| 2 | Old Fenwick | Not built. Cuff fix in the script. |
| 3 | Tully Roe | Not built. Cuff fix in the script. |

Next: rebuild Hank, check renders + game, commit the GLB; then Mara, Fenwick, Tully, one at a time, same loop.

## Build one survivor
```
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/make_survivors.py -- <0-3>
```
- About 11 min. Blender peaks at ~3.7 GB (meshing 1 mm head + hands, 2 mm body, then the bake; the AO bake alone is ~3 min).
  It needs roughly 4 GB free; close Discord/ChatGPT/Epic/browser windows first. The last run was killed by Claude Code's
  low-memory reaper during the bake while other apps were open.
- A memory-watching wrapper (samples Blender's peak, stops it below 0.6 GB free) was used this session; it lives in the session
  scratchpad, so rewrite it if needed: Start-Process blender, poll `WorkingSet64` and `Win32_OperatingSystem.FreePhysicalMemory`.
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
2. **Bake cage picks up nearby parts.** `bake()` casts from 12 mm outside the game mesh (`cage_extrusion 0.012`). A differently
   coloured part within ~12 mm *outside* a thin shell bakes onto it: Hank's silver braces passed 6 mm from the collar and left pale
   spots with dark rims that looked like holes. Fixed by keeping the braces clear (`neckclear` 0.108, braces at x ±0.10).
   Watch Mara's scarf, Fenwick's beard and lapels, Tully's bib edge and braces.
3. **Eyes** (shared `head()`, fixed for everyone): eyeball radius 0.0114 (was 0.0122); the socket carve is a soft shallow hollow no
   wider than the lids (the old one left a trench round a proud eyeball dome = goggle look); lids blend with k 0.0038; an orbital
   fill ellipsoid smooths the lids into brow and cheek.
4. Cuff patches use `XSide(sx, 0.2)` per side (the old `XOut` put both cuffs on each side).

Probe for pitfall 1 (rewrite into a scratch file if gone): with `SURV_NOMAIN=1`, import `make_survivors as M`,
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
