"""Project & script versioning service (RF-07, RF-08)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.models import Project, ScriptVersion, Utterance
from app.schemas.resources import ProjectCreate, ProjectOut, ScriptVersionCreate, ScriptVersionOut


def _serialize_project(project: Project) -> ProjectOut:
    versions = [ScriptVersionOut.model_validate(v) for v in project.versions]
    latest = versions[-1] if versions else None
    return ProjectOut(
        id=project.id,
        title=project.title,
        kind=project.kind,
        created_at=project.created_at,
        updated_at=project.updated_at,
        latest_version=latest,
        versions=versions,
    )


def create_project(
    db: Session,
    payload: ProjectCreate,
    *,
    user_id: uuid.UUID | None = None,
) -> ProjectOut:
    project = Project(title=payload.title, kind=payload.kind, user_id=user_id)
    db.add(project)
    db.flush()

    version = ScriptVersion(
        project_id=project.id,
        version_number=1,
        author_id=user_id,
        change_note=payload.change_note,
    )
    db.add(version)
    db.flush()

    for utt in payload.utterances:
        db.add(
            Utterance(
                version_id=version.id,
                order_index=utt.order_index,
                speaker=utt.speaker,
                voice_id=utt.voice_id,
                text=utt.text,
            )
        )
    db.commit()
    return get_project(db, project.id)


def get_project(db: Session, project_id: uuid.UUID) -> ProjectOut:
    stmt = (
        select(Project)
        .options(selectinload(Project.versions).selectinload(ScriptVersion.utterances))
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if not project:
        raise AppError("Proyecto no encontrado.", code="PROJECT_NOT_FOUND", status_code=404)
    return _serialize_project(project)


def list_projects(db: Session, *, limit: int = 50, offset: int = 0) -> tuple[int, list[ProjectOut]]:
    total = db.scalar(select(func.count()).select_from(Project)) or 0
    stmt = (
        select(Project)
        .options(selectinload(Project.versions).selectinload(ScriptVersion.utterances))
        .order_by(Project.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    projects = db.scalars(stmt).all()
    return int(total), [_serialize_project(p) for p in projects]


def add_script_version(
    db: Session,
    project_id: uuid.UUID,
    payload: ScriptVersionCreate,
    *,
    author_id: uuid.UUID | None = None,
) -> ScriptVersionOut:
    project = db.get(Project, project_id)
    if not project:
        raise AppError("Proyecto no encontrado.", code="PROJECT_NOT_FOUND", status_code=404)

    max_num = (
        db.scalar(
            select(func.max(ScriptVersion.version_number)).where(
                ScriptVersion.project_id == project_id
            )
        )
        or 0
    )

    version = ScriptVersion(
        project_id=project_id,
        version_number=int(max_num) + 1,
        author_id=author_id,
        change_note=payload.change_note,
    )
    db.add(version)
    db.flush()

    for utt in payload.utterances:
        db.add(
            Utterance(
                version_id=version.id,
                order_index=utt.order_index,
                speaker=utt.speaker,
                voice_id=utt.voice_id,
                text=utt.text,
            )
        )
    db.commit()

    reloaded = db.scalar(
        select(ScriptVersion)
        .options(selectinload(ScriptVersion.utterances))
        .where(ScriptVersion.id == version.id)
    )
    return ScriptVersionOut.model_validate(reloaded)
