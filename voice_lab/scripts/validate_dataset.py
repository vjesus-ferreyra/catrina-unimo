#!/usr/bin/env python3
"""Valida y prepara un dataset LJSpeech (metadata.csv + WAVs) para fine-tuning de Piper TTS.

Optimizado para límites de VRAM de 6 GB (RTX 3050): marca clips < 1.5s o > 9.5s,
detecta clipping/silencio y convierte audio crudo a 22050 Hz mono 16-bit PCM con ffmpeg.
"""

from __future__ import annotations

import argparse
import math
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

TARGET_SAMPLE_RATE = 22050
MIN_DURATION_SEC = 1.5
MAX_DURATION_SEC = 9.5


def inspect_wav(path: Path) -> dict:
    with wave.open(str(path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        rate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    duration = nframes / float(rate) if rate else 0.0
    peak = 0.0
    rms = 0.0
    if sampwidth == 2 and raw:
        samples = struct.unpack(f"<{len(raw) // 2}h", raw)
        if samples:
            peak = max(abs(s) for s in samples) / 32768.0
            rms = math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768.0
    return {
        "channels": channels,
        "sampwidth": sampwidth,
        "rate": rate,
        "duration": round(duration, 2),
        "peak": round(peak, 4),
        "rms": round(rms, 4),
    }


def prepare_wav(src: Path, dst: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg no está instalado en el sistema.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Resample to 22050Hz mono 16-bit, gentle highpass (70Hz) to remove mic rumble,
    # normalize loudness, and trim excessive leading/trailing silence.
    af_filter = (
        "highpass=f=70,"
        "silenceremove=start_periods=1:start_duration=0.15:start_threshold=-45dB:"
        "stop_periods=-1:stop_duration=0.35:stop_threshold=-45dB,"
        "loudnorm=I=-18:TP=-1.5:LRA=11"
    )
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-af",
            af_filter,
            "-ar",
            str(TARGET_SAMPLE_RATE),
            "-ac",
            "1",
            "-sample_fmt",
            "s16",
            str(dst),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Error procesando {src.name}: {proc.stderr.strip()}")


def load_metadata(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "|" not in stripped:
            raise ValueError(f"Línea {lineno} sin separador '|': {stripped}")
        clip_id, text = stripped.split("|", 1)
        rows.append((clip_id.strip(), text.strip()))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Validador y preparador de dataset para Piper TTS")
    parser.add_argument("--metadata", type=Path, required=True, help="Archivo metadata.csv (id|texto)")
    parser.add_argument("--wav-dir", type=Path, required=True, help="Carpeta con archivos .wav")
    parser.add_argument(
        "--prepare-dir",
        type=Path,
        default=None,
        help="Si se indica, convierte y limpia los WAV hacia esta carpeta de salida",
    )
    args = parser.parse_args()

    entries = load_metadata(args.metadata)
    print(f"[VoiceLab] Entradas en metadata: {len(entries)}")

    missing = 0
    warnings = 0
    total_sec = 0.0

    for clip_id, text in entries:
        src_wav = args.wav_dir / f"{clip_id}.wav"
        if not src_wav.is_file():
            missing += 1
            print(f"  [FALTA] {src_wav.name} — \"{text[:50]}\"")
            continue

        target_wav = src_wav
        if args.prepare_dir is not None:
            target_wav = args.prepare_dir / f"{clip_id}.wav"
            prepare_wav(src_wav, target_wav)

        info = inspect_wav(target_wav)
        total_sec += info["duration"]
        issues: list[str] = []
        if info["rate"] != TARGET_SAMPLE_RATE:
            issues.append(f"sample_rate={info['rate']} (esperado {TARGET_SAMPLE_RATE})")
        if info["channels"] != 1:
            issues.append(f"channels={info['channels']} (esperado 1 mono)")
        if info["sampwidth"] != 2:
            issues.append(f"sampwidth={info['sampwidth']} (esperado 16-bit)")
        if info["duration"] < MIN_DURATION_SEC:
            issues.append(f"muy corto ({info['duration']}s < {MIN_DURATION_SEC}s)")
        if info["duration"] > MAX_DURATION_SEC:
            issues.append(f"muy largo para 6GB VRAM ({info['duration']}s > {MAX_DURATION_SEC}s)")
        if info["peak"] >= 0.99:
            issues.append("posible clipping/saturación (peak >= 0.99)")
        if info["rms"] < 0.015:
            issues.append(f"volumen muy bajo (rms={info['rms']})")

        if issues:
            warnings += 1
            print(f"  [AVISO] {target_wav.name} ({info['duration']}s): {', '.join(issues)}")

    mins = total_sec / 60.0
    print("\n--- Resumen del dataset ---")
    print(f"  Clips encontrados: {len(entries) - missing}/{len(entries)}")
    print(f"  Duración total:    {total_sec:.1f} s ({mins:.1f} min)")
    print(f"  Faltantes:         {missing}")
    print(f"  Con advertencias:  {warnings}")
    return 1 if missing > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
