"""Shared pytest fixtures for Catrina TTS Backend (TDD suite)."""

from __future__ import annotations

import io
import math
import struct
import wave
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.adapters.tts.base import SynthesisResult, TTSAdapter, TTSAdapterError, VoiceSpec
from app.core.config import Settings
from app.db.base import Base
from app.main import create_app


def make_sine_wav_bytes(
    duration_seconds: float = 0.25,
    sample_rate: int = 22050,
    frequency_hz: float = 440.0,
) -> bytes:
    """Generate deterministic, valid 16-bit mono PCM WAV audio bytes for testing."""
    num_frames = max(1, int(sample_rate * duration_seconds))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_frames):
            sample = int(12000 * math.sin(2.0 * math.pi * frequency_hz * (i / sample_rate)))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


class FakeTTSAdapter(TTSAdapter):
    """Deterministic in-memory TTS adapter for fast, reliable integration tests."""

    engine_name = "piper"

    def __init__(self, fail_on_substring: str | None = None, healthy: bool = True) -> None:
        self.fail_on_substring = fail_on_substring
        self.healthy = healthy
        self.calls: list[dict[str, Any]] = []
        self._voices = [
            VoiceSpec(
                id="es_MX-ald-medium",
                alias="es_MX_1",
                display_name="Voz Masculina - México (Piper es_MX-ald-medium)",
                engine="piper",
                locale="es_MX",
                gender="male",
                quality="medium",
                license="MIT / revisar MODEL_CARD",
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
                license="MIT / revisar MODEL_CARD",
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
                license="MIT / revisar MODEL_CARD",
                is_active=True,
            ),
        ]

    def synthesize(self, text: str, voice_id: str, speed: float = 1.0) -> SynthesisResult:
        self.calls.append({"text": text, "voice_id": voice_id, "speed": speed})
        if self.fail_on_substring and self.fail_on_substring in text:
            raise TTSAdapterError(
                f"Fallo simulado del motor TTS para el segmento: {text[:30]}",
                code="TTS_ENGINE_ERROR",
            )
        # Vary pitch slightly per voice and duration by text length / speed
        freq = 440.0 if "ald" in voice_id else 587.33 if "claude" in voice_id else 523.25
        base_duration = min(1.5, max(0.15, len(text) / 120.0)) / max(speed, 0.5)
        wav_bytes = make_sine_wav_bytes(duration_seconds=base_duration, frequency_hz=freq)
        return SynthesisResult(
            wav_bytes=wav_bytes,
            sample_rate=22050,
            voice_id=voice_id,
            engine=self.engine_name,
        )

    def list_voices(self) -> list[VoiceSpec]:
        return list(self._voices)

    def health_check(self) -> dict[str, Any]:
        return {
            "status": "ok" if self.healthy else "unavailable",
            "engine": self.engine_name,
            "loaded_voices": len(self._voices),
        }


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Isolated settings pointing audio storage to a temporary directory."""
    return Settings(
        app_name="Catrina TTS Test API",
        organization_name="Organización de Prueba",
        environment="test",
        database_url="sqlite+pysqlite:///:memory:",
        audio_storage_dir=tmp_path / "audios",
        max_generation_characters=20_000,
        dialogue_pause_ms=250,
        paragraph_pause_ms=500,
        auth_mode="disabled",
        cors_origins=["http://localhost:5173"],
    )


@pytest.fixture()
def db_session_factory():
    """Create an isolated in-memory SQLAlchemy engine + sessionmaker per test."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_session_factory) -> Session:
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def fake_tts() -> FakeTTSAdapter:
    return FakeTTSAdapter()


@pytest.fixture()
def client(test_settings: Settings, db_session_factory, fake_tts: FakeTTSAdapter) -> TestClient:
    """FastAPI TestClient wired with isolated DB, temp storage, and FakeTTSAdapter."""
    app = create_app(
        settings=test_settings,
        session_factory=db_session_factory,
        tts_adapter=fake_tts,
    )
    with TestClient(app) as test_client:
        yield test_client
