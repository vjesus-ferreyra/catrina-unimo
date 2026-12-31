"""FastAPI dependency injection providers."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.tts.base import TTSAdapter
from app.core.config import Settings
from app.core.security import AuthError, verify_google_id_token
from app.db.models import User, utcnow
from app.services.storage import AudioStorage
from app.services.tts_service import TTSOrchestrator


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Generator[Session, None, None]:
    session_factory = request.app.state.session_factory
    session: Session = session_factory()
    try:
        yield session
    finally:
        session.close()


def get_tts_adapter(request: Request) -> TTSAdapter:
    return request.app.state.tts_adapter


def get_audio_storage(request: Request) -> AudioStorage:
    return request.app.state.audio_storage


def get_tts_orchestrator(
    settings: Settings = Depends(get_app_settings),
    adapter: TTSAdapter = Depends(get_tts_adapter),
    storage: AudioStorage = Depends(get_audio_storage),
) -> TTSOrchestrator:
    return TTSOrchestrator(settings=settings, adapter=adapter, storage=storage)


def get_current_user_optional(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_app_settings),
    db: Session = Depends(get_db),
) -> User | None:
    """Resolve authenticated user when AUTH_MODE=google; returns None when AUTH_MODE=disabled."""
    if settings.auth_mode == "disabled":
        return None

    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError("Se requiere un token Bearer de autenticación.")

    raw_token = authorization.split(" ", 1)[1].strip()
    identity = verify_google_id_token(raw_token, settings=settings)

    user = db.scalar(select(User).where(User.google_sub == identity.google_sub))
    if not user:
        user = db.scalar(select(User).where(User.email == identity.email))
    if not user:
        user = User(
            google_sub=identity.google_sub,
            email=identity.email,
            full_name=identity.full_name,
            role="creator",
            last_access_at=utcnow(),
        )
        db.add(user)
    else:
        user.google_sub = identity.google_sub
        user.last_access_at = utcnow()
    db.commit()
    db.refresh(user)
    return user
