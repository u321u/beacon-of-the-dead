// Loading screen: crossfading slideshow of real in-game shots (public/loading/shot*.jpg, captured from the
// running game) with map captions and rotating field notes. Stops itself once #loading is hidden.
// [file, map id, place, subtitle, focus (background-position, keeps the action in frame on narrow screens)]
const SLIDES = [
  ['shot1.jpg', 'harbor', 'THE TERMINAL', 'Sunset container port', '40% center'],
  ['shot2.jpg', 'harbor', 'THE TERMINAL', 'Drowned hounds, turrets live', '25% center'],
  ['shot3.jpg', 'depot', 'ASHFALL DEPOT', 'Night mining town', '50% center'],
  ['shot4.jpg', 'depot', 'ASHFALL DEPOT', 'They come in packs', '55% center'],
  ['shot5.jpg', 'museum', 'BLACKWOOD MUSEUM', 'Indoors, after closing', '45% center'],
  ['shot6.jpg', 'museum', 'BLACKWOOD MUSEUM', 'Nothing stays on display', '25% center'],
  ['shot7.jpg', 'saltmarrow', 'SALTMARROW LIGHTHOUSE', 'Storm island, rising tide', '60% center'],
  ['shot8.jpg', 'saltmarrow', 'SALTMARROW LIGHTHOUSE', 'The tide brings them in', '25% center'],
];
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
  const cap = document.getElementById('lcap'), idx = document.getElementById('lidx'), cnt = document.getElementById('lcount');
  const place = document.getElementById('lplace'), sub = document.getElementById('lsub'), tip = document.getElementById('ltip');
  // the map being loaded leads (hound shot first), the rest follow shuffled
  const map = currentMap(); const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = (Math.random() * (i + 1)) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const mine = SLIDES.map((_, i) => i).filter((i) => SLIDES[i][1] === map).reverse();
  const order = [...mine, ...shuffle(SLIDES.map((_, i) => i).filter((i) => SLIDES[i][1] !== map))];
  const els = order.map((k, n) => { const d = document.createElement('div'); d.className = `ls-slide kb${n % 2}`; d.style.backgroundImage = `url('/loading/${SLIDES[k][0]}')`; d.style.backgroundPosition = SLIDES[k][4]; box.appendChild(d); return d; });
  // preload the next image so a crossfade never shows a half-loaded frame
  const pre = (n) => { const im = new Image(); im.src = `/loading/${SLIDES[order[n % order.length]][0]}`; };
  cnt.textContent = String(SLIDES.length).padStart(2, '0');
  let cur = -1;
  const show = (n) => {
    n %= els.length; if (cur >= 0) els[cur].classList.remove('on');
    const el = els[n]; el.classList.remove('on'); void el.offsetWidth; el.classList.add('on'); cur = n;   // restart the Ken Burns drift
    const [, , p, s] = SLIDES[order[n]];
    cap.classList.add('swap');
    setTimeout(() => { idx.textContent = String(n + 1).padStart(2, '0'); place.textContent = p; sub.textContent = s; cap.classList.remove('swap'); }, 350);
    pre(n + 1);
  };
  let t = (Math.random() * TIPS.length) | 0;
  const nextTip = () => { tip.classList.add('swap'); setTimeout(() => { tip.textContent = TIPS[t++ % TIPS.length]; tip.classList.remove('swap'); }, 400); };
  tip.textContent = TIPS[t++ % TIPS.length];
  show(0);
  const a = setInterval(() => show(cur + 1), HOLD), b = setInterval(nextTip, TIP_HOLD);
  const watch = setInterval(() => { if (root.classList.contains('hidden')) { clearInterval(a); clearInterval(b); clearInterval(watch); box.textContent = ''; } }, 500);
}
