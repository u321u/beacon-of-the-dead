# Steam store checklist – Duskline: Dead Tide

Sizes follow Steamworks' current graphical-asset rules; re-check the partner site's *Store Graphical Assets* page
before uploading, since Valve adjusts them occasionally. All art must be original (no third-party logos, no
references to other zombie games), and capsules may only show the game's art, logo and approved text.

## Account / setup (owner)

- [ ] Steamworks partner account (individual or company), tax interview, bank info.
- [ ] Steam Direct fee: **$100 per app** (recoupable after $1,000 gross revenue).
- [ ] App created -> real **App ID** and depot ID (see BUILD.md). Never ship with 480.
- [ ] 30-day wait from paying the fee to release; store page must be live ("Coming Soon") at least 2 weeks before release.
- [ ] Build review and store page review by Valve (allow 3–5 business days each).

## Capsule images

| Asset | Size (px) | Notes |
|---|---|---|
| Header capsule | 920 x 430 | Logo must be legible; top of store page, lists. |
| Small capsule | 462 x 174 | Mostly logo; tiny in search results. |
| Main capsule | 1232 x 706 | Front-page carousel. |
| Vertical capsule | 748 x 896 | Seasonal sales/front page. |
| Page background | 1438 x 810 | Optional; subtle, low contrast. |
| Library capsule | 600 x 900 | Steam library grid. |
| Library header | 920 x 430 | |
| Library hero | 3840 x 1240 | No logo or text. |
| Library logo | 1280 wide and/or 720 tall, transparent PNG | Placed over the hero. |
| Client icon / community icon | 184 x 184 (community), `.ico` for client | Can reuse `desktop/icon.png` art at higher res. |

Good source material: the title screen background (`public/loading-bg.svg`) and the 4 map vistas.

## Screenshots

- [ ] At least **5** (aim for 8–10), **1920 x 1080**, 16:9, real gameplay, no menus-only shots.
- [ ] One per map (The Terminal, Ashfall Depot, Blackwood Museum, Saltmarrow Lighthouse), each boss, a packed late round,
      the Reforge Press / Salvage Crate moment, power restore.
- [ ] Capture on High quality; hide debug overlays.

## Trailer

- [ ] 30–90 s, first 5 s are gameplay (autoplay is muted, so no slow logo intro).
- [ ] 1920 x 1080, 30 or 60 fps, H.264 MP4, high bitrate. Show: round counter climbing, horde, a boss, the map variety.
- [ ] Original or properly licensed music only.

## Store text and tags

- [ ] Short description (≤ 300 chars), long description with GIFs, feature bullets, system requirements.
- [ ] Suggested tags (pick up to 20, order matters): Zombies, FPS, Wave-Based / Survival, Shooter, Action, First-Person,
      Horror, Arcade, Singleplayer, Atmospheric, Gore (only if accurate), Replay Value, Difficult, Indie.
- [ ] Minimum requirements: be honest – WebGL2-capable GPU, 4 GB RAM, Windows 10 64-bit; recommend testing on a
      low-end laptop with the **Low** preset (pixel ratio 1, no shadows, no post-processing).
- [ ] Controller support: the game has gamepad input – declare "Partial" or "Full" only after testing every menu with a pad.

## Pricing notes

- [ ] Comparable wave-survival indies sell for **$4.99–$14.99**. A 4-map round-based game fits roughly $7.99–$9.99.
- [ ] Use Valve's regional pricing suggestions; launch discount of 10–20 % for the first week is common.
- [ ] Decide early whether the Next Fest demo is free forever or removed after launch.

## Content / age rating

- [ ] Steamworks *Content Survey* (mature content): answer honestly for frequent violence/gore against undead.
- [ ] IARC questionnaire (free, inside Steamworks) generates ESRB/PEGI/USK etc. ratings: violence toward
      non-human/undead characters, blood, no online interaction (unless added), no purchases in-game.
- [ ] Germany: check USK outcome for gore; a low-violence toggle may be needed for some regions.

## Next Fest demo plan

- [ ] Register for the next Steam Next Fest on the partner site (deadline is weeks ahead of the event).
- [ ] Demo = separate demo app (created from the main app's page). Ship **one map (The Terminal)**, rounds 1–15 cap,
      boss locked or unlockable as a teaser, achievements off.
- [ ] Demo build: same `desktop:build`, with a build-time flag that limits the map select (to implement).
- [ ] Livestream/broadcast during the fest (pre-recorded gameplay loop is fine).
- [ ] Wishlist call-to-action on the demo's game-over screen.
- [ ] Gather feedback: Steam discussions + a short form linked from the title screen.
