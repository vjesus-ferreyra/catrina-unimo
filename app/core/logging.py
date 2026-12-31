"""Structured logging with an in-memory ring buffer for the TI dashboard."""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class LogRecordEntry:
    timestamp: str
    level: str
    logger: str
    message: str


class InMemoryLogHandler(logging.Handler):
    """Stores recent log lines safely in memory for /api/v1/system/logs."""

    def __init__(self, maxlen: int = 200) -> None:
        super().__init__()
        self._buffer: deque[LogRecordEntry] = deque(maxlen=maxlen)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            entry = LogRecordEntry(
                timestamp=datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
                level=record.levelname,
                logger=record.name,
                message=self.format(record),
            )
            self._buffer.append(entry)
        except Exception:
            self.handleError(record)

    def recent(self, limit: int = 50) -> list[LogRecordEntry]:
        items = list(self._buffer)
        return items[-max(1, limit) :]


_log_handler = InMemoryLogHandler(maxlen=250)
_log_handler.setFormatter(logging.Formatter("%(message)s"))


def configure_logging(level: str = "INFO") -> InMemoryLogHandler:
    """Configure root logger and attach the in-memory handler once."""
    root = logging.getLogger("catrina")
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    if not any(isinstance(h, InMemoryLogHandler) for h in root.handlers):
        root.addHandler(_log_handler)

    if not any(isinstance(h, logging.StreamHandler) for h in root.handlers):
        stream = logging.StreamHandler()
        stream.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        root.addHandler(stream)

    return _log_handler


def get_log_handler() -> InMemoryLogHandler:
    return _log_handler
