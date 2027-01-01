# JARVIS v0.6.2 — Progressive Streaming Architecture

## End-to-End Pipeline (Verified Through Electron `45.8.3` React Renderer)
```text
Cloud Provider SSE (Groq / OpenRouter / Gemini)
  -> ProviderRegistry.stream_with_route()    # incremental yield + TTFT + cancel_event + mid-stream guard
  -> ConversationEngine.stream_message()     # persists assistant reply ONCE (partial/cancelled tagged)
  -> FastAPI POST /api/chat/stream           # real SSE StreamingResponse + request.is_disconnected() cancel
  -> Electron main.cjs (AbortController map) # streams raw bytes -> parses SSE frames immediately
  -> preload.cjs (contextBridge)             # restricted jarvis:stream-event channel (zero secrets)
  -> React ChatPanel.tsx                     # live delta append + TTFT badge + Stop Gen + Copy + Auto-scroll
```

## Controlled Full-Stack Measurements (`ISOLATED_TEST` inside real Electron `45.8.3` `LIVE_E2E`)
- Fixture: `5` Unicode/Hindi/multiline chunks spaced `160 ms` apart (`नमस्ते Sir! ... STREAM_END_OK`).
- **Provider first delta:** `0.01 ms`
- **Desktop first visible text:** **`218.78 ms`** *(rendered **~586 ms BEFORE** provider finished!)*
- **Total generation time:** **`804.57 ms`** (`first / total = 27.2%`)
- **Cancellation latency (`Stop Gen`):** **`24.95 ms`**
- **Live Cloud AI streaming (`LIVE_API`):** **`BLOCKED`** — valid free-tier provider key required (`docs/CLOUD_INTELLIGENCE.md`).

## Safety Guarantees
- Client disconnect (`request.is_disconnected()`) and **Stop Gen** abort both renderer fetch and upstream provider stream.
- Mid-stream failure preserves partial text and **never** restarts silently on another provider.
- Non-streaming providers explicitly labeled `buffered: true`.
