"""Provider adapters. Each returns one JSON object that matches a given JSON Schema."""

from __future__ import annotations

import json
from typing import Any, Protocol

from .config import AIConfig, AINotConfiguredError


class ProviderError(RuntimeError):
    """The provider failed (network, auth, rate limit, malformed output)."""


class RefusalError(ProviderError):
    """The model declined the request."""


class Provider(Protocol):
    name: str
    model: str

    def generate_json(self, *, system: str, user: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
        """Return a JSON object conforming to ``schema``."""
        ...


class AnthropicProvider:
    """Claude through the official Anthropic SDK, with structured outputs."""

    name = "anthropic"

    def __init__(self, config: AIConfig, client: Any | None = None):
        import anthropic

        self._anthropic = anthropic
        self.model = config.resolved_model or ""
        self._effort = config.effort
        if client is None:
            kwargs: dict[str, Any] = {"timeout": config.timeout_seconds}
            if config.api_key:
                kwargs["api_key"] = config.api_key
            client = anthropic.Anthropic(**kwargs)
        self._client = client

    def generate_json(self, *, system: str, user: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
        anthropic = self._anthropic
        try:
            response = self._client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": self._effort, "format": {"type": "json_schema", "schema": schema}},
                # If the primary model declines, the API retries on a fallback model in the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise ProviderError("The Anthropic API rejected the credentials.") from exc
        except anthropic.RateLimitError as exc:
            raise ProviderError("The Anthropic API rate limit was reached. Try again later.") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"The Anthropic API returned HTTP {exc.status_code}.") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError("Could not reach the Anthropic API.") from exc

        if response.stop_reason == "refusal":
            raise RefusalError("The model declined to answer this request.")
        if response.stop_reason == "max_tokens":
            raise ProviderError("The model's answer was cut off before it finished.")
        text = "".join(block.text for block in response.content if block.type == "text")
        return _parse_object(text)


class OpenAICompatibleProvider:
    """Any OpenAI-compatible chat completions API: OpenAI, Ollama, LM Studio, vLLM, ..."""

    name = "openai"

    def __init__(self, config: AIConfig, client: Any | None = None):
        import openai

        self._openai = openai
        if not config.resolved_model:
            raise AINotConfiguredError("Set CODESLOP_AI_MODEL to the model name your OpenAI-compatible server uses.")
        self.model = config.resolved_model
        if client is None:
            kwargs: dict[str, Any] = {"timeout": config.timeout_seconds}
            if config.base_url:
                kwargs["base_url"] = config.base_url
            if config.api_key:
                kwargs["api_key"] = config.api_key
            elif config.base_url:
                kwargs["api_key"] = "not-needed"  # local servers usually ignore the key
            client = openai.OpenAI(**kwargs)
        self._client = client

    def generate_json(self, *, system: str, user: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
        openai = self._openai
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": schema_name, "schema": schema, "strict": True},
                },
            )
        except openai.AuthenticationError as exc:
            raise ProviderError("The AI provider rejected the credentials.") from exc
        except openai.RateLimitError as exc:
            raise ProviderError("The AI provider's rate limit was reached. Try again later.") from exc
        except openai.APIStatusError as exc:
            raise ProviderError(f"The AI provider returned HTTP {exc.status_code}.") from exc
        except openai.APIConnectionError as exc:
            raise ProviderError("Could not reach the AI provider.") from exc

        choice = response.choices[0]
        if getattr(choice.message, "refusal", None):
            raise RefusalError("The model declined to answer this request.")
        if choice.finish_reason == "length":
            raise ProviderError("The model's answer was cut off before it finished.")
        return _parse_object(choice.message.content or "")


def _parse_object(text: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProviderError("The model did not return valid JSON.") from exc
    if not isinstance(data, dict):
        raise ProviderError("The model did not return a JSON object.")
    return data


def create_provider(config: AIConfig) -> Provider:
    if config.provider == "anthropic":
        return AnthropicProvider(config)
    if config.provider == "openai":
        return OpenAICompatibleProvider(config)
    raise AINotConfiguredError("AI features are not configured. Set CODESLOP_AI_PROVIDER to anthropic or openai.")
