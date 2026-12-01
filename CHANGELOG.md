# Changelog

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
