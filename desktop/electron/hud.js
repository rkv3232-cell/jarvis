'use strict';

const orb = document.getElementById('orb');
const lbl = document.getElementById('state-lbl');
const cap = document.getElementById('caption');
let muted = false;
let activeMode = 'HUD';

window.jarvisHud?.onState((st) => {
  if (!st || typeof st !== 'object') return;
  const s = String(st.state || 'idle').toLowerCase();
  if (st.mode) activeMode = String(st.mode).toUpperCase();
  if (orb) orb.className = `orb ${s}`;
  if (lbl) lbl.textContent = `${activeMode} • ${s.toUpperCase()}`;
  if (cap) {
    if (st.caption) {
      cap.textContent = String(st.caption);
      cap.hidden = false;
    } else {
      cap.hidden = true;
    }
  }
});

document.getElementById('btn-open')?.addEventListener('click', () => {
  window.jarvisHud?.openMain();
});

document.getElementById('btn-mute')?.addEventListener('click', () => {
  muted = !muted;
  if (orb) orb.className = `orb ${muted ? 'idle' : 'idle'}`;
  if (lbl) lbl.textContent = `${activeMode} • ${muted ? 'MUTED' : 'IDLE'}`;
  window.jarvisHud?.toggleMute(muted);
});

document.getElementById('btn-stop')?.addEventListener('click', () => {
  if (orb) orb.className = 'orb error';
  if (lbl) lbl.textContent = 'STOPPED';
  window.jarvisHud?.emergencyStop();
});
