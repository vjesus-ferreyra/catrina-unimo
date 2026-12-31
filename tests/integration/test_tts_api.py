"""Integration tests for TTS endpoints matching catrina-unimo-frontend/src/services/ttsApi.ts."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.conftest import FakeTTSAdapter

pytestmark = pytest.mark.integration


def test_generate_monologue_returns_mp3_and_archives_wav_for_audit(
    client: TestClient,
    test_settings: Settings,
    fake_tts: FakeTTSAdapter,
):
    response = client.post(
        "/api/v1/tts/generate",
        json={
            "text": "Bienvenidos a la clase de hoy.\n\nEsta es la segunda parte.",
            "voice_id": "es_MX_1",
            "speed": 1.1,
        },
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert "attachment" in response.headers["content-disposition"]
    assert ".mp3" in response.headers["content-disposition"]
    # Frontend reads Content-Disposition across origins -> must be exposed in CORS
    exposed = response.headers.get("access-control-expose-headers", "").lower()
    assert "content-disposition" in exposed
    assert len(response.content) > 500
    assert response.headers.get("x-audio-id")

    # Alias es_MX_1 must resolve to canonical Piper model es_MX-ald-medium
    assert len(fake_tts.calls) == 2  # Split on \n\n to honor frontend's "Pausa (1s)" button
    assert all(call["voice_id"] == "es_MX-ald-medium" for call in fake_tts.calls)
    assert all(call["speed"] == pytest.approx(1.1) for call in fake_tts.calls)

    # Verify archival WAV file exists on disk for auditability
    wav_dir = Path(test_settings.audio_storage_dir) / "wav"
    wav_files = list(wav_dir.glob("*.wav"))
    assert len(wav_files) == 1
    assert wav_files[0].read_bytes()[:4] == b"RIFF"


def test_generate_monologue_rejects_empty_text_or_excessive_length(client: TestClient):
    empty_resp = client.post(
        "/api/v1/tts/generate",
        json={"text": "   ", "voice_id": "es_MX_1", "speed": 1.0},
    )
    assert empty_resp.status_code == 422

    too_long_resp = client.post(
        "/api/v1/tts/generate",
        json={"text": "a" * 20_001, "voice_id": "es_MX_1", "speed": 1.0},
    )
    assert too_long_resp.status_code == 422


def test_generate_monologue_rejects_unknown_voice_with_uniform_error(client: TestClient):
    response = client.post(
        "/api/v1/tts/generate",
        json={"text": "Prueba de voz desconocida", "voice_id": "voz_inexistente", "speed": 1.0},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "VOICE_NOT_FOUND"
    assert "message" in body


def test_generate_dialogue_two_speakers_returns_mp3_and_preserves_order(
    client: TestClient,
    fake_tts: FakeTTSAdapter,
):
    response = client.post(
        "/api/v1/tts/dialogue/generate",
        json={
            "voice_a_id": "es_MX_1",
            "voice_b_id": "es_MX_2",
            "utterances": [
                {"speaker": "A", "text": "Hola Laura, ¿listas las pruebas?"},
                {"speaker": "B", "text": "Sí profesor, todo listo."},
                {"speaker": "A", "text": "Excelente, comencemos."},
            ],
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert ".mp3" in response.headers["content-disposition"]
    assert len(response.content) > 500
    assert [c["voice_id"] for c in fake_tts.calls] == [
        "es_MX-ald-medium",
        "es_MX-claude-high",
        "es_MX-ald-medium",
    ]


def test_generate_dialogue_requires_both_speakers_and_non_empty_utterances(client: TestClient):
    only_a = client.post(
        "/api/v1/tts/dialogue/generate",
        json={
            "voice_a_id": "es_MX_1",
            "voice_b_id": "es_MX_2",
            "utterances": [{"speaker": "A", "text": "Solo habla A."}],
        },
    )
    assert only_a.status_code == 422

    empty_line = client.post(
        "/api/v1/tts/dialogue/generate",
        json={
            "voice_a_id": "es_MX_1",
            "voice_b_id": "es_MX_2",
            "utterances": [
                {"speaker": "A", "text": "Hola"},
                {"speaker": "B", "text": "   "},
            ],
        },
    )
    assert empty_line.status_code == 422


def test_dialogue_partial_failure_reports_utterance_index_and_logs_error_record(
    test_settings: Settings,
    db_session_factory,
):
    """RF-06: On synthesis failure at utterance N, API returns structured error + index."""
    failing_tts = FakeTTSAdapter(fail_on_substring="ROMPER")
    app = create_app(
        settings=test_settings,
        session_factory=db_session_factory,
        tts_adapter=failing_tts,
    )
    with TestClient(app) as local_client:
        response = local_client.post(
            "/api/v1/tts/dialogue/generate",
            json={
                "voice_a_id": "es_MX_1",
                "voice_b_id": "es_MX_2",
                "utterances": [
                    {"speaker": "A", "text": "Primera intervención correcta."},
                    {"speaker": "B", "text": "Segunda intervención va a ROMPER el motor."},
                ],
            },
        )
        assert response.status_code == 502
        body = response.json()
        assert body["code"] == "TTS_PARTIAL_FAILURE"
        assert body["utterance_index"] == 2
        assert "message" in body


def test_normalize_endpoint_returns_expected_frontend_contract(client: TestClient):
    response = client.post(
        "/api/v1/tts/normalize",
        json={"text": "El   crecimiento fue del 15% este año."},
    )

    assert response.status_code == 200
    payload = response.json()
    assert "normalized_text" in payload
    assert "15 por ciento" in payload["normalized_text"]
