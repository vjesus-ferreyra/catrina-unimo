"""Integration tests for Projects and Script Versioning (RF-07, RF-08, ADR-0001)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_create_project_add_edited_versions_and_generate_audio(client: TestClient):
    create_resp = client.post(
        "/api/v1/projects",
        json={
            "title": "Lección 1 - Introducción",
            "kind": "monologue",
            "utterances": [
                {
                    "order_index": 1,
                    "speaker": "A",
                    "voice_id": "es_MX_1",
                    "text": "Versión inicial.",
                }
            ],
            "change_note": "Borrador inicial",
        },
    )
    assert create_resp.status_code == 201
    project = create_resp.json()
    project_id = project["id"]
    assert project["latest_version"]["version_number"] == 1

    # RF-07: Edit text to fix pronunciation -> creates version 2 while preserving version 1
    v2_resp = client.post(
        f"/api/v1/projects/{project_id}/versions",
        json={
            "change_note": "Corrección de pronunciación",
            "utterances": [
                {
                    "order_index": 1,
                    "speaker": "A",
                    "voice_id": "es_MX_1",
                    "text": "Versión corregida con mejor ritmo.",
                }
            ],
        },
    )
    assert v2_resp.status_code == 201
    v2 = v2_resp.json()
    assert v2["version_number"] == 2

    # Generate audio directly from version 2
    gen_resp = client.post(f"/api/v1/projects/{project_id}/versions/{v2['id']}/generate")
    assert gen_resp.status_code == 200
    assert gen_resp.headers["content-type"] == "audio/mpeg"

    # Fetch project shows both versions preserved
    fetched = client.get(f"/api/v1/projects/{project_id}")
    assert fetched.status_code == 200
    assert len(fetched.json()["versions"]) == 2
