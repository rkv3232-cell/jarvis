# JARVIS v0.8.0 — Zero-Cost Free-Model Routing (`providers/free_model_router.py`)

- **Strict Rule:** Only models with verified **`pricing.prompt == 0 && pricing.completion == 0`** AND text output (`out_mod == "text"`) are eligible. Audio-generation preview models (e.g. Lyria) and paid models are excluded automatically.
- **Working Default Anchored:** **`liquid/lfm-3-1.7b:free`** remains the owner's configured default and safe fallback (`default_changed: false`, `paid_fallback: false`).
- **API Endpoint:** `GET /api/providers/free-models?provider_id=openrouter_cloud` (allowlisted in Electron IPC & surfaced in the **HUD Overview** tab).

## Bounded Live Probe Results (2027-01-01, `cost: 0`, Synthetic Prompt)

| Model | Probe Outcome | Latency | Status Tag |
| :--- | :--- | :---: | :--- |
| **`liquid/lfm-3-1.7b:free`** | Non-stream `max_tokens=128` → `"OK"` (`64` reasoning tok); stream `14+28` → `"42"`; `test-gen max_tokens=192` → `"OK"` (`cost: 0`) | `760–1819 ms` | **`live_verified`** |
| `nvidia/nemotron-3.5-lightning:free` | HTTP `200`, `finish_reason="length"`, `reasoning_tokens=160` at `max_tokens=160`, empty visible content | `7748 ms` | `empty_on_low_budget` |
| `recursive/flint-v1.1:free` | HTTP `200`, `finish_reason="length"`, `reasoning_tokens=0` at `max_tokens=160`, empty visible content | `5304 ms` | `empty_on_low_budget` |
| `z-ai/glm-5.3:free` | HTTP `429` (`RATE_LIMITED`) | `770 ms` | `rate_limited` |
| `google/gemma-4-26b-a4b-it:free` | Previously reported `RATE_LIMITED` | — | `rate_limited` |
| Other `10` discovered zero-cost text models | Metadata discovered (`context_length`, `modality`); **not** yet live-quality-probed | — | `metadata_only_unverified` |

> **Honesty Rule:** Metadata alone is **never** presented as quality proof.
