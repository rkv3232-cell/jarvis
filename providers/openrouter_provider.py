"""Async OpenRouter cloud provider client (official OpenAI-compatible schema)."""

from __future__ import annotations

from typing import Any

from providers.base import ProviderCapabilities, ProviderRequest
from providers.groq_provider import GroqProvider

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class OpenRouterProvider(GroqProvider):
    """Reuses pooled OpenAI-compatible async chat/stream/discovery logic for OpenRouter.

    Supports optional `reasoning: {"enabled": false}` on fast chat turns so free reasoning
    models return crisp visible output instead of exhausting `max_tokens` on hidden thought traces.
    """

    provider_id = "openrouter_cloud"
    api_key_env = "OPENROUTER_API_KEY"
    model_env = "OPENROUTER_MODEL"

    def __init__(self, *, base_url: str = OPENROUTER_BASE_URL, **kwargs: Any) -> None:
        super().__init__(base_url=base_url, **kwargs)

    def _build_payload(self, request: ProviderRequest, *, stream: bool) -> dict[str, Any]:
        payload = super()._build_payload(request, stream=stream)
        # Send reasoning disable only on non-streaming requests until streaming compatibility
        # is verified per model (prevents HTTP 400 observed on stream=true + reasoning:false).
        if request.disable_reasoning and not stream:
            payload["reasoning"] = {"enabled": False}
        return payload

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=True,
            model_discovery=True,
            vision=True,
            free_tier_configured=self.free_tier,
            api_key_env=self.api_key_env,
            model_env=self.model_env,
        )
