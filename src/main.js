import { Game } from './game.js';
import { startLoadScreen, showLoadError } from './loadscreen.js';

startLoadScreen();

// three.js needs WebGL 2. With hardware acceleration off (or a blocked driver) the context can't be made, and the
// renderer used to throw before the boot catch below, leaving the bar at 0%: check first and say what to do instead.
function hasWebGL2() {
  try {
    const gl = window.WebGL2RenderingContext && document.createElement('canvas').getContext('webgl2');
    if (!gl) return false;
    const lose = gl.getExtension('WEBGL_lose_context'); if (lose) lose.loseContext();   // free the probe context now
    return true;
  } catch { return false; }
}
const fail = (err) => { console.error(err); showLoadError(/webgl|context/i.test(String(err && err.message || err)) ? 'webgl' : 'error', err && err.message ? err.message : err); };

if (!hasWebGL2()) showLoadError('webgl');
else {
  let game = null;
  try { game = new Game(); } catch (err) { fail(err); }
  if (game) {
    window.__game = game; // handy for debugging in the console
    game.boot().catch(fail);
  }
}
