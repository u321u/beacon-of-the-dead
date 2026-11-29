---
name: game-polish-pass
description: How strong game teams build and polish a game, distilled into a repeatable pass. Use when asked to "polish", "make it AAA", "add detail", "make it less generic", upgrade a level's look, or plan what to improve next in an existing game (any engine, including three.js). Covers environmental storytelling, landmark-driven level layout, game feel, enemy readability, round-based zombies map conventions, and a measured verification loop. Not for engine setup or asset loading.
---

# Game polish pass

A polish pass is not "more stuff". It is making every space, enemy and action say something specific,
then proving it still plays and runs. Work in this order; each step has a check.

## 1. Measure before touching (performance first, like every shipped team)

- Profile the real hot paths first (spawn, update, render). Fix stutters before adding detail:
  a beautiful hitch is still a hitch. Typical culprits: building meshes at spawn time, shader
  compiles on first use, repeated freeze-frames (hit-stop) stacking.
- Batch static detail: merge geometry per material, share materials, cache geometry. Detail
  that costs a draw call per prop is how polish passes kill frame rate.
- Keep a regression script that plays the core loop end to end and fails on console errors.

## 2. Environmental storytelling: every area answers "what happened here?"

(Worch & Smith, "What Happened Here?", GDC 2010; Level Design Book; Naughty Dog / Valve practice)

- Give each zone **one specific event**, then stage its aftermath with props that imply it:
  a collapsed evacuation checkpoint, a last stand behind sandbags, a shift abandoned
  mid-task. Players connect the clues; do not explain them in text.
- Use **specific objects, not generic filler**: a named, dated notice; a tally of days scratched on
  a wall; spent shell casings next to a barricade; a dropped lunch tin. Generic crates and barrels
  are background noise. Every hero prop should belong to *this* place and *this* event.
- Writing on the world (signs, graffiti, notices) is high value and cheap: short,
  in-world voice, never tutorial voice.
- Repeat the story across zones so it builds: the same company logo, the same evacuation
  order number, the same survivor's handwriting.

## 3. Layout and wayfinding

- **Landmarks**: every zone needs one tall, unique, lit silhouette visible from afar so the
  player always knows where they are (crane, chimney, dome).
- **Light leads**: the brightest, warmest light marks the way forward and the stations that matter.
  Darkness is fine where nothing important is.
- **Frame the reveal**: doors and gates open onto a view of the next landmark.
- Round-based zombies conventions (Treyarch practice): a starting area that teaches the loop,
  wall buys spread out so players must move, a mystery box that relocates, circular "training"
  loops in open areas, and a quest or easter egg layered on top for veterans.

## 4. Enemies: readable first, detailed second

- Silhouette and motion read at 30 m; detail reads at 3 m. Fix the silhouette before textures.
- Variety from cheap variation (tint, dirt, wetness, scale, gait) beats a few expensive models.
- Feedback per hit location (head snap, limb flail, stagger), wounds that persist, deaths that
  follow the shot direction. (Valve L4D2 wounds, GDC 2010; Dying Light hit reactions.)

## 5. Game feel ("juice", in moderation)

(Jonasson & Purho, "Juice It or Lose It", GDC Europe 2012; Kelly, "Don't Juice It or Lose It", 2014)

- Layer feedback on every core verb: sound, flash, particles, camera kick, UI pop.
- Then cut what hurts readability or immersion. Juice must clarify the action, not bury it.
- Rate-limit freeze-frames and shakes so they never chain into stutter.

## 6. Polish checklist (walk it per zone)

1. What specific event happened here? Is it staged with at least 3 clue props?
2. Is there a landmark and a light that leads somewhere?
3. Any large flat, untextured surface? Break it up (decals, trim, wear, puddles).
4. Any prop used so often it reads as copy-paste? Vary scale, rotation, tint, or swap it.
5. Is every interactive station distinct, lit and readable from a distance?
6. Does every sign and piece of graffiti say something in-world and specific?
7. Did frame time, draw calls and load time stay within budget? (Measure, don't guess.)

## 7. Verify

- Screenshot each zone from the player's eye height before and after; compare side by side.
- Run the full-loop regression and the reachability check (new props must not block paths
  or bury interactables).
- Report what changed per zone, what was measured, and what was not checked.

## Sources

- Worch & Smith, "What Happened Here? Environmental Storytelling", GDC 2010: https://slidetodoc.com/level-design-workshop-what-happened-here-environmental-storytelling/
- Level Design Book, environmental storytelling: https://book.leveldesignbook.com/process/env-art/storytelling
- Burgess, Gaynor, Scott, GDC China 2012 level design workshop: https://www.slideshare.net/slideshow/level-design-workshop-gdc-china-2012/15306714
- Vlachos, "Left 4 Dead 2 wounds", GDC 2010: https://es.slideshare.net/alexvlachos/gdc-2010-left4dead2-wounds
- Jonasson & Purho, "Juice It or Lose It", GDC Europe 2012; Kelly, "Don't Juice It or Lose It": https://gdcvault.com/play/1020861/Don-t-Juice-It-or
- Treyarch on Black Ops 7 Zombies design: https://gamesbeat.com/?p=307271
- GDC 2019, high zombie throughput (instancing, cheap variation): https://gpuopen.com/gdc-presentations/2019/gdc-2019-agtd4-high-zombie-throughput-in-modern-graphics.pdf
