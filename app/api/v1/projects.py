"""Projects and script versioning endpoints (RF-07, RF-08)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user_optional, get_db, get_tts_orchestrator
from app.core.errors import AppError
from app.db.models import ScriptVersion, User
from app.schemas.resources import (
    ProjectCreate,
    ProjectListResponse,
    ProjectOut,
    ScriptVersionCreate,
    ScriptVersionOut,
)
from app.services import project_service
from app.services.tts_service import TTSOrchestrator

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=ProjectListResponse, summary="Listar proyectos y guiones")
def list_projects(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> ProjectListResponse:
    total, items = project_service.list_projects(db, limit=limit, offset=offset)
    return ProjectListResponse(total=total, items=items)


@router.post("", response_model=ProjectOut, status_code=201, summary="Crear proyecto con versión 1")
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
) -> ProjectOut:
    return project_service.create_project(
        db,
        payload,
        user_id=current_user.id if current_user else None,
    )


@router.get("/{project_id}", response_model=ProjectOut, summary="Consultar proyecto y versiones")
def get_project(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> ProjectOut:
    return project_service.get_project(db, project_id)


@router.post(
    "/{project_id}/versions",
    response_model=ScriptVersionOut,
    status_code=201,
    summary="Guardar una nueva versión corregida del guion (RF-07)",
)
def add_version(
    project_id: uuid.UUID,
    payload: ScriptVersionCreate,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
) -> ScriptVersionOut:
    return project_service.add_script_version(
        db,
        project_id,
        payload,
        author_id=current_user.id if current_user else None,
    )


@router.post(
    "/{project_id}/versions/{version_id}/generate",
    summary="Generar audio MP3 a partir de una versión específica del guion",
)
def generate_from_version(
    project_id: uuid.UUID,
    version_id: uuid.UUID,
    speed: float = Query(default=1.0, ge=0.5, le=2.0),
    db: Session = Depends(get_db),
    orchestrator: TTSOrchestrator = Depends(get_tts_orchestrator),
    current_user: User | None = Depends(get_current_user_optional),
) -> Response:
    version = db.scalar(
        select(ScriptVersion)
        .options(selectinload(ScriptVersion.utterances), selectinload(ScriptVersion.project))
        .where(ScriptVersion.id == version_id, ScriptVersion.project_id == project_id)
    )
    if not version:
        raise AppError("Versión de guion no encontrada.", code="VERSION_NOT_FOUND", status_code=404)

    ordered = sorted(version.utterances, key=lambda u: u.order_index)
    if not ordered:
        raise AppError(
            "La versión no contiene intervenciones.", code="EMPTY_VERSION", status_code=400
        )

    user_id = current_user.id if current_user else None
    if version.project.kind == "dialogue" or len({u.speaker for u in ordered}) > 1:
        voice_a = next((u.voice_id for u in ordered if u.speaker == "A"), ordered[0].voice_id)
        voice_b = next((u.voice_id for u in ordered if u.speaker == "B"), ordered[-1].voice_id)
        result = orchestrator.generate_dialogue(
            db,
            voice_a_id=voice_a,
            voice_b_id=voice_b,
            utterances=[{"speaker": u.speaker, "text": u.text} for u in ordered],
            speed=speed,
            user_id=user_id,
            version_id=version.id,
        )
    else:
        combined_text = "\n\n".join(u.text for u in ordered)
        result = orchestrator.generate_monologue(
            db,
            text=combined_text,
            voice_id=ordered[0].voice_id,
            speed=speed,
            user_id=user_id,
            version_id=version.id,
        )

    return Response(
        content=result.mp3_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": f'attachment; filename="{result.filename}"',
            "X-Audio-Id": str(result.audio_id),
            "X-Audio-Wav-Sha256": result.wav_sha256,
        },
    )
