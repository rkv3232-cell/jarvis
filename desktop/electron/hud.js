'use strict';

const bot = document.getElementById('bot');
const lbl = document.getElementById('state-lbl');
const cap = document.getElementById('caption');
const progWrap = document.getElementById('prog-wrap');
const progFill = document.getElementById('prog-fill');
const cmdInput = document.getElementById('cmd-input');
let muted = false;
let activeMode = 'HUD';

window.jarvisHud?.onState((st) => {
  if (!st || typeof st !== 'object') return;
  const s = String(st.state || 'idle').toLowerCase();
  if (st.mode) activeMode = String(st.mode).toUpperCase();
  if (bot) bot.className = `mini-bot ${s}`;
  if (lbl) lbl.textContent = `${activeMode} • ${muted ? 'MUTED' : s.toUpperCase()}`;
  if (cap) {
    if (st.caption) {
      cap.textContent = String(st.caption);
      cap.hidden = false;
    } else {
      cap.hidden = true;
    }
  }
  const pct = Number(st.progressPct || 0);
  if (progWrap && progFill) {
    if (pct > 0) {
      progWrap.hidden = false;
      progFill.style.width = `${Math.min(100, Math.max(0, pct))}%`;
    } else {
      progWrap.hidden = true;
      progFill.style.width = '0%';
    }
  }
});

function submitQuick() {
  const txt = (cmdInput?.value || '').trim();
  if (!txt) return;
  window.jarvisHud?.sendCommand(txt);
  cmdInput.value = '';
}

document.getElementById('btn-send')?.addEventListener('click', submitQuick);
cmdInput?.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') submitQuick();
});
document.getElementById('btn-open')?.addEventListener('click', () => window.jarvisHud?.openMain());
document.getElementById('btn-mute')?.addEventListener('click', () => {
  muted = !muted;
  if (lbl) lbl.textContent = `${activeMode} • ${muted ? 'MUTED' : 'IDLE'}`;
  window.jarvisHud?.toggleMute(muted);
});
document.getElementById('btn-hide')?.addEventListener('click', () => window.jarvisHud?.hidePet());
document.getElementById('btn-stop')?.addEventListener('click', () => {
  if (bot) bot.className = 'mini-bot error';
  if (lbl) lbl.textContent = 'STOPPED';
  window.jarvisHud?.emergencyStop();
});
