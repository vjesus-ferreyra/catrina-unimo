"""Unit tests for WAV inspection, dialogue stitching, silence insertion, and MP3 export."""

from __future__ import annotations

import pytest

from app.services.audio_processor import AudioProcessingError, AudioProcessor
from tests.conftest import make_sine_wav_bytes

pytestmark = pytest.mark.unit


def test_inspect_valid_wav_returns_accurate_metadata():
    wav_bytes = make_sine_wav_bytes(duration_seconds=0.5, sample_rate=22050)
    processor = AudioProcessor()

    meta = processor.inspect_wav(wav_bytes)

    assert meta.sample_rate == 22050
    assert meta.channels == 1
    assert meta.sample_width == 2
    assert meta.duration_seconds == pytest.approx(0.5, abs=0.02)
    assert len(meta.sha256) == 64


def test_inspect_invalid_wav_raises_audio_processing_error():
    processor = AudioProcessor()

    with pytest.raises(AudioProcessingError):
        processor.inspect_wav(b"not a real wav file")


def test_concatenate_wav_segments_adds_silence_pause_between_segments():
    seg_a = make_sine_wav_bytes(duration_seconds=0.3, sample_rate=22050, frequency_hz=440.0)
    seg_b = make_sine_wav_bytes(duration_seconds=0.4, sample_rate=22050, frequency_hz=660.0)
    processor = AudioProcessor()

    merged = processor.concatenate_wav([seg_a, seg_b], pause_ms=500)
    meta = processor.inspect_wav(merged)

    # 0.3s + 0.5s pause + 0.4s = 1.2s
    assert meta.duration_seconds == pytest.approx(1.2, abs=0.03)
    assert meta.sample_rate == 22050


def test_concatenate_wav_handles_mismatched_sample_rates():
    """Dialogue voices from different Piper models can differ in sample rate (16k vs 22.05k)."""
    seg_a = make_sine_wav_bytes(duration_seconds=0.25, sample_rate=16000)
    seg_b = make_sine_wav_bytes(duration_seconds=0.25, sample_rate=22050)
    processor = AudioProcessor()

    merged = processor.concatenate_wav([seg_a, seg_b], pause_ms=200)
    meta = processor.inspect_wav(merged)

    assert meta.duration_seconds == pytest.approx(0.7, abs=0.05)


def test_convert_wav_to_mp3_produces_valid_mp3_bytes():
    wav_bytes = make_sine_wav_bytes(duration_seconds=0.5, sample_rate=22050)
    processor = AudioProcessor(mp3_bitrate="128k")

    mp3_bytes = processor.wav_to_mp3(wav_bytes)

    assert len(mp3_bytes) > 500
    # Valid MP3 starts with ID3 header or MPEG frame sync (0xFF 0xFB / 0xF3 / 0xF2)
    assert mp3_bytes[:3] == b"ID3" or (mp3_bytes[0] == 0xFF and (mp3_bytes[1] & 0xE0) == 0xE0)
