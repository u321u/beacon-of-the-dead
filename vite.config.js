import { defineConfig } from 'vite';

// Relative base so dist/ works wherever it is served from (vite preview, the Electron app:// protocol, a sub-path).
// Runtime asset URLs in src/ ('/models/...', '/textures/...') stay root-absolute; the desktop build serves dist/
// at the root of app://game/ so they resolve unchanged.
export default defineConfig({
  base: './',
  // module workers (src/navworker.js, the Recast nav mesh build): the default iife format cannot code-split
  worker: { format: 'es' },
});
