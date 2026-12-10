"""AI configuration, read from environment variables only. Keys never reach the frontend."""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse

DEFAULT_ANTHROPIC_MODEL = "claude-opus-5-5"


class AINotConfiguredError(RuntimeError):
    """AI features were requested but no provider is configured."""


@dataclass(frozen=True)
class AIConfig:
    provider: str = "none"  # "none" | "anthropic" | "openai"
    model: str | None = None
    base_url: str | None = None  # OpenAI-compatible servers (Ollama, LM Studio, ...)
    api_key: str | None = None  # optional override; SDKs also read their own env vars
    effort: str = "medium"  # Anthropic effort level
    timeout_seconds: float = 120.0

    @property
    def enabled(self) -> bool:
        return self.provider != "none"

    @property
    def resolved_model(self) -> str | None:
        if self.model:
            return self.model
        return DEFAULT_ANTHROPIC_MODEL if self.provider == "anthropic" else None

    @property
    def destination(self) -> str | None:
        """Where submitted code is sent, for the disclosure shown before any AI request."""
        if self.provider == "anthropic":
            return "Anthropic API (api.anthropic.com)"
        if self.provider == "openai":
            host = urlparse(self.base_url).netloc if self.base_url else "api.openai.com"
            return f"OpenAI-compatible API ({host})"
        return None

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> AIConfig:
        env = dict(os.environ) if env is None else env
        provider = env.get("CODESLOP_AI_PROVIDER", "none").strip().lower() or "none"
        if provider not in {"none", "anthropic", "openai"}:
            raise ValueError(f"CODESLOP_AI_PROVIDER must be none, anthropic or openai (got {provider!r})")
        return cls(
            provider=provider,
            model=env.get("CODESLOP_AI_MODEL") or None,
            base_url=env.get("CODESLOP_AI_BASE_URL") or None,
            api_key=env.get("CODESLOP_AI_API_KEY") or None,
            effort=env.get("CODESLOP_AI_EFFORT", "medium"),
            timeout_seconds=float(env.get("CODESLOP_AI_TIMEOUT", "120")),
        )
