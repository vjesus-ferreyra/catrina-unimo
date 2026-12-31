"""Unit tests for the standalone Piper TTS Engine pronunciation lexicon."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Allow importing tts_service/lexicon.py directly for unit verification
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tts_service"))
from lexicon import EngineLexicon, LexiconEntry  # noqa: E402

pytestmark = pytest.mark.unit


def test_engine_lexicon_persists_and_fixes_custom_and_misspelled_words(tmp_path: Path):
    lex_path = tmp_path / "lexicon.json"
    lex = EngineLexicon(lex_path)

    lex.upsert(
        LexiconEntry(
            term="UNIMO",
            replacement="Únimo",
            notes="Sigla institucional",
            case_sensitive=False,
        )
    )
    lex.upsert(
        LexiconEntry(
            term="KatrinaAI",
            replacement="Catrina inteligencia artificial",
            notes="Neologismo / marca de prueba",
            case_sensitive=True,
        )
    )

    assert lex.apply("Bienvenidos a UNIMO usando KatrinaAI.") == (
        "Bienvenidos a Únimo usando Catrina inteligencia artificial."
    )

    # Reload from disk proves persistence across container restarts
    reloaded = EngineLexicon(lex_path)
    assert len(reloaded.list_entries()) == 2
    assert reloaded.delete("UNIMO") is True
    assert reloaded.apply("Bienvenidos a UNIMO.") == "Bienvenidos a UNIMO."
