"""Pydantic schemas for TTS generation, dialogue synthesis, and text normalization."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class GenerateAudioRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Texto a sintetizar a voz.")
    voice_id: str = Field(
        default="es_MX_1",
        min_length=1,
        max_length=128,
        description="ID canónico de Piper o alias del frontend (ej. es_MX_1).",
    )
    speed: float = Field(
        default=1.0,
        ge=0.5,
        le=2.0,
        description="Velocidad de habla (0.5 lento a 2.0 rápido).",
    )
    project_title: str | None = Field(default=None, max_length=255)

    @field_validator("text")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El texto no puede estar vacío.")
        return value


class DialogueUtteranceInput(BaseModel):
    speaker: Literal["A", "B"]
    text: str = Field(..., min_length=1)

    @field_validator("text")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Cada intervención debe contener texto.")
        return value


class DialogueGenerateRequest(BaseModel):
    voice_a_id: str = Field(..., min_length=1, max_length=128)
    voice_b_id: str = Field(..., min_length=1, max_length=128)
    utterances: list[DialogueUtteranceInput] = Field(..., min_length=2)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    project_title: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _validate_two_speakers(self) -> DialogueGenerateRequest:
        speakers = {u.speaker for u in self.utterances}
        if "A" not in speakers or "B" not in speakers:
            raise ValueError("El diálogo debe incluir al menos una intervención de A y una de B.")
        return self


class NormalizeRequest(BaseModel):
    text: str = Field(..., min_length=1)

    @field_validator("text")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El texto a normalizar no puede estar vacío.")
        return value


class NormalizeResponse(BaseModel):
    normalized_text: str
