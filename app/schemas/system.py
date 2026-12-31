"""Pydantic schemas for Users, Voices, Auth, Metrics, and System Health."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.resources import AudioAssetOut


class UserCreate(BaseModel):
    email: str = Field(..., min_length=3, max_length=320)
    full_name: str | None = Field(default=None, max_length=255)
    role: Literal["creator", "supervisor", "admin"] = "creator"

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Correo electrónico inválido.")
        return cleaned


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    role: str
    is_active: bool = True
    audios_generated: int = 0
    last_access: datetime | None = None
    created_at: datetime


class UserListResponse(BaseModel):
    data: list[UserOut]


class UserProfileOut(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    auth_mode: str
    authenticated: bool


class UserHistoryOut(BaseModel):
    user_id: uuid.UUID
    total: int
    items: list[AudioAssetOut]


class VoiceOut(BaseModel):
    id: str
    alias: str | None = None
    display_name: str
    engine: str
    locale: str
    gender: str
    quality: str
    license: str
    is_active: bool


class VoiceListResponse(BaseModel):
    items: list[VoiceOut]


class GoogleAuthRequest(BaseModel):
    credential: str = Field(..., min_length=10)


class SystemHealthOut(BaseModel):
    api: dict[str, Any]
    database: dict[str, Any]
    tts: dict[str, Any]
    auth_mode: str
    environment: str


class ProductionMetricsOut(BaseModel):
    total_audios_generated: int
    monologues_count: int
    dialogues_count: int
    failed_generations_count: int
    total_synthesized_seconds: float
    total_synthesized_hours: float
    total_characters_processed: int
    active_users_count: int


class LogEntryOut(BaseModel):
    timestamp: str
    level: str
    logger: str
    message: str


class LogListResponse(BaseModel):
    items: list[LogEntryOut]
