"""Pydantic schemas for the HTTP boundary.

Report responses use the engine's own dataclasses as the response model (FastAPI
builds their JSON Schema), while the body is produced by ``AnalysisReport.to_dict()``,
the same serialiser the CLI uses.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    api_version: str
    engine_version: str
    supported_languages: list[str]


class AnalyzeRequest(BaseModel):
    source: str = Field(description="Source code to analyse.")
    filename: str | None = Field(default=None, max_length=255, description="Optional name, used for display and "
                                 "language detection.")
    language: Literal["python"] | None = Field(default=None, description="Defaults to detection from the filename, "
                                               "then Python.")


class RuleInfo(BaseModel):
    rule_id: str
    name: str
    dimension: str
    description: str
    rationale: str


class MethodologyResponse(BaseModel):
    formula: str
    weights: dict[str, float]
    severity_points: dict[str, float]
    limitations: list[str]
    complexity_assumptions: list[str]
    rules: list[RuleInfo]


class ErrorResponse(BaseModel):
    detail: str
