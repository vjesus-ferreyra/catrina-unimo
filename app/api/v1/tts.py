"""TTS generation and text normalization endpoints (matches frontend src/services/ttsApi.ts)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, get_db, get_tts_orchestrator
from app.db.models import User
from app.schemas.tts import (
    DialogueGenerateRequest,
    GenerateAudioRequest,
    NormalizeRequest,
    NormalizeResponse,
)
from app.services.tts_service import TTSOrchestrator

router = APIRouter(prefix="/tts", tags=["TTS"])


@router.post(
    "/generate",
    summary="Generar audio sintético (monólogo) en formato MP3 (WAV archivado internamente)",
    responses={
        200: {"content": {"audio/mpeg": {}}, "description": "Archivo de audio MP3 exportado."},
    },
)
def generate_audio(
    payload: GenerateAudioRequest,
    db: Session = Depends(get_db),
    orchestrator: TTSOrchestrator = Depends(get_tts_orchestrator),
    current_user: User | None = Depends(get_current_user_optional),
) -> Response:
    result = orchestrator.generate_monologue(
        db,
        text=payload.text,
        voice_id=payload.voice_id,
        speed=payload.speed,
        user_id=current_user.id if current_user else None,
        project_title=payload.project_title,
    )
    return Response(
        content=result.mp3_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": f'attachment; filename="{result.filename}"',
            "X-Audio-Id": str(result.audio_id),
            "X-Audio-Wav-Sha256": result.wav_sha256,
            "X-Duration-Seconds": str(result.duration_seconds),
            "X-Generation-Ms": str(result.generation_ms),
        },
    )


@router.post(
    "/dialogue/generate",
    summary="Generar podcast / diálogo con dos interlocutores en MP3 (WAV archivado internamente)",
    responses={
        200: {"content": {"audio/mpeg": {}}, "description": "Archivo de audio MP3 exportado."},
    },
)
def generate_dialogue_audio(
    payload: DialogueGenerateRequest,
    db: Session = Depends(get_db),
    orchestrator: TTSOrchestrator = Depends(get_tts_orchestrator),
    current_user: User | None = Depends(get_current_user_optional),
) -> Response:
    result = orchestrator.generate_dialogue(
        db,
        voice_a_id=payload.voice_a_id,
        voice_b_id=payload.voice_b_id,
        utterances=[u.model_dump() for u in payload.utterances],
        speed=payload.speed,
        user_id=current_user.id if current_user else None,
        project_title=payload.project_title,
    )
    return Response(
        content=result.mp3_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": f'attachment; filename="{result.filename}"',
            "X-Audio-Id": str(result.audio_id),
            "X-Audio-Wav-Sha256": result.wav_sha256,
            "X-Duration-Seconds": str(result.duration_seconds),
            "X-Generation-Ms": str(result.generation_ms),
        },
    )


@router.post(
    "/normalize",
    response_model=NormalizeResponse,
    summary="Normalizar texto español y aplicar reglas activas de pronunciación",
)
def normalize_text(
    payload: NormalizeRequest,
    db: Session = Depends(get_db),
    orchestrator: TTSOrchestrator = Depends(get_tts_orchestrator),
    _current_user: User | None = Depends(get_current_user_optional),
) -> NormalizeResponse:
    normalized = orchestrator.normalize_text(db, payload.text)
    return NormalizeResponse(normalized_text=normalized)
