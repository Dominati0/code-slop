"""FastAPI application factory. Run with: uvicorn codeslop_api.main:app --reload"""

from __future__ import annotations

import codeslop_engine
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .schemas import HealthResponse
from .settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="Code Slop API", version=__version__)
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    v1 = APIRouter(prefix="/api/v1")

    @v1.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            api_version=__version__,
            engine_version=codeslop_engine.__version__,
            supported_languages=list(codeslop_engine.SUPPORTED_LANGUAGES),
        )

    app.include_router(v1)
    return app


app = create_app()
