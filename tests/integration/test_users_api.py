"""Integration tests for User Management endpoints matching frontend README proposal."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def test_users_crud_profile_and_audit_history(client: TestClient):
    # Create a user (role: creator)
    created = client.post(
        "/api/v1/users",
        json={
            "email": "creador@institucion.edu.mx",
            "full_name": "Creador de Prueba",
            "role": "creator",
        },
    )
    assert created.status_code == 201
    user = created.json()
    assert user["email"] == "creador@institucion.edu.mx"
    assert user["role"] == "creator"

    # Duplicate email returns 409 Conflict
    dup = client.post(
        "/api/v1/users",
        json={"email": "creador@institucion.edu.mx", "role": "creator"},
    )
    assert dup.status_code == 409

    # List users matches frontend README envelope { data: [...] }
    listed = client.get("/api/v1/users")
    assert listed.status_code == 200
    payload = listed.json()
    assert "data" in payload
    assert any(u["id"] == user["id"] for u in payload["data"])

    # Current user profile works in MVP disabled-auth mode
    me = client.get("/api/v1/users/me")
    assert me.status_code == 200
    assert "role" in me.json()

    # User history endpoint returns audio list for auditing
    history = client.get(f"/api/v1/users/{user['id']}/history")
    assert history.status_code == 200
    assert history.json()["user_id"] == user["id"]
    assert isinstance(history.json()["items"], list)
