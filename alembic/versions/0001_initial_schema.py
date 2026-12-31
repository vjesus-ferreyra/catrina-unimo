"""Initial schema for Catrina TTS Backend (ADR-0001).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-31
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("google_sub", sa.String(length=255), nullable=True, unique=True),
        sa.Column("email", sa.String(length=320), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="creator"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_access_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "voices",
        sa.Column("id", sa.String(length=128), primary_key=True, nullable=False),
        sa.Column("alias", sa.String(length=64), nullable=True, unique=True),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("engine", sa.String(length=64), nullable=False, server_default="piper"),
        sa.Column("locale", sa.String(length=32), nullable=False, server_default="es_MX"),
        sa.Column("gender", sa.String(length=32), nullable=False, server_default="neutral"),
        sa.Column("quality", sa.String(length=32), nullable=False, server_default="medium"),
        sa.Column("license", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_voices_alias", "voices", ["alias"], unique=True)

    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False, server_default="monologue"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_projects_user_id", "projects", ["user_id"])

    op.create_table(
        "script_versions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column(
            "author_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("change_note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "version_number", name="uq_script_version_project_num"),
    )
    op.create_index("ix_script_versions_project_id", "script_versions", ["project_id"])

    op.create_table(
        "utterances",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("script_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("speaker", sa.String(length=16), nullable=False, server_default="A"),
        sa.Column("voice_id", sa.String(length=128), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("normalized_text", sa.Text(), nullable=True),
    )
    op.create_index("ix_utterances_version_id", "utterances", ["version_id"])

    op.create_table(
        "audio_assets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "version_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("script_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("kind", sa.String(length=32), nullable=False, server_default="monologue"),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("engine", sa.String(length=64), nullable=False, server_default="piper"),
        sa.Column("voice_summary", sa.String(length=255), nullable=False),
        sa.Column("wav_path", sa.String(length=512), nullable=True),
        sa.Column("wav_sha256", sa.String(length=64), nullable=True),
        sa.Column("wav_size_bytes", sa.Integer(), nullable=True),
        sa.Column("mp3_path", sa.String(length=512), nullable=True),
        sa.Column("mp3_size_bytes", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("character_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("speed", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("generation_ms", sa.Integer(), nullable=True),
        sa.Column("error_detail", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audio_assets_version_id", "audio_assets", ["version_id"])
    op.create_index("ix_audio_assets_user_id", "audio_assets", ["user_id"])
    op.create_index("ix_audio_assets_kind", "audio_assets", ["kind"])
    op.create_index("ix_audio_assets_status", "audio_assets", ["status"])
    op.create_index("ix_audio_assets_created_at", "audio_assets", ["created_at"])

    op.create_table(
        "pronunciation_rules",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("term", sa.String(length=255), nullable=False, unique=True),
        sa.Column("replacement", sa.String(length=500), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("case_sensitive", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_regex", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_pronunciation_rules_term", "pronunciation_rules", ["term"], unique=True)
    op.create_index("ix_pronunciation_rules_is_active", "pronunciation_rules", ["is_active"])


def downgrade() -> None:
    op.drop_table("pronunciation_rules")
    op.drop_table("audio_assets")
    op.drop_table("utterances")
    op.drop_table("script_versions")
    op.drop_table("projects")
    op.drop_table("voices")
    op.drop_table("users")
