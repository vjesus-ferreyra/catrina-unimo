"""Authentication endpoints (Google OIDC ready when institutional domain is assigned)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_db
from app.core.config import Settings
from app.core.security import verify_google_id_token
from app.db.models import User, utcnow
from app.schemas.system import GoogleAuthRequest, UserProfileOut

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/google",
    response_model=UserProfileOut,
    summary="Verificar ID Token de Google OIDC (requiere GOOGLE_CLIENT_ID)",
)
def google_login(
    payload: GoogleAuthRequest,
    settings: Settings = Depends(get_app_settings),
    db: Session = Depends(get_db),
) -> UserProfileOut:
    identity = verify_google_id_token(payload.credential, settings=settings)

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

    return UserProfileOut(
        id=str(user.id),
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        auth_mode=settings.auth_mode,
        authenticated=True,
    )


@router.post("/logout", summary="Cerrar sesión actual")
def logout() -> dict[str, str]:
    return {"status": "ok", "message": "Sesión finalizada."}
