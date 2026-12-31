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

const { app, BrowserWindow, ipcMain, dialog, Menu } = require('electron');
const path = require('node:path');
const fs = require('node:fs');
const crypto = require('node:crypto');

const DESKTOP_VERSION = '0.6.0';
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
const ALLOWED_DOC_EXTS = new Set(['.txt', '.md', '.csv', '.json', '.pdf', '.docx', '.xlsx']);

const DEFAULT_PREFS = {
  theme: 'dark',
  displayMode: 'hud', // 'hud' | 'dock' | 'focus' | 'cockpit'
  defaultTarget: 'AUTO', // 'AUTO' | 'LAPTOP' | 'PC' | 'MOBILE'
  lowResourceMode: false,
  petEnabled: false,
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
    const displayMode = ['hud', 'dock', 'focus', 'cockpit'].includes(raw.displayMode) ? raw.displayMode : 'hud';
    const defaultTarget = ['AUTO', 'LAPTOP', 'PC', 'MOBILE'].includes(raw.defaultTarget) ? raw.defaultTarget : 'AUTO';
    return {
      theme,
      displayMode,
      defaultTarget,
      lowResourceMode: Boolean(raw.lowResourceMode),
      petEnabled: Boolean(raw.petEnabled),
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
    if (['hud', 'dock', 'focus', 'cockpit'].includes(partial.displayMode)) next.displayMode = partial.displayMode;
    if (['AUTO', 'LAPTOP', 'PC', 'MOBILE'].includes(partial.defaultTarget)) next.defaultTarget = partial.defaultTarget;
    if (typeof partial.lowResourceMode === 'boolean') next.lowResourceMode = partial.lowResourceMode;
    if (typeof partial.petEnabled === 'boolean') next.petEnabled = partial.petEnabled;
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
  { method: 'POST', re: /^\/api\/commands$/ },
  { method: 'GET', re: /^\/api\/tasks(\?.*)?$/ },
  { method: 'GET', re: /^\/api\/tasks\/task-[a-zA-Z0-9-]+$/ },
  { method: 'GET', re: /^\/api\/tasks\/task-[a-zA-Z0-9-]+\/events$/ },
  { method: 'POST', re: /^\/api\/tasks\/task-[a-zA-Z0-9-]+\/cancel$/ },
  { method: 'GET', re: /^\/api\/devices$/ },
  { method: 'GET', re: /^\/api\/mesh\/health$/ },
  { method: 'GET', re: /^\/api\/providers\/status$/ },
  { method: 'GET', re: /^\/api\/providers\/capabilities$/ },
  { method: 'GET', re: /^\/api\/skills$/ },
  { method: 'GET', re: /^\/api\/system\/status$/ },
  { method: 'POST', re: /^\/api\/chat$/ },
  { method: 'POST', re: /^\/api\/chat\/stream$/ },
  { method: 'GET', re: /^\/api\/conversations(\?.*)?$/ },
  { method: 'GET', re: /^\/api\/conversations\/[a-zA-Z0-9_-]+(\?.*)?$/ },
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

function createPetWindow() {
  if (petWindow && !petWindow.isDestroyed()) {
    petWindow.show();
    return;
  }
  petWindow = new BrowserWindow({
    width: 196,
    height: 186,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    resizable: false,
    skipTaskbar: true,
    webPreferences: {
      preload: path.join(__dirname, 'hudPreload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
    },
  });
  lockDownNavigation(petWindow);
  petWindow.loadFile(path.join(__dirname, 'hud.html'));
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
    });
  }
  return { ok: true };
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

ipcMain.handle('jarvis:emergency-stop', async () => {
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

ipcMain.on('jarvis-hud:toggle-mute', (_event, muted) => {
  isMuted = Boolean(muted);
  mainWindow?.webContents.send('jarvis:muted', { muted: isMuted });
});

ipcMain.on('jarvis-hud:emergency-stop', () => {
  mainWindow?.webContents.send('jarvis:emergency-stop-requested');
});

app.whenReady().then(() => {
  createMainWindow();
  const prefs = loadPrefs();
  if (prefs.petEnabled && !config.qaMode) {
    createPetWindow();
  }
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
