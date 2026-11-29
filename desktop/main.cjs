// Electron shell for the Windows/Steam build. Serves dist/ through a privileged app:// scheme so the game's
// root-absolute asset URLs ('/models/...', '/textures/...') work exactly as on the web.
const { app, BrowserWindow, Menu, protocol, net, ipcMain, session } = require('electron');
const path = require('path');
const { pathToFileURL } = require('url');
const steam = require('./steam.cjs');

const DIST = path.join(__dirname, '..', 'dist');
const ORIGIN = 'app://game';
const devArg = process.argv.find((a) => a.startsWith('--dev-server='));
const DEV_URL = !app.isPackaged && devArg ? devArg.slice('--dev-server='.length) : null;

// Prefer the discrete GPU on dual-GPU laptops; ignore the blocklist so older but working drivers keep WebGL
// on the GPU instead of falling back to the (unplayably slow) software rasterizer.
app.commandLine.appendSwitch('force_high_performance_gpu');
app.commandLine.appendSwitch('ignore-gpu-blocklist');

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
  // Only what a game needs; deny camera, mic, notifications, etc.
  const allowed = new Set(['pointerLock', 'fullscreen']);
  session.defaultSession.setPermissionRequestHandler((_wc, perm, cb) => cb(allowed.has(perm)));
  session.defaultSession.setPermissionCheckHandler((_wc, perm) => allowed.has(perm));

  ipcMain.on('steam:is', (e) => { e.returnValue = steam.isSteam(); });
  ipcMain.handle('steam:achieve', (_e, id) => steam.unlockAchievement(id));
  ipcMain.handle('steam:stat', (_e, name, value) => steam.setStat(name, value));

  const win = new BrowserWindow({
    title: 'Duskline: Dead Tide', width: 1600, height: 900, minWidth: 960, minHeight: 540,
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

  win.loadURL(DEV_URL || `${ORIGIN}/index.html`);
}

app.on('window-all-closed', () => app.quit());
