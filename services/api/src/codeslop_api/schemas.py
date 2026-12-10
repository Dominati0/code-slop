"""Pydantic response/request schemas."""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    api_version: str
    engine_version: str
    supported_languages: list[str]
