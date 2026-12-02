from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from modules.database.meme_repository import MemeRepository
from modules.database.pipeline import PipelineStage
from modules.utils.paths import derived_metadata_path

_NSFW_PATTERNS: tuple[tuple[str, str], ...] = (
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
    ("naga/nagi/nagie/nago", r"\bnag(?:a|i|ie|o|ich)\b"),
    ("goły/goła/gołe", r"\bgoł(?:y|a|e|ych)\b"),
    ("obnaż*", r"\bobnaż\w*"),
    ("seks*", r"\bseks\w*"),
)

_COMPILED: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (label, re.compile(pattern)) for label, pattern in _NSFW_PATTERNS
)

CONFIDENCE_BASE = 0.62
CONFIDENCE_STEP = 0.08
CONFIDENCE_MAX = 0.95
CLEAN_CONFIDENCE = 0.60
NO_TEXT_CONFIDENCE = 0.35

@dataclass(frozen=True)
class NsfwResult:

    meme_id: str
    nsfw: bool
    confidence: float
    source: str
    matched: tuple[str, ...] = ()

    def to_record(self) -> dict[str, object]:
        return {
            "meme_id": self.meme_id,
            "nsfw": self.nsfw,
            "confidence": round(self.confidence, 4),
            "source": self.source,
        }

def classify_text(text: str) -> tuple[bool, float, tuple[str, ...]]:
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
    return NsfwResult(
        meme_id=meme_id,
        nsfw=nsfw,
        confidence=1.0,
        source="human",
    )

def write_nsfw_to_derived(
    result: NsfwResult, path: Path | None = None
) -> Path:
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
    repo.set_nsfw_flag(result.meme_id, result.nsfw)
    path = write_nsfw_to_derived(result, derived_path)
    if connection is not None:
        connection.commit()
    return path

def classify_pending(
    connection: sqlite3.Connection,
    repo: MemeRepository,
    *,
    platform: str | None = None,
    force: bool = False,
    derived_dir: Path | None = None,
) -> list[NsfwResult]:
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
        sql += " AND m.nsfw_flag IS NULL"
    if platform:
        sql += " AND m.source_platform = ?"
        params.append(platform)

    results: list[NsfwResult] = []
    for row in connection.execute(sql, params).fetchall():
        result = classify_meme(row)
        derived_path = (
            derived_dir / f"{result.meme_id}.json" if derived_dir else None
        )
        apply_nsfw(repo, result, derived_path=derived_path)
        results.append(result)
    return results
