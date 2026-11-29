"""Every Claude API call goes through here: timeout, retry, token log, prompt caching,
structured output and stop_reason checks (design §6).

- Sonnet 5.5: thinks and talks (Intake, Scoring, Recommendation, voucher images, answers).
- Haiku 5.5: reads fast and cheap (Input Guard, Follow-up Router, Sourcing, analyzers).
"""

import logging
from typing import Any, Literal

from anthropic import AsyncAnthropic

from app.config import get_settings

log = logging.getLogger(__name__)

Tier = Literal["sonnet", "haiku"]
Effort = Literal["low", "medium", "high"]

SONNET_BETAS = ["server-side-fallback-2026-07-01"]


class LLMError(Exception):
    pass


class LLMRefused(LLMError):
    """The model (and its fallback) declined the request."""


class LLMTruncated(LLMError):
    """Output hit max_tokens before finishing."""


class LLMBadOutput(LLMError):
    """Structured output missing or not matching the schema."""


def as_data(tag: str, text: str) -> str:
    """Wrap untrusted content (descriptions, reviews) so the prompt treats it as data (design §7).

    Closing tags inside the content are neutralized so it cannot break out of its wrapper.
    """
    safe = text.replace(f"</{tag}>", f"</ {tag}>")
    return f"<{tag}>\n{safe}\n</{tag}>"


class LLMClient:
    def __init__(self, client: AsyncAnthropic | None = None) -> None:
        s = get_settings()
        self._client = client or AsyncAnthropic(
            api_key=s.anthropic_api_key, timeout=s.llm_timeout_s, max_retries=s.llm_max_retries
        )
        self._models: dict[Tier, str] = {"sonnet": s.sonnet_model, "haiku": s.haiku_model}

    async def structured[T](
        self,
        *,
        tier: Tier,
        system: str,
        user: str | list[dict[str, Any]],
        output_type: type[T],
        effort: Effort = "low",
        max_tokens: int = 8000,
    ) -> T:
        """One call that must return `output_type` (a Pydantic model)."""
        kwargs: dict[str, Any] = {
            "model": self._models[tier],
            "max_tokens": max_tokens,
            # Stable system prompt first, cached; per-request data goes in the user turn.
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": user}],
            "output_format": output_type,
            "output_config": {"effort": effort},
        }
        response: Any
        if tier == "sonnet":
            # Server-side fallback on refusal (design §6: Sonnet enables fallbacks "default").
            response = await self._client.beta.messages.parse(
                **kwargs, betas=SONNET_BETAS, fallbacks="default"
            )
        else:
            response = await self._client.messages.parse(**kwargs)
        self._check(response, tier)
        parsed = response.parsed_output
        if parsed is None:
            raise LLMBadOutput(f"{tier}: no parsed output")
        return parsed  # type: ignore[no-any-return]

    async def text(
        self, *, tier: Tier, system: str, user: str, effort: Effort = "low", max_tokens: int = 4000
    ) -> str:
        """Free-text answer (follow-up questions about a product)."""
        response = await self._client.messages.create(
            model=self._models[tier],
            max_tokens=max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_config={"effort": effort},
        )
        self._check(response, tier)
        return "".join(b.text for b in response.content if b.type == "text")

    @staticmethod
    def _check(response: Any, tier: Tier) -> None:
        usage = response.usage
        log.info(
            "llm %s in=%s out=%s cache_read=%s stop=%s",
            tier,
            usage.input_tokens,
            usage.output_tokens,
            getattr(usage, "cache_read_input_tokens", None),
            response.stop_reason,
        )
        if response.stop_reason == "refusal":
            raise LLMRefused(f"{tier} refused")
        if response.stop_reason == "max_tokens":
            raise LLMTruncated(f"{tier} hit max_tokens")
