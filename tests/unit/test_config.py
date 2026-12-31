"""Regression tests for environment variable parsing (CSV & empty lists in pydantic-settings)."""

from __future__ import annotations

import pytest

from app.core.config import Settings

pytestmark = pytest.mark.unit


def test_settings_parses_csv_cors_and_empty_allowed_domains_from_env(monkeypatch):
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
    )
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "")

    cfg = Settings(_env_file=None)

    assert cfg.cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
    ]
    assert cfg.allowed_email_domains == []


def test_settings_parses_multiple_institutional_domains_from_env(monkeypatch):
    monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "unimo.edu.mx, montrer.edu.mx, campus.unimo.edu.mx")

    cfg = Settings(_env_file=None)

    assert cfg.allowed_email_domains == [
        "unimo.edu.mx",
        "montrer.edu.mx",
        "campus.unimo.edu.mx",
    ]
