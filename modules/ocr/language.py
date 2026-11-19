"""Language detection for OCR text (PRD Component D).

V1 supports Polish and English. ``SUPPORTED_LANGUAGES`` is the single
extension point: add a code there (and to the OCR engine lang lists) to
support more languages without touching the pipeline.
"""

from __future__ import annotations

# V1 supported languages, in order of preference for fallbacks.
SUPPORTED_LANGUAGES = ("pl", "en")

_POLISH_DIACRITICS = frozenset("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")


def _has_polish_diacritics(text: str) -> bool:
    return any(ch in _POLISH_DIACRITICS for ch in text)


def detect_language(text: str | None) -> str | None:
    """Detect the language of OCR text.

    Strategy (V1, pl/en):
      1. Empty / whitespace-only text -> ``None``.
      2. Polish diacritics present -> ``"pl"`` (unambiguous signal).
      3. ``langdetect`` restricted to ``SUPPORTED_LANGUAGES`` when the
         package is available and the text is long enough for it.
      4. Fallback: ``"en"`` (most common meme language in V1 scope).
    """
    text = (text or "").strip()
    if not text:
        return None

    if _has_polish_diacritics(text):
        return "pl"

    try:
        from langdetect import detect_langs

        candidates = [
            (prob, lang)
            for prob, lang in detect_langs(text)
            if lang in SUPPORTED_LANGUAGES
        ]
        if candidates:
            return max(candidates)[1]
    except ImportError:
        pass
    except Exception:
        # LangDetectException on very short text, etc. -> fall through.
        pass

    return "en"
