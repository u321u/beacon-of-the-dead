import { chromium } from 'playwright';
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage(); const errs = [];
p.on('pageerror', (e) => errs.push(e.message + '\n' + (e.stack || '').split('\n').slice(0, 5).join('\n'))); p.on('console', (m) => { if (m.type() === 'error') errs.push(m.text()); });
await p.goto('http://localhost:5179/'); await p.waitForTimeout(25000);
console.log(await p.evaluate(() => document.getElementById('ltext').textContent + ' | state=' + (window.__game && window.__game.state)));
console.log(errs.join('\n---\n')); await b.close();
