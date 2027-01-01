# JARVIS v0.9.0 — Zero-Cost AI Model Evaluation Scorecard (`12/12` Budget)

> **Strict Budget:** Exactly **12 total live generation requests** executed across Phase 07 (`cost: 0`, synthetic non-private prompts only, zero retries on `429`). Read-only `/models` discovery returned **15 zero-cost text-output models**.
> **Limitation:** Small bounded sample (2 prompts per top candidate); do **not** claim comprehensive ranking across all 15 models or long conversations.

## 100-Point Rubric & Weights
Correctness (`25`) | Hinglish (`20`) | Instruction Following (`15`) | Reasoning/Coding (`15`) | Reliability (`10`) | Latency (`10`) | Structured JSON (`5`).

## Actual Tested Models (2027-01-01, `cost: 0`)

| Model | Lifecycle | Req(s) | Key Outcome & Latency | Score / 100 |
| :--- | :---: | :---: | :--- | :---: |
| **`nvidia/nemotron-3.5-lightning:free`** *(with `reasoning: {enabled: false}`, non-stream)* | **`live_verified`** | 3, 9, 10 | P1 (`102`, Hindi→EN, honest unknown weather): **`863.1 ms`**, `0` reasoning tok; P2 raw valid JSON (`list`/`tuple`): **`1929.6 ms`**; default-reasoning P1 timed out at `768` hidden tokens (`8825 ms`) | **`87 / 100`** |
| **`liquid/lfm-3-1.7b:free`** *(owner default — preserved!)* | **`live_verified`** | 1, 2, 8 | P1 (`102`, Hindi→EN, honest unknown weather, 3 lines): **`2476.6 ms`** (`385` reasoning tok); P2 JSON hit `finish_reason=length` even at `effort=low` (`400`/`768` reasoning tok) | **`68 / 100`** |
| `prime-intellect/intellect-4:free` | `tested` | 5 | HTTP `200`, `3993.6 ms`, `reasoning_tokens=768` consumed budget (`empty`) | Unscored |
| `google/gemma-4-31b-it:free` | `tested` | 4 | HTTP **`429 RATE_LIMITED`** (`261.2 ms`, not retried) | Unscored |
| `particle-ai/particle-1:free` | `tested` | 6 | HTTP **`429 RATE_LIMITED`**, `Retry-After: 1` (`355.0 ms`) | Unscored |
| `scaledown/toolcall:free` | `tested` | 7 | HTTP `400` (`187.6 ms`, toolcall-specialized endpoint) | Unscored |
| `z-ai/glm-5.3:free` | `tested` *(v0.8.0)* | — | HTTP `429 RATE_LIMITED` (`770.5 ms`) | Unscored |

### Streaming Note (REQ 11 & 12 / 12 — Real Electron Live Check)
- In Electron `v0.9.0`, sending `stream: true` together with `reasoning: {"enabled": false}` returned **HTTP `400 BAD_REQUEST`** on OpenRouter (2 requests consumed: REQ 11 & 12).
- **Fix applied immediately** (`providers/openrouter_provider.py`): `reasoning: {"enabled": false}` is now sent **strictly on non-streaming requests (`not stream`)** until per-model streaming compatibility is re-verified inside a future phase budget. No 13th live call was made!

## Default Model Decision (Preserved Safely)
- **Active vault default on disk (`D:\Agent anti\jarvis\data\providers_config.json`):** **`liquid/lfm-3-1.7b:free`** (preserved untouched — never silently overwritten!).
- **Recommended #1 selectable alternative (`HUD → Model Intelligence`):** **`nvidia/nemotron-3.5-lightning:free`** (`1M` ctx, **3× faster** `863 ms` non-stream P1, exact valid JSON P2 at `cost: 0` when `reasoning` disabled).
