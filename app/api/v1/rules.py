"""Dynamic pronunciation rules CRUD endpoints (seed-ready, no hardcoded institutional seeds)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, get_db
from app.core.errors import AppError
from app.db.models import PronunciationRule, User
from app.schemas.resources import (
    PronunciationRuleCreate,
    PronunciationRuleListResponse,
    PronunciationRuleOut,
    PronunciationRuleUpdate,
)

router = APIRouter(prefix="/pronunciation-rules", tags=["Pronunciation Rules"])


@router.get(
    "",
    response_model=PronunciationRuleListResponse,
    summary="Listar reglas de pronunciación",
)
def list_rules(
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> PronunciationRuleListResponse:
    rows = db.scalars(select(PronunciationRule).order_by(PronunciationRule.term.asc())).all()
    return PronunciationRuleListResponse(
        total=len(rows),
        items=[PronunciationRuleOut.model_validate(r) for r in rows],
    )


@router.post(
    "",
    response_model=PronunciationRuleOut,
    status_code=201,
    summary="Crear una regla de pronunciación",
)
def create_rule(
    payload: PronunciationRuleCreate,
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> PronunciationRuleOut:
    existing = db.scalar(
        select(PronunciationRule).where(PronunciationRule.term == payload.term.strip())
    )
    if existing:
        raise AppError(
            f"Ya existe una regla para el término '{payload.term}'.",
            code="RULE_ALREADY_EXISTS",
            status_code=409,
        )

    rule = PronunciationRule(
        term=payload.term.strip(),
        replacement=payload.replacement.strip(),
        description=payload.description,
        case_sensitive=payload.case_sensitive,
        is_regex=payload.is_regex,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return PronunciationRuleOut.model_validate(rule)


@router.patch(
    "/{rule_id}",
    response_model=PronunciationRuleOut,
    summary="Actualizar una regla de pronunciación",
)
def update_rule(
    rule_id: uuid.UUID,
    payload: PronunciationRuleUpdate,
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> PronunciationRuleOut:
    rule = db.get(PronunciationRule, rule_id)
    if not rule:
        raise AppError(
            "Regla de pronunciación no encontrada.",
            code="RULE_NOT_FOUND",
            status_code=404,
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rule, field, value)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return PronunciationRuleOut.model_validate(rule)


@router.delete("/{rule_id}", status_code=204, summary="Eliminar una regla de pronunciación")
def delete_rule(
    rule_id: uuid.UUID,
    db: Session = Depends(get_db),
    _current_user: User | None = Depends(get_current_user_optional),
) -> Response:
    rule = db.get(PronunciationRule, rule_id)
    if not rule:
        raise AppError(
            "Regla de pronunciación no encontrada.",
            code="RULE_NOT_FOUND",
            status_code=404,
        )

    db.delete(rule)
    db.commit()
    return Response(status_code=204)
