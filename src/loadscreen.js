// Loading screen: three real in-game shots of the map being loaded (public/loading/<map>-1..3.webp) and rotating tips.
// Stops itself once #loading is hidden.
const PLACES = { harbor: ['THE TERMINAL', 'Sunset container port'], depot: ['ASHFALL DEPOT', 'Night mining town'], museum: ['BLACKWOOD MUSEUM', 'Indoors, after closing'], saltmarrow: ['SALTMARROW LIGHTHOUSE', 'Storm island, rising tide'] };
function currentMap() {   // same rule as maps/layouts.js pick(): ?map= wins, then the saved choice
  try { return new URLSearchParams(location.search).get('map') || localStorage.getItem('deadtide.map') || 'harbor'; } catch { return 'harbor'; }
}
const TIPS = [
  'Hounds carry back-mounted guns. Break line of sight, then close in and put them down.',
  'Throw a Siren Can (T) to pull the horde off you and buy time to reload.',
  'Sprint, then press C to slide under a lunge and keep your momentum.',
  'Hold E to rebuild barricades between waves. Every board buys you seconds.',
  'Overdrive (F) is your panic button. Save it for when the room fills up.',
  'Melee (V) saves ammo on a lone Drowned. Never try it on a pack.',
  'Quick-switch (Q) is faster than reloading when a hound is closing.',
  'Check your stats with Tab between rounds to see where your points went.',
];
const HOLD = 6500, TIP_HOLD = 8000;

export function startLoadScreen() {
  const root = document.getElementById('loading'); const box = document.getElementById('lslides');
  if (!root || !box) return;
  const tip = document.getElementById('ltip'), id = currentMap(), map = PLACES[id] ? id : 'harbor';
  document.getElementById('lplace').textContent = PLACES[map][0]; document.getElementById('lsub').textContent = PLACES[map][1];
  // three shots of the map being loaded, each fetched as the one before it goes up
  const els = [1, 2, 3].map((n) => { const d = document.createElement('div'); d.className = `ls-slide kb${n % 2}`; box.appendChild(d); return d; });
  const load = (n) => { const d = els[n % 3]; if (!d.style.backgroundImage) d.style.backgroundImage = `url('/loading/${map}-${(n % 3) + 1}.webp')`; };
  let cur = -1;
  const show = (n) => { n %= 3; if (cur >= 0) els[cur].classList.remove('on'); load(n); const el = els[n]; void el.offsetWidth; el.classList.add('on'); cur = n; setTimeout(() => load(n + 1), 1500); };
  let t = (Math.random() * TIPS.length) | 0;
  const nextTip = () => { tip.classList.add('swap'); setTimeout(() => { tip.textContent = TIPS[t++ % TIPS.length]; tip.classList.remove('swap'); }, 400); };
  tip.textContent = TIPS[t++ % TIPS.length];
  show(0);
  const a = setInterval(() => show(cur + 1), HOLD), b = setInterval(nextTip, TIP_HOLD);
  const watch = setInterval(() => { if (root.classList.contains('hidden')) { clearInterval(a); clearInterval(b); clearInterval(watch); box.textContent = ''; } }, 500);
}

// Start-up failed: replace the progress bar with a plain explanation and a way to retry, instead of a bar stuck at 0%.
// kind 'webgl': no WebGL 2 (3D graphics off, blocked, or no driver support); anything else: an error message.
export function showLoadError(kind, detail) {
  const root = document.getElementById('loading'); if (!root || root.querySelector('.ls-error')) return;
  root.classList.remove('hidden'); root.classList.add('failed');
  const box = document.createElement('div'); box.className = 'ls-error'; box.setAttribute('role', 'alert');
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  if (kind === 'webgl') {
    box.append(el('div', 'ls-errhead', '3D GRAPHICS ARE OFF'),
      el('p', 'ls-errtext', 'Beacon of the Dead runs on WebGL 2, the 3D graphics in your browser, and this browser has it switched off or blocked right now.'));
    const ol = el('ol', 'ls-errsteps');
    for (const [b, t] of [['Turn on graphics acceleration.', ' Chrome or Edge: Settings > System > "Use graphics acceleration when available", then relaunch. Firefox: Settings > General > Performance.'],
      ['Update your graphics driver', ' from your PC or GPU maker, then restart the browser.'],
      ['Still nothing?', ' Try another up-to-date browser (Chrome, Edge or Firefox).']]) { const li = el('li'); li.append(el('b', '', b), t); ol.append(li); }
    box.append(ol);
  } else {
    box.append(el('div', 'ls-errhead', 'THE GAME COULDN’T START'),
      el('p', 'ls-errtext', 'Something went wrong while loading. Trying again usually fixes it; if not, restart the browser.'));
    if (detail) box.append(el('p', 'ls-errdetail', String(detail).slice(0, 240)));
  }
  const btn = el('button', 'ls-errbtn', 'TRY AGAIN'); btn.type = 'button'; btn.addEventListener('click', () => location.reload());
  box.append(btn); root.append(box); btn.focus();
}
