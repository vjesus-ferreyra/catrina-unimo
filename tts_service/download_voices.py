"""Downloads configured Piper ONNX voice models into VOICES_DIR if missing."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("piper-downloader")

DEFAULT_VOICES = "es_MX-ald-medium,es_MX-claude-high,es_ES-davefx-medium"


def download_voice(voice_id: str, voices_dir: Path) -> None:
    onnx_path = voices_dir / f"{voice_id}.onnx"
    json_path = voices_dir / f"{voice_id}.onnx.json"
    if onnx_path.is_file() and json_path.is_file():
        logger.info("Voz ya presente en volumen: %s", voice_id)
        return

    logger.info("Descargando modelo Piper: %s -> %s", voice_id, voices_dir)
    for module_name in ("piper.download_voices", "piper_tts.download_voices"):
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                module_name,
                "--download-dir",
                str(voices_dir),
                voice_id,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and onnx_path.is_file():
            logger.info("Voz descargada correctamente: %s", voice_id)
            return
        logger.debug("Intento con %s devolvió %s: %s", module_name, proc.returncode, proc.stderr)

    logger.warning(
        "No se pudo descargar automáticamente la voz %s. "
        "Puedes colocar %s.onnx y %s.onnx.json manualmente en %s.",
        voice_id,
        voice_id,
        voice_id,
        voices_dir,
    )


def main() -> None:
    voices_dir = Path(os.getenv("VOICES_DIR", "/data/voices"))
    voices_dir.mkdir(parents=True, exist_ok=True)

    raw = os.getenv("TTS_VOICES_TO_PRELOAD", DEFAULT_VOICES)
    voice_ids = [v.strip() for v in raw.split(",") if v.strip()]
    for voice_id in voice_ids:
        download_voice(voice_id, voices_dir)


if __name__ == "__main__":
    main()
