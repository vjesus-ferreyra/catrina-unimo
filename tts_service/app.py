"""Dedicated HTTP microservice wrapping OHF-Voice/piper1-gpl (ADR-0003, RNF-05).

Designed to run completely independently from the main backend so you can test voices,
inspect IPA phonemes, hot-patch pronunciations via /lexicon, and drop in newly trained
ONNX models without touching the core API.
"""

from __future__ import annotations

import io
import json
import logging
import os
import threading
import wave
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from lexicon import EngineLexicon, LexiconEntry

try:
    from piper import PiperVoice, SynthesisConfig
except ImportError:  # pragma: no cover - fallback namespace across piper-tts releases
    from piper_tts import PiperVoice, SynthesisConfig  # type: ignore[no-redef]

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("catrina.piper-service")

VOICES_DIR = Path(os.getenv("VOICES_DIR", "/data/voices"))
LEXICON_PATH = Path(os.getenv("LEXICON_PATH", str(VOICES_DIR / "lexicon.json")))
USE_CUDA = os.getenv("PIPER_USE_CUDA", "false").lower() in {"1", "true", "yes"}

app = FastAPI(
    title="Catrina Piper TTS Engine Service",
    version="0.2.0",
    description=(
        "Motor TTS independiente basado en OHF-Voice/piper1-gpl. Incluye prueba directa de voces, "
        "inspección de fonemas (/phonemize) y diccionario en vivo (/lexicon) para corregir "
        "palabras nuevas, siglas o errores de pronunciación sin reentrenar."
    ),
)

lexicon = EngineLexicon(LEXICON_PATH)
_loaded_voices: dict[str, Any] = {}
_voice_locks: dict[str, threading.Lock] = {}
_registry_lock = threading.Lock()


class SynthesizeRequest(BaseModel):
    text: str = Field(..., min_length=1)
    voice: str = Field(..., min_length=1)
    length_scale: float = Field(default=1.0, ge=0.25, le=4.0)
    noise_scale: float = Field(default=0.667, ge=0.0, le=2.0)
    noise_w_scale: float = Field(default=0.8, ge=0.0, le=2.0)
    volume: float = Field(default=1.0, ge=0.1, le=2.0)
    sentence_silence: float = Field(default=0.2, ge=0.0, le=3.0)
    apply_lexicon: bool = Field(
        default=True,
        description="Aplica el diccionario local (/lexicon) antes de sintetizar.",
    )


class PhonemizeRequest(BaseModel):
    text: str = Field(..., min_length=1)
    voice: str = Field(..., min_length=1)
    apply_lexicon: bool = True


class LexiconUpsertRequest(BaseModel):
    replacement: str = Field(..., min_length=1)
    notes: str = ""
    case_sensitive: bool = False
    is_regex: bool = False
    is_active: bool = True


def _discover_onnx_files() -> dict[str, Path]:
    if not VOICES_DIR.exists():
        return {}
    found: dict[str, Path] = {}
    for path in sorted(VOICES_DIR.rglob("*.onnx")):
        found[path.stem] = path
    return found


def _get_or_load_voice(voice_id: str) -> tuple[Any, threading.Lock]:
    with _registry_lock:
        if voice_id in _loaded_voices:
            return _loaded_voices[voice_id], _voice_locks[voice_id]

        available = _discover_onnx_files()
        model_path = available.get(voice_id)
        if not model_path:
            raise HTTPException(
                status_code=404,
                detail=f"Modelo de voz '{voice_id}' no encontrado en {VOICES_DIR}.",
            )

        logger.info("Cargando modelo Piper ONNX: %s (cuda=%s)", model_path.name, USE_CUDA)
        voice = PiperVoice.load(str(model_path), use_cuda=USE_CUDA)
        lock = threading.Lock()
        _loaded_voices[voice_id] = voice
        _voice_locks[voice_id] = lock
        return voice, lock


@app.get("/health", tags=["Health"])
def health() -> dict[str, Any]:
    available = _discover_onnx_files()
    return {
        "status": "ok",
        "engine": "piper",
        "voices_dir": str(VOICES_DIR),
        "available_voices": len(available),
        "loaded_voices": len(_loaded_voices),
        "lexicon_entries": len(lexicon.list_entries()),
        "cuda": USE_CUDA,
    }


@app.get("/voices", tags=["Voices"])
def list_voices() -> dict[str, Any]:
    voices: list[dict[str, Any]] = []
    for voice_id, onnx_path in _discover_onnx_files().items():
        config_path = onnx_path.with_suffix(".onnx.json")
        locale = voice_id.split("-")[0] if "-" in voice_id else "es_MX"
        quality = voice_id.split("-")[-1] if "-" in voice_id else "medium"
        sample_rate = 22050
        if config_path.is_file():
            try:
                cfg = json.loads(config_path.read_text(encoding="utf-8"))
                sample_rate = int(cfg.get("audio", {}).get("sample_rate", 22050))
                lang_code = cfg.get("language", {}).get("code")
                if lang_code:
                    locale = str(lang_code)
            except Exception:
                pass
        voices.append(
            {
                "id": voice_id,
                "locale": locale,
                "quality": quality,
                "sample_rate": sample_rate,
                "loaded": voice_id in _loaded_voices,
            }
        )
    return {"voices": voices}


@app.get("/lexicon", tags=["Lexicon"], summary="Listar correcciones de pronunciación del motor")
def get_lexicon() -> dict[str, Any]:
    return {"entries": [asdict(e) for e in lexicon.list_entries()]}


@app.put(
    "/lexicon/{term}",
    tags=["Lexicon"],
    summary="Crear o actualizar una corrección de palabra/sigla/neologismo",
)
def put_lexicon_entry(term: str, payload: LexiconUpsertRequest) -> dict[str, Any]:
    saved = lexicon.upsert(
        LexiconEntry(
            term=term,
            replacement=payload.replacement,
            notes=payload.notes,
            case_sensitive=payload.case_sensitive,
            is_regex=payload.is_regex,
            is_active=payload.is_active,
        )
    )
    return asdict(saved)


@app.delete("/lexicon/{term}", tags=["Lexicon"], summary="Eliminar una entrada del diccionario")
def delete_lexicon_entry(term: str) -> dict[str, Any]:
    if not lexicon.delete(term):
        raise HTTPException(status_code=404, detail=f"Término '{term}' no encontrado en el léxico.")
    return {"deleted": term}


@app.post(
    "/phonemize",
    tags=["Voice Lab"],
    summary="Inspeccionar cómo el motor convierte texto a fonemas IPA",
)
def phonemize(payload: PhonemizeRequest) -> dict[str, Any]:
    voice, lock = _get_or_load_voice(payload.voice)
    processed = lexicon.apply(payload.text) if payload.apply_lexicon else payload.text
    with lock:
        sentences_phonemes = voice.phonemize(processed)
    return {
        "input_text": payload.text,
        "processed_text": processed,
        "voice": payload.voice,
        "phonemes": ["".join(sentence) for sentence in sentences_phonemes],
    }


@app.post("/synthesize", tags=["Synthesis"], responses={200: {"content": {"audio/wav": {}}}})
def synthesize(payload: SynthesizeRequest) -> Response:
    voice, lock = _get_or_load_voice(payload.voice)
    processed_text = lexicon.apply(payload.text) if payload.apply_lexicon else payload.text
    syn_config = SynthesisConfig(
        volume=payload.volume,
        length_scale=payload.length_scale,
        noise_scale=payload.noise_scale,
        noise_w_scale=payload.noise_w_scale,
        normalize_audio=True,
    )

    buf = io.BytesIO()
    with lock, wave.open(buf, "wb") as wav_file:
        voice.synthesize_wav(processed_text, wav_file, syn_config=syn_config)

    wav_bytes = buf.getvalue()
    if not wav_bytes:
        raise HTTPException(status_code=500, detail="Piper generó un flujo de audio vacío.")

    return Response(content=wav_bytes, media_type="audio/wav")
