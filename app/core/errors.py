"""Uniform domain exceptions and error payloads (RF-06)."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base application exception translated to a uniform JSON response."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        utterance_index: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.utterance_index = utterance_index
        self.details = details

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
        }
        if self.utterance_index is not None:
            payload["utterance_index"] = self.utterance_index
        if self.details:
            payload["details"] = self.details
        return payload
