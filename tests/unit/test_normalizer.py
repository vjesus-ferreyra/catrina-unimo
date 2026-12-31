"""Unit tests for Spanish text normalization and dynamic pronunciation rules (RNF-01)."""

from __future__ import annotations

import pytest

from app.services.normalizer import PronunciationRuleData, TextNormalizer

pytestmark = pytest.mark.unit


def test_normalizer_cleans_whitespace_and_preserves_paragraph_pauses():
    normalizer = TextNormalizer()
    raw = "  Hola   mundo.\t\n\n\nSegunda   línea.  "

    result = normalizer.normalize(raw)

    assert result == "Hola mundo.\n\nSegunda línea."


def test_normalizer_expands_common_spanish_symbols_and_percentages():
    normalizer = TextNormalizer()

    result = normalizer.normalize("El avance subió 14% con un costo de $1,250.50 MXN.")

    assert "14 por ciento" in result
    assert "pesos" in result


def test_normalizer_applies_dynamic_database_rules_without_hardcoded_org_seeds():
    normalizer = TextNormalizer()
    # Without rules, acronyms remain untouched (no hardcoded org seeds!)
    assert normalizer.normalize("Bienvenidos a UNIMO.") == "Bienvenidos a UNIMO."

    # With dynamic rules loaded from PostgreSQL, replacements are applied cleanly
    rules = [
        PronunciationRuleData(
            term="UNIMO",
            replacement="Ú-ni-mo",
            case_sensitive=False,
            is_regex=False,
            is_active=True,
        ),
        PronunciationRuleData(
            term="TTS",
            replacement="te te ese",
            case_sensitive=True,
            is_regex=False,
            is_active=True,
        ),
        PronunciationRuleData(
            term="INACTIVA",
            replacement="NO_APLICAR",
            case_sensitive=False,
            is_regex=False,
            is_active=False,
        ),
    ]

    result = normalizer.normalize("Bienvenidos a UNIMO con TTS e INACTIVA.", rules=rules)

    assert "Ú-ni-mo" in result
    assert "te te ese" in result
    assert "INACTIVA" in result
    assert "NO_APLICAR" not in result


def test_normalizer_respects_word_boundaries_for_plain_terms():
    normalizer = TextNormalizer()
    rules = [
        PronunciationRuleData(
            term="IA",
            replacement="inteligencia artificial",
            case_sensitive=True,
            is_regex=False,
            is_active=True,
        ),
    ]

    result = normalizer.normalize("La IA cambia la historia diaria.", rules=rules)

    assert result == "La inteligencia artificial cambia la historia diaria."
