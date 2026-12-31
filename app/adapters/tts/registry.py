"""Voice catalog defaults and frontend alias resolution."""

from __future__ import annotations

from app.adapters.tts.base import VoiceSpec

DEFAULT_PIPER_VOICES: list[VoiceSpec] = [
    VoiceSpec(
        id="es_MX-ald-medium",
        alias="es_MX_1",
        display_name="Voz Masculina - México (Piper es_MX-ald-medium)",
        engine="piper",
        locale="es_MX",
        gender="male",
        quality="medium",
        license="MIT / verificar MODEL_CARD en rhasspy/piper-voices",
        is_active=True,
    ),
    VoiceSpec(
        id="es_MX-claude-high",
        alias="es_MX_2",
        display_name="Voz Femenina - México (Piper es_MX-claude-high)",
        engine="piper",
        locale="es_MX",
        gender="female",
        quality="high",
        license="Verificar MODEL_CARD en rhasspy/piper-voices",
        is_active=True,
    ),
    VoiceSpec(
        id="es_ES-davefx-medium",
        alias="es_ES_1",
        display_name="Voz Neutra Académica (Piper es_ES-davefx-medium)",
        engine="piper",
        locale="es_ES",
        gender="male",
        quality="medium",
        license="MIT / verificar MODEL_CARD en rhasspy/piper-voices",
        is_active=True,
    ),
]


class VoiceRegistry:
    """Resolves both frontend aliases (es_MX_1) and canonical Piper IDs (es_MX-ald-medium)."""

    def __init__(self, voices: list[VoiceSpec] | None = None) -> None:
        source = voices if voices is not None else DEFAULT_PIPER_VOICES
        self._voices: list[VoiceSpec] = list(source)

    def list_voices(self) -> list[VoiceSpec]:
        return list(self._voices)

    def find_voice(self, identifier: str) -> VoiceSpec | None:
        needle = identifier.strip()
        for voice in self._voices:
            if voice.id == needle or (voice.alias and voice.alias == needle):
                return voice
        return None

    def resolve_voice_id(self, identifier: str) -> str | None:
        voice = self.find_voice(identifier)
        return voice.id if voice else None
