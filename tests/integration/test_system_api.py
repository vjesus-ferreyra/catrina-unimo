"""Integration tests for Voices catalog, Health checks, Production metrics, and Logs."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_list_voices_returns_active_catalog_with_aliases_and_licenses(client: TestClient):
    response = client.get("/api/v1/voices")
    assert response.status_code == 200
    voices = response.json()["items"]
    assert len(voices) >= 3
    aliases = {v["alias"] for v in voices}
    assert {"es_MX_1", "es_MX_2", "es_ES_1"}.issubset(aliases)
    for voice in voices:
        assert voice["engine"] == "piper"
        assert voice["license"]


def test_system_health_metrics_and_logs(client: TestClient):
    # Basic liveness probe
    live = client.get("/health")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    # Generate one audio so metrics reflect real activity
    gen = client.post(
        "/api/v1/tts/generate",
        json={
            "text": "Audio para verificar métricas del panel.",
            "voice_id": "es_MX_1",
            "speed": 1.0,
        },
    )
    assert gen.status_code == 200

    # Deep system health (for PiperServerDashboard.vue)
    sys_health = client.get("/api/v1/system/health")
    assert sys_health.status_code == 200
    health_data = sys_health.json()
    assert health_data["api"]["status"] == "ok"
    assert health_data["database"]["status"] == "ok"
    assert health_data["tts"]["status"] == "ok"

    # Production metrics (for ProductionDashboard.vue)
    metrics = client.get("/api/v1/system/metrics")
    assert metrics.status_code == 200
    m = metrics.json()
    assert m["total_audios_generated"] >= 1
    assert m["total_synthesized_seconds"] > 0
    assert m["total_characters_processed"] > 0

    # Recent system logs (for PiperServerDashboard.vue)
    logs = client.get("/api/v1/system/logs")
    assert logs.status_code == 200
    assert isinstance(logs.json()["items"], list)
