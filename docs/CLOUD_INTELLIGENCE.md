# JARVIS v1.0.0-rc2 — Cloud Intelligence & Model Status

## Configured Providers (`data/providers_config.json`, encrypted `windows_dpapi` vault)

| Provider | Priority | Key Status | LLM Model / Eligibility | STT Status |
| :--- | :---: | :---: | :--- | :--- |
| **OpenRouter** | `1` (Primary) | DPAPI Vault (`SET`) | `liquid/lfm-3-1.7b:free` (`verified_free`, `free_tier_only: true`, `reasoning.mandatory: True`) | N/A |
| **Google Gemini** | `2` | Env (previously invalid) | `unknown` (fail closed) | N/A |
| **Groq** | `3` (Secondary) | **DPAPI Vault (`SET`)** from authorized backup | `unknown` (fail closed until explicit free LLM verification; `GET /models` lists `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, `openai/gpt-oss-120b`) | **`whisper-large-v3-turbo` (`READY_VERIFIED`, `100 RPD` Free Tier)** |

*Backup file `D:\Agent anti\JARVIS_IMPORTANT_BACKUP\env\jarvis_brain.env` was read strictly read-only and never modified or copied into Git. Zero credentials printed or committed.*

## Model Selection Justification

- **`liquid/lfm-3-1.7b:free`** *(preserved owner default)*: Proven reliable inside real Electron Desktop with compact `PromptBuilder` (`915–6472 ms` across arithmetic, Hinglish coding + Python code blocks, and valid JSON).
- **`nvidia/nemotron-3.5-lightning:free`** *(verified zero-cost alternative)*: `reasoning.mandatory: False`, `1M` context, Phase 07 non-stream `863.1 ms` (`87/100`), Phase 08 direct stream `6` chunks (`5691 ms`). Note: during Phase 09A live Electron testing, our `AUTO` routing bug accidentally routed `REQ 3–6` back to `liquid` — fixed in `core/conversation_engine.py` and verified via spy unit test (0 extra live calls beyond the `6/6` cap!).
- **Paid Fallback:** Strictly **`DISABLED`** (`paid_usage_enabled=False`, `free_tier_only=True`).
