// Electron shell for the Windows/Steam build. Serves dist/ through a privileged app:// scheme so the game's
// root-absolute asset URLs ('/models/...', '/textures/...') work exactly as on the web.
const { app, BrowserWindow, Menu, protocol, net, ipcMain, session } = require('electron');
const path = require('path');
const { pathToFileURL } = require('url');
const fs = require('fs');
const steam = require('./steam.cjs');

const DIST = path.join(__dirname, '..', 'dist');
const ORIGIN = 'app://game';
const devArg = process.argv.find((a) => a.startsWith('--dev-server='));
const DEV_URL = !app.isPackaged && devArg ? devArg.slice('--dev-server='.length) : null;

// Prefer the discrete GPU on dual-GPU laptops; ignore the blocklist so older but working drivers keep WebGL
// on the GPU instead of falling back to the (unplayably slow) software rasterizer.
app.commandLine.appendSwitch('force_high_performance_gpu');
app.commandLine.appendSwitch('ignore-gpu-blocklist');

// The game used to be called "Duskline Dead Tide": an install from then keeps its save folder (settings, progress and
// high scores live in its localStorage) instead of starting over under the new name.
try { const old = path.join(app.getPath('appData'), 'Duskline Dead Tide'); if (fs.existsSync(old) && !fs.existsSync(app.getPath('userData'))) app.setPath('userData', old); } catch {}

// Graphics backend: ANGLE on Vulkan compiles the game's shaders in parallel and cut the cold start from ~25 s to
// ~10 s on the test laptop (Direct3D 11 compiles them one by one). If WebGL does not come up on Vulkan, the choice is
// remembered and the game relaunches on Chromium's default backend. Override: --angle=d3d11|gl|vulkan|default.
const GPU_FILE = path.join(app.getPath('userData'), 'gpu.json');
const gpuPref = (() => { try { return JSON.parse(fs.readFileSync(GPU_FILE, 'utf8')); } catch { return {}; } })();
const angleArg = (process.argv.find((a) => a.startsWith('--angle=')) || '').slice(8);
const ANGLE = angleArg || (gpuPref.vulkanFailed ? 'default' : 'vulkan');
if (ANGLE !== 'default') app.commandLine.appendSwitch('use-angle', ANGLE);
function vulkanFailed() { try { fs.mkdirSync(path.dirname(GPU_FILE), { recursive: true }); fs.writeFileSync(GPU_FILE, JSON.stringify({ ...gpuPref, vulkanFailed: true })); } catch {} app.relaunch(); app.exit(0); }

protocol.registerSchemesAsPrivileged([{ scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true, corsEnabled: true } }]);

// a shipped build must not expose a debugger: Chromium honours this switch from the command line, so refuse to run with it
if (app.isPackaged && ['remote-debugging-port', 'remote-debugging-pipe', 'inspect', 'inspect-brk'].some((s) => app.commandLine.hasSwitch(s))) app.exit(1);
else if (!app.requestSingleInstanceLock()) app.quit();
else if (!steam.initSteam()) app.quit();
else app.whenReady().then(start);

function serveDist() {
  protocol.handle('app', async (req) => {
    const { pathname } = new URL(req.url);
    const rel = decodeURIComponent(pathname === '/' ? '/index.html' : pathname);
    const file = path.normalize(path.join(DIST, rel));
    if (!file.startsWith(DIST + path.sep)) return new Response('Forbidden', { status: 403 });
    try { return await net.fetch(pathToFileURL(file).toString()); } catch { return new Response('Not found', { status: 404 }); }
  });
}

function start() {
  Menu.setApplicationMenu(null);
  if (!DEV_URL) serveDist();
  // Only what a game needs: the microphone (audio only, for co-op voice chat); deny camera, notifications, etc.
  const allowed = new Set(['pointerLock', 'fullscreen']);
  const audioOnly = (d) => !!d && Array.isArray(d.mediaTypes) && d.mediaTypes.length > 0 && d.mediaTypes.every((t) => t === 'audio');
  session.defaultSession.setPermissionRequestHandler((_wc, perm, cb, details) => cb(allowed.has(perm) || (perm === 'media' && audioOnly(details))));
  session.defaultSession.setPermissionCheckHandler((_wc, perm, _origin, details) => allowed.has(perm) || (perm === 'media' && (!details || !details.mediaType || details.mediaType === 'audio')));

  ipcMain.on('steam:is', (e) => { e.returnValue = steam.isSteam(); });
  ipcMain.handle('steam:achieve', (_e, id) => steam.unlockAchievement(id));
  ipcMain.handle('steam:stat', (_e, name, value) => steam.setStat(name, value));

  const win = new BrowserWindow({
    title: 'Beacon of the Dead', width: 1600, height: 900, minWidth: 960, minHeight: 540,
    fullscreen: true, autoHideMenuBar: true, backgroundColor: '#140c10', show: false,
    icon: path.join(__dirname, 'icon.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true,
      devTools: !app.isPackaged, backgroundThrottling: false, spellcheck: false,
    },
  });
  win.once('ready-to-show', () => win.show());
  win.on('page-title-updated', (e) => e.preventDefault());

  // F11 / Alt+Enter toggle windowed mode.
  win.webContents.on('before-input-event', (e, input) => {
    if (input.type !== 'keyDown') return;
    if (input.key === 'F11' || (input.alt && input.key === 'Enter')) { e.preventDefault(); win.setFullScreen(!win.isFullScreen()); }
  });

  // Stay on the game origin (map select reloads the page with ?map=); no popups.
  const home = DEV_URL ? new URL(DEV_URL).origin : ORIGIN;
  win.webContents.on('will-navigate', (e, url) => { if (new URL(url).origin !== home) e.preventDefault(); });
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));

  // Vulkan check: no WebGL 2 context (or a dead GPU process) on the Vulkan backend -> fall back for good
  if (ANGLE === 'vulkan' && !angleArg) {
    win.webContents.once('did-finish-load', async () => {
      const ok = await win.webContents.executeJavaScript("!!document.createElement('canvas').getContext('webgl2')").catch(() => false);
      if (!ok) vulkanFailed();
    });
    app.on('child-process-gone', (_e, d) => { if (d.type === 'GPU' && d.reason !== 'clean-exit' && !gpuPref.vulkanFailed) vulkanFailed(); });
  }
  const mapArg = (process.argv.find((a) => a.startsWith('--map=')) || '').slice(6).replace(/[^a-z]/g, ''); // test hook: start on a given map
  win.loadURL(DEV_URL || `${ORIGIN}/index.html${mapArg ? `?map=${mapArg}` : ''}`);
}

app.on('window-all-closed', () => app.quit());
