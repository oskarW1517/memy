"""NSFW classification for scraped memes (PRD goal: "classify NSFW content").

Local-first heuristic classifier — no cloud APIs, no new dependencies:

* Scores the meme's caption + OCR text against curated Polish/English
  keyword patterns. Only explicit terms are used so that meme staples like
  "hard", "hot", "title" or "nagroda" never trigger a flag.
* Emits the PRD NSFW record shape::

      {"meme_id": "abc123", "nsfw": true, "confidence": 0.78, "source": "classifier"}

* The boolean lands in ``memes.nsfw_flag`` (DB); the full record is merged
  into the per-meme derived metadata JSON (``data/metadata/derived/{id}.json``,
  ``DerivedMetadata``) for auditability.
* Manual overrides (``launcher.py nsfw --set/--clear MEME_ID``) are stored
  with ``source="human"`` and always win over the heuristic on re-runs.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from modules.database.meme_repository import MemeRepository
from modules.utils.paths import derived_metadata_path

# ---------------------------------------------------------------------------
# Keyword patterns (label, compiled regex). Word-bounded on purpose.
# ---------------------------------------------------------------------------

_NSFW_PATTERNS: tuple[tuple[str, str], ...] = (
    # English — explicit terms only.
    ("nsfw", r"\bnsfw\b"),
    ("not_safe_for_work", r"not\s+safe\s+for\s+work"),
    ("nude", r"\bnude\b"),
    ("naked", r"\bnaked\b"),
    ("porn*", r"\bporn\w*"),
    ("dick", r"\bdick\b"),
    ("cock", r"\bcock\b"),
    ("pussy", r"\bpussy\b"),
    ("tits", r"\btits\b"),
    ("blowjob*", r"\bblowjob\w*"),
    # Polish.
    ("naga/nagi/nagie/nago", r"\bnag(?:a|i|ie|o|ich)\b"),
    ("goły/goła/gołe", r"\bgoł(?:y|a|e|ych)\b"),
    ("obnaż*", r"\bobnaż\w*"),
    ("seks*", r"\bseks\w*"),
)

_COMPILED: tuple[tuple[str, re.Pattern[str]], ...] = (
    (label, re.compile(pattern)) for label, pattern in _NSFW_PATTERNS
)

# ---------------------------------------------------------------------------
# Confidence model (V1 heuristic): base + step per distinct matched term,
# capped. "Clean" verdicts carry a lower confidence than "nsfw" hits.
# ---------------------------------------------------------------------------

CONFIDENCE_BASE = 0.62
CONFIDENCE_STEP = 0.08
CONFIDENCE_MAX = 0.95
CLEAN_CONFIDENCE = 0.60
NO_TEXT_CONFIDENCE = 0.35


@dataclass(frozen=True)
class NsfwResult:
    """Outcome of NSFW classification for one meme."""

    meme_id: str
    nsfw: bool
    confidence: float
    source: str  # "classifier" | "human"
    matched: tuple[str, ...] = ()

    def to_record(self) -> dict[str, object]:
        """PRD NSFW schema record (``nsfw`` / ``confidence`` / ``source``)."""
        return {
            "meme_id": self.meme_id,
            "nsfw": self.nsfw,
            "confidence": round(self.confidence, 4),
            "source": self.source,
        }


def classify_text(text: str) -> tuple[bool, float, tuple[str, ...]]:
    """Score free text. Returns ``(nsfw, confidence, matched_labels)``."""
    lowered = (text or "").lower()
    if not lowered.strip():
        return False, NO_TEXT_CONFIDENCE, ()
    matched = tuple(label for label, rx in _COMPILED if rx.search(lowered))
    if not matched:
        return False, CLEAN_CONFIDENCE, ()
    confidence = min(
        CONFIDENCE_MAX,
        CONFIDENCE_BASE + CONFIDENCE_STEP * min(len(matched), 4),
    )
    return True, confidence, matched


def classify_meme(row: sqlite3.Row) -> NsfwResult:
    """Classify one meme row from its caption + OCR text (pure, no DB writes)."""
    text = " ".join(
        str(row[key])
        for key in ("caption_text", "ocr_text")
        if row[key] is not None and str(row[key]).strip()
    )
    nsfw, confidence, matched = classify_text(text)
    return NsfwResult(
        meme_id=str(row["meme_id"]),
        nsfw=nsfw,
        confidence=confidence,
        source="classifier",
        matched=matched,
    )


def human_result(meme_id: str, nsfw: bool) -> NsfwResult:
    """Manual operator decision — full confidence, never overridden."""
    return NsfwResult(
        meme_id=meme_id,
        nsfw=nsfw,
        confidence=1.0,
        source="human",
    )



def write_nsfw_to_derived(
    result: NsfwResult, path: Path | None = None
) -> Path:
    """Merge the NSFW result into the per-meme derived metadata JSON.

    Keeps any other derived fields already present in the file.
    """
    from modules.scraper.metadata.derived_schema import DerivedMetadata

    path = path or derived_metadata_path(result.meme_id)
    record = DerivedMetadata.load_if_exists(path) or DerivedMetadata(
        meme_id=result.meme_id
    )
    record.nsfw_flag = result.nsfw
    record.nsfw_confidence = round(result.confidence, 4)
    record.nsfw_source = result.source
    record.nsfw_matched = list(result.matched)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(record.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def read_nsfw_source(path: Path | None = None, meme_id: str | None = None) -> str | None:
    """Return the ``nsfw_source`` stored in the derived JSON (``None`` if absent)."""
    from modules.scraper.metadata.derived_schema import DerivedMetadata

    path = path or (derived_metadata_path(meme_id) if meme_id else None)
    if path is None:
        return None
    record = DerivedMetadata.load_if_exists(path)
    if record is None:
        return None
    return record.nsfw_source


def apply_nsfw(
    repo: MemeRepository,
    result: NsfwResult,
    *,
    derived_path: Path | None = None,
    connection: sqlite3.Connection | None = None,
) -> Path:
    """Persist flag (DB) + record (derived JSON) for one classification."""
    repo.set_nsfw_flag(result.meme_id, result.nsfw)
    path = write_nsfw_to_derived(result, derived_path)
    if connection is not None:
        connection.commit()
    return path
