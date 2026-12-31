"""Authentication & multi-domain authorization hooks (RF-09)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.config import Settings
from app.core.errors import AppError


class AuthError(AppError):
    """Raised when identity verification or domain authorization fails."""

    def __init__(self, message: str, *, code: str = "UNAUTHORIZED", status_code: int = 401) -> None:
        super().__init__(message, code=code, status_code=status_code)


@dataclass(frozen=True)
class VerifiedIdentity:
    google_sub: str
    email: str
    full_name: str
    hosted_domain: str | None = None


def is_email_domain_allowed(email: str, allowed_domains: list[str]) -> bool:
    """Return True if email belongs to one of the allowed institutional domains.

    When `allowed_domains` is empty, any verified email is permitted (pending domain config).
    """
    if not allowed_domains:
        return True
    if "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1].strip().lower()
    normalized_allowed = {d.strip().lower().lstrip("@") for d in allowed_domains if d.strip()}
    return domain in normalized_allowed


def verify_google_token_payload(payload: dict[str, Any], settings: Settings) -> VerifiedIdentity:
    """Validate claims extracted from a verified Google OIDC ID token."""
    sub = str(payload.get("sub") or "").strip()
    email = str(payload.get("email") or "").strip().lower()
    email_verified = bool(payload.get("email_verified", False))
    full_name = str(payload.get("name") or email.split("@")[0] or "Usuario").strip()
    hosted_domain = payload.get("hd")

    if not sub or not email:
        raise AuthError("El token de Google no contiene identidad válida (sub/email).")
    if not email_verified:
        raise AuthError("La cuenta de Google no tiene el correo verificado.", status_code=403)
    if not is_email_domain_allowed(email, settings.allowed_email_domains):
        raise AuthError(
            "El dominio del correo electrónico no está autorizado para esta plataforma.",
            code="DOMAIN_NOT_ALLOWED",
            status_code=403,
        )

    return VerifiedIdentity(
        google_sub=sub,
        email=email,
        full_name=full_name,
        hosted_domain=str(hosted_domain) if hosted_domain else None,
    )


def verify_google_id_token(raw_token: str, settings: Settings) -> VerifiedIdentity:
    """Verify a Google ID token signature, audience, and issuer via google-auth."""
    if not settings.google_client_id:
        raise AuthError(
            "GOOGLE_CLIENT_ID no está configurado en el servidor.",
            code="AUTH_NOT_CONFIGURED",
            status_code=503,
        )

    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        payload = id_token.verify_oauth2_token(
            raw_token,
            google_requests.Request(),
            settings.google_client_id,
        )
    except Exception as exc:  # pragma: no cover - external Google certs
        raise AuthError(f"Token de Google inválido o expirado: {exc}") from exc

    return verify_google_token_payload(payload, settings=settings)
