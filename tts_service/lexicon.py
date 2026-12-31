"""Hot-reloadable custom pronunciation & neologism lexicon for the Piper TTS Engine."""

from __future__ import annotations

import json
import re
import threading
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class LexiconEntry:
    term: str
    replacement: str
    notes: str = ""
    case_sensitive: bool = False
    is_regex: bool = False
    is_active: bool = True


class EngineLexicon:
    """Persists and applies word-level pronunciation overrides directly inside the TTS engine.

    Allows correcting mispronounced words, acronyms, misspellings, or newly coined terms
    instantly without retraining the voice model.
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._entries: dict[str, LexiconEntry] = {}
        self.reload()

    def reload(self) -> None:
        with self._lock:
            if not self.path.is_file():
                self._entries = {}
                return
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                entries: dict[str, LexiconEntry] = {}
                for item in raw.get("entries", []):
                    term = str(item.get("term", "")).strip()
                    replacement = str(item.get("replacement", "")).strip()
                    if not term or not replacement:
                        continue
                    entries[term.lower()] = LexiconEntry(
                        term=term,
                        replacement=replacement,
                        notes=str(item.get("notes", "")),
                        case_sensitive=bool(item.get("case_sensitive", False)),
                        is_regex=bool(item.get("is_regex", False)),
                        is_active=bool(item.get("is_active", True)),
                    )
                self._entries = entries
            except Exception:
                self._entries = {}

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"entries": [asdict(e) for e in self._entries.values()]}
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def list_entries(self) -> list[LexiconEntry]:
        with self._lock:
            return sorted(self._entries.values(), key=lambda e: e.term.lower())

    def upsert(self, entry: LexiconEntry) -> LexiconEntry:
        with self._lock:
            key = entry.term.strip().lower()
            cleaned = LexiconEntry(
                term=entry.term.strip(),
                replacement=entry.replacement.strip(),
                notes=entry.notes.strip(),
                case_sensitive=entry.case_sensitive,
                is_regex=entry.is_regex,
                is_active=entry.is_active,
            )
            self._entries[key] = cleaned
            self._save_locked()
            return cleaned

    def delete(self, term: str) -> bool:
        with self._lock:
            key = term.strip().lower()
            if key not in self._entries:
                return False
            del self._entries[key]
            self._save_locked()
            return True

    def apply(self, text: str) -> str:
        if not text:
            return text
        with self._lock:
            active = [e for e in self._entries.values() if e.is_active]
        ordered = sorted(active, key=lambda e: len(e.term), reverse=True)
        result = text
        for entry in ordered:
            flags = 0 if entry.case_sensitive else re.IGNORECASE
            if entry.is_regex:
                try:
                    pattern = re.compile(entry.term, flags)
                except re.error:
                    continue
            else:
                pattern = re.compile(rf"(?<!\w){re.escape(entry.term)}(?!\w)", flags)
            result = pattern.sub(entry.replacement, result)
        return result
