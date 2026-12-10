"""Environment-based configuration. Every variable is prefixed with ``CODESLOP_``."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from codeslop_ai import AIConfig


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)
    max_source_bytes: int = 200_000
    rate_limit_per_minute: int = 60  # per client IP; 0 disables the limiter
    trust_proxy_headers: bool = False  # use X-Forwarded-For for the client IP (only behind a trusted proxy)
    ai_rate_limit_per_minute: int = 10  # stricter limit for endpoints that call an AI provider; 0 disables
    ai: AIConfig = field(default_factory=AIConfig)
    # Benchmarks run submitted code (sandboxed). Off unless the operator turns them on.
    benchmarks_enabled: bool = False
    bench_rate_limit_per_minute: int = 5
    bench_concurrency: int = 1
    bench_max_n: int = 100_000
    web_dist: str | None = None  # path to the web app's `dist/`; when set, the API also serves the web app

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        env = dict(os.environ) if env is None else env
        origins = env.get("CODESLOP_CORS_ORIGINS")
        return cls(
            environment=env.get("CODESLOP_ENV", cls.environment),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()) if origins else cls.cors_origins,
            max_source_bytes=int(env.get("CODESLOP_MAX_SOURCE_BYTES", cls.max_source_bytes)),
            rate_limit_per_minute=int(env.get("CODESLOP_RATE_LIMIT_PER_MINUTE", cls.rate_limit_per_minute)),
            trust_proxy_headers=env.get("CODESLOP_TRUST_PROXY_HEADERS", "").lower() in {"1", "true", "yes"},
            ai_rate_limit_per_minute=int(env.get("CODESLOP_AI_RATE_LIMIT_PER_MINUTE", cls.ai_rate_limit_per_minute)),
            ai=AIConfig.from_env(env),
            benchmarks_enabled=env.get("CODESLOP_BENCHMARKS_ENABLED", "").lower() in {"1", "true", "yes"},
            bench_rate_limit_per_minute=int(env.get("CODESLOP_BENCH_RATE_LIMIT_PER_MINUTE", 5)),
            bench_concurrency=int(env.get("CODESLOP_BENCH_CONCURRENCY", 1)),
            bench_max_n=int(env.get("CODESLOP_BENCH_MAX_N", 100_000)),
            web_dist=env.get("CODESLOP_WEB_DIST") or None,
        )
