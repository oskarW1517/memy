from __future__ import annotations

SUPPORTED_LANGUAGES = ("pl", "en")

# Below this probability we cannot tell pl from en on short/garbage OCR text,
# so we report None instead of guessing (a wrong guess is worse than no data).
MIN_CONFIDENCE = 0.5

_POLISH_DIACRITICS = frozenset("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")

def _has_polish_diacritics(text: str) -> bool:
    return any(ch in _POLISH_DIACRITICS for ch in text)

def detect_language(text: str | None) -> str | None:
    """Detect pl/en from OCR text; returns None when uncertain."""
    text = (text or "").strip()
    if not text:
        return None

    if _has_polish_diacritics(text):
        return "pl"

    try:
        from langdetect import detect_langs

        detected = detect_langs(text)
    except Exception:
        return None

    candidates: list[tuple[float, str]] = []
    for item in detected:
        if isinstance(item, tuple):  # older langdetect returns (prob, code)
            probability, language = float(item[0]), str(item[1])
        else:  # newer langdetect returns Language objects with .prob/.lang
            probability, language = float(item.prob), str(item.lang)
        if language in SUPPORTED_LANGUAGES:
            candidates.append((probability, language))

    if candidates and max(candidates)[0] >= MIN_CONFIDENCE:
        return max(candidates)[1]
    return None

