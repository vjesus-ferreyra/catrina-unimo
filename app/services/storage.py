"""Filesystem storage for immutable archival WAV masters and exported MP3 files."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class StoredAudioPaths:
    wav_rel_path: str
    mp3_rel_path: str
    wav_abs_path: Path
    mp3_abs_path: Path


class AudioStorage:
    """Stores archival WAVs under `<root>/wav/` and exported MP3s under `<root>/mp3/`."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = Path(root_dir)
        self.wav_dir = self.root_dir / "wav"
        self.mp3_dir = self.root_dir / "mp3"
        self.wav_dir.mkdir(parents=True, exist_ok=True)
        self.mp3_dir.mkdir(parents=True, exist_ok=True)

    def save_pair(
        self,
        audio_id: uuid.UUID,
        *,
        wav_bytes: bytes,
        mp3_bytes: bytes,
    ) -> StoredAudioPaths:
        wav_rel = f"wav/{audio_id}.wav"
        mp3_rel = f"mp3/{audio_id}.mp3"
        wav_abs = self.root_dir / wav_rel
        mp3_abs = self.root_dir / mp3_rel

        wav_abs.write_bytes(wav_bytes)
        mp3_abs.write_bytes(mp3_bytes)
        return StoredAudioPaths(
            wav_rel_path=wav_rel,
            mp3_rel_path=mp3_rel,
            wav_abs_path=wav_abs,
            mp3_abs_path=mp3_abs,
        )

    def read_bytes(self, rel_path: str) -> bytes | None:
        target = (self.root_dir / rel_path).resolve()
        root_resolved = self.root_dir.resolve()
        if not str(target).startswith(str(root_resolved)) or not target.is_file():
            return None
        return target.read_bytes()

    def delete(self, rel_path: str | None) -> None:
        if not rel_path:
            return
        target = (self.root_dir / rel_path).resolve()
        root_resolved = self.root_dir.resolve()
        if str(target).startswith(str(root_resolved)) and target.is_file():
            target.unlink(missing_ok=True)
