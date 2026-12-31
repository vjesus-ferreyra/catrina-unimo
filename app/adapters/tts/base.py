"""Abstract TTS engine contract (RNF-05: swap TTS engine without touching business logic)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.core.errors import AppError


class TTSAdapterError(AppError):
    """Raised when the underlying TTS engine fails or is unreachable."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "TTS_ENGINE_ERROR",
        status_code: int = 502,
        utterance_index: int | None = None,
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status_code,
            utterance_index=utterance_index,
        )


@dataclass(frozen=True)
class VoiceSpec:
    id: str
    display_name: str
    engine: str
    locale: str
    gender: str = "neutral"
    quality: str = "medium"
    license: str = "Revisar MODEL_CARD"
    alias: str | None = None
    is_active: bool = True


@dataclass(frozen=True)
class SynthesisResult:
    wav_bytes: bytes
    sample_rate: int
    voice_id: str
    engine: str


class TTSAdapter(ABC):
    """Pluggable interface for Text-to-Speech engines (Piper, Kokoro, future engines)."""

    engine_name: str = "unknown"

    @abstractmethod
    def synthesize(self, text: str, voice_id: str, speed: float = 1.0) -> SynthesisResult:
        """Synthesize text into lossless WAV bytes using the specified canonical voice ID."""

    @abstractmethod
    def list_voices(self) -> list[VoiceSpec]:
        """Return voices available in this engine."""

    @abstractmethod
    def health_check(self) -> dict[str, Any]:
        """Return engine health status."""
