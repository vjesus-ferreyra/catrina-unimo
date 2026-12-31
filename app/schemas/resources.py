"""Pydantic schemas for Audio Assets, Projects, Script Versions, and Pronunciation Rules."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AudioAssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    kind: str
    filename: str
    status: str
    engine: str
    voice_summary: str
    wav_sha256: str | None = None
    wav_size_bytes: int | None = None
    mp3_size_bytes: int | None = None
    duration_seconds: float | None = None
    character_count: int
    speed: float
    generation_ms: int | None = None
    error_detail: dict[str, Any] | None = None
    created_at: datetime


class AudioListResponse(BaseModel):
    total: int
    items: list[AudioAssetOut]


class UtteranceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_index: int = Field(..., ge=1)
    speaker: Literal["A", "B"] = "A"
    voice_id: str = Field(..., min_length=1, max_length=128)
    text: str = Field(..., min_length=1)

    @field_validator("text")
    @classmethod
    def _validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El texto de la intervención no puede estar vacío.")
        return value


class UtteranceOut(UtteranceSchema):
    id: uuid.UUID
    normalized_text: str | None = None


class ScriptVersionCreate(BaseModel):
    change_note: str | None = Field(default=None, max_length=500)
    utterances: list[UtteranceSchema] = Field(..., min_length=1)


class ScriptVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    version_number: int
    change_note: str | None = None
    created_at: datetime
    utterances: list[UtteranceOut] = Field(default_factory=list)


class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    kind: Literal["monologue", "dialogue"] = "monologue"
    change_note: str | None = Field(default=None, max_length=500)
    utterances: list[UtteranceSchema] = Field(..., min_length=1)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    kind: str
    created_at: datetime
    updated_at: datetime
    latest_version: ScriptVersionOut | None = None
    versions: list[ScriptVersionOut] = Field(default_factory=list)


class ProjectListResponse(BaseModel):
    total: int
    items: list[ProjectOut]


class PronunciationRuleCreate(BaseModel):
    term: str = Field(..., min_length=1, max_length=255)
    replacement: str = Field(..., min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=500)
    case_sensitive: bool = False
    is_regex: bool = False
    is_active: bool = True


class PronunciationRuleUpdate(BaseModel):
    term: str | None = Field(default=None, min_length=1, max_length=255)
    replacement: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=500)
    case_sensitive: bool | None = None
    is_regex: bool | None = None
    is_active: bool | None = None


class PronunciationRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    term: str
    replacement: str
    description: str | None = None
    case_sensitive: bool
    is_regex: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PronunciationRuleListResponse(BaseModel):
    total: int
    items: list[PronunciationRuleOut]
