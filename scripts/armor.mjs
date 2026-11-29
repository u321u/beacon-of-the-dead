import { chromium } from 'playwright';
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage();
await page.goto('http://localhost:5179/');
await page.waitForFunction(() => window.__game && window.__game.state === 'title', null, { timeout: 120000 });
console.log(await page.evaluate(() => {
  const g = window.__game; g.startMode('survival'); g.state = 'playing'; const P = g.player;
  for (const b of g.bots) b.remove(); g.bots = []; g.entities = [P]; g.mode.queue = []; g.mode.state = 'hold'; g.timers = [];
  const A = { moveX: 0, moveY: 0, lookX: 0, lookY: 0, rawDX: 0, rawDY: 0, slot: -1, cycle: 0 };
  const sim = (s) => { for (let i = 0; i < s * 60; i++) g._play(1 / 60, 1 / 60, A); };
  const r = {};
  g.damage(P, 100, { source: null, from: P.pos.clone().setX(5) }); r.hit = P.armor;
  sim(0.95); r.t095 = +P.armor.toFixed(1); sim(0.1); r.t105 = +P.armor.toFixed(1); sim(1); r.t205 = +P.armor.toFixed(1); r.rate = +((r.t205 - r.t105)).toFixed(1);
  sim(2); r.full = P.armor;
  g.damage(P, 170, { source: null, from: P.pos.clone().setX(5) }); r.broken = P.armorBroken; r.hp = P.hp; r.armorState = document.getElementById('armorstate').textContent;
  // player damage multiplier
  const { Bot } = { Bot: g.bots.constructor };
  return r;
}));
await browser.close();
