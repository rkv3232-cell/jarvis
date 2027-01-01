"""Zero-cost OpenRouter free-model metadata catalog & router (v0.8.0).

Safety rules:
- Strictly accepts models with verified zero prompt & completion pricing (or `:free` suffix).
- Metadata rankings are ALWAYS flagged `metadata_only_unverified` until backed by real bounded probe output.
- Keeps the owner's configured working default (`liquid/lfm-3-1.7b:free`) anchored as safe fallback.
- Never silently switches to paid models or changes the owner's configured default.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass(frozen=True)
class FreeModelInfo:
    model_id: str
    name: str
    context_length: int
    modality: str
    streaming: bool = True
    supports_vision: bool = False
    supports_audio: bool = False
    verified_status: str = "metadata_only_unverified"  # live_verified | rate_limited | empty_on_low_budget | metadata_only_unverified
    categories: tuple[str, ...] = field(default_factory=tuple)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "name": self.name,
            "context_length": self.context_length,
            "modality": self.modality,
            "streaming": self.streaming,
            "supports_vision": self.supports_vision,
            "supports_audio": self.supports_audio,
            "verified_status": self.verified_status,
            "categories": list(self.categories),
            "notes": self.notes,
        }


def is_zero_cost_model(entry: dict[str, Any]) -> bool:
    """Strictly verify zero prompt AND zero completion cost before considering eligibility."""
    mid = str(entry.get("id") or "").strip()
    if not mid:
        return False
    pr = entry.get("pricing") or {}
    if not isinstance(pr, dict):
        return False
    try:
        p_in = float(pr.get("prompt", 1))
        p_out = float(pr.get("completion", 1))
    except (TypeError, ValueError):
        return False
    return p_in == 0.0 and p_out == 0.0


def classify_free_model(entry: dict[str, Any], *, live_notes: Optional[dict[str, dict[str, str]]] = None) -> Optional[FreeModelInfo]:
    """Convert raw OpenRouter `/models` entry into structured FreeModelInfo, rejecting any paid entry."""
    if not is_zero_cost_model(entry):
        return None
    mid = str(entry.get("id") or "").strip()
    name = str(entry.get("name") or mid).strip()
    ctx = int(entry.get("context_length") or 0)
    arch = entry.get("architecture") or {}
    modality = str(arch.get("modality") or "text->text")
    # Strictly allow text-output models only (excludes audio/music generation preview models like Lyria)
    out_mod = modality.split("->", 1)[1].strip().lower() if "->" in modality else ""
    if out_mod != "text":
        return None

    low = mid.lower()
    supports_vision = "image" in modality
    supports_audio = "audio" in modality

    cats: list[str] = ["general"]
    if ctx >= 200_000:
        cats.append("document")
    if any(k in low for k in ("reasoning", "intellect", "ultra", "glm", "flint", "gemma")):
        cats.append("reasoning")
    if any(k in low for k in ("glm", "flint", "intellect", "ultra", "toolcall", "lightning")):
        cats.append("coding")
    if any(k in low for k in ("gemma", "glm", "lfm", "lightning", "ultra")):
        cats.append("hinglish")
    if supports_vision:
        cats.append("multimodal")

    v_status = "metadata_only_unverified"
    note = "Ranked from live provider metadata only — not yet quality-verified."
    if live_notes and mid in live_notes:
        v_status = live_notes[mid].get("status", v_status)
        note = live_notes[mid].get("note", note)

    return FreeModelInfo(
        model_id=mid,
        name=name,
        context_length=ctx,
        modality=modality,
        streaming=True,
        supports_vision=supports_vision,
        supports_audio=supports_audio,
        verified_status=v_status,
        categories=tuple(dict.fromkeys(cats)),
        notes=note,
    )


def recommend_free_routes(
    models: list[FreeModelInfo],
    *,
    configured_default: str = "liquid/lfm-3-1.7b:free",
) -> dict[str, Any]:
    """Build task-category candidate lists while always anchoring configured_default as safe fallback."""
    by_id = {m.model_id: m for m in models}
    status_rank = {
        "live_verified": 0,
        "empty_on_low_budget": 1,
        "metadata_only_unverified": 2,
        "rate_limited": 3,
    }

    def _pick(category: str) -> list[str]:
        matched = [m for m in models if category in m.categories]
        matched.sort(key=lambda m: (status_rank.get(m.verified_status, 9), -m.context_length, m.model_id))
        ids = [m.model_id for m in matched[:4]]
        if configured_default and configured_default not in ids and (configured_default in by_id or not models):
            ids.append(configured_default)
        return ids

    return {
        "configured_default": configured_default,
        "default_changed": False,
        "paid_fallback": False,
        "routes": {
            "general": _pick("general"),
            "hinglish": _pick("hinglish"),
            "reasoning": _pick("reasoning"),
            "coding": _pick("coding"),
            "document": _pick("document"),
            "multimodal": _pick("multimodal"),
        },
        "models": [m.to_dict() for m in sorted(models, key=lambda x: (status_rank.get(x.verified_status, 9), -x.context_length, x.model_id))],
    }
