"""AI layer tests. No network: providers are exercised with fake SDK clients."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx2
import pytest
from codeslop_ai import (
    AI_STYLE_DISCLAIMER,
    AIConfig,
    AINotConfiguredError,
    ProviderError,
    RefusalError,
    create_provider,
    explain,
    optimize,
)
from codeslop_ai.prompts import engine_context, explain_prompt, numbered_source
from codeslop_ai.providers import AnthropicProvider, OpenAICompatibleProvider
from codeslop_ai.schemas import ExplainOutput, OptimizeOutput, strict_schema
from codeslop_engine import analyze

SOURCE = """\
def dedupe(items):
    seen = []
    for x in items:
        if x not in seen:
            seen.append(x)
    return seen
"""

FASTER = """\
def dedupe(items):
    seen = set()
    out = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out
"""


class FakeProvider:
    name = "fake"
    model = "fake-1"

    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def generate_json(self, *, system, user, schema, schema_name):
        self.calls.append({"system": system, "user": user, "schema": schema, "schema_name": schema_name})
        return self.answer


def explain_answer(**overrides):
    answer = {
        "summary": "Membership test on a list makes this O(n^2).",
        "findings": [{"finding_id": 0, "explanation": "Use a set.", "improved_snippet": "seen = set()"}],
        "overengineering": [],
        "tradeoffs": [{"function": "dedupe", "discussion": "A set keeps it O(n) but needs hashable items."}],
        "ai_style": {"assessment": "insufficient_evidence", "signals": [], "reasoning": "Too short."},
    }
    answer.update(overrides)
    return answer


@pytest.fixture
def report():
    r = analyze(SOURCE, filename="dedupe.py")
    assert [f.rule_id for f in r.findings] == ["CS008"]
    return r


# --- config ---------------------------------------------------------------------------------------


def test_config_defaults_to_disabled():
    config = AIConfig.from_env({})
    assert not config.enabled
    with pytest.raises(AINotConfiguredError):
        create_provider(config)


def test_config_anthropic_defaults_model():
    config = AIConfig.from_env({"CODESLOP_AI_PROVIDER": "Anthropic"})
    assert config.provider == "anthropic"
    assert config.resolved_model == "claude-opus-5-5"
    assert config.effort == "medium"


def test_config_rejects_unknown_provider():
    with pytest.raises(ValueError, match="CODESLOP_AI_PROVIDER"):
        AIConfig.from_env({"CODESLOP_AI_PROVIDER": "magic"})


def test_openai_provider_requires_model():
    with pytest.raises(AINotConfiguredError, match="CODESLOP_AI_MODEL"):
        OpenAICompatibleProvider(AIConfig(provider="openai"), client=object())


# --- schemas and prompts ---------------------------------------------------------------------------


@pytest.mark.parametrize("model", [ExplainOutput, OptimizeOutput])
def test_schemas_are_strict(model):
    schema = strict_schema(model)
    text = json.dumps(schema)
    assert "$ref" not in text and "$defs" not in text and '"title"' not in text

    def check(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert set(node["required"]) == set(node["properties"])
            for v in node.values():
                check(v)
        elif isinstance(node, list):
            for v in node:
                check(v)

    check(schema)


def test_prompt_contains_engine_evidence(report):
    system, user = explain_prompt(SOURCE, report)
    assert "Never invent" in system
    assert "must not claim it was AI-generated" in system
    assert "   4 |         if x not in seen:" in user
    context = engine_context(report)
    assert context["findings"][0]["id"] == 0
    assert context["findings"][0]["rule"] == "CS008"
    assert numbered_source("a\nb").splitlines() == ["   1 | a", "   2 | b"]


# --- explain ---------------------------------------------------------------------------------------


def test_explain_returns_validated_result(report):
    provider = FakeProvider(explain_answer())
    result = explain(SOURCE, report, provider)
    assert provider.calls[0]["schema_name"] == "code_slop_explanation"
    assert result["generated_by_ai"] is True
    assert result["provider"] == "fake"
    [finding] = result["findings"]
    assert finding["rule_id"] == "CS008" and finding["line"] == 4
    assert finding["snippet_parses"] is True
    assert result["summary_unverified_claims"] == []  # O(n^2) is what the engine reported
    assert result["tradeoffs"][0]["unverified_claims"] == []
    assert result["ai_style"]["disclaimer"] == AI_STYLE_DISCLAIMER
    assert result["dropped_items"] == 0


def test_explain_drops_items_that_do_not_match_the_code(report):
    answer = explain_answer(
        findings=[
            {"finding_id": 7, "explanation": "No such finding.", "improved_snippet": None},
            {"finding_id": 0, "explanation": "Use a set.", "improved_snippet": "def broken(:"},
            {"finding_id": 0, "explanation": "Duplicate.", "improved_snippet": None},
        ],
        overengineering=[{"line": 99, "observation": "x", "simpler_alternative": "y"}],
        tradeoffs=[{"function": "not_here", "discussion": "z"}],
        ai_style={"assessment": "few_signals", "signals": [{"line": 50, "signal": "?"}], "reasoning": "r"},
    )
    result = explain(SOURCE, report, FakeProvider(answer))
    assert len(result["findings"]) == 1
    assert result["findings"][0]["snippet_parses"] is False
    assert result["overengineering"] == [] and result["tradeoffs"] == []
    assert result["ai_style"]["signals"] == []
    assert result["dropped_items"] == 4


def test_explain_flags_complexity_the_engine_did_not_report(report):
    answer = explain_answer(summary="This runs in O(n log n) time, or maybe O(n^2).")
    result = explain(SOURCE, report, FakeProvider(answer))
    assert result["summary_unverified_claims"] == ["O(n log n)"]


def test_explain_rejects_malformed_answer(report):
    with pytest.raises(ProviderError, match="structure"):
        explain(SOURCE, report, FakeProvider({"summary": "only this"}))


def test_explain_requires_parseable_source():
    broken = analyze("def f(:\n", filename="x.py")
    with pytest.raises(ValueError):
        explain("def f(:\n", broken, FakeProvider(explain_answer()))


# --- optimize --------------------------------------------------------------------------------------


def test_optimize_is_checked_by_the_engine(report):
    provider = FakeProvider({
        "proposed_code": FASTER,
        "summary": "Track seen items in a set; O(n) instead of O(n^2).",
        "changes": [{"description": "set for membership", "finding_ids": [0, 42]}],
        "expected_effects": "Linear time. Runs 10x faster.",
    })
    result = optimize(SOURCE, report, provider, filename="dedupe.py")
    assert result["changes"][0]["finding_ids"] == [0]
    assert result["proposed_code"] == FASTER
    assert result["unverified_claims"] == []
    comparison = result["comparison"]
    assert comparison["validation"]["status"] == "static_checks_passed"
    assert comparison["validation"]["behavior_verified"] is False
    assert comparison["findings_resolved"] == {"CS008": 1}


def test_optimize_reports_invalid_code(report):
    provider = FakeProvider({"proposed_code": "def dedupe(:", "summary": "s", "changes": [], "expected_effects": "e"})
    result = optimize(SOURCE, report, provider)
    assert result["comparison"]["validation"]["status"] == "invalid_syntax"


# --- Anthropic adapter -----------------------------------------------------------------------------


class FakeAnthropicMessages:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.kwargs = response, error, None

    def create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.response


def anthropic_client(messages):
    return SimpleNamespace(beta=SimpleNamespace(messages=messages))


def anthropic_response(text, stop_reason="end_turn"):
    return SimpleNamespace(stop_reason=stop_reason, content=[
        SimpleNamespace(type="thinking", thinking=""),
        SimpleNamespace(type="text", text=text),
    ])


def test_anthropic_request_shape():
    messages = FakeAnthropicMessages(anthropic_response('{"ok": true}'))
    provider = AnthropicProvider(AIConfig(provider="anthropic", effort="high"), client=anthropic_client(messages))
    out = provider.generate_json(system="sys", user="usr", schema={"type": "object"}, schema_name="n")
    assert out == {"ok": True}
    kw = messages.kwargs
    assert kw["model"] == "claude-opus-5-5"
    assert kw["system"] == "sys"
    assert kw["messages"] == [{"role": "user", "content": "usr"}]
    assert kw["output_config"] == {"effort": "high", "format": {"type": "json_schema", "schema": {"type": "object"}}}
    assert kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert kw["fallbacks"] == "default"
    assert "thinking" not in kw and "temperature" not in kw


@pytest.mark.parametrize(("stop_reason", "error"), [("refusal", RefusalError), ("max_tokens", ProviderError)])
def test_anthropic_stop_reasons(stop_reason, error):
    messages = FakeAnthropicMessages(anthropic_response("{}", stop_reason))
    provider = AnthropicProvider(AIConfig(provider="anthropic"), client=anthropic_client(messages))
    with pytest.raises(error):
        provider.generate_json(system="s", user="u", schema={}, schema_name="n")


def test_anthropic_errors_are_mapped():
    import anthropic

    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.APIConnectionError(request=request)
    provider = AnthropicProvider(AIConfig(provider="anthropic"),
                                 client=anthropic_client(FakeAnthropicMessages(error=error)))
    with pytest.raises(ProviderError, match="Could not reach"):
        provider.generate_json(system="s", user="u", schema={}, schema_name="n")


def test_anthropic_non_json_output():
    messages = FakeAnthropicMessages(anthropic_response("not json"))
    provider = AnthropicProvider(AIConfig(provider="anthropic"), client=anthropic_client(messages))
    with pytest.raises(ProviderError, match="valid JSON"):
        provider.generate_json(system="s", user="u", schema={}, schema_name="n")


# --- OpenAI-compatible adapter ---------------------------------------------------------------------


def openai_client(messages):
    return SimpleNamespace(chat=SimpleNamespace(completions=messages))


def openai_response(content, finish_reason="stop", refusal=None):
    message = SimpleNamespace(content=content, refusal=refusal)
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish_reason)])


def test_openai_request_shape():
    completions = FakeAnthropicMessages(openai_response('{"a": 1}'))
    config = AIConfig(provider="openai", model="llama3.1", base_url="http://localhost:11434/v1")
    provider = OpenAICompatibleProvider(config, client=openai_client(completions))
    assert provider.generate_json(system="sys", user="usr", schema={"type": "object"}, schema_name="n") == {"a": 1}
    kw = completions.kwargs
    assert kw["model"] == "llama3.1"
    assert kw["messages"][0] == {"role": "system", "content": "sys"}
    assert kw["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "n", "schema": {"type": "object"}, "strict": True},
    }


def test_openai_refusal_and_truncation():
    config = AIConfig(provider="openai", model="m")
    refused = OpenAICompatibleProvider(config, client=openai_client(
        FakeAnthropicMessages(openai_response(None, refusal="no"))))
    with pytest.raises(RefusalError):
        refused.generate_json(system="s", user="u", schema={}, schema_name="n")
    cut = OpenAICompatibleProvider(config, client=openai_client(
        FakeAnthropicMessages(openai_response('{"a"', finish_reason="length"))))
    with pytest.raises(ProviderError, match="cut off"):
        cut.generate_json(system="s", user="u", schema={}, schema_name="n")
