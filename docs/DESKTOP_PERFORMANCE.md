# J.A.R.V.I.S 08 Desktop Performance Report (v0.6.0)

- **Host:** Windows 11 Laptop (`i5-10300H`, `7.87 GB RAM`, `GTX 1650`, `C: 6.15 GB free`, `D: 37.48 GB free`)
- **Build Output:**
  - `dist/index.html`: `0.77 kB` (`0.45 kB` gzip)
  - `dist/assets/*.css`: `5.97 kB` (`1.66 kB` gzip)
  - `dist/assets/*.js`: `260.85 kB` (`80.96 kB` gzip)
  - Build time (`tsc --noEmit && vite build`): **`2.35 s`**
- **Electron `35.7.5` Live Measurements (`tests/e2e_electron_runner.py`):**
  - Cold startup to `ONLINE` badge: **`1530.8 ms`** (~1.53 s)
  - Full Chromium multi-process tree RSS (main + renderer + GPU + utility): **`405.2 MB`** (honest note: heavier than Python core's `55.66 MB`, normal for Electron 35; **Low-Resource Mode** & minimize/hidden `rAF` pause keep CPU near zero when idle!)
  - Graceful shutdown: **`133.93 ms`**
- **Disk Hygiene:**
  - `npm` & Electron caches kept strictly on **`D:`** (`D:\Agent anti\.npm_cache`, `D:\Agent anti\.electron_cache`).
  - `C:` drive stayed unchanged (`~6.15 GB` free).
  - Zero local AI models / Ollama / OCR / voice weights downloaded.
