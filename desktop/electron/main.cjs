'use strict';

/**
 * J.A.R.V.I.S 08 Desktop — Hardened Electron Main Process (v0.6.0)
 *
 * Security guarantees:
 * - contextIsolation: true, nodeIntegration: false, sandbox: true on EVERY window.
 * - JARVIS_CORE_TOKEN lives ONLY in this main process memory — NEVER exposed to renderer or localStorage.
 * - Renderer communicates strictly through allowlisted IPC routes (jarvis:api, jarvis:prefs, jarvis:pet, etc.).
 * - Blocks arbitrary navigation and popup windows.
 * - Private camera OFF and zero silent screen-capture IPC channels.
 * - Zero global disruptive shortcuts (uses safe local window menu/shortcuts only).
 */

const { app, BrowserWindow, ipcMain, dialog, Menu, screen } = require('electron');
const path = require('node:path');
const fs = require('node:fs');
const crypto = require('node:crypto');

const DESKTOP_VERSION = '1.0.0-rc4';
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
const ALLOWED_DOC_EXTS = new Set(['.txt', '.md', '.csv', '.json', '.pdf', '.docx', '.xlsx']);
const http = require('node:http');
const https = require('node:https');

const activeStreams = new Map(); // streamId -> AbortController
let taskWsSocket = null;
let taskWsReconnectTimer = null;
let taskWsBackoffMs = 1000;
let taskWsStopped = false;
let taskWsStatus = 'disconnected';
const seenTaskEventKeys = new Set();

const DEFAULT_PREFS = {
  theme: 'dark',
  displayMode: 'hud', // 'hud' | 'focus' | 'cockpit' | 'minimal' | 'conversation' | 'companion'
  defaultTarget: 'AUTO', // 'AUTO' | 'LAPTOP' | 'PC' | 'MOBILE'
  lowResourceMode: false,
  reducedMotion: false,
  rendererPreference: 'auto', // 'auto' | 'robot-3d' | 'canvas-orb-2d'
  privacyMode: 'local_only', // 'local_only' | 'cloud_chat' | 'private_session' (NEVER auto-enabled!)
  includeSafeHistory: false,
  manualModel: '',
  voiceEnabled: false,
  ttsOutputMode: 'short_summary',
  ttsVoiceId: '',
  ttsRate: 0,
  ttsVolume: 0.85,
  explicitAudioConsent: false,
  petEnabled: false,
  petAlwaysOnTop: true,
  petClickThrough: false,
  petDockEdge: 'none', // 'none' | 'left' | 'right'
  petX: null,
  petY: null,
};

function sanitizeBrainUrl(rawUrl) {
  const fallback = 'http://127.0.0.1:8788';
  if (!rawUrl || typeof rawUrl !== 'string') return fallback;
  try {
    const parsed = new URL(rawUrl.trim());
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return fallback;
    if (parsed.username || parsed.password) return fallback;
    return `${parsed.protocol}//${parsed.host}`;
  } catch {
    return fallback;
  }
}

const config = {
  brainUrl: sanitizeBrainUrl(process.env.JARVIS_BRAIN_URL || 'http://127.0.0.1:8788'),
  // Held strictly in main process memory; never returned to renderer!
  authToken: String(process.env.JARVIS_CORE_TOKEN || '').trim(),
  qaMode: process.env.JARVIS_QA_MODE === '1',
};

let mainWindow = null;
let petWindow = null;
let petClickThroughState = false;
let isMuted = false;

function getPrefsPath() {
  return path.join(app.getPath('userData'), 'jarvis_desktop_prefs.json');
}

function loadPrefs() {
  try {
    const p = getPrefsPath();
    if (!fs.existsSync(p)) return { ...DEFAULT_PREFS };
    const raw = JSON.parse(fs.readFileSync(p, 'utf8'));
    const theme = raw.theme === 'light' ? 'light' : 'dark';
    const validModes = ['hud', 'focus', 'cockpit', 'minimal', 'conversation', 'companion'];
    const displayMode = validModes.includes(raw.displayMode) ? raw.displayMode : 'hud';
    const defaultTarget = ['AUTO', 'LAPTOP', 'PC', 'MOBILE'].includes(raw.defaultTarget) ? raw.defaultTarget : 'AUTO';
    const rendererPreference = ['auto', 'robot-3d', 'canvas-orb-2d'].includes(raw.rendererPreference) ? raw.rendererPreference : 'auto';
    const privacyMode = ['local_only', 'cloud_chat', 'private_session'].includes(raw.privacyMode) ? raw.privacyMode : 'local_only';
    const petDockEdge = ['none', 'left', 'right'].includes(raw.petDockEdge) ? raw.petDockEdge : 'none';
    return {
      theme,
      displayMode,
      defaultTarget,
      lowResourceMode: Boolean(raw.lowResourceMode),
      reducedMotion: Boolean(raw.reducedMotion),
      rendererPreference,
      privacyMode,
      includeSafeHistory: Boolean(raw.includeSafeHistory),
      manualModel: typeof raw.manualModel === 'string' ? raw.manualModel.slice(0, 160) : '',
      voiceEnabled: Boolean(raw.voiceEnabled),
      ttsOutputMode: ['text_only', 'voice_commands_only', 'short_summary', 'speak_all'].includes(raw.ttsOutputMode) ? raw.ttsOutputMode : 'short_summary',
      ttsVoiceId: typeof raw.ttsVoiceId === 'string' ? raw.ttsVoiceId.slice(0, 160) : '',
      ttsRate: typeof raw.ttsRate === 'number' && Number.isFinite(raw.ttsRate) ? Math.max(-6, Math.min(6, Math.round(raw.ttsRate))) : 0,
      ttsVolume: typeof raw.ttsVolume === 'number' && Number.isFinite(raw.ttsVolume) ? Math.max(0, Math.min(1, raw.ttsVolume)) : 0.85,
      explicitAudioConsent: Boolean(raw.explicitAudioConsent),
      petEnabled: Boolean(raw.petEnabled),
      petAlwaysOnTop: raw.petAlwaysOnTop !== false,
      petClickThrough: Boolean(raw.petClickThrough),
      petDockEdge,
      petX: typeof raw.petX === 'number' ? raw.petX : null,
      petY: typeof raw.petY === 'number' ? raw.petY : null,
    };
  } catch {
    return { ...DEFAULT_PREFS };
  }
}

function savePrefs(partial) {
  const cur = loadPrefs();
  const next = { ...cur };
  if (partial && typeof partial === 'object') {
    if (partial.theme === 'light' || partial.theme === 'dark') next.theme = partial.theme;
    if (['hud', 'focus', 'cockpit', 'minimal', 'conversation', 'companion'].includes(partial.displayMode)) next.displayMode = partial.displayMode;
    if (['AUTO', 'LAPTOP', 'PC', 'MOBILE'].includes(partial.defaultTarget)) next.defaultTarget = partial.defaultTarget;
    if (['auto', 'robot-3d', 'canvas-orb-2d'].includes(partial.rendererPreference)) next.rendererPreference = partial.rendererPreference;
    if (['local_only', 'cloud_chat', 'private_session'].includes(partial.privacyMode)) next.privacyMode = partial.privacyMode;
    if (typeof partial.includeSafeHistory === 'boolean') next.includeSafeHistory = partial.includeSafeHistory;
    if (typeof partial.manualModel === 'string') next.manualModel = partial.manualModel.slice(0, 160);
    if (typeof partial.voiceEnabled === 'boolean') next.voiceEnabled = partial.voiceEnabled;
    if (['text_only', 'voice_commands_only', 'short_summary', 'speak_all'].includes(partial.ttsOutputMode)) next.ttsOutputMode = partial.ttsOutputMode;
    if (typeof partial.ttsVoiceId === 'string') next.ttsVoiceId = partial.ttsVoiceId.slice(0, 160);
    if (typeof partial.ttsRate === 'number' && Number.isFinite(partial.ttsRate)) next.ttsRate = Math.max(-6, Math.min(6, Math.round(partial.ttsRate)));
    if (typeof partial.ttsVolume === 'number' && Number.isFinite(partial.ttsVolume)) next.ttsVolume = Math.max(0, Math.min(1, partial.ttsVolume));
    if (typeof partial.explicitAudioConsent === 'boolean') next.explicitAudioConsent = partial.explicitAudioConsent;
    if (['none', 'left', 'right'].includes(partial.petDockEdge)) next.petDockEdge = partial.petDockEdge;
    if (typeof partial.lowResourceMode === 'boolean') next.lowResourceMode = partial.lowResourceMode;
    if (typeof partial.reducedMotion === 'boolean') next.reducedMotion = partial.reducedMotion;
    if (typeof partial.petEnabled === 'boolean') next.petEnabled = partial.petEnabled;
    if (typeof partial.petAlwaysOnTop === 'boolean') next.petAlwaysOnTop = partial.petAlwaysOnTop;
    if (typeof partial.petClickThrough === 'boolean') next.petClickThrough = partial.petClickThrough;
    if (typeof partial.petX === 'number' && Number.isFinite(partial.petX)) next.petX = Math.round(partial.petX);
    if (typeof partial.petY === 'number' && Number.isFinite(partial.petY)) next.petY = Math.round(partial.petY);
  }
  const p = getPrefsPath();
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, JSON.stringify(next, null, 2), 'utf8');
  return next;
}

const ALLOWED_ROUTE_PATTERNS = [
  { method: 'GET', re: /^\/health$/ },
  { method: 'GET', re: /^\/ready$/ },
  { method: 'GET', re: /^\/api\/version$/ },
  { method: 'GET', re: /^\/api\/capabilities$/ },
  { method: 'GET', re: /^\/api\/capabilities\/dashboard$/ },
  { method: 'POST', re: /^\/api\/commands$/ },
  { method: 'GET', re: /^\/api\/tasks(\?.*)?$/ },
  { method: 'GET', re: /^\/api\/tasks\/task-[a-zA-Z0-9-]+$/ },
  { method: 'GET', re: /^\/api\/tasks\/task-[a-zA-Z0-9-]+\/events$/ },
  { method: 'POST', re: /^\/api\/tasks\/task-[a-zA-Z0-9-]+\/cancel$/ },
  { method: 'GET', re: /^\/api\/devices$/ },
  { method: 'GET', re: /^\/api\/mesh\/health$/ },
  { method: 'GET', re: /^\/api\/providers\/status$/ },
  { method: 'GET', re: /^\/api\/providers\/capabilities$/ },
  { method: 'GET', re: /^\/api\/providers\/config$/ },
  { method: 'GET', re: /^\/api\/providers\/free-models(\?.*)?$/ },
  { method: 'GET', re: /^\/api\/models\/registry$/ },
  { method: 'GET', re: /^\/api\/voice\/status$/ },
  { method: 'POST', re: /^\/api\/voice\/transcribe$/ },
  { method: 'POST', re: /^\/api\/voice\/speak$/ },
  { method: 'POST', re: /^\/api\/voice\/cancel$/ },
  { method: 'GET', re: /^\/api\/computer\/status$/ },
  { method: 'GET', re: /^\/api\/computer\/windows$/ },
  { method: 'GET', re: /^\/api\/computer\/windows\/\d+\/controls$/ },
  { method: 'GET', re: /^\/api\/computer\/windows\/\d+\/a11y$/ },
  { method: 'POST', re: /^\/api\/computer\/window-action$/ },
  { method: 'GET', re: /^\/api\/computer\/telemetry$/ },
  { method: 'POST', re: /^\/api\/computer\/capture$/ },
  { method: 'POST', re: /^\/api\/computer\/capture\/crop$/ },
  { method: 'POST', re: /^\/api\/computer\/capture\/(frm|crop)-[a-zA-Z0-9]+\/discard$/ },
  { method: 'POST', re: /^\/api\/computer\/pause$/ },
  { method: 'POST', re: /^\/api\/computer\/resume$/ },
  { method: 'POST', re: /^\/api\/computer\/workflows\/run$/ },
  { method: 'POST', re: /^\/api\/computer\/files$/ },
  { method: 'POST', re: /^\/api\/computer\/cancel$/ },
  { method: 'POST', re: /^\/api\/providers\/configure$/ },
  { method: 'POST', re: /^\/api\/providers\/[a-z_]+\/remove-key$/ },
  { method: 'POST', re: /^\/api\/providers\/[a-z_]+\/discover$/ },
  { method: 'POST', re: /^\/api\/providers\/[a-z_]+\/test-connection$/ },
  { method: 'POST', re: /^\/api\/providers\/[a-z_]+\/test-generation$/ },
  { method: 'GET', re: /^\/api\/skills$/ },
  { method: 'GET', re: /^\/api\/system\/status$/ },
  { method: 'POST', re: /^\/api\/chat$/ },
  { method: 'POST', re: /^\/api\/chat\/stream$/ },
  { method: 'GET', re: /^\/api\/conversations(\?.*)?$/ },
  { method: 'GET', re: /^\/api\/conversations\/[a-zA-Z0-9_-]+(\?.*)?$/ },
  { method: 'POST', re: /^\/api\/conversations\/[a-zA-Z0-9_-]+\/rename$/ },
  { method: 'GET', re: /^\/api\/memory\/search(\?.*)?$/ },
  { method: 'POST', re: /^\/api\/memory$/ },
  { method: 'POST', re: /^\/api\/documents\/analyze$/ },
  { method: 'GET', re: /^\/api\/reminders$/ },
  { method: 'POST', re: /^\/api\/reminders$/ },
  { method: 'POST', re: /^\/api\/reminders\/rem-[a-zA-Z0-9-]+\/cancel$/ },
  { method: 'GET', re: /^\/api\/scheduler\/status$/ },
  { method: 'GET', re: /^\/api\/channels\/status$/ },
  { method: 'GET', re: /^\/api\/adapters\/status$/ },
  { method: 'POST', re: /^\/api\/research\/fetch$/ },
];

function isRouteAllowed(method, apiPath) {
  if (typeof apiPath !== 'string' || !apiPath.startsWith('/') || apiPath.includes('..')) return false;
  return ALLOWED_ROUTE_PATTERNS.some((p) => p.method === method && p.re.test(apiPath));
}

async function performBackendFetch({ method, apiPath, body, timeoutMs = 15000, requestId }) {
  const normMethod = String(method || 'GET').toUpperCase();
  if (!isRouteAllowed(normMethod, apiPath)) {
    return { ok: false, status: 403, errorCode: 'ROUTE_NOT_ALLOWED', message: 'IPC route allowlist mein nahi hai.' };
  }

  const reqId = typeof requestId === 'string' && requestId.trim() ? requestId.trim().slice(0, 80) : `desk-${crypto.randomBytes(6).toString('hex')}`;
  const controller = new AbortController();
  const clampedTimeout = Math.max(1000, Math.min(Number(timeoutMs) || 15000, 30000));
  const timer = setTimeout(() => controller.abort(), clampedTimeout);
  const headers = { 'X-Request-ID': reqId };
  if (config.authToken) headers.Authorization = `Bearer ${config.authToken}`;
  if (body !== undefined && normMethod !== 'GET') headers['Content-Type'] = 'application/json';

  try {
    const resp = await fetch(`${config.brainUrl}${apiPath}`, {
      method: normMethod,
      headers,
      body: body !== undefined && normMethod !== 'GET' ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
    const text = await resp.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = { rawText: text.slice(0, 12000) };
    }
    if (!resp.ok) {
      let errorCode = 'HTTP_ERROR';
      if (resp.status === 401) errorCode = 'AUTH_FAILED';
      else if (resp.status === 503 && String(data?.detail || '').toLowerCase().includes('token')) errorCode = 'AUTH_REQUIRED';
      else if (resp.status === 409) errorCode = 'CONFLICT';
      else if (resp.status === 422) errorCode = 'VALIDATION_ERROR';
      return {
        ok: false,
        status: resp.status,
        errorCode,
        requestId: reqId,
        data,
        message: (data && (data.detail || data.message || data.error_code)) || `HTTP ${resp.status}`,
      };
    }
    return { ok: true, status: resp.status, requestId: reqId, data };
  } catch (err) {
    if (err && err.name === 'AbortError') {
      return { ok: false, status: 0, errorCode: 'TIMEOUT', requestId: reqId, message: 'Backend request timed out.' };
    }
    return { ok: false, status: 0, errorCode: 'OFFLINE', requestId: reqId, message: 'JARVIS Core backend offline ya unreachable hai.' };
  } finally {
    clearTimeout(timer);
  }
}

function lockDownNavigation(win) {
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.webContents.on('will-navigate', (event, targetUrl) => {
    const isLocalFile = targetUrl.startsWith('file://');
    const isLocalDev = targetUrl.startsWith('http://127.0.0.1:5173');
    if (!isLocalFile && !isLocalDev) {
      event.preventDefault();
    }
  });
}

function sendPetState(payload) {
  if (petWindow && !petWindow.isDestroyed()) {
    petWindow.webContents.send('jarvis-hud:state', payload);
  }
}

function clampPetPosition(x, y, winW, winH, dockEdge) {
  const primary = screen.getPrimaryDisplay().workArea;
  const displays = screen.getAllDisplays().map((d) => d.workArea);
  let target = primary;
  if (typeof x === 'number' && typeof y === 'number') {
    const match = displays.find((b) => x >= b.x - 40 && x <= b.x + b.width + 40 && y >= b.y - 40 && y <= b.y + b.height + 40);
    if (match) target = match;
  }
  let outX = typeof x === 'number' ? x : target.x + target.width - winW - 24;
  let outY = typeof y === 'number' ? y : target.y + target.height - winH - 24;
  if (dockEdge === 'left') outX = target.x + 8;
  else if (dockEdge === 'right') outX = target.x + target.width - winW - 8;
  outX = Math.max(target.x, Math.min(outX, target.x + target.width - winW));
  outY = Math.max(target.y, Math.min(outY, target.y + target.height - winH));
  return { x: Math.round(outX), y: Math.round(outY) };
}

function createPetWindow() {
  if (petWindow && !petWindow.isDestroyed()) {
    petWindow.show();
    return;
  }
  const prefs = loadPrefs();
  const winW = 228;
  const winH = 252;
  const pos = clampPetPosition(prefs.petX, prefs.petY, winW, winH, prefs.petDockEdge);
  petWindow = new BrowserWindow({
    width: winW,
    height: winH,
    x: pos.x,
    y: pos.y,
    frame: false,
    transparent: true,
    alwaysOnTop: prefs.petAlwaysOnTop !== false,
    resizable: false,
    skipTaskbar: true,
    focusable: true,
    webPreferences: {
      preload: path.join(__dirname, 'hudPreload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
    },
  });
  if (prefs.petClickThrough) {
    petWindow.setIgnoreMouseEvents(true, { forward: true });
    petClickThroughState = true;
  } else {
    petClickThroughState = false;
  }
  lockDownNavigation(petWindow);
  petWindow.loadFile(path.join(__dirname, 'hud.html'));
  petWindow.on('moved', () => {
    if (!petWindow || petWindow.isDestroyed()) return;
    const [bx, by] = petWindow.getPosition();
    savePrefs({ petX: bx, petY: by });
  });
  petWindow.on('closed', () => {
    petWindow = null;
  });
}

function closePetWindow() {
  if (petWindow && !petWindow.isDestroyed()) {
    petWindow.close();
    petWindow = null;
  }
}

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 520,
    minHeight: 540,
    backgroundColor: '#020408',
    title: 'J.A.R.V.I.S 08 — Desktop Command Center',
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
    },
  });
  Menu.setApplicationMenu(null);
  lockDownNavigation(mainWindow);

  const distIndex = path.join(__dirname, '..', 'dist', 'index.html');
  const devUrl = process.env.JARVIS_DESKTOP_DEV_URL;
  if (devUrl && devUrl.startsWith('http://127.0.0.1:5173')) {
    mainWindow.loadURL(devUrl);
  } else if (fs.existsSync(distIndex)) {
    mainWindow.loadFile(distIndex);
  } else {
    mainWindow.loadURL('data:text/html,<h2>JARVIS Desktop dist/ missing. Run npm run build first.</h2>');
  }

  mainWindow.webContents.on('did-finish-load', () => {
    emitTaskWsStatus(taskWsStatus);
  });
  mainWindow.on('minimize', () => {
    mainWindow?.webContents.send('jarvis:visibility', { hidden: true });
  });
  mainWindow.on('restore', () => {
    mainWindow?.webContents.send('jarvis:visibility', { hidden: false });
  });
  mainWindow.on('closed', () => {
    closePetWindow();
    mainWindow = null;
  });
}

// --- Validated IPC Handlers (ZERO secret exposure, ZERO camera/screen hijack) ---

ipcMain.handle('jarvis:get-meta', () => ({
  isElectron: true,
  desktopVersion: DESKTOP_VERSION,
  brainUrl: config.brainUrl,
  authConfigured: Boolean(config.authToken),
  wsStatus: taskWsStatus,
  qaMode: config.qaMode,
  privacy: {
    privateCamera: 'OFF',
    voiceCloning: 'ON HOLD',
    localModels: 'DISABLED',
    paidApis: 'DISABLED',
  },
}));

ipcMain.handle('jarvis:api', async (_event, payload) => {
  if (!payload || typeof payload !== 'object') {
    return { ok: false, status: 400, errorCode: 'BAD_IPC_PAYLOAD', message: 'Invalid IPC payload.' };
  }
  return performBackendFetch(payload);
});

ipcMain.handle('jarvis:prefs:load', () => loadPrefs());
ipcMain.handle('jarvis:prefs:save', (_event, partial) => savePrefs(partial));

ipcMain.handle('jarvis:pet:toggle', (_event, show) => {
  const enable = Boolean(show);
  if (enable) createPetWindow();
  else closePetWindow();
  savePrefs({ petEnabled: enable });
  return { ok: true, open: Boolean(petWindow && !petWindow.isDestroyed()) };
});

ipcMain.handle('jarvis:pet:state', (_event, payload) => {
  if (payload && typeof payload === 'object') {
    sendPetState({
      state: String(payload.state || 'idle').slice(0, 24),
      mode: String(payload.mode || 'HUD').slice(0, 16),
      caption: String(payload.caption || '').slice(0, 140),
      progressPct: Math.max(0, Math.min(100, Number(payload.progressPct || 0))),
    });
  }
  return { ok: true };
});

ipcMain.handle('jarvis:pet:options', (_event, opts) => {
  if (!petWindow || petWindow.isDestroyed() || !opts || typeof opts !== 'object') {
    return { ok: true };
  }
  if (typeof opts.alwaysOnTop === 'boolean') petWindow.setAlwaysOnTop(opts.alwaysOnTop);
  if (typeof opts.clickThrough === 'boolean') {
    petWindow.setIgnoreMouseEvents(opts.clickThrough, { forward: true });
    petClickThroughState = opts.clickThrough;
  }
  if (typeof opts.x === 'number' && typeof opts.y === 'number') {
    const [bw, bh] = petWindow.getSize();
    const p = clampPetPosition(opts.x, opts.y, bw, bh, 'none');
    petWindow.setPosition(p.x, p.y);
    savePrefs({ petX: p.x, petY: p.y });
  }
  if (['none', 'left', 'right'].includes(opts.dockEdge) && opts.dockEdge !== 'none') {
    const [bx, by] = petWindow.getPosition();
    const [bw, bh] = petWindow.getSize();
    const p = clampPetPosition(bx, by, bw, bh, opts.dockEdge);
    petWindow.setPosition(p.x, p.y);
    savePrefs({ petX: p.x, petY: p.y, petDockEdge: opts.dockEdge });
  }
  return { ok: true };
});

ipcMain.handle('jarvis:pet:inspect', () => {
  const open = Boolean(petWindow && !petWindow.isDestroyed());
  if (!open) return { open: false, count: 0 };
  const b = petWindow.getBounds();
  return {
    open: true,
    count: 1,
    bounds: b,
    alwaysOnTop: Boolean(petWindow.isAlwaysOnTop()),
    clickThrough: Boolean(petClickThroughState),
    visible: Boolean(petWindow.isVisible()),
    muted: Boolean(isMuted),
  };
});

ipcMain.handle('jarvis:window:action', (_event, action) => {
  if (!mainWindow || mainWindow.isDestroyed()) return { ok: false };
  if (action === 'minimize') mainWindow.minimize();
  else if (action === 'restore') {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
  }
  return { ok: true, minimized: mainWindow.isMinimized() };
});

ipcMain.handle('jarvis:doc:pick', async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    title: 'Select document for JARVIS Q&A',
    properties: ['openFile'],
    filters: [{ name: 'Supported Documents', extensions: ['txt', 'md', 'csv', 'json', 'pdf', 'docx', 'xlsx'] }],
  });
  if (result.canceled || !result.filePaths.length) {
    return { ok: false, cancelled: true };
  }
  const fp = result.filePaths[0];
  const ext = path.extname(fp).toLowerCase();
  if (!ALLOWED_DOC_EXTS.has(ext)) {
    return { ok: false, errorCode: 'UNSUPPORTED_FORMAT', message: `Unsupported extension: ${ext}` };
  }
  const stat = fs.statSync(fp);
  if (stat.size > MAX_UPLOAD_BYTES) {
    return { ok: false, errorCode: 'DOCUMENT_TOO_LARGE', message: 'Document exceeds 5 MB limit.' };
  }
  const raw = fs.readFileSync(fp);
  return {
    ok: true,
    filename: path.basename(fp),
    sizeBytes: stat.size,
    contentBase64: raw.toString('base64'),
  };
});

function emitTaskWsStatus(status) {
  taskWsStatus = status;
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send('jarvis:ws-status', { status });
  }
}

function connectTaskWebSocket() {
  if (taskWsStopped || !config.authToken || taskWsSocket) return;
  let parsed;
  try {
    parsed = new URL(config.brainUrl);
  } catch {
    return;
  }
  const mod = parsed.protocol === 'https:' ? https : http;
  const wsKey = crypto.randomBytes(16).toString('base64');
  const req = mod.request({
    hostname: parsed.hostname,
    port: parsed.port || (parsed.protocol === 'https:' ? 443 : 80),
    path: '/ws/tasks',
    method: 'GET',
    headers: {
      Connection: 'Upgrade',
      Upgrade: 'websocket',
      'Sec-WebSocket-Key': wsKey,
      'Sec-WebSocket-Version': '13',
      Authorization: `Bearer ${config.authToken}`,
    },
  });

  const scheduleReconnect = () => {
    taskWsSocket = null;
    if (taskWsStopped) return;
    emitTaskWsStatus('reconnecting');
    if (taskWsReconnectTimer) clearTimeout(taskWsReconnectTimer);
    const delay = taskWsBackoffMs;
    taskWsBackoffMs = Math.min(15000, taskWsBackoffMs * 2);
    taskWsReconnectTimer = setTimeout(connectTaskWebSocket, delay);
  };

  req.on('upgrade', (_res, socket) => {
    taskWsSocket = socket;
    taskWsBackoffMs = 1000;
    emitTaskWsStatus('connected');
    let buf = Buffer.alloc(0);

    socket.on('data', (chunk) => {
      buf = Buffer.concat([buf, chunk]);
      while (buf.length >= 2) {
        const opcode = buf[0] & 0x0f;
        let len = buf[1] & 0x7f;
        let offset = 2;
        if (len === 126) {
          if (buf.length < 4) return;
          len = buf.readUInt16BE(2);
          offset = 4;
        } else if (len === 127) {
          if (buf.length < 10) return;
          len = Number(buf.readBigUInt64BE(2));
          offset = 10;
        }
        if (buf.length < offset + len) return;
        const payload = buf.subarray(offset, offset + len);
        buf = buf.subarray(offset + len);
        if (opcode === 0x8) {
          socket.end();
          return;
        }
        if (opcode === 0x1) {
          try {
            const msg = JSON.parse(payload.toString('utf8'));
            if (msg && msg.type === 'task_update' && msg.task_id) {
              const dedupKey = `${msg.task_id}:${msg.state}:${msg.updated_at || ''}`;
              if (seenTaskEventKeys.has(dedupKey)) continue;
              seenTaskEventKeys.add(dedupKey);
              if (seenTaskEventKeys.size > 300) {
                const first = seenTaskEventKeys.values().next().value;
                seenTaskEventKeys.delete(first);
              }
              if (mainWindow && !mainWindow.isDestroyed()) {
                mainWindow.webContents.send('jarvis:task-event', msg);
              }
            }
          } catch {
            // ignore malformed frame
          }
        }
      }
    });
    socket.on('close', scheduleReconnect);
    socket.on('error', scheduleReconnect);
  });

  req.on('error', scheduleReconnect);
  req.on('response', () => scheduleReconnect());
  req.end();
}

function stopTaskWebSocket() {
  taskWsStopped = true;
  if (taskWsReconnectTimer) {
    clearTimeout(taskWsReconnectTimer);
    taskWsReconnectTimer = null;
  }
  if (taskWsSocket) {
    try {
      taskWsSocket.destroy();
    } catch {
      // ignore
    }
    taskWsSocket = null;
  }
}

ipcMain.handle('jarvis:chat-stream-start', async (_event, payload) => {
  if (!payload || typeof payload !== 'object' || typeof payload.streamId !== 'string') {
    return { ok: false, errorCode: 'BAD_STREAM_PAYLOAD' };
  }
  const streamId = payload.streamId.slice(0, 80);
  const prev = activeStreams.get(streamId);
  if (prev) prev.abort();
  const controller = new AbortController();
  activeStreams.set(streamId, controller);

  const sendEv = (eventType, data) => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('jarvis:stream-event', { streamId, event: eventType, data });
    }
  };

  const headers = {
    'Content-Type': 'application/json',
    'X-Request-ID': streamId,
  };
  if (config.authToken) headers.Authorization = `Bearer ${config.authToken}`;

  (async () => {
    try {
      const resp = await fetch(`${config.brainUrl}/api/chat/stream`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          text: String(payload.text || '').trim(),
          conversation_id: payload.conversation_id || undefined,
          target: String(payload.target || 'AUTO'),
          allow_cloud_chat: Boolean(payload.allow_cloud_chat),
          privacy_mode: ['local_only', 'cloud_chat', 'private_session'].includes(payload.privacy_mode) ? payload.privacy_mode : undefined,
          include_safe_history: Boolean(payload.include_safe_history),
          explicit_outbound_approval: Boolean(payload.explicit_outbound_approval),
          manual_model: typeof payload.manual_model === 'string' && payload.manual_model.trim() ? payload.manual_model.trim().slice(0, 160) : undefined,
          request_id: streamId,
        }),
        signal: controller.signal,
      });
      if (!resp.ok || !resp.body) {
        sendEv('error', { code: `HTTP_${resp.status}`, message: `Stream rejected (HTTP ${resp.status})` });
        return;
      }
      const reader = resp.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocks = buffer.split('\n\n');
        buffer = blocks.pop() || '';
        for (const blk of blocks) {
          let evName = 'message';
          let dataLine = '';
          for (const ln of blk.split('\n')) {
            if (ln.startsWith('event:')) evName = ln.slice(6).trim();
            else if (ln.startsWith('data:')) dataLine += ln.slice(5).trim();
          }
          if (!dataLine) continue;
          try {
            sendEv(evName, JSON.parse(dataLine));
          } catch {
            sendEv(evName, { raw: dataLine });
          }
        }
      }
    } catch (err) {
      if (err && err.name === 'AbortError') {
        sendEv('cancelled', { reason: 'stopped_by_user' });
      } else {
        sendEv('error', { code: 'OFFLINE', message: 'Backend stream disconnected.' });
      }
    } finally {
      activeStreams.delete(streamId);
    }
  })();

  return { ok: true, streamId };
});

ipcMain.handle('jarvis:chat-stream-stop', (_event, streamId) => {
  const controller = activeStreams.get(String(streamId || ''));
  if (controller) {
    controller.abort();
    activeStreams.delete(String(streamId || ''));
    return { ok: true, stopped: true };
  }
  return { ok: true, stopped: false };
});

ipcMain.handle('jarvis:emergency-stop', async () => {
  // Abort any active SSE streams immediately too
  for (const [, ctrl] of activeStreams.entries()) {
    try { ctrl.abort(); } catch { /* ignore */ }
  }
  activeStreams.clear();
  sendPetState({ state: 'error', mode: 'STOP', caption: 'Emergency stop triggered' });
  const listResp = await performBackendFetch({ method: 'GET', apiPath: '/api/tasks?limit=50', timeoutMs: 5000 });
  if (!listResp.ok) {
    return { ok: false, errorCode: listResp.errorCode, cancelledCount: 0, message: listResp.message };
  }
  const tasks = Array.isArray(listResp.data?.tasks) ? listResp.data.tasks : [];
  const activeStates = new Set(['received', 'validating', 'planning', 'ready', 'running', 'waiting_for_device', 'awaiting_approval']);
  let cancelledCount = 0;
  for (const t of tasks) {
    if (t && activeStates.has(String(t.state || '')) && String(t.task_id || '').startsWith('task-')) {
      const c = await performBackendFetch({ method: 'POST', apiPath: `/api/tasks/${t.task_id}/cancel`, timeoutMs: 5000 });
      if (c.ok) cancelledCount += 1;
    }
  }
  return { ok: true, cancelledCount };
});

ipcMain.handle('jarvis:app:quit', () => {
  app.quit();
});

ipcMain.on('jarvis-hud:open-main', () => {
  if (mainWindow && !mainWindow.isDestroyed()) {
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
    mainWindow.focus();
  }
});

ipcMain.on('jarvis-hud:hide', () => {
  closePetWindow();
  savePrefs({ petEnabled: false });
});

ipcMain.on('jarvis-hud:command', (_event, text) => {
  const clean = String(text || '').trim().slice(0, 300);
  if (!clean) return;
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send('jarvis:pet-command', { text: clean });
  }
});

ipcMain.on('jarvis-hud:toggle-mute', (_event, muted) => {
  isMuted = Boolean(muted);
  mainWindow?.webContents.send('jarvis:muted', { muted: isMuted });
});

ipcMain.on('jarvis-hud:emergency-stop', () => {
  mainWindow?.webContents.send('jarvis:emergency-stop-requested');
});

app.whenReady().then(() => {
  createMainWindow();
  connectTaskWebSocket();
  const prefs = loadPrefs();
  if (prefs.petEnabled && !config.qaMode) {
    createPetWindow();
  }
});

app.on('before-quit', () => {
  stopTaskWebSocket();
  for (const [, ctrl] of activeStreams.entries()) {
    try { ctrl.abort(); } catch { /* ignore */ }
  }
  activeStreams.clear();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
