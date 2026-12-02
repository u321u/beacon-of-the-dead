# Handoff: co-op player characters + pick-up-and-slap revive (branch `characters`)

Branch `characters` is off `master` (579133b). Nothing from it is merged or deployed.

## Rules
- Master and the live game (beacon-of-the-dead.vercel.app) stay untouched until Manny OKs it.
- Add a CHANGELOG.md entry for each step. Nothing paid.
- Tests stay light: one test window at a time. Extra windows froze his computer; close servers and windows afterwards.
- One Blender process at a time. Files stay LF. `tools/` is in `.git/info/exclude`, so use `git add -f`.

## Where things stand
- `tools/blender/make_survivors.py -- <0-3>` builds one survivor with `kitlib` and bakes it into `public/models/characters/survivor_<n>.glb`.
  - Rest pose: standing, arms straight down. Blender Z up, front = Blender -Y (= game +Z).
- Built so far: only **Hank (0)**, 18.2k triangles, 1.2 MB, about 2 minutes in Blender.
- Preview render script: copy `render_char.py` (body + face close-up, EEVEE) from the old session scratchpad, or rewrite it. It imports the GLB, adds two suns and renders from (0.9, -3.2, 1.2) and from the face at (0.16, -0.55, 1.82) with an 85 mm lens.

## What's wrong with Hank (fix before building the others)
- **Eyes** are buried inside the head. Move the eyeballs forward, or shape eye openings and lids, so they read.
- **Nose** is a big wedge. It needs a narrower bridge, a smaller rounded tip and nostrils.
- **Lips** are separate spheres floating off the face. Shape them into the head mesh, or fit thin shells to the surface.
- **Stubble** dots sit off the skin. Use a beard shell or a darker jaw texture instead.
- **Body:** shoulder caps and arms are too bulky, the torso is blocky, and the hands are crude.
- **Textures:** the baked colour looks flat. Add variation: skin tone and blush, fabric wear, dirt at the hems.
- Use the installed skills in `.claude/skills` (character-artist, sculpting, materials, texture-workflow). Consider a 2048 atlas for the face area if load time allows. Characters are only needed in co-op, so load them lazily.

## The four survivors (one per co-op slot, slot colour in the outfit)
0. **Hank Duarte** (amber): stevedore. Amber hi-vis rain jacket with reflective tape, hard hat, navy work trousers, rubber boots, stubble, work gloves.
1. **Mara Quill** (teal): keeper's apprentice. Long teal oilskin, red knit scarf, hair in a bun, leather boots.
2. **Old Fenwick** (red): bosun. Navy double-breasted pea coat with brass buttons, red watch cap, big white beard.
3. **Tully Roe** (green): young fisherman. Green chest waders over a cream cable-knit sweater, bucket hat, stubble.

## Rig approach (works with the current animations)
- The game's humanoid (`src/characters.js` `buildHumanoid`) is joint Groups that `animateHumanoid` rotates. Rest world positions (rig root at 0):
  - hips (0, 0.98, 0); spine 1.08; chest 1.34; neck 1.61; head 1.71
  - l/rShoulder = Upper (∓0.25, 1.56, 0); Fore 1.28; Hand 1.02
  - l/rThigh (∓0.1, 0.92, 0); Shin 0.48; Foot 0.05
  - Note: `l` is at -x. The front is +z.
- Plan (new file `src/net/survivor.js`):
  1. Load the GLB lazily when a co-op session starts.
  2. Build the operator rig and hide its meshes, keeping the joints and the held rifle.
  3. Make a `SkinnedMesh` from the baked geometry, with `frustumCulled = false`.
  4. Compute skin weights at load by body region with smooth blends along height: head/neck; arms by `|x| > 0.2` → upper/fore/hand; legs below the hips → thigh/shin/foot by side; torso → hips/spine/chest.
  5. Bind with `new THREE.Skeleton(jointGroups)`, taking the inverses from the rest-pose matrixWorld (the rig at the origin), then `mesh.bind(skeleton, mesh.matrixWorld)`.
- In `src/net/remote.js`:
  - Use the survivor rig for slot `pid % 4`, falling back to `buildHumanoid('operator')` until it loads.
  - Drop the procedural colour bands; keep the name tags.

## Pick-up-and-slap revive (replaces the current 1.5 s hold + single slap)
- Hold Use 0.5 s, then a committed sequence of about 2.7 s:
  - lift 0–0.9 s
  - slaps at 1.0, 1.38 and 1.76 s (forehand, backhand, forehand)
  - let go, the revived player staggers, until 2.7 s
- The `rv` message already reaches everyone. On receipt, each machine runs the same timeline locally and plays the slap sounds at the same times.
- **Reviver, first person:**
  - Input is locked; the player steps to about 0.75 m from the target.
  - The camera stays on the target's head as it rises from 0.5 m to 1.6 m.
  - The gun is lowered and the free hand reaches down and lifts.
  - Then three slaps using `SLAP_POSE` (in `weapons.js` `Viewmodel.update`), alternating direction, with small shakes.
- **Downed player, first person:**
  - Invulnerable during the sequence; the bleed-out timer is frozen.
  - The camera faces the reviver and rises from eye height 0.55 to 1.65 m during the lift.
  - On each slap: a hard yaw jolt (alternating), pitch jitter, shake, red flash and the slap sound.
  - At the end: back up at 60% health, keeping perks, plus a Keeper line.
- **Third person** (`RemotePlayer.startRevive(role, other)`, an override after `animateHumanoid`):
  - **Reviver:** crouch to stand while both arms reach down then up. Then the right arm holds the collar while the left arm slaps three times.
  - **Target:** blend from the downed pose to standing. The head snaps on each slap (`J.head.rotation.y` ±0.6, decaying) with limp arms, then a stagger.
  - Both face each other.

## One-window test setup
1. Shipping build (`npm run build:ship`), then one `vite preview` server and one headful Chromium window (`--use-angle=vulkan`).
2. Host a co-op session alone, push fake roster entries (pids 1–3), call `startMatch()`, then place stand-in `RemotePlayer`s with `applyState` to screenshot the models and the third-person anims.
3. First-person checks: run the reviver sequence against a stand-in. For the target view, put the local player in `coopDown` and start the sequence from a stand-in reviver.
4. Network handlers: call `g.net._msg({ t: 'rv', tp, by }, from)` directly. No second window.
5. Also run the solo round test (`roundtest.mjs`) on one map at a time.
