"""Output schemas. Written as strict JSON Schema (all fields required, no extra keys) so both
Anthropic structured outputs and OpenAI strict mode accept them; Pydantic re-validates the result."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FindingExplanation(_Strict):
    finding_id: int
    explanation: str
    improved_snippet: str | None


class Overengineering(_Strict):
    line: int
    observation: str
    simpler_alternative: str


class Tradeoff(_Strict):
    function: str
    discussion: str


class StyleSignal(_Strict):
    line: int
    signal: str


class AIStyle(_Strict):
    assessment: Literal["insufficient_evidence", "few_signals", "some_signals", "many_signals"]
    signals: list[StyleSignal]
    reasoning: str


class ExplainOutput(_Strict):
    summary: str
    findings: list[FindingExplanation]
    overengineering: list[Overengineering]
    tradeoffs: list[Tradeoff]
    ai_style: AIStyle


class Change(_Strict):
    description: str
    finding_ids: list[int]


class OptimizeOutput(_Strict):
    proposed_code: str
    summary: str
    changes: list[Change]
    expected_effects: str


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Inline Pydantic's JSON Schema into the strict, ref-free subset both providers accept."""
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(defs[node["$ref"].split("/")[-1]])
            out = {k: walk(v) for k, v in node.items() if k not in {"title", "default"}}
            if out.get("type") == "object" and "properties" in out:
                out["required"] = list(out["properties"])
                out["additionalProperties"] = False
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(raw)
