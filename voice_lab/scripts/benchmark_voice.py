#!/usr/bin/env python3
"""Prueba independiente de voces y léxico directo contra el motor Piper (puerto 5000).

Genera archivos WAV y un reporte Markdown compatible con la matriz §12.3 de la documentación.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_PHRASES = [
    ("acentos", "El pingüino académico analizó la acción rápida: ¿cómo optimizamos el código?"),
    ("numeros", "El 21 de octubre de 2026 se registraron 1,250 estudiantes con un avance del 14 por ciento."),
    ("siglas", "En este laboratorio probamos el motor TTS y la API en español de México."),
    ("larga", "Cuando un sistema de voz opera localmente en servidores propios, la institución gana control total sobre la calidad, la auditoría y la evolución tecnológica."),
]


def post_json(url: str, payload: dict) -> tuple[bytes, float]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as resp:
        body = resp.read()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return body, elapsed_ms


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark directo contra el motor Piper TTS")
    parser.add_argument("--url", default="http://127.0.0.1:5000", help="URL del servicio Piper TTS")
    parser.add_argument("--voice", default="es_MX-ald-medium", help="ID del modelo ONNX en Piper")
    parser.add_argument("--out-dir", type=Path, default=Path("voice_lab/out_benchmark"))
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[str] = []

    print(f"[VoiceLab] Evaluando voz '{args.voice}' en {args.url}...")
    for label, text in DEFAULT_PHRASES:
        wav_bytes, elapsed_ms = post_json(
            f"{args.url.rstrip('/')}/synthesize",
            {"text": text, "voice": args.voice, "length_scale": 1.0, "apply_lexicon": True},
        )
        out_wav = args.out_dir / f"{args.voice}_{label}.wav"
        out_wav.write_bytes(wav_bytes)
        print(f"  OK [{label}] -> {out_wav.name} ({len(wav_bytes):,} bytes, {elapsed_ms:.0f} ms)")
        rows.append(
            f"| `{label}` | {len(text)} chars | {elapsed_ms:.0f} ms | {len(wav_bytes):,} B | `{out_wav.name}` |"
        )

    report = (
        f"# Reporte de Benchmark — {args.voice}\n\n"
        f"- Fecha UTC: {datetime.now(tz=UTC).isoformat()}\n"
        f"- Motor: `{args.url}`\n"
        f"- Voz: `{args.voice}`\n\n"
        "| Caso | Longitud | Tiempo | Tamaño WAV | Archivo |\n"
        "| --- | ---: | ---: | ---: | --- |\n"
        + "\n".join(rows)
        + "\n"
    )
    report_path = args.out_dir / f"report_{args.voice}.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"\n[VoiceLab] Reporte guardado en: {report_path}")


if __name__ == "__main__":
    main()
