# JARVIS v0.9.0 — Conversation Engine & Natural Hinglish Personality

- Upgraded [config/SOUL.md](../config/SOUL.md) for natural **Roman Hinglish** with accurate English technical terms (`mutable`, `immutable`, `list`, `tuple`, `API`, `RAM`, `CPU`) — zero awkward Hindi translations.
- Avoids repeated greetings and forced `"Sir"` on every sentence; leads directly with the answer; adapts length cleanly (`short`, `1 line`, `detailed`).
- Understands informal Hinglish spelling (`kya`, `kyu`, `batao`, `chhota`, `samjhao`, `kar do`).
- Enforces strict cloud context gating via `core/cloud_privacy.py` across **both** `/api/chat` and `/api/chat/stream` (never blindly sends the last 8 messages or sets `contains_private_context=False`).
- Keeps deterministic local commands (`RAM`, `PC online`, memory save/recall, capabilities, last task status, document Q&A, safe Win32 UIA QA editor) fast & 100% local without touching any LLM.
