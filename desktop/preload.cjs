// Sandboxed preload: exposes only the Steam calls the game uses, nothing else from Node/Electron.
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('duskSteam', {
  isSteam: ipcRenderer.sendSync('steam:is'),
  unlockAchievement: (id) => ipcRenderer.invoke('steam:achieve', String(id)),
  setStat: (name, value) => ipcRenderer.invoke('steam:stat', String(name), Number(value)),
});
