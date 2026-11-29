// Steamworks bridge for the Electron main process. Only active when a Steam App ID is known;
// everything is a no-op otherwise, so the desktop build also runs outside Steam.
const fs = require('fs');
const path = require('path');
const { app } = require('electron');

let client = null;

function readAppId() {
  // Steam sets SteamAppId when it launches the game; STEAM_APP_ID / steam_appid.txt are for local testing.
  const fromEnv = process.env.STEAM_APP_ID || process.env.SteamAppId;
  if (fromEnv) return fromEnv.trim();
  for (const dir of [path.dirname(process.execPath), process.cwd()]) {
    try { return fs.readFileSync(path.join(dir, 'steam_appid.txt'), 'utf8').trim(); } catch {}
  }
  return '';
}

// Returns false when the app should quit because Steam is relaunching it.
function initSteam() {
  const raw = readAppId(); const appId = Number(raw);
  if (!raw || !Number.isInteger(appId) || appId <= 0) return true;
  // 480 is Valve's public test app (Spacewar): fine for local testing, never for a shipped build.
  if (appId === 480 && app.isPackaged) { console.warn('[steam] refusing test App ID 480 in a packaged build'); return true; }
  let steamworks;
  try { steamworks = require('steamworks.js'); } catch (e) { console.warn('[steam] steamworks.js unavailable:', e.message); return true; }
  try {
    // A packaged build started outside Steam gets relaunched through Steam so ownership/overlay work.
    if (app.isPackaged && steamworks.restartAppIfNecessary(appId)) return false;
    client = steamworks.init(appId);
    steamworks.electronEnableSteamOverlay();
    console.log('[steam] initialised for app', appId);
  } catch (e) { client = null; console.warn('[steam] init failed (is Steam running?):', e.message); }
  return true;
}

const ID_RE = /^[A-Z0-9_]{1,64}$/;

function unlockAchievement(id) {
  if (!client || typeof id !== 'string' || !ID_RE.test(id)) return false;
  try { return client.achievement.isActivated(id) || client.achievement.activate(id); } catch { return false; }
}

function setStat(name, value) {
  if (!client || typeof name !== 'string' || !ID_RE.test(name) || !Number.isFinite(value)) return false;
  try { return client.stats.setInt(name, Math.trunc(value)) && client.stats.store(); } catch { return false; }
}

module.exports = { initSteam, unlockAchievement, setStat, isSteam: () => !!client };
