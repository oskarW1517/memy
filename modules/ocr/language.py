from __future__ import annotations

SUPPORTED_LANGUAGES = ("pl", "en")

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
        pass

    return "en"
