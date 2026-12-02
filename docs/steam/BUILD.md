# Building Beacon of the Dead for Windows / Steam

## Commands

| Command | What it does |
|---|---|
| `npm run dev` | Web dev server at http://localhost:5173 (unchanged). |
| `npm run build` | Production web build into `dist/` (relative base, works under any path). |
| `npm run preview` | Serve `dist/` locally for a quick check. |
| `npm run desktop:dev` | Electron window against the running Vite dev server (start `npm run dev` first). DevTools allowed. |
| `npm run desktop:start` | Build `dist/` and run it in Electron unpackaged (the real `app://` path, no installer). |
| `npm run desktop:build` | `vite build` + electron-builder `dir` target -> `release/win-unpacked/BeaconOfTheDead.exe`. **This folder is what you upload to Steam.** |
| `npm run desktop:dist` | NSIS installer + portable `.exe` in `release/` (for itch.io / direct download; Steam does not need these). |

## How the desktop build works

- `desktop/main.cjs` registers a privileged `app://game/` scheme mapped to `dist/`, so the game's root-absolute
  asset URLs (`/models/...`, `/textures/pbr/...`) resolve exactly as they do on the web. No source changes needed
  when new assets are added under `public/`.
- Window: titled "Beacon of the Dead", starts fullscreen, **F11 or Alt+Enter** toggles windowed, no menu bar,
  single instance, DevTools disabled when packaged.
- Security: `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, navigation locked to the app
  origin, popups denied, only `pointerLock`/`fullscreen` permissions granted. The preload exposes only
  `window.duskSteam = { isSteam, unlockAchievement(id), setStat(name, value) }`. Packaged builds flip Electron
  fuses (no `ELECTRON_RUN_AS_NODE`, no `--inspect`, no `NODE_OPTIONS`, asar-only + integrity check), so
  Playwright's `_electron.launch` cannot drive the packaged exe; test it with `--remote-debugging-port` + CDP instead.
- Size: `release/win-unpacked` is ~370 MB (Electron runtime ~300 MB + ~60 MB game assets in `app.asar`).
- GPU: `force_high_performance_gpu` (discrete GPU on laptops) and `ignore-gpu-blocklist` (keep WebGL on the GPU
  instead of the software rasterizer).
- Fonts: `index.html` loads Chakra Petch / Barlow Condensed from Google Fonts. Offline, the game falls back to
  system fonts. Before release, self-host the two fonts (download the woff2 files into `public/fonts/` and swap the
  `<link>` for an `@font-face` block) so the look does not depend on a network connection.

## Steam App ID

Steam is only initialised when an App ID is found, in this order:

1. `SteamAppId` env var (set automatically when Steam launches the game) or `STEAM_APP_ID` env var.
2. `steam_appid.txt` next to the `.exe`, or in the current working directory (handy for `desktop:dev`).

With no App ID (browser, or Electron without one) every Steam call is a silent no-op.
App ID `480` (Spacewar) is accepted only in unpackaged runs, for local testing; a packaged build refuses it.

Local testing with your real App ID: put `steam_appid.txt` (just the number) in the project root, start the Steam
client, run `npm run desktop:start`. **Do not ship `steam_appid.txt` in the depot** – when it is absent, a
packaged build started outside Steam is relaunched through Steam (`restartAppIfNecessary`).

The Steamworks native module (`steamworks.js`, includes `steam_api64.dll`) is unpacked from the asar
(`asarUnpack`) so it can be loaded at runtime.

## Uploading with SteamCMD (high level)

1. Steamworks partner site: create the app, then under *SteamPipe > Depots* note the depot ID (usually AppID+1).
   Under *Installation > General*, add a launch option: executable `BeaconOfTheDead.exe`, OS Windows.
2. Download the Steamworks SDK; use `sdk/tools/ContentBuilder/`.
3. `npm run desktop:build`, then copy `release/win-unpacked/*` into `ContentBuilder/content/windows/`.
4. Scripts in `ContentBuilder/scripts/`:

   `app_build_<APPID>.vdf`
   ```
   "AppBuild"
   {
     "AppID" "<APPID>"
     "Desc" "Beacon of the Dead 1.0.0"
     "ContentRoot" "..\content\"
     "BuildOutput" "..\output\"
     "Depots" { "<DEPOTID>" "depot_build_<DEPOTID>.vdf" }
   }
   ```
   `depot_build_<DEPOTID>.vdf`
   ```
   "DepotBuild"
   {
     "DepotID" "<DEPOTID>"
     "FileMapping" { "LocalPath" "windows\*" "DepotPath" "." "Recursive" "1" }
     "FileExclusion" "*.pdb"
     "FileExclusion" "steam_appid.txt"
   }
   ```
5. `builder\steamcmd.exe +login <builder_account> +run_app_build ..\scripts\app_build_<APPID>.vdf +quit`
   (use a dedicated build account with Steam Guard).
6. On the partner site, *SteamPipe > Builds*: set the new build live on a `beta` branch, test from the Steam
   client, then promote to `default`.

## Achievements

`src/steam.js` holds the list and `achieve(id)` (deduped per session). Create each one in Steamworks
(*Stats & Achievements > Achievements*) with the **same API name**; see `ACHIEVEMENTS.md`. Publish the
Stats & Achievements config, otherwise unlocks are ignored.
