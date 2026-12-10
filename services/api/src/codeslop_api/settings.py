"""Environment-based configuration. Every variable is prefixed with ``CODESLOP_``."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)
    max_source_bytes: int = 200_000

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        env = dict(os.environ) if env is None else env
        origins = env.get("CODESLOP_CORS_ORIGINS")
        return cls(
            environment=env.get("CODESLOP_ENV", cls.environment),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()) if origins else cls.cors_origins,
            max_source_bytes=int(env.get("CODESLOP_MAX_SOURCE_BYTES", cls.max_source_bytes)),
        )
