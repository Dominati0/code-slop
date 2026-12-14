"""Pydantic schemas for the HTTP boundary.

Report responses use the engine's own dataclasses as the response model (FastAPI
builds their JSON Schema), while the body is produced by ``AnalysisReport.to_dict()``,
the same serialiser the CLI uses.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AIStatus(BaseModel):
    enabled: bool
    provider: str | None = Field(description="anthropic, openai, or null when AI is off.")
    model: str | None
    destination: str | None = Field(description="Where code is sent when an AI feature is used.")


class BenchmarkStatus(BaseModel):
    enabled: bool
    network_isolated: bool | None = Field(description="Whether the sandbox can cut off network access here.")
    input_kinds: list[str]
    max_n: int


class HealthResponse(BaseModel):
    status: str
    api_version: str
    engine_version: str
    supported_languages: list[str]
    ai: AIStatus
    benchmarks: BenchmarkStatus


class AnalyzeRequest(BaseModel):
    source: str = Field(description="Source code to analyse.")
    filename: str | None = Field(default=None, max_length=255, description="Optional name, used for display and "
                                 "language detection.")
    language: Literal["python", "javascript", "typescript", "c", "cpp", "java", "go"] | None = Field(
        default=None, description="Defaults to detection from the filename, then Python. JavaScript, TypeScript, C, "
        "C++, Java and Go need the engine's optional Tree-sitter extras (see /health supported_languages).")


class CompareRequest(BaseModel):
    original: str = Field(description="The current code.")
    proposed: str = Field(description="The candidate replacement, written by hand or by the AI.")
    filename: str | None = Field(default=None, max_length=255)


class LessonsRequest(BaseModel):
    rule_ids: list[str] = Field(max_length=100, description="Rule ids, e.g. the findings' rule_id values.")
    language: Literal["python", "javascript", "typescript", "c", "cpp", "java", "go"] = "python"
    lang: Literal["en", "id"] = Field(default="en", description="English or Indonesian.")


class AIRequest(BaseModel):
    source: str = Field(description="Python source to send to the configured AI provider.")
    filename: str | None = Field(default=None, max_length=255)
    third_party_consent: bool = Field(
        default=False,
        description="Must be true: confirms the user agreed to send this code to the provider named in "
        "/health's ai.destination.",
    )


class BenchmarkRequest(BaseModel):
    original: str = Field(description="Python source containing the function.")
    proposed: str | None = Field(default=None, description="Optional second version, run on identical inputs.")
    function: str = Field(max_length=100, description="Top-level function taking one argument.")
    input_kind: str = Field(default="list[int]", description="Generated input: see /health benchmarks.input_kinds.")
    sizes: list[int] = Field(default=[100, 1000, 10000], description="Input sizes, increasing.")


class RuleInfo(BaseModel):
    rule_id: str
    name: str
    dimension: str
    description: str
    rationale: str
    languages: list[str] = Field(description="Languages this server can check the rule for.")


class MethodologyResponse(BaseModel):
    formula: str
    weights: dict[str, float]
    severity_points: dict[str, float]
    limitations: list[str]
    complexity_assumptions: list[str]
    rules: list[RuleInfo]


class ErrorResponse(BaseModel):
    detail: str
