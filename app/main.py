"""FastAPI application factory (ADR-0002)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.tts.base import TTSAdapter
from app.adapters.tts.piper import PiperHTTPAdapter
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.db.session import build_engine, build_session_factory
from app.services.storage import AudioStorage

logger = logging.getLogger("catrina.app")


def create_app(
    *,
    settings: Settings | None = None,
    session_factory: sessionmaker[Session] | None = None,
    tts_adapter: TTSAdapter | None = None,
    audio_storage: AudioStorage | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    engine = None
    if session_factory is None:
        engine = build_engine(cfg.database_url)
        session_factory = build_session_factory(engine)

    adapter = tts_adapter or PiperHTTPAdapter(
        base_url=cfg.tts_service_url,
        timeout_seconds=cfg.tts_timeout_seconds,
    )
    storage = audio_storage or AudioStorage(cfg.audio_storage_dir)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        logger.info(
            "Iniciando %s v%s (entorno=%s, motor=%s, auth=%s)",
            cfg.app_name,
            cfg.app_version,
            cfg.environment,
            adapter.engine_name,
            cfg.auth_mode,
        )
        yield
        if engine is not None:
            engine.dispose()

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description=(
            "API institucional de gestión y síntesis Text-to-Speech (TTS). "
            "Archiva internamente audio WAV sin pérdida para auditoría y exporta MP3."
        ),
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.session_factory = session_factory
    app.state.tts_adapter = adapter
    app.state.audio_storage = storage

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "X-Audio-Id",
            "X-Audio-Wav-Sha256",
            "X-Duration-Seconds",
            "X-Generation-Ms",
        ],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload())

    @app.get("/health", tags=["Health"], summary="Sonda de disponibilidad básica")
    def liveness() -> dict[str, str]:
        return {"status": "ok", "service": cfg.app_name, "version": cfg.app_version}

    app.include_router(api_v1_router)
    return app


app = create_app()
