"""Production metrics aggregation service for the supervision dashboard."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import AudioAsset, User
from app.schemas.system import ProductionMetricsOut


def compute_production_metrics(db: Session) -> ProductionMetricsOut:
    total_ready = (
        db.scalar(
            select(func.count()).select_from(AudioAsset).where(AudioAsset.status == "ready")
        )
        or 0
    )
    monologues = (
        db.scalar(
            select(func.count())
            .select_from(AudioAsset)
            .where(AudioAsset.status == "ready", AudioAsset.kind == "monologue")
        )
        or 0
    )
    dialogues = (
        db.scalar(
            select(func.count())
            .select_from(AudioAsset)
            .where(AudioAsset.status == "ready", AudioAsset.kind == "dialogue")
        )
        or 0
    )
    failed = (
        db.scalar(
            select(func.count()).select_from(AudioAsset).where(AudioAsset.status == "error")
        )
        or 0
    )
    total_seconds = (
        db.scalar(
            select(func.coalesce(func.sum(AudioAsset.duration_seconds), 0.0)).where(
                AudioAsset.status == "ready"
            )
        )
        or 0.0
    )
    total_chars = (
        db.scalar(
            select(func.coalesce(func.sum(AudioAsset.character_count), 0)).where(
                AudioAsset.status == "ready"
            )
        )
        or 0
    )
    active_users = (
        db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))) or 0
    )

    return ProductionMetricsOut(
        total_audios_generated=int(total_ready),
        monologues_count=int(monologues),
        dialogues_count=int(dialogues),
        failed_generations_count=int(failed),
        total_synthesized_seconds=round(float(total_seconds), 2),
        total_synthesized_hours=round(float(total_seconds) / 3600.0, 3),
        total_characters_processed=int(total_chars),
        active_users_count=int(active_users),
    )
