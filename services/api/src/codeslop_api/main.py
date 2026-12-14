"""FastAPI application factory. Run with: uvicorn codeslop_api.main:app --reload

The API never executes submitted code and never stores it: a request's source
lives only for the duration of that request.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import codeslop_ai
import codeslop_engine
from codeslop_ai import AINotConfiguredError, Provider, ProviderError, RefusalError, create_provider
from codeslop_bench import (
    INPUT_KINDS,
    BenchmarkSpec,
    BenchmarkSpecError,
    SandboxError,
    benchmark,
    compare_benchmarks,
    network_isolation_available,
)
from codeslop_bench.runner import NOTES as BENCH_NOTES
from codeslop_engine import (
    AnalysisReport,
    Comparison,
    EngineConfig,
    SourceTooLargeError,
    UnsupportedLanguageError,
    all_rules,
    analyze,
    compare,
    rule_languages,
)
from codeslop_engine.complexity import BASE_ASSUMPTION, SPACE_ASSUMPTION
from codeslop_engine.fixes import fix_payload
from codeslop_engine.lessons import lessons_payload
from codeslop_engine.scoring import FORMULA, LIMITATIONS, SEVERITY_POINTS, WEIGHTS
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from . import __version__
from .ratelimit import RateLimiter
from .schemas import (
    AIRequest,
    AIStatus,
    AnalyzeRequest,
    BenchmarkRequest,
    BenchmarkStatus,
    CompareRequest,
    ErrorResponse,
    HealthResponse,
    LessonsRequest,
    MethodologyResponse,
    RuleInfo,
)
from .settings import Settings

log = logging.getLogger("codeslop.api")
AI_PATHS = {"/api/v1/explain", "/api/v1/optimize"}
BENCH_PATH = "/api/v1/benchmark"
_ERRORS = {code: {"model": ErrorResponse} for code in (400, 413, 422, 429)}
_AI_ERRORS = {**_ERRORS, **{code: {"model": ErrorResponse} for code in (502, 503)}}


def create_app(settings: Settings | None = None, provider: Provider | None = None) -> FastAPI:
    """``provider`` overrides the one built from ``settings.ai`` (used by tests)."""
    settings = settings or Settings.from_env()
    limiter = RateLimiter(settings.rate_limit_per_minute)
    ai_limiter = RateLimiter(settings.ai_rate_limit_per_minute)
    bench_limiter = RateLimiter(settings.bench_rate_limit_per_minute)
    bench_slots = threading.BoundedSemaphore(max(1, settings.bench_concurrency))
    engine_config = EngineConfig(max_source_bytes=settings.max_source_bytes)
    if provider is None and settings.ai.enabled:
        provider = create_provider(settings.ai)  # misconfiguration fails at startup, not on first request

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
            if retry_after is None and request.url.path in AI_PATHS:
                retry_after = ai_limiter.check(client)
            if retry_after is None and request.url.path == BENCH_PATH:
                retry_after = bench_limiter.check(client)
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
            ai=AIStatus(
                enabled=provider is not None,
                provider=provider.name if provider else None,
                model=provider.model if provider else None,
                destination=settings.ai.destination if provider else None,
            ),
            benchmarks=BenchmarkStatus(
                enabled=settings.benchmarks_enabled,
                network_isolated=network_isolation_available() if settings.benchmarks_enabled else None,
                input_kinds=list(INPUT_KINDS),
                max_n=settings.bench_max_n,
            ),
        )

    @v1.post(
        "/analyze",
        response_model=AnalysisReport,
        responses=_ERRORS,
        summary="Run static analysis on source code",
    )
    def analyze_source(body: AnalyzeRequest) -> JSONResponse:
        """Returns the engine report. A syntax error is a normal response with `parsed: false`."""
        language = body.language or ("python" if not body.filename else None)
        return JSONResponse(_analyze(body.source, body.filename, language).to_dict())

    def _analyze(source: str, filename: str | None, language: str | None = None) -> AnalysisReport:
        try:
            return analyze(source, filename=filename, language=language, config=engine_config)
        except SourceTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from None
        except UnsupportedLanguageError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None

    @v1.post("/compare", response_model=Comparison, responses=_ERRORS,
             summary="Diff, re-analyse and statically validate a proposed replacement")
    def compare_sources(body: CompareRequest) -> JSONResponse:
        """No AI involved. The proposal is parsed and analysed, never executed."""
        try:
            result = compare(body.original, body.proposed, filename=body.filename, config=engine_config)
        except SourceTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from None
        except UnsupportedLanguageError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        return JSONResponse(result.to_dict())

    @v1.post("/fix", responses=_ERRORS, summary="Plan, apply and verify the automatic fixes (nothing is written)")
    def fix_sources(body: AnalyzeRequest) -> JSONResponse:
        """The same fixes as `codeslop analyze --fix`, re-analysed; the caller decides whether to use the result."""
        language = body.language or ("python" if not body.filename else None)
        try:
            payload = fix_payload(body.source, filename=body.filename, language=language, config=engine_config)
        except SourceTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from None
        except UnsupportedLanguageError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        return JSONResponse(payload)

    @v1.post("/lessons", responses=_ERRORS, summary="Learning-mode lessons (`--learn`) for a list of rules")
    def lessons(body: LessonsRequest) -> JSONResponse:
        return JSONResponse(lessons_payload(body.rule_ids, body.language, body.lang))

    def _ai_ready(body: AIRequest) -> tuple[Provider, AnalysisReport]:
        if provider is None:
            raise HTTPException(status_code=503, detail="AI features are not configured on this server. "
                                "Static analysis and /compare work without them.")
        if not body.third_party_consent:
            raise HTTPException(status_code=400, detail="Set third_party_consent to true to confirm the code may "
                                f"be sent to {settings.ai.destination or 'the AI provider'}.")
        report = _analyze(body.source, body.filename, None if body.filename else "python")
        if report.language != "python":
            raise HTTPException(status_code=400, detail="AI features support Python only for now.")
        if not report.parsed:
            raise HTTPException(status_code=422, detail="The code has a syntax error. Fix it before asking the AI.")
        return provider, report

    def _run_ai(fn, *args: Any, **kwargs: Any) -> JSONResponse:
        try:
            return JSONResponse(fn(*args, **kwargs))
        except RefusalError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except (ProviderError, AINotConfiguredError) as exc:
            log.warning("AI provider error: %s", exc)
            raise HTTPException(status_code=502, detail=str(exc)) from None

    @v1.post("/explain", responses=_AI_ERRORS, summary="AI explanation grounded in the engine's findings")
    def explain_source(body: AIRequest) -> JSONResponse:
        """Sends the code and the engine report to the configured provider. Never changes the score."""
        ai, report = _ai_ready(body)
        return _run_ai(codeslop_ai.explain, body.source, report, ai)

    @v1.post("/optimize", responses=_AI_ERRORS, summary="AI-proposed rewrite, checked by the engine")
    def optimize_source(body: AIRequest) -> JSONResponse:
        """Returns the proposal with an engine comparison. The code is never executed or saved."""
        ai, report = _ai_ready(body)
        return _run_ai(codeslop_ai.optimize, body.source, report, ai, filename=body.filename)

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
                         rationale=r.rationale, languages=rule_languages(r.rule_id))
                for r in all_rules()
            ],
        )

    @v1.post(
        "/benchmark",
        responses={**_ERRORS, 503: {"model": ErrorResponse}},
        summary="Run a function on generated inputs in the sandbox and measure it",
    )
    def run_benchmark(body: BenchmarkRequest) -> JSONResponse:
        """Off unless CODESLOP_BENCHMARKS_ENABLED=true. Runs in a separate, limited, network-isolated process."""
        if not settings.benchmarks_enabled:
            raise HTTPException(status_code=503, detail="Benchmarking is disabled on this server. Static analysis "
                                "and comparison work without it; the CLI can benchmark locally.")
        for text in (body.original, body.proposed or ""):
            if len(text.encode()) > settings.max_source_bytes:
                raise HTTPException(status_code=413, detail="Source too large to benchmark.")
        spec = BenchmarkSpec(function=body.function, input_kind=body.input_kind, sizes=tuple(body.sizes))
        try:
            spec.validate(max_n=settings.bench_max_n)
        except BenchmarkSpecError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        if not bench_slots.acquire(blocking=False):
            raise HTTPException(status_code=429, detail="Another benchmark is running. Try again shortly.")
        try:
            if body.proposed is not None:
                return JSONResponse(compare_benchmarks(body.original, body.proposed, spec).to_dict())
            run, isolated = benchmark(body.original, spec)
            return JSONResponse({"spec": {**spec.__dict__, "sizes": list(spec.sizes)}, "original": run.to_dict(),
                                 "network_isolated": isolated, "notes": BENCH_NOTES})
        except BenchmarkSpecError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except SandboxError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        finally:
            bench_slots.release()

    app.include_router(v1)
    if settings.web_dist:
        _serve_web(app, Path(settings.web_dist))
    return app


def _serve_web(app: FastAPI, dist: Path) -> None:
    """Serve the built web app from the same origin as the API, with client-side routing."""
    index = dist / "index.html"
    if not index.is_file():
        raise RuntimeError(f"CODESLOP_WEB_DIST={dist} does not contain index.html. Run `npm run build` first.")
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (root / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(index)  # every other path is a client-side route


def _client_ip(request: Request, trust_proxy_headers: bool) -> str:
    if trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


app = create_app()
