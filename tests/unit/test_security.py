"""Unit tests for authentication mode and multi-domain institutional allowlist (RF-09)."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.security import AuthError, is_email_domain_allowed, verify_google_token_payload

pytestmark = pytest.mark.unit


def test_multi_domain_allowlist_accepts_any_configured_institutional_domain():
    allowed = ["unimo.edu.mx", "montrer.edu.mx", "campus.montrer.edu.mx"]

    assert is_email_domain_allowed("ana@unimo.edu.mx", allowed) is True
    assert is_email_domain_allowed("docente@MONTRER.EDU.MX", allowed) is True
    assert is_email_domain_allowed("externo@gmail.com", allowed) is False


def test_empty_domain_allowlist_permits_any_verified_email():
    assert is_email_domain_allowed("anyone@example.org", []) is True


def test_verify_google_payload_rejects_unverified_email_or_disallowed_domain():
    settings = Settings(
        auth_mode="google",
        google_client_id="client-id-123",
        allowed_email_domains=["unimo.edu.mx", "montrer.edu.mx"],
    )

    with pytest.raises(AuthError):
        verify_google_token_payload(
            {"sub": "123", "email": "user@gmail.com", "email_verified": True},
            settings=settings,
        )

    with pytest.raises(AuthError):
        verify_google_token_payload(
            {"sub": "123", "email": "user@unimo.edu.mx", "email_verified": False},
            settings=settings,
        )

    identity = verify_google_token_payload(
        {
            "sub": "google-sub-42",
            "email": "profesor@montrer.edu.mx",
            "email_verified": True,
            "name": "Prof. Montrer",
        },
        settings=settings,
    )
    assert identity.google_sub == "google-sub-42"
    assert identity.email == "profesor@montrer.edu.mx"
