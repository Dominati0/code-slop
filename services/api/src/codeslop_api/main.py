"""FastAPI application factory. Run with: uvicorn codeslop_api.main:app --reload

The API never executes submitted code and never stores it: a request's source
lives only for the duration of that request.
"""

from __future__ import annotations

import codeslop_engine
from codeslop_engine import (
    AnalysisReport,
    EngineConfig,
    SourceTooLargeError,
    UnsupportedLanguageError,
    all_rules,
    analyze,
)
from codeslop_engine.complexity import BASE_ASSUMPTION, SPACE_ASSUMPTION
from codeslop_engine.scoring import FORMULA, LIMITATIONS, SEVERITY_POINTS, WEIGHTS
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .ratelimit import RateLimiter
from .schemas import AnalyzeRequest, ErrorResponse, HealthResponse, MethodologyResponse, RuleInfo
from .settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    limiter = RateLimiter(settings.rate_limit_per_minute)
    engine_config = EngineConfig(max_source_bytes=settings.max_source_bytes)

    app = FastAPI(
        title="Code Slop API",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method == "POST":
            client = _client_ip(request, settings.trust_proxy_headers)
            retry_after = limiter.check(client)
            if retry_after is not None:
                return JSONResponse(
                    {"detail": "Rate limit exceeded. Try again shortly."},
                    status_code=429,
                    headers={"Retry-After": str(max(1, round(retry_after)))},
                )
            length = request.headers.get("content-length")
            # JSON escaping can inflate the body, so allow headroom over the source limit.
            if length and length.isdigit() and int(length) > settings.max_source_bytes * 2 + 4096:
                return JSONResponse({"detail": "Request body too large."}, status_code=413)
        return await call_next(request)

    v1 = APIRouter(prefix="/api/v1")

    @v1.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            api_version=__version__,
            engine_version=codeslop_engine.__version__,
            supported_languages=list(codeslop_engine.SUPPORTED_LANGUAGES),
        )

    @v1.post(
        "/analyze",
        response_model=AnalysisReport,
        responses={400: {"model": ErrorResponse}, 413: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
        summary="Run static analysis on source code",
    )
    def analyze_source(body: AnalyzeRequest) -> JSONResponse:
        """Returns the engine report. A syntax error is a normal response with `parsed: false`."""
        language = body.language or ("python" if not body.filename else None)
        try:
            report = analyze(body.source, filename=body.filename, language=language, config=engine_config)
        except SourceTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from None
        except UnsupportedLanguageError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        return JSONResponse(report.to_dict())

    @v1.get("/methodology", response_model=MethodologyResponse, summary="Scoring formula, weights and rules")
    def methodology() -> MethodologyResponse:
        return MethodologyResponse(
            formula=FORMULA,
            weights={d.value: w for d, w in WEIGHTS.items()},
            severity_points={s.value: p for s, p in SEVERITY_POINTS.items()},
            limitations=LIMITATIONS,
            complexity_assumptions=[BASE_ASSUMPTION, SPACE_ASSUMPTION],
            rules=[
                RuleInfo(rule_id=r.rule_id, name=r.name, dimension=r.dimension.value, description=r.description,
                         rationale=r.rationale)
                for r in all_rules()
            ],
        )

    app.include_router(v1)
    return app


def _client_ip(request: Request, trust_proxy_headers: bool) -> str:
    if trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


app = create_app()
