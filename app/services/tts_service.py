"""Core TTS orchestration: normalization -> synthesis -> WAV archival -> MP3 export -> DB audit."""

from __future__ import annotations

import logging
import re
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.tts.base import TTSAdapter, TTSAdapterError
from app.adapters.tts.registry import VoiceRegistry
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import AudioAsset, Project, PronunciationRule, ScriptVersion, Utterance
from app.services.audio_processor import AudioProcessor
from app.services.normalizer import PronunciationRuleData, TextNormalizer
from app.services.storage import AudioStorage

logger = logging.getLogger("catrina.tts")

_PARAGRAPH_SPLIT_RE = re.compile(r"\n{2,}")


@dataclass(frozen=True)
class GeneratedAudioPayload:
    audio_id: uuid.UUID
    filename: str
    mp3_bytes: bytes
    wav_sha256: str
    duration_seconds: float
    generation_ms: int


class TTSOrchestrator:
    """Coordinates voice resolution, normalization, Piper synthesis, WAV archival & MP3 export."""

    def __init__(
        self,
        *,
        settings: Settings,
        adapter: TTSAdapter,
        storage: AudioStorage,
        processor: AudioProcessor | None = None,
        normalizer: TextNormalizer | None = None,
    ) -> None:
        self.settings = settings
        self.adapter = adapter
        self.storage = storage
        self.processor = processor or AudioProcessor(mp3_bitrate=settings.mp3_bitrate)
        self.normalizer = normalizer or TextNormalizer()

    def _voice_registry(self) -> VoiceRegistry:
        return VoiceRegistry(self.adapter.list_voices())

    def _resolve_voice_or_raise(self, voice_id: str) -> str:
        registry = self._voice_registry()
        resolved = registry.resolve_voice_id(voice_id)
        if not resolved:
            raise AppError(
                f"La voz '{voice_id}' no está disponible en el motor {self.adapter.engine_name}.",
                code="VOICE_NOT_FOUND",
                status_code=400,
            )
        return resolved

    def _load_active_rules(self, db: Session) -> list[PronunciationRuleData]:
        rows = db.scalars(
            select(PronunciationRule).where(PronunciationRule.is_active.is_(True))
        ).all()
        return [
            PronunciationRuleData(
                term=r.term,
                replacement=r.replacement,
                case_sensitive=r.case_sensitive,
                is_regex=r.is_regex,
                is_active=r.is_active,
            )
            for r in rows
        ]

    def normalize_text(self, db: Session, text: str) -> str:
        self._enforce_character_limit(len(text))
        rules = self._load_active_rules(db)
        return self.normalizer.normalize(text, rules=rules)

    def generate_monologue(
        self,
        db: Session,
        *,
        text: str,
        voice_id: str,
        speed: float = 1.0,
        user_id: uuid.UUID | None = None,
        version_id: uuid.UUID | None = None,
        project_title: str | None = None,
    ) -> GeneratedAudioPayload:
        self._enforce_character_limit(len(text))
        canonical_voice = self._resolve_voice_or_raise(voice_id)

        rules = self._load_active_rules(db)
        normalized_full = self.normalizer.normalize(text, rules=rules)

        if version_id is None:
            stamp = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M")
            version_id = self._create_ad_hoc_version(
                db,
                title=project_title or f"Narración {stamp}",
                kind="monologue",
                user_id=user_id,
                utterances=[
                    {
                        "order_index": 1,
                        "speaker": "A",
                        "voice_id": canonical_voice,
                        "text": text,
                        "normalized_text": normalized_full,
                    }
                ],
            )

        audio_id = uuid.uuid4()
        filename = f"catrina_monologo_{datetime.now(tz=UTC).strftime('%Y%m%d_%H%M%S')}.mp3"
        asset = AudioAsset(
            id=audio_id,
            version_id=version_id,
            user_id=user_id,
            kind="monologue",
            filename=filename,
            status="pending",
            engine=self.adapter.engine_name,
            voice_summary=canonical_voice,
            character_count=len(text),
            speed=speed,
        )
        db.add(asset)
        db.commit()

        started = time.perf_counter()
        try:
            paragraphs = [
                p.strip() for p in _PARAGRAPH_SPLIT_RE.split(normalized_full) if p.strip()
            ]
            wav_segments: list[bytes] = []
            for para in paragraphs:
                res = self.adapter.synthesize(para, canonical_voice, speed=speed)
                wav_segments.append(res.wav_bytes)

            master_wav = self.processor.concatenate_wav(
                wav_segments,
                pause_ms=self.settings.paragraph_pause_ms,
            )
            return self._finalize_audio(
                db=db,
                asset=asset,
                master_wav=master_wav,
                started=started,
            )
        except AppError as exc:
            self._record_failure(db, asset, exc)
            raise
        except Exception as exc:
            err = AppError(
                f"Error inesperado al generar audio: {exc}",
                code="TTS_INTERNAL_ERROR",
                status_code=500,
            )
            self._record_failure(db, asset, err)
            raise err from exc

    def generate_dialogue(
        self,
        db: Session,
        *,
        voice_a_id: str,
        voice_b_id: str,
        utterances: list[dict[str, str]],
        speed: float = 1.0,
        user_id: uuid.UUID | None = None,
        version_id: uuid.UUID | None = None,
        project_title: str | None = None,
    ) -> GeneratedAudioPayload:
        total_chars = sum(len(u["text"]) for u in utterances)
        self._enforce_character_limit(total_chars)

        canonical_a = self._resolve_voice_or_raise(voice_a_id)
        canonical_b = self._resolve_voice_or_raise(voice_b_id)
        voice_map = {"A": canonical_a, "B": canonical_b}

        rules = self._load_active_rules(db)
        prepared: list[dict[str, str | int]] = []
        for idx, item in enumerate(utterances, start=1):
            speaker = item["speaker"]
            raw_text = item["text"]
            norm_text = self.normalizer.normalize(raw_text, rules=rules)
            prepared.append(
                {
                    "order_index": idx,
                    "speaker": speaker,
                    "voice_id": voice_map[speaker],
                    "text": raw_text,
                    "normalized_text": norm_text,
                }
            )

        if version_id is None:
            version_id = self._create_ad_hoc_version(
                db,
                title=project_title or f"Diálogo {datetime.now(tz=UTC).strftime('%Y-%m-%d %H:%M')}",
                kind="dialogue",
                user_id=user_id,
                utterances=prepared,
            )

        audio_id = uuid.uuid4()
        filename = f"catrina_dialogo_{datetime.now(tz=UTC).strftime('%Y%m%d_%H%M%S')}.mp3"
        asset = AudioAsset(
            id=audio_id,
            version_id=version_id,
            user_id=user_id,
            kind="dialogue",
            filename=filename,
            status="pending",
            engine=self.adapter.engine_name,
            voice_summary=f"A:{canonical_a} / B:{canonical_b}",
            character_count=total_chars,
            speed=speed,
        )
        db.add(asset)
        db.commit()

        started = time.perf_counter()
        wav_segments: list[bytes] = []
        try:
            for item in prepared:
                idx = int(item["order_index"])
                seg_text = str(item["normalized_text"])
                seg_voice = str(item["voice_id"])
                try:
                    res = self.adapter.synthesize(seg_text, seg_voice, speed=speed)
                    wav_segments.append(res.wav_bytes)
                except TTSAdapterError as exc:
                    partial_err = TTSAdapterError(
                        f"No se pudo sintetizar la intervención {idx}: {exc.message}",
                        code="TTS_PARTIAL_FAILURE",
                        status_code=502,
                        utterance_index=idx,
                    )
                    self._record_failure(db, asset, partial_err)
                    raise partial_err from exc

            master_wav = self.processor.concatenate_wav(
                wav_segments,
                pause_ms=self.settings.dialogue_pause_ms,
            )
            return self._finalize_audio(
                db=db,
                asset=asset,
                master_wav=master_wav,
                started=started,
            )
        except AppError:
            raise
        except Exception as exc:
            err = AppError(
                f"Error inesperado al ensamblar diálogo: {exc}",
                code="TTS_INTERNAL_ERROR",
                status_code=500,
            )
            self._record_failure(db, asset, err)
            raise err from exc

    def _finalize_audio(
        self,
        *,
        db: Session,
        asset: AudioAsset,
        master_wav: bytes,
        started: float,
    ) -> GeneratedAudioPayload:
        wav_meta = self.processor.inspect_wav(master_wav)
        mp3_bytes = self.processor.wav_to_mp3(master_wav)
        paths = self.storage.save_pair(asset.id, wav_bytes=master_wav, mp3_bytes=mp3_bytes)
        elapsed_ms = int((time.perf_counter() - started) * 1000)

        asset.status = "ready"
        asset.wav_path = paths.wav_rel_path
        asset.wav_sha256 = wav_meta.sha256
        asset.wav_size_bytes = wav_meta.size_bytes
        asset.mp3_path = paths.mp3_rel_path
        asset.mp3_size_bytes = len(mp3_bytes)
        asset.duration_seconds = wav_meta.duration_seconds
        asset.generation_ms = elapsed_ms
        db.add(asset)
        db.commit()

        logger.info(
            "Audio generado [%s] id=%s voz=%s duracion=%.2fs (%dms) wav_sha256=%s",
            asset.kind,
            asset.id,
            asset.voice_summary,
            wav_meta.duration_seconds,
            elapsed_ms,
            wav_meta.sha256[:12],
        )

        return GeneratedAudioPayload(
            audio_id=asset.id,
            filename=asset.filename,
            mp3_bytes=mp3_bytes,
            wav_sha256=wav_meta.sha256,
            duration_seconds=wav_meta.duration_seconds,
            generation_ms=elapsed_ms,
        )

    def _record_failure(self, db: Session, asset: AudioAsset, exc: AppError) -> None:
        asset.status = "error"
        asset.error_detail = exc.to_payload()
        db.add(asset)
        db.commit()
        logger.warning(
            "Error en generación id=%s code=%s utterance=%s msg=%s",
            asset.id,
            exc.code,
            exc.utterance_index,
            exc.message,
        )

    def _enforce_character_limit(self, length: int) -> None:
        limit = self.settings.max_generation_characters
        if length > limit:
            raise AppError(
                f"El texto excede el límite permitido de {limit:,} caracteres.",
                code="TEXT_TOO_LONG",
                status_code=422,
            )

    @staticmethod
    def _create_ad_hoc_version(
        db: Session,
        *,
        title: str,
        kind: str,
        user_id: uuid.UUID | None,
        utterances: list[dict],
    ) -> uuid.UUID:
        project = Project(title=title, kind=kind, user_id=user_id)
        db.add(project)
        db.flush()

        version = ScriptVersion(
            project_id=project.id,
            version_number=1,
            author_id=user_id,
            change_note="Generación directa desde estudio",
        )
        db.add(version)
        db.flush()

        for item in utterances:
            db.add(
                Utterance(
                    version_id=version.id,
                    order_index=int(item["order_index"]),
                    speaker=str(item["speaker"]),
                    voice_id=str(item["voice_id"]),
                    text=str(item["text"]),
                    normalized_text=str(item.get("normalized_text") or ""),
                )
            )
        db.commit()
        return version.id
