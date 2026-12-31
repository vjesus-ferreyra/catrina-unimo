"""Integration tests for Audio Library, WAV archival audit download, MP3 export, and deletion."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_audio_library_lists_generated_audios_and_supports_mp3_and_wav_downloads(
    client: TestClient,
):
    gen_mono = client.post(
        "/api/v1/tts/generate",
        json={"text": "Audio de prueba para biblioteca.", "voice_id": "es_MX_1", "speed": 1.0},
    )
    assert gen_mono.status_code == 200
    audio_id = gen_mono.headers["x-audio-id"]

    gen_dial = client.post(
        "/api/v1/tts/dialogue/generate",
        json={
            "voice_a_id": "es_MX_1",
            "voice_b_id": "es_MX_2",
            "utterances": [
                {"speaker": "A", "text": "Pregunta del docente."},
                {"speaker": "B", "text": "Respuesta del estudiante."},
            ],
        },
    )
    assert gen_dial.status_code == 200

    # List all audios
    listing = client.get("/api/v1/audios")
    assert listing.status_code == 200
    data = listing.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2

    # Filter by kind=dialogue
    filtered = client.get("/api/v1/audios", params={"kind": "dialogue"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["kind"] == "dialogue"

    # Retrieve single metadata including audit SHA-256 of internal WAV
    detail = client.get(f"/api/v1/audios/{audio_id}")
    assert detail.status_code == 200
    meta = detail.json()
    assert meta["id"] == audio_id
    assert meta["status"] == "ready"
    assert len(meta["wav_sha256"]) == 64
    assert meta["duration_seconds"] > 0

    # Default download is MP3 (export format)
    dl_mp3 = client.get(f"/api/v1/audios/{audio_id}/download")
    assert dl_mp3.status_code == 200
    assert dl_mp3.headers["content-type"] == "audio/mpeg"
    assert ".mp3" in dl_mp3.headers["content-disposition"]

    # Audit download explicitly returns internal lossless WAV
    dl_wav = client.get(f"/api/v1/audios/{audio_id}/download", params={"format": "wav"})
    assert dl_wav.status_code == 200
    assert dl_wav.headers["content-type"] == "audio/wav"
    assert dl_wav.content[:4] == b"RIFF"

    # Delete audio removes record and files cleanly
    deleted = client.delete(f"/api/v1/audios/{audio_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/audios/{audio_id}").status_code == 404
