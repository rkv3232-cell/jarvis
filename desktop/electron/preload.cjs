'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('jarvisApi', {
  isElectron: true,
  getMeta: () => ipcRenderer.invoke('jarvis:get-meta'),
  apiRequest: (req) => ipcRenderer.invoke('jarvis:api', req),
  loadPrefs: () => ipcRenderer.invoke('jarvis:prefs:load'),
  savePrefs: (partial) => ipcRenderer.invoke('jarvis:prefs:save', partial),
  togglePet: (show) => ipcRenderer.invoke('jarvis:pet:toggle', Boolean(show)),
  setPetState: (state) => ipcRenderer.invoke('jarvis:pet:state', state),
  setPetOptions: (opts) => ipcRenderer.invoke('jarvis:pet:options', opts),
  inspectPet: () => ipcRenderer.invoke('jarvis:pet:inspect'),
  windowAction: (action) => ipcRenderer.invoke('jarvis:window:action', String(action || '')),
  onPetCommand: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = (_e, data) => cb(String((data && data.text) || ''));
    ipcRenderer.on('jarvis:pet-command', handler);
    return () => ipcRenderer.removeListener('jarvis:pet-command', handler);
  },
  pickDocument: () => ipcRenderer.invoke('jarvis:doc:pick'),
  emergencyStop: () => ipcRenderer.invoke('jarvis:emergency-stop'),
  startChatStream: (payload) => ipcRenderer.invoke('jarvis:chat-stream-start', payload),
  stopChatStream: (streamId) => ipcRenderer.invoke('jarvis:chat-stream-stop', String(streamId || '')),
  onStreamEvent: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = (_e, data) => cb(data);
    ipcRenderer.on('jarvis:stream-event', handler);
    return () => ipcRenderer.removeListener('jarvis:stream-event', handler);
  },
  onTaskEvent: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = (_e, data) => cb(data);
    ipcRenderer.on('jarvis:task-event', handler);
    return () => ipcRenderer.removeListener('jarvis:task-event', handler);
  },
  onWsStatus: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = (_e, data) => cb(String((data && data.status) || 'disconnected'));
    ipcRenderer.on('jarvis:ws-status', handler);
    return () => ipcRenderer.removeListener('jarvis:ws-status', handler);
  },
  quitApp: () => ipcRenderer.invoke('jarvis:app:quit'),
  onVisibilityChange: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = (_e, data) => cb(Boolean(data && data.hidden));
    ipcRenderer.on('jarvis:visibility', handler);
    return () => ipcRenderer.removeListener('jarvis:visibility', handler);
  },
  onEmergencyStopRequested: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = () => cb();
    ipcRenderer.on('jarvis:emergency-stop-requested', handler);
    return () => ipcRenderer.removeListener('jarvis:emergency-stop-requested', handler);
  },
  onMutedChange: (cb) => {
    if (typeof cb !== 'function') return () => {};
    const handler = (_e, data) => cb(Boolean(data && data.muted));
    ipcRenderer.on('jarvis:muted', handler);
    return () => ipcRenderer.removeListener('jarvis:muted', handler);
  },
});
