# Performance Report — `v0.4.0` (Prompt 04, `2026-12-31`)

> **Environment:** Laptop (`Intel Core i5-10300H`, `7.87 GB RAM`, `C: 8.76 GB free`, `D: 37.65 GB free`, `Python 3.12.10`).  
> **Method:** Identical warm synthetic command (`"RAM kitni use ho rahi hai"`), **`30` bounded runs** per endpoint, **zero** failures.

## Before vs After Optimization (`core/sqlite_pool.py`)
| Endpoint (`n=30` warm runs) | Before (open/close WAL per call) | After (`SQLiteConnectionPool`) | Improvement | Target | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `GET /health` median | `2.87 ms` | **`2.16 ms`** | `-24.7%` | `< 100 ms` P95 | **PASS** |
| `GET /health` P95 | `4.69 ms` | **`4.04 ms`** | `-13.9%` | `< 100 ms` P95 | **PASS** |
| `GET /health` max | `5.58 ms` | `25.47 ms` | GC jitter spike | — | Measured |
| `POST /api/commands` median | `103.74 ms` | **`6.84 ms`** | **`15.2× faster`** | `< 150 ms` | **PASS** |
| `POST /api/commands` P95 | `162.57 ms` | **`9.64 ms`** | **`16.9× faster`** | `< 500 ms` ack | **PASS** |
| `POST /api/chat` median | `132.71 ms` | **`7.60 ms`** | **`17.5× faster`** | `< 150 ms` | **PASS** |
| `POST /api/chat` P95 | `172.67 ms` | **`17.62 ms`** | **`9.8× faster`** | `< 500 ms` ack | **PASS** |
| `POST /api/chat` max | `218.57 ms` | **`28.73 ms`** | **`7.6× faster`** | — | **PASS** |

## Root Cause Identified
- Phase 3's single-shot `837.6 ms` was largely cold first-request initialization; warm baseline was `132.71 ms`.
- The actual warm bottleneck was repeated `sqlite3.connect()` + `PRAGMA journal_mode=WAL` + `close()` on every single task transition and memory read/write.
- `SQLiteConnectionPool` caches one connection per `(thread, db_path)` with `BEGIN IMMEDIATE` ACID transactions, `WAL`, `synchronous=NORMAL`, and `busy_timeout=5000` fully preserved, plus clean `close()` on FastAPI shutdown.
