"""System health, production metrics, and TI logs endpoints."""

from __future__ import annotations

import platform

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.adapters.tts.base import TTSAdapter
from app.api.deps import get_app_settings, get_current_user_optional, get_db, get_tts_adapter
from app.core.config import Settings
from app.core.logging import get_log_handler
from app.db.models import User
from app.db.session import check_database_health
from app.schemas.system import (
    LogEntryOut,
    LogListResponse,
    ProductionMetricsOut,
    SystemHealthOut,
)
from app.services.metrics_service import compute_production_metrics

router = APIRouter(prefix="/system", tags=["System & Supervision"])


@router.get(
    "/health",
    response_model=SystemHealthOut,
    summary="Estado detallado de API, DB y Piper",
)
def system_health(
    settings: Settings = Depends(get_app_settings),
    db: Session = Depends(get_db),
    adapter: TTSAdapter = Depends(get_tts_adapter),
) -> SystemHealthOut:
    return SystemHealthOut(
        api={
            "status": "ok",
            "version": settings.app_version,
            "python": platform.python_version(),
        },
        database=check_database_health(db),
        tts=adapter.health_check(),
        auth_mode=settings.auth_mode,
        environment=settings.environment,
    )


@router.get(
    "/metrics",
    response_model=ProductionMetricsOut,
    summary="Métricas globales de producción de audio",
)
def production_metrics(
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> ProductionMetricsOut:
    return compute_production_metrics(db)


@router.get(
    "/logs",
    response_model=LogListResponse,
    summary="Últimos eventos registrados por el API",
)
def recent_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _current_user: User | None = Depends(get_current_user_optional),
) -> LogListResponse:
    entries = get_log_handler().recent(limit=limit)
    return LogListResponse(
        items=[
            LogEntryOut(
                timestamp=e.timestamp,
                level=e.level,
                logger=e.logger,
                message=e.message,
            )
            for e in entries
        ]
    )
