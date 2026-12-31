"""User management endpoints matching frontend README contract."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_current_user_optional, get_db
from app.core.config import Settings
from app.db.models import User
from app.schemas.system import (
    UserCreate,
    UserHistoryOut,
    UserListResponse,
    UserOut,
    UserProfileOut,
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=UserListResponse, summary="Listar usuarios y conteo de audios")
def list_users(
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> UserListResponse:
    return UserListResponse(data=user_service.list_users(db))


@router.post("", response_model=UserOut, status_code=201, summary="Registrar un usuario")
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> UserOut:
    return user_service.create_user(db, payload)


@router.get("/me", response_model=UserProfileOut, summary="Perfil del usuario actual")
def get_me(
    settings: Settings = Depends(get_app_settings),
    current_user: User | None = Depends(get_current_user_optional),
) -> UserProfileOut:
    if current_user:
        return UserProfileOut(
            id=str(current_user.id),
            full_name=current_user.full_name,
            email=current_user.email,
            role=current_user.role,
            auth_mode=settings.auth_mode,
            authenticated=True,
        )
    return UserProfileOut(
        id="mvp-guest",
        full_name="Operador MVP",
        email="pendiente@institucion.local",
        role="creator",
        auth_mode=settings.auth_mode,
        authenticated=False,
    )


@router.get(
    "/{user_id}/history",
    response_model=UserHistoryOut,
    summary="Historial y auditoría de audios de un usuario",
)
def get_user_history(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> UserHistoryOut:
    return user_service.get_user_history(db, user_id)
