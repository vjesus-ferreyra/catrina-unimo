"""Integration tests for dynamic Pronunciation Rules CRUD and live normalization."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_pronunciation_rules_crud_and_integration_with_normalize_endpoint(client: TestClient):
    # Starts empty (no hardcoded org seeds!)
    initial = client.get("/api/v1/pronunciation-rules")
    assert initial.status_code == 200
    assert initial.json()["items"] == []

    # Create a rule dynamically
    created = client.post(
        "/api/v1/pronunciation-rules",
        json={
            "term": "UNIMO",
            "replacement": "Ú-ni-mo",
            "description": "Pronunciación institucional de sigla",
            "case_sensitive": False,
            "is_regex": False,
            "is_active": True,
        },
    )
    assert created.status_code == 201
    rule_id = created.json()["id"]

    # Normalize endpoint immediately uses the persisted rule
    norm = client.post("/api/v1/tts/normalize", json={"text": "Bienvenidos a UNIMO."})
    assert norm.status_code == 200
    assert norm.json()["normalized_text"] == "Bienvenidos a Ú-ni-mo."

    # Deactivate rule -> no longer applied
    updated = client.patch(f"/api/v1/pronunciation-rules/{rule_id}", json={"is_active": False})
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False

    norm_after = client.post("/api/v1/tts/normalize", json={"text": "Bienvenidos a UNIMO."})
    assert norm_after.json()["normalized_text"] == "Bienvenidos a UNIMO."

    # Delete rule
    deleted = client.delete(f"/api/v1/pronunciation-rules/{rule_id}")
    assert deleted.status_code == 204
