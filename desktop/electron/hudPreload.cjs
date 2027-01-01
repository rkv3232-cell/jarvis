'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('jarvisHud', {
  onState: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = (_e, state) => cb(state);
    ipcRenderer.on('jarvis-hud:state', handler);
    return () => ipcRenderer.removeListener('jarvis-hud:state', handler);
  },
  openMain: () => ipcRenderer.send('jarvis-hud:open-main'),
  hidePet: () => ipcRenderer.send('jarvis-hud:hide'),
  sendCommand: (text) => ipcRenderer.send('jarvis-hud:command', String(text || '').slice(0, 300)),
  toggleMute: (muted) => ipcRenderer.send('jarvis-hud:toggle-mute', Boolean(muted)),
  emergencyStop: () => ipcRenderer.send('jarvis-hud:emergency-stop'),
});
