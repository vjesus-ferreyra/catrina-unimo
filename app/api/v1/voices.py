"""Voice catalog endpoints (RF-02)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.adapters.tts.base import TTSAdapter
from app.api.deps import get_current_user_optional, get_tts_adapter
from app.db.models import User
from app.schemas.system import VoiceListResponse, VoiceOut

router = APIRouter(prefix="/voices", tags=["Voices"])


@router.get("", response_model=VoiceListResponse, summary="Listar modelos de voz disponibles")
def list_voices(
    adapter: TTSAdapter = Depends(get_tts_adapter),
    _current_user: User | None = Depends(get_current_user_optional),
) -> VoiceListResponse:
    voices = adapter.list_voices()
    return VoiceListResponse(
        items=[
            VoiceOut(
                id=v.id,
                alias=v.alias,
                display_name=v.display_name,
                engine=v.engine,
                locale=v.locale,
                gender=v.gender,
                quality=v.quality,
                license=v.license,
                is_active=v.is_active,
            )
            for v in voices
        ]
    )
