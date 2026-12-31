# JARVIS v0.6.1 — Progressive Streaming Architecture

## End-to-End Pipeline (Replaced v0.6.0 Buffered 48-Char Split!)
```text
Cloud Provider SSE (Groq / OpenRouter / Gemini)
  -> ProviderRegistry.stream_with_route()    # incremental yield + TTFT + cancel_event + mid-stream guard
  -> ConversationEngine.stream_message()     # persists assistant reply ONCE (partial/cancelled tagged)
  -> FastAPI POST /api/chat/stream           # real SSE StreamingResponse + request.is_disconnected() cancel
  -> Electron main.cjs (AbortController map) # streams raw bytes -> parses SSE frames immediately
  -> preload.cjs (contextBridge)             # restricted jarvis:stream-event channel (zero secrets)
  -> React ChatPanel.tsx                     # live delta append + TTFT badge + Stop Gen button
```

## Event Contract
- `event: meta` — `{conversation_id, route, provenance, provider_id, model, streaming, buffered}`
- `event: delta` — `{text}` (incremental Unicode-safe chunk; labeled `buffered: true` when provider lacks streaming)
- `event: cancelled` — `{conversation_id, partial_chars, ttft_ms}`
- `event: error` — `{conversation_id, code, message, mid_stream, partial_chars}`
- `event: done` — `{ok, conversation_id, provenance, ttft_ms, total_ms, chars}`

## Safety Guarantees
- Client disconnect (`request.is_disconnected()`) immediately sets `cancel_event`, stopping upstream HTTP stream.
- **Stop Gen** button aborts both the renderer `AbortController` inside `main.cjs` and the upstream provider stream.
- Mid-stream failure preserves partial text and **never** restarts silently on a second provider (zero duplicate replies).
- Verified via controlled delayed fixture (`tests/test_phase6b2_streaming_ws.py`) proving `first_delta_ms < total_ms * 0.5`.
