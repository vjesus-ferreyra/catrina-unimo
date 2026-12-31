"""HTTP client adapter communicating with the isolated Piper TTS microservice (ADR-0003)."""

from __future__ import annotations

import io
import wave
from typing import Any

import httpx

from app.adapters.tts.base import SynthesisResult, TTSAdapter, TTSAdapterError, VoiceSpec
from app.adapters.tts.registry import DEFAULT_PIPER_VOICES


class PiperHTTPAdapter(TTSAdapter):
    """Calls the dedicated Piper TTS container over internal HTTP.

    Keeping Piper in its own container isolates the GPL-3.0 component and allows
    independent CPU/GPU resource allocation (ADR-0003, ADR-0004, RNF-05).
    """

    engine_name = "piper"

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 120.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout_seconds,
            transport=self._transport,
        )

    def synthesize(self, text: str, voice_id: str, speed: float = 1.0) -> SynthesisResult:
        # In Piper, length_scale is inversely proportional to speaking speed.
        length_scale = round(1.0 / max(speed, 0.25), 4)
        payload = {
            "text": text,
            "voice": voice_id,
            "length_scale": length_scale,
        }
        try:
            with self._client() as client:
                response = client.post("/synthesize", json=payload)
        except httpx.TimeoutException as exc:
            raise TTSAdapterError(
                "El motor Piper TTS excedió el tiempo máximo de respuesta.",
                code="TTS_TIMEOUT",
                status_code=504,
            ) from exc
        except httpx.HTTPError as exc:
            raise TTSAdapterError(
                f"No fue posible conectar con el servicio Piper TTS: {exc}",
                code="TTS_UNAVAILABLE",
                status_code=503,
            ) from exc

        if response.status_code == 503:
            raise TTSAdapterError(
                f"El motor Piper TTS no está disponible: {response.text}",
                code="TTS_UNAVAILABLE",
                status_code=503,
            )
        if response.status_code >= 400:
            raise TTSAdapterError(
                f"El motor Piper TTS devolvió un error ({response.status_code}): {response.text}",
                code="TTS_ENGINE_ERROR",
                status_code=502,
            )

        wav_bytes = response.content
        sample_rate = self._read_sample_rate(wav_bytes)
        return SynthesisResult(
            wav_bytes=wav_bytes,
            sample_rate=sample_rate,
            voice_id=voice_id,
            engine=self.engine_name,
        )

    def list_voices(self) -> list[VoiceSpec]:
        alias_by_id = {v.id: v for v in DEFAULT_PIPER_VOICES}
        try:
            with self._client() as client:
                response = client.get("/voices")
                response.raise_for_status()
                payload = response.json()
        except Exception:
            return list(DEFAULT_PIPER_VOICES)

        discovered: list[VoiceSpec] = []
        raw_voices = payload.get("voices", []) if isinstance(payload, dict) else []
        for item in raw_voices:
            vid = str(item.get("id", "")).strip()
            if not vid:
                continue
            default = alias_by_id.get(vid)
            discovered.append(
                VoiceSpec(
                    id=vid,
                    alias=default.alias if default else item.get("alias"),
                    display_name=default.display_name if default else item.get("display_name", vid),
                    engine="piper",
                    locale=item.get("locale") or (default.locale if default else "es_MX"),
                    gender=default.gender if default else item.get("gender", "neutral"),
                    quality=item.get("quality") or (default.quality if default else "medium"),
                    license=item.get("license")
                    or (default.license if default else "Revisar MODEL_CARD"),
                    is_active=True,
                )
            )
        return discovered or list(DEFAULT_PIPER_VOICES)

    def health_check(self) -> dict[str, Any]:
        try:
            with self._client() as client:
                response = client.get("/health", timeout=5.0)
                if response.status_code == 200:
                    data = response.json()
                    return {
                        "status": "ok",
                        "engine": self.engine_name,
                        "loaded_voices": data.get("loaded_voices", 0),
                        "available_voices": data.get("available_voices", 0),
                    }
                return {
                    "status": "degraded",
                    "engine": self.engine_name,
                    "detail": f"HTTP {response.status_code}",
                }
        except Exception as exc:
            return {
                "status": "unavailable",
                "engine": self.engine_name,
                "detail": str(exc),
            }

    @staticmethod
    def _read_sample_rate(wav_bytes: bytes) -> int:
        try:
            with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
                return wf.getframerate()
        except wave.Error as exc:
            raise TTSAdapterError(
                "El motor TTS devolvió un flujo de audio WAV inválido.",
                code="TTS_INVALID_AUDIO",
                status_code=502,
            ) from exc
