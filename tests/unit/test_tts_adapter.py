"""Unit tests for TTS adapter abstraction, voice alias registry, and Piper HTTP client (RNF-05)."""

from __future__ import annotations

import httpx
import pytest

from app.adapters.tts.base import TTSAdapterError
from app.adapters.tts.piper import PiperHTTPAdapter
from app.adapters.tts.registry import VoiceRegistry
from tests.conftest import make_sine_wav_bytes

pytestmark = pytest.mark.unit


def test_voice_registry_resolves_frontend_aliases_and_canonical_ids():
    registry = VoiceRegistry()

    assert registry.resolve_voice_id("es_MX_1") == "es_MX-ald-medium"
    assert registry.resolve_voice_id("es_MX_2") == "es_MX-claude-high"
    assert registry.resolve_voice_id("es_ES_1") == "es_ES-davefx-medium"
    assert registry.resolve_voice_id("es_MX-ald-medium") == "es_MX-ald-medium"


def test_piper_http_adapter_converts_speed_to_length_scale_and_returns_wav():
    captured: dict = {}
    sample_wav = make_sine_wav_bytes(duration_seconds=0.2)

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = request.read().decode("utf-8")
        return httpx.Response(200, content=sample_wav, headers={"Content-Type": "audio/wav"})

    transport = httpx.MockTransport(handler)
    adapter = PiperHTTPAdapter(base_url="http://tts:5000", transport=transport)

    result = adapter.synthesize(text="Hola mundo", voice_id="es_MX-ald-medium", speed=1.25)

    assert result.wav_bytes == sample_wav
    assert result.voice_id == "es_MX-ald-medium"
    assert captured["url"] == "http://tts:5000/synthesize"
    assert '"length_scale": 0.8' in captured["body"] or '"length_scale":0.8' in captured["body"]


def test_piper_http_adapter_raises_structured_error_on_engine_failure():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"detail": "Modelo no cargado"})

    adapter = PiperHTTPAdapter(
        base_url="http://tts:5000",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(TTSAdapterError) as exc_info:
        adapter.synthesize(text="Prueba", voice_id="es_MX-ald-medium", speed=1.0)

    assert exc_info.value.code == "TTS_UNAVAILABLE"
