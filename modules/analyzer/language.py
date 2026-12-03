"""Language estimation for scraped memes (Block 6 extension).

Detects the language of a meme by combining several text signals with
different reliability weights:

* structured metadata (caption + platform categories) - most reliable,
* tags - weak signal; platforms tag posts with multilingual SEO terms and
  proper nouns that carry little language information,
* OCR text - least reliable; meme-image OCR is full of digits and garbage.

Signals are detected separately and combined via weighted voting restricted
to ``SUPPORTED_LANGUAGES``. A diacritics fast path handles Polish text that
langdetect struggles with when it is short, and a small lexicon of
unambiguous Polish words covers diacritic-free captions (OCR often drops
diacritics). Ambiguous results return ``None`` instead of guessing.

Results are stored in ``memes.detected_language`` with provenance written to
the derived metadata JSON so ranking can prefer target-language content.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import langdetect
from langdetect import LangDetectException

from modules.database.meme_repository import MemeRepository
from modules.database.pipeline import PipelineStage
from modules.utils.paths import derived_metadata_path

SUPPORTED_LANGUAGES: tuple[str, ...] = ("pl", "en")

CONFIDENCE_THRESHOLD = 0.55
DIACRITICS_CONFIDENCE = 0.92
NO_TEXT_CONFIDENCE = 0.35

MIN_TEXT_LENGTH = 12
MIN_WINNER_VOTE = 0.75
MIN_MARGIN = 0.15

STRUCTURED_WEIGHT = 3.0
TAGS_WEIGHT = 0.5
OCR_WEIGHT = 0.25

# Letters that only occur in properly inflected Central-European text, so
# seeing one is near-proof the text is not English. Code points are spelled
# out to keep the file readable in any console encoding; the comments use
# unicodedata.name() wording (checked against UnicodeData).
_POLISH_DIACRITICS = frozenset(
    "\u00d3\u00f3"  # O with acute
    "\u0104\u0105"  # A with ogonek
    "\u0106\u0107"  # C with acute
    "\u0118\u0119"  # E with ogonek
    "\u0141\u0142"  # L with stroke
    "\u0143\u0144"  # N with acute
    "\u015a\u015b"  # S with acute
    "\u0179\u017a\u017b\u017c"  # Z with acute, Z with dot above
)

_POLISH_LEXICON = frozenset(
    {
        "zabawne",
        "trudno",
        "humorystyczny",
        "memy",
        "ciekawostki",
        "\u017cartobliwy",
        "polityka",
    }
)

_TOKEN_RE = re.compile(r"[^\s]+")

@dataclass(frozen=True)
class LanguageEstimate:

    meme_id: str | None
    language: str | None
    confidence: float
    source: str
    text_length: int

    def to_record(self) -> dict[str, object]:
        return {
            "meme_id": self.meme_id,
            "language": self.language,
            "confidence": round(self.confidence, 4),
            "source": self.source,
            "text_length": self.text_length,
        }

def _clean_ocr_text(text: str) -> str:
    """Drop OCR tokens that are mostly digits/symbols or too short."""
    kept: list[str] = []
    for token in _TOKEN_RE.findall(text):
        letters = sum(1 for ch in token if ch.isalpha())
        if len(token) >= 3 and letters / len(token) > 0.6:
            kept.append(token)
    return " ".join(kept)

def _detect_signal(text: str) -> dict[str, float]:
    """Run langdetect on one signal; returns {language: probability}."""
    try:
        detected = langdetect.detect_langs(text)
    except LangDetectException:
        return {}
    probs: dict[str, float] = {}
    for item in detected:
        if isinstance(item, tuple):
            probability, language = float(item[0]), str(item[1])
        else:
            probability, language = float(item.prob), str(item.lang)
        if language not in SUPPORTED_LANGUAGES:
            continue
        probs[language] = max(probs.get(language, 0.0), probability)
    return probs

def _has_polish_diacritics(text: str) -> bool:
    return any(ch in _POLISH_DIACRITICS for ch in text)

def _polish_lexicon_hits(text: str) -> int:
    words = {
        w.strip('.,!?;:"\'()[]').lower()
        for w in text.split()
    }
    return len(words & _POLISH_LEXICON)

def estimate_language(
    *,
    caption_text: str | None = None,
    categories: list[str] | tuple[str, ...] | None = None,
    tags: list[str] | tuple[str, ...] | None = None,
    ocr_text: str | None = None,
) -> LanguageEstimate:
    """Estimate the language of a meme from all available text signals."""
    structured_parts: list[str] = []
    if caption_text and str(caption_text).strip():
        structured_parts.append(str(caption_text).strip())
    for item in tuple(categories or ()):
        if not item:
            continue
        if not str(item).strip():
            continue
        structured_parts.append(str(item).strip())
    tags_text = " ".join(
        str(t).strip()
        for t in tuple(tags or ())
        if t and str(t).strip()
    )
    ocr_clean = _clean_ocr_text(str(ocr_text)) if ocr_text else ""
    structured_text = " ".join(structured_parts)
    combined = " ".join(
        part for part in (structured_text, tags_text, ocr_clean) if part
    )
    total_length = len(combined.strip())
    if total_length < MIN_TEXT_LENGTH:
        return LanguageEstimate(None, None, NO_TEXT_CONFIDENCE, "none", total_length)

    if _has_polish_diacritics(structured_text):
        return LanguageEstimate(
            None, "pl", DIACRITICS_CONFIDENCE, "diacritics", total_length
        )

    votes: dict[str, float] = {}
    for text, weight in (
        (structured_text, STRUCTURED_WEIGHT),
        (tags_text, TAGS_WEIGHT),
        (ocr_clean, OCR_WEIGHT),
    ):
        if len(text.strip()) < 8:
            continue
        for language, probability in _detect_signal(text).items():
            votes[language] = votes.get(language, 0.0) + weight * probability

    if _polish_lexicon_hits(structured_text) or _polish_lexicon_hits(tags_text):
        votes["pl"] = votes.get("pl", 0.0) + STRUCTURED_WEIGHT * 0.5

    winner, winner_vote = (
        max(votes.items(), key=lambda kv: kv[1]) if votes else (None, 0.0)
    )
    if winner is None or winner_vote < MIN_WINNER_VOTE:
        return LanguageEstimate(None, None, NO_TEXT_CONFIDENCE, "text", total_length)

    total_votes = sum(votes.values())
    ranked = sorted((v for v in votes.values() if v > 0), reverse=True)
    winner_prob = winner_vote / total_votes
    runner_up_prob = ranked[1] / total_votes if len(ranked) > 1 else 0.0
    margin = winner_prob - runner_up_prob
    length_factor = min(1.0, total_length / 200.0)
    confidence = round(winner_prob * (0.5 + 0.5 * length_factor), 4)
    if margin < MIN_MARGIN or confidence < CONFIDENCE_THRESHOLD:
        return LanguageEstimate(None, None, confidence, "text", total_length)
    return LanguageEstimate(None, winner, confidence, "text", total_length)

def estimate_from_row(row: sqlite3.Row) -> LanguageEstimate:
    """Run the estimator on one database row (tags/categories are JSON columns)."""

    def _json_list(key: str) -> list[str]:
        if key not in row.keys():
            return []
        raw = row[key]
        if not raw:
            return []
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            return []
        if isinstance(value, list):
            return [str(v) for v in value]
        return []

    estimate = estimate_language(
        caption_text=row["caption_text"],
        categories=_json_list("categories"),
        tags=_json_list("tags"),
        ocr_text=row["ocr_text"],
    )
    return LanguageEstimate(
        meme_id=str(row["meme_id"]),
        language=estimate.language,
        confidence=estimate.confidence,
        source=estimate.source,
        text_length=estimate.text_length,
    )

def write_language_to_derived(
    estimate: LanguageEstimate, path: Path | None = None
) -> Path:
    """Merge language provenance into the derived metadata JSON for the meme."""
    from modules.scraper.metadata.derived_schema import DerivedMetadata

    meme_id = str(estimate.meme_id) if estimate.meme_id else "unknown"
    path = path or derived_metadata_path(meme_id)
    record = DerivedMetadata.load_if_exists(path) or DerivedMetadata(meme_id=meme_id)
    if estimate.language is not None:
        record.detected_language = estimate.language
    record.language_confidence = round(estimate.confidence, 4)
    record.language_source = estimate.source
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(record.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path

def classify_pending(
    connection: sqlite3.Connection,
    repo: MemeRepository,
    *,
    platform: str | None = None,
    force: bool = False,
    derived_dir: Path | None = None,
) -> list[LanguageEstimate]:
    """Estimate language for memes that have OCR text but no language yet."""
    sql = """
        SELECT m.* FROM memes m
        JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
        WHERE ps.stage IN (?, ?, ?)
    """
    params: list[object] = [
        PipelineStage.OCR_COMPLETE.value,
        PipelineStage.EMBEDDING_QUEUED.value,
        PipelineStage.EMBEDDING_READY.value,
    ]
    if not force:
        sql += " AND m.detected_language IS NULL"
    if platform:
        sql += " AND m.source_platform = ?"
        params.append(platform)

    results: list[LanguageEstimate] = []
    for row in connection.execute(sql, params).fetchall():
        estimate = estimate_from_row(row)
        if estimate.language is not None:
            repo.set_detected_language(str(row["meme_id"]), estimate.language)
        derived_path = (
            derived_dir / f"{row['meme_id']}.json" if derived_dir else None
        )
        write_language_to_derived(estimate, derived_path)
        results.append(estimate)
    return results

def set_manual_language(
    repo: MemeRepository, meme_id: str, language: str | None
) -> None:
    """Human override: pins or clears the language of one meme."""
    repo.set_detected_language(meme_id, language)
