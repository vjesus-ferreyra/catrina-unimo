"""SQLAlchemy 2.0 ORM models aligned with ADR-0001 and 11.4 data model."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(tz=UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="creator")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_access_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    projects: Mapped[list[Project]] = relationship(back_populates="owner")
    audios: Mapped[list[AudioAsset]] = relationship(back_populates="user")


class Voice(Base):
    __tablename__ = "voices"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    alias: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    engine: Mapped[str] = mapped_column(String(64), nullable=False, default="piper")
    locale: Mapped[str] = mapped_column(String(32), nullable=False, default="es_MX")
    gender: Mapped[str] = mapped_column(String(32), nullable=False, default="neutral")
    quality: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    license: Mapped[str] = mapped_column(String(255), nullable=False, default="Revisar MODEL_CARD")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="monologue")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    owner: Mapped[User | None] = relationship(back_populates="projects")
    versions: Mapped[list[ScriptVersion]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ScriptVersion.version_number",
    )


class ScriptVersion(Base):
    __tablename__ = "script_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_script_version_project_num"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    change_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    project: Mapped[Project] = relationship(back_populates="versions")
    utterances: Mapped[list[Utterance]] = relationship(
        back_populates="version",
        cascade="all, delete-orphan",
        order_by="Utterance.order_index",
    )
    audios: Mapped[list[AudioAsset]] = relationship(
        back_populates="version",
        cascade="all, delete-orphan",
    )


class Utterance(Base):
    __tablename__ = "utterances"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("script_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(16), nullable=False, default="A")
    voice_id: Mapped[str] = mapped_column(String(128), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    version: Mapped[ScriptVersion] = relationship(back_populates="utterances")


class AudioAsset(Base):
    """Persists metadata for every synthesis job.

    Internal master audio is always archived in lossless WAV (`wav_path`, `wav_sha256`)
    for auditing and model evaluation, while downloads/exports default to MP3.
    """

    __tablename__ = "audio_assets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("script_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="monologue", index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    engine: Mapped[str] = mapped_column(String(64), nullable=False, default="piper")
    voice_summary: Mapped[str] = mapped_column(String(255), nullable=False)

    # Internal lossless WAV archival metadata (audit trail)
    wav_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    wav_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    wav_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Exported MP3 metadata
    mp3_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mp3_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)

    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    character_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    speed: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    generation_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_detail: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    version: Mapped[ScriptVersion | None] = relationship(back_populates="audios")
    user: Mapped[User | None] = relationship(back_populates="audios")


class PronunciationRule(Base):
    __tablename__ = "pronunciation_rules"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    term: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    replacement: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    case_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_regex: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
