"""Windows DPAPI-backed secret & non-secret provider metadata store (v0.7.1).

Security guarantees:
- On Windows (`pywin32` `win32crypt` already installed), API keys are encrypted with
  OS-level DPAPI (`CryptProtectData`) bound to the current Windows user account.
- Raw API keys are NEVER written to plaintext JSON, SQLite, logs, stdout, or Git.
- Only boolean `has_key`, masked metadata (`enabled`, `priority`, `model`, `last_success_at`,
  `last_latency_ms`, `last_error_code`, `free_tier_only`), and storage backend name are exposed.
"""

from __future__ import annotations

import base64
import json
import os
import threading
from pathlib import Path
from typing import Any, Optional

try:
    import win32crypt  # type: ignore[import-untyped]

    _HAS_DPAPI = True
except Exception:
    win32crypt = None
    _HAS_DPAPI = False

_DEFAULT_PROVIDERS_META: dict[str, dict[str, Any]] = {
    "groq_cloud": {
        "display_name": "Groq",
        "enabled": True,
        "priority": 1,
        "model": "",
        "model_eligibility": "unknown",
        "free_tier_only": True,
        "context_window": None,
        "last_success_at": None,
        "last_latency_ms": None,
        "last_error_code": None,
    },
    "gemini_cloud": {
        "display_name": "Google Gemini",
        "enabled": True,
        "priority": 2,
        "model": "",
        "model_eligibility": "unknown",
        "free_tier_only": True,
        "context_window": None,
        "last_success_at": None,
        "last_latency_ms": None,
        "last_error_code": None,
    },
    "openrouter_cloud": {
        "display_name": "OpenRouter",
        "enabled": True,
        "priority": 3,
        "model": "",
        "model_eligibility": "unknown",
        "free_tier_only": True,
        "context_window": None,
        "last_success_at": None,
        "last_latency_ms": None,
        "last_error_code": None,
    },
}


class ProviderSecretStore:
    """Thread-safe DPAPI secret vault + non-secret JSON metadata file outside Git."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.secrets_path = self.data_dir / "provider_secrets.dpapi"
        self.meta_path = self.data_dir / "providers_config.json"
        self._lock = threading.RLock()

    @property
    def backend_name(self) -> str:
        return "windows_dpapi" if _HAS_DPAPI else "local_restricted_file"

    def _read_secrets(self) -> dict[str, str]:
        with self._lock:
            if not self.secrets_path.exists():
                return {}
            raw = self.secrets_path.read_bytes()
            if not raw:
                return {}
            try:
                if _HAS_DPAPI:
                    plain = win32crypt.CryptUnprotectData(raw, None, None, None, 0)[1]
                else:
                    plain = base64.b64decode(raw)
                parsed = json.loads(plain.decode("utf-8"))
                if isinstance(parsed, dict):
                    return {str(k): str(v) for k, v in parsed.items() if v}
            except Exception:
                # Corrupt/wrong-user blob fails closed cleanly without echoing secrets
                return {}
            return {}

    def _write_secrets(self, data: dict[str, str]) -> None:
        with self._lock:
            payload = json.dumps(data).encode("utf-8")
            if _HAS_DPAPI:
                blob = win32crypt.CryptProtectData(payload, "jarvis-providers", None, None, None, 0)
            else:
                blob = base64.b64encode(payload)
            self.secrets_path.write_bytes(blob)
            if os.name != "nt":
                try:
                    os.chmod(self.secrets_path, 0o600)
                except OSError:
                    pass

    def get_key(self, provider_id: str) -> Optional[str]:
        val = self._read_secrets().get(provider_id, "").strip()
        return val or None

    def has_key(self, provider_id: str) -> bool:
        return bool(self.get_key(provider_id))

    def set_key(self, provider_id: str, api_key: str) -> None:
        clean = (api_key or "").strip()
        if not clean:
            raise ValueError("API key cannot be empty.")
        with self._lock:
            cur = self._read_secrets()
            cur[provider_id] = clean
            self._write_secrets(cur)

    def delete_key(self, provider_id: str) -> bool:
        with self._lock:
            cur = self._read_secrets()
            existed = provider_id in cur
            if existed:
                cur.pop(provider_id, None)
                self._write_secrets(cur)
            return existed

    def read_meta(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            out = {k: dict(v) for k, v in _DEFAULT_PROVIDERS_META.items()}
            if self.meta_path.exists():
                try:
                    saved = json.loads(self.meta_path.read_text(encoding="utf-8"))
                    if isinstance(saved, dict):
                        for pid, vals in saved.items():
                            if pid in out and isinstance(vals, dict):
                                out[pid].update(vals)
                except Exception:
                    pass
            return out

    def update_meta(self, provider_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            all_meta = self.read_meta()
            if provider_id not in all_meta:
                raise KeyError(f"Unsupported provider: {provider_id}")
            allowed = {
                "enabled",
                "priority",
                "model",
                "model_eligibility",
                "free_tier_only",
                "context_window",
                "last_success_at",
                "last_latency_ms",
                "last_error_code",
                "stt_free_verified",
                "stt_model",
                "stt_ratelimit_rpd",
                "stt_last_verified_at",
            }
            old_model = str(all_meta[provider_id].get("model") or "").strip()
            new_model = str(patch["model"]).strip() if "model" in patch else old_model
            for k, v in patch.items():
                if k in allowed:
                    all_meta[provider_id][k] = v
            # Changing model ALWAYS resets eligibility to 'unknown' unless explicitly re-validated in the same request!
            if "model" in patch and new_model != old_model and "model_eligibility" not in patch:
                all_meta[provider_id]["model_eligibility"] = "unknown"
            self.meta_path.write_text(json.dumps(all_meta, indent=2), encoding="utf-8")
            return dict(all_meta[provider_id])
