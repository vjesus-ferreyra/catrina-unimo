"""Generic Spanish text normalizer + dynamic database pronunciation rules engine (RNF-01)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class PronunciationRuleData:
    term: str
    replacement: str
    case_sensitive: bool = False
    is_regex: bool = False
    is_active: bool = True


_CURRENCY_MXN_RE = re.compile(
    r"\$\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)\s*(?:MXN|mxn)?\b"
)
_PERCENT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
_MULTI_NEWLINE_RE = re.compile(r"\n{2,}")
_INLINE_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
_SPACE_BEFORE_PUNCT_RE = re.compile(r"\s+([,.;:!?])")


class TextNormalizer:
    """Normalizes Spanish text for clearer TTS pronunciation without hardcoded org seeds.

    Organization-specific acronyms/vocabulary are applied purely from active rules
    persisted in PostgreSQL (`pronunciation_rules`).
    """

    def normalize(
        self,
        text: str,
        rules: Iterable[PronunciationRuleData] | None = None,
    ) -> str:
        if not text:
            return ""

        # Preserve double-newline paragraph breaks (used by the frontend "Pausa (1s)" button)
        cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
        paragraphs = _MULTI_NEWLINE_RE.split(cleaned.strip())
        normalized_paragraphs: list[str] = []

        active_rules = [r for r in (rules or []) if r.is_active and r.term]

        for paragraph in paragraphs:
            part = paragraph.replace("\n", " ")
            part = _INLINE_SPACE_RE.sub(" ", part).strip()
            if not part:
                continue

            part = self._expand_symbols(part)
            part = self._apply_rules(part, active_rules)
            part = _INLINE_SPACE_RE.sub(" ", part).strip()
            part = _SPACE_BEFORE_PUNCT_RE.sub(r"\1", part)
            normalized_paragraphs.append(part)

        return "\n\n".join(normalized_paragraphs)

    @staticmethod
    def _expand_symbols(text: str) -> str:
        def _replace_currency(match: re.Match[str]) -> str:
            raw_amount = match.group(1).replace(",", "")
            if "." in raw_amount:
                whole, cents = raw_amount.split(".", 1)
                cents_int = int(cents.ljust(2, "0")[:2])
                if cents_int > 0:
                    return f"{whole} pesos con {cents_int} centavos"
                return f"{whole} pesos"
            return f"{raw_amount} pesos"

        text = _CURRENCY_MXN_RE.sub(_replace_currency, text)
        text = _PERCENT_RE.sub(r"\1 por ciento", text)
        text = text.replace(" & ", " y ")
        return text

    @staticmethod
    def _apply_rules(text: str, rules: list[PronunciationRuleData]) -> str:
        # Apply longer terms first so multi-word rules take precedence over shorter substrings.
        ordered = sorted(rules, key=lambda r: len(r.term), reverse=True)
        for rule in ordered:
            flags = 0 if rule.case_sensitive else re.IGNORECASE
            if rule.is_regex:
                try:
                    pattern = re.compile(rule.term, flags)
                except re.error:
                    continue
            else:
                pattern = re.compile(rf"(?<!\w){re.escape(rule.term)}(?!\w)", flags)
            text = pattern.sub(rule.replacement, text)
        return text
