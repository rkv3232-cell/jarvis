"""Structured model capability registry tracking verified pricing, metadata & observed stats (v0.9.0).

Distinguishes strictly between:
- `discovered` (seen in live `/models` metadata only)
- `configured` (selected by owner in DPAPI vault metadata)
- `tested` (received a bounded probe request — may have hit 429 or empty budget)
- `live_verified` (returned genuine valid text at cost=0)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


@dataclass
class ModelCapabilityRecord:
    model_id: str
    provider_id: str = "openrouter_cloud"
    display_name: str = ""
    pricing_eligibility: str = "unknown"  # verified_free | unknown | paid
    context_length: int = 0
    input_modalities: list[str] = field(default_factory=lambda: ["text"])
    streaming_supported: bool = True
    tool_calling_supported: bool = False
    structured_output_supported: bool = False
    reasoning_model: bool = False
    max_completion_tokens: Optional[int] = None
    lifecycle_stage: str = "discovered"  # discovered | configured | tested | live_verified
    observed_latency_ms: Optional[float] = None
    rate_limit_hits: int = 0
    reliability_note: str = "Metadata only — not yet live-benchmarked."
    last_success_at: Optional[str] = None
    last_verified_at: Optional[str] = None
    score_100: Optional[float] = None
    categories: list[str] = field(default_factory=lambda: ["general"])

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ModelCapabilityRegistry:
    """In-memory + JSON-refreshable registry of eligible zero-cost cloud models."""

    def __init__(self, initial: Optional[list[ModelCapabilityRecord]] = None) -> None:
        self._records: dict[str, ModelCapabilityRecord] = {}
        for rec in initial or []:
            self._records[rec.model_id] = rec

    def upsert(self, rec: ModelCapabilityRecord) -> None:
        self._records[rec.model_id] = rec

    def get(self, model_id: str) -> Optional[ModelCapabilityRecord]:
        return self._records.get(model_id)

    def record_observation(
        self,
        model_id: str,
        *,
        ok: bool,
        latency_ms: Optional[float] = None,
        rate_limited: bool = False,
        verified_at_iso: Optional[str] = None,
        note: Optional[str] = None,
    ) -> None:
        rec = self._records.get(model_id)
        if rec is None:
            return
        if latency_ms is not None:
            rec.observed_latency_ms = round(float(latency_ms), 1)
        if rate_limited:
            rec.rate_limit_hits += 1
            if rec.lifecycle_stage == "discovered":
                rec.lifecycle_stage = "tested"
        if ok:
            rec.lifecycle_stage = "live_verified"
            rec.last_success_at = verified_at_iso
        elif rec.lifecycle_stage == "discovered":
            rec.lifecycle_stage = "tested"
        if verified_at_iso:
            rec.last_verified_at = verified_at_iso
        if note:
            rec.reliability_note = note

    def list_all(self, *, only_verified_free: bool = True) -> list[dict[str, Any]]:
        rows = list(self._records.values())
        if only_verified_free:
            rows = [r for r in rows if r.pricing_eligibility == "verified_free"]
        stage_rank = {"live_verified": 0, "configured": 1, "tested": 2, "discovered": 3}
        rows.sort(key=lambda r: (stage_rank.get(r.lifecycle_stage, 9), -(r.score_100 or 0.0), r.rate_limit_hits, -r.context_length))
        return [r.to_dict() for r in rows]

    def ingest_openrouter_models(self, raw_models: list[dict[str, Any]], *, configured_model: str = "") -> int:
        added = 0
        for m in raw_models:
            mid = str(m.get("id") or "").strip()
            if not mid:
                continue
            pr = m.get("pricing") or {}
            try:
                p_in = float(pr.get("prompt", 1))
                p_out = float(pr.get("completion", 1))
            except (TypeError, ValueError):
                continue
            if p_in != 0.0 or p_out != 0.0:
                continue
            arch = m.get("architecture") or {}
            mod = str(arch.get("modality") or "text->text")
            out_mod = mod.split("->", 1)[1].strip().lower() if "->" in mod else ""
            if out_mod != "text":
                continue
            sup = m.get("supported_parameters") or []
            in_mods = ["text"]
            in_part = mod.split("->", 1)[0].lower()
            for extra in ("image", "audio", "video"):
                if extra in in_part:
                    in_mods.append(extra)
            existing = self._records.get(mid)
            if existing is not None:
                existing.context_length = int(m.get("context_length") or existing.context_length)
                existing.input_modalities = in_mods
                existing.tool_calling_supported = ("tools" in sup or "tool_choice" in sup)
                existing.structured_output_supported = ("structured_outputs" in sup or "response_format" in sup)
                existing.reasoning_model = ("reasoning" in sup or "include_reasoning" in sup)
                continue
            cats = ["general"]
            low = mid.lower()
            ctx = int(m.get("context_length") or 0)
            if ctx >= 200_000:
                cats.append("summarization")
            if any(k in low for k in ("reasoning", "intellect", "ultra", "glm", "flint", "gemma")):
                cats.append("reasoning")
            if any(k in low for k in ("glm", "flint", "intellect", "ultra", "toolcall", "lightning", "lfm")):
                cats.append("coding")
            if any(k in low for k in ("gemma", "glm", "lfm", "lightning", "ultra")):
                cats.append("hinglish")
            stage = "configured" if mid == configured_model else "discovered"
            self._records[mid] = ModelCapabilityRecord(
                model_id=mid,
                provider_id="openrouter_cloud",
                display_name=str(m.get("name") or mid),
                pricing_eligibility="verified_free",
                context_length=ctx,
                input_modalities=in_mods,
                streaming_supported=True,
                tool_calling_supported=("tools" in sup or "tool_choice" in sup),
                structured_output_supported=("structured_outputs" in sup or "response_format" in sup),
                reasoning_model=("reasoning" in sup or "include_reasoning" in sup),
                max_completion_tokens=(m.get("top_provider") or {}).get("max_completion_tokens"),
                lifecycle_stage=stage,
                categories=list(dict.fromkeys(cats)),
            )
            added += 1
        return added
