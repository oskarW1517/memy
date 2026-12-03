from __future__ import annotations

SUPPORTED_LANGUAGES = ("pl", "en")



MIN_CONFIDENCE = 0.5

_POLISH_DIACRITICS = frozenset("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")

def _has_polish_diacritics(text: str) -> bool:
    return any(ch in _POLISH_DIACRITICS for ch in text)

def detect_language(text: str | None) -> str | None:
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
        if isinstance(item, tuple):
            probability, language = float(item[0]), str(item[1])
        else:
            probability, language = float(item.prob), str(item.lang)
        if language in SUPPORTED_LANGUAGES:
            candidates.append((probability, language))

    if candidates and max(candidates)[0] >= MIN_CONFIDENCE:
        return max(candidates)[1]
    return None

