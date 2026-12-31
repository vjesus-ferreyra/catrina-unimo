"""Audio inspection, WAV dialogue stitching with pauses, and WAV -> MP3 transcoding."""

from __future__ import annotations

import hashlib
import io
import shutil
import subprocess
import wave
from dataclasses import dataclass

from app.core.errors import AppError


class AudioProcessingError(AppError):
    """Raised when WAV inspection, concatenation, or MP3 encoding fails."""

    def __init__(self, message: str, *, code: str = "AUDIO_PROCESSING_ERROR") -> None:
        super().__init__(message, code=code, status_code=500)


@dataclass(frozen=True)
class WavMetadata:
    sample_rate: int
    channels: int
    sample_width: int
    frame_count: int
    duration_seconds: float
    size_bytes: int
    sha256: str


class AudioProcessor:
    """Handles internal lossless WAV assembly and MP3 export via ffmpeg."""

    def __init__(self, mp3_bitrate: str = "192k", ffmpeg_bin: str = "ffmpeg") -> None:
        self.mp3_bitrate = mp3_bitrate
        self.ffmpeg_bin = ffmpeg_bin

    def inspect_wav(self, wav_bytes: bytes) -> WavMetadata:
        if not wav_bytes:
            raise AudioProcessingError("El contenido de audio WAV está vacío.")
        try:
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                channels = wf.getnchannels()
                sample_width = wf.getsampwidth()
                sample_rate = wf.getframerate()
                frame_count = wf.getnframes()
        except (wave.Error, EOFError) as exc:
            raise AudioProcessingError(f"El flujo de audio WAV no es válido: {exc}") from exc

        if sample_rate <= 0:
            raise AudioProcessingError("Frecuencia de muestreo WAV inválida.")

        duration = round(frame_count / float(sample_rate), 3)
        digest = hashlib.sha256(wav_bytes).hexdigest()
        return WavMetadata(
            sample_rate=sample_rate,
            channels=channels,
            sample_width=sample_width,
            frame_count=frame_count,
            duration_seconds=duration,
            size_bytes=len(wav_bytes),
            sha256=digest,
        )

    def _normalize_wav_format(
        self,
        wav_bytes: bytes,
        *,
        target_rate: int,
        target_channels: int = 1,
    ) -> bytes:
        """Resample/convert a WAV segment via ffmpeg so all segments share one PCM format."""
        ffmpeg = self._require_ffmpeg()
        proc = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                "pipe:0",
                "-ar",
                str(target_rate),
                "-ac",
                str(target_channels),
                "-f",
                "wav",
                "pipe:1",
            ],
            input=wav_bytes,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            raise AudioProcessingError(f"Error al normalizar formato WAV con ffmpeg: {stderr}")
        return proc.stdout

    def concatenate_wav(self, segments: list[bytes], *, pause_ms: int = 450) -> bytes:
        """Stitch multiple WAV segments in order with clean PCM silence pauses between them."""
        if not segments:
            raise AudioProcessingError("Se requiere al menos un segmento WAV para unir.")
        if len(segments) == 1:
            self.inspect_wav(segments[0])
            return segments[0]

        metas = [self.inspect_wav(seg) for seg in segments]
        target_rate = max(m.sample_rate for m in metas)
        target_channels = 1
        target_width = 2

        silence_frames = int(target_rate * max(0, pause_ms) / 1000.0)
        silence_bytes = b"\x00" * (silence_frames * target_channels * target_width)

        out_buf = io.BytesIO()
        with wave.open(out_buf, "wb") as out_wav:
            out_wav.setnchannels(target_channels)
            out_wav.setsampwidth(target_width)
            out_wav.setframerate(target_rate)

            for idx, (seg_bytes, meta) in enumerate(zip(segments, metas, strict=True)):
                if (
                    meta.sample_rate != target_rate
                    or meta.channels != target_channels
                    or meta.sample_width != target_width
                ):
                    seg_bytes = self._normalize_wav_format(
                        seg_bytes,
                        target_rate=target_rate,
                        target_channels=target_channels,
                    )
                with wave.open(io.BytesIO(seg_bytes), "rb") as in_wav:
                    out_wav.writeframes(in_wav.readframes(in_wav.getnframes()))
                if idx < len(segments) - 1 and silence_bytes:
                    out_wav.writeframes(silence_bytes)

        return out_buf.getvalue()

    def wav_to_mp3(self, wav_bytes: bytes) -> bytes:
        """Encode archival lossless WAV into MP3 for export/download."""
        self.inspect_wav(wav_bytes)
        ffmpeg = self._require_ffmpeg()
        proc = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                "pipe:0",
                "-vn",
                "-codec:a",
                "libmp3lame",
                "-b:a",
                self.mp3_bitrate,
                "-f",
                "mp3",
                "pipe:1",
            ],
            input=wav_bytes,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            raise AudioProcessingError(f"Error al convertir WAV a MP3 con ffmpeg: {stderr}")
        return proc.stdout

    def _require_ffmpeg(self) -> str:
        resolved = shutil.which(self.ffmpeg_bin)
        if not resolved:
            raise AudioProcessingError(
                "ffmpeg no está instalado o no se encuentra en el PATH del contenedor."
            )
        return resolved
