"""Audio library endpoints: listing, metadata, MP3 export / WAV audit download, deletion."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_audio_storage, get_current_user_optional, get_db
from app.core.errors import AppError
from app.db.models import AudioAsset, User
from app.schemas.resources import AudioAssetOut, AudioListResponse
from app.services.storage import AudioStorage

router = APIRouter(prefix="/audios", tags=["Audios"])


@router.get("", response_model=AudioListResponse, summary="Listar biblioteca e historial de audios")
def list_audios(
    q: str | None = Query(default=None, description="Búsqueda por nombre o voz"),
    kind: Literal["monologue", "dialogue"] | None = Query(default=None),
    status: Literal["pending", "ready", "error"] | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> AudioListResponse:
    stmt = select(AudioAsset)
    count_stmt = select(func.count()).select_from(AudioAsset)

    if q:
        pattern = f"%{q.strip()}%"
        cond = or_(AudioAsset.filename.ilike(pattern), AudioAsset.voice_summary.ilike(pattern))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    if kind:
        stmt = stmt.where(AudioAsset.kind == kind)
        count_stmt = count_stmt.where(AudioAsset.kind == kind)
    if status:
        stmt = stmt.where(AudioAsset.status == status)
        count_stmt = count_stmt.where(AudioAsset.status == status)

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        stmt.order_by(AudioAsset.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return AudioListResponse(
        total=int(total),
        items=[AudioAssetOut.model_validate(row) for row in rows],
    )


@router.get("/{audio_id}", response_model=AudioAssetOut, summary="Detalle y auditoría de un audio")
def get_audio_detail(
    audio_id: uuid.UUID,
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> AudioAssetOut:
    asset = db.get(AudioAsset, audio_id)
    if not asset:
        raise AppError("Audio no encontrado.", code="AUDIO_NOT_FOUND", status_code=404)
    return AudioAssetOut.model_validate(asset)


@router.get(
    "/{audio_id}/download",
    summary="Descargar audio (MP3 por defecto para usuario; WAV maestro para auditoría)",
)
def download_audio(
    audio_id: uuid.UUID,
    format: Literal["mp3", "wav"] = Query(default="mp3"),
    db: Session = Depends(get_db),
    storage: AudioStorage = Depends(get_audio_storage),
    _current_user: User | None = Depends(get_current_user_optional),
) -> Response:
    asset = db.get(AudioAsset, audio_id)
    if not asset:
        raise AppError("Audio no encontrado.", code="AUDIO_NOT_FOUND", status_code=404)
    if asset.status != "ready":
        raise AppError(
            "El archivo de audio aún no está disponible para descarga.",
            code="AUDIO_NOT_READY",
            status_code=409,
        )

    if format == "wav":
        rel_path = asset.wav_path
        media_type = "audio/wav"
        download_name = asset.filename.rsplit(".", 1)[0] + ".wav"
    else:
        rel_path = asset.mp3_path
        media_type = "audio/mpeg"
        download_name = asset.filename.rsplit(".", 1)[0] + ".mp3"

    data = storage.read_bytes(rel_path) if rel_path else None
    if data is None:
        raise AppError(
            "El archivo físico no se encontró en el almacenamiento.",
            code="AUDIO_FILE_MISSING",
            status_code=404,
        )

    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )


@router.delete("/{audio_id}", status_code=204, summary="Eliminar registro y archivos de audio")
def delete_audio(
    audio_id: uuid.UUID,
    db: Session = Depends(get_db),
    storage: AudioStorage = Depends(get_audio_storage),
    _current_user: User | None = Depends(get_current_user_optional),
) -> Response:
    asset = db.get(AudioAsset, audio_id)
    if not asset:
        raise AppError("Audio no encontrado.", code="AUDIO_NOT_FOUND", status_code=404)

    storage.delete(asset.wav_path)
    storage.delete(asset.mp3_path)
    db.delete(asset)
    db.commit()
    return Response(status_code=204)
