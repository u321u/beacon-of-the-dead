import { Game } from './game.js';
import { startLoadScreen } from './loadscreen.js';

startLoadScreen();

const game = new Game();
window.__game = game; // handy for debugging in the console
game.boot().catch((err) => {
  console.error(err);
  const t = document.getElementById('ltext');
  if (t) t.textContent = 'Failed to start: ' + (err && err.message ? err.message : err);
});
