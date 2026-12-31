"""User management and audit history service (RF-09)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import AudioAsset, User
from app.schemas.resources import AudioAssetOut
from app.schemas.system import UserCreate, UserHistoryOut, UserOut


def create_user(db: Session, payload: UserCreate) -> UserOut:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise AppError(
            f"Ya existe un usuario registrado con el correo '{payload.email}'.",
            code="USER_ALREADY_EXISTS",
            status_code=409,
        )

    display_name = payload.full_name or payload.email.split("@")[0].replace(".", " ").title()
    user = User(
        email=payload.email,
        full_name=display_name,
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        audios_generated=0,
        last_access=user.last_access_at,
        created_at=user.created_at,
    )


def list_users(db: Session) -> list[UserOut]:
    users = db.scalars(select(User).order_by(User.created_at.desc())).all()
    counts = dict(
        db.execute(
            select(AudioAsset.user_id, func.count(AudioAsset.id))
            .where(AudioAsset.user_id.is_not(None))
            .group_by(AudioAsset.user_id)
        ).all()
    )
    return [
        UserOut(
            id=u.id,
            full_name=u.full_name,
            email=u.email,
            role=u.role,
            is_active=u.is_active,
            audios_generated=int(counts.get(u.id, 0)),
            last_access=u.last_access_at,
            created_at=u.created_at,
        )
        for u in users
    ]


def get_user_history(db: Session, user_id: uuid.UUID) -> UserHistoryOut:
    user = db.get(User, user_id)
    if not user:
        raise AppError("Usuario no encontrado.", code="USER_NOT_FOUND", status_code=404)

    items = db.scalars(
        select(AudioAsset)
        .where(AudioAsset.user_id == user_id)
        .order_by(AudioAsset.created_at.desc())
    ).all()
    return UserHistoryOut(
        user_id=user.id,
        total=len(items),
        items=[AudioAssetOut.model_validate(item) for item in items],
    )
