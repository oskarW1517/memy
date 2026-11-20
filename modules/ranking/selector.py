"""
Selection of upload candidates based on quality scoring.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from modules.database.connection import Database
from modules.database.meme_repository import MemeRepository
from modules.ranking.config import RankingConfig


@dataclass(frozen=True)
class RankedCandidate:
    """Result of ranking operation for a single meme."""

    meme_id: str
    score: float
    source_platform: str | None
    detected_language: str | None
    duplicate_status: str
    likes_count: int | None
    comments_count: int | None


def select_upload_candidates(
    connection: sqlite3.Connection,
    config: RankingConfig,
    *,
    platform: str | None = None,
) -> list[RankedCandidate]:
    """
    Finds the best memes to upload based on ranking criteria.

    Args:
        connection: SQLite connection.
        config: Ranking configuration.
        platform: Filter by source platform if provided.

    Returns:
        A sorted list of candidates with scores.
    """
    meme_repo = MemeRepository(connection)
    candidates: list[RankedCandidate] = []

    # 1. Fetch candidates that pass hard filters:
    #    - upload_status is NOT set (not uploaded yet)
    #    - duplicate_status is NOT in exclusion list
    #    - (Optional) Language matches preferred_languages
    #    - (Optional) source_platform matches target_platform
    
    sql = """
        SELECT 
            meme_id, 
            source_platform, 
            detected_language, 
            duplicate_status, 
            likes_count, 
            comments_count,
            download_timestamp
        FROM memes
        WHERE upload_status IS NULL
        AND duplicate_status NOT IN ({})
    """.format(",".join(["?"] * len(config.exclude_duplicate_status)))

    params = list(config.exclude_duplicate_status)

    # Filter by platform if provided
    if platform:
        sql += " AND source_platform = ?"
        params.append(platform)

    # Filter by language if configured
    if config.preferred_languages:
        placeholders = ", ".join(["?"] * len(config.preferred_languages))
        sql += f" AND detected_language IN ({placeholders})"
        params.extend(config.preferred_languages)

    # We need to filter by "target_platform" being DIFFERENT in the scoring
    # but we don't know what target_platform is for the database query itself
    # because we are selecting from a single source.
    # The logic in scorer.py handles the diversity score.

    cursor = connection.execute(sql, params)
    rows = cursor.fetchall()

    # 2. Score each candidate
    from modules.ranking.scorer import compute_quality_score

    for row in rows:
        # Create a temporary record for scoring
        # We need minimal fields for compute_quality_score
        # Note: we'll use a dummy MemeRecord for the scorer to avoid DB hits in loop
        # but the scorer is designed to take the row or a record. 
        # Let's use a lightweight mock-like approach by passing the row fields directly
        # to a helper if we want to be super efficient, or just use a minimal record.
        
        # For simplicity in this implementation, we'll use the actual record fields.
        # We'll need to build a MemeRecord-like object or adjust scorer to take a dict/row.
        # Since MemeRecord is a dataclass, we can instantiate it.
        from modules.database.models import MemeRecord
        
        # We need a few more fields for scoring (like download_timestamp) 
        # which we've included in the SELECT.
        
        # We'll manually map row to a minimal version of MemeRecord
        # Since MemeRecord has many required fields (due to how it's defined),
        # let's just use a dictionary-based scoring approach if possible 
        # or just fill in the rest with defaults.
        
        meme_id = row["meme_id"]
        
        # Minimal instantiation of MemeRecord (most are None)
        meme = MemeRecord(
            meme_id=meme_id,
            source_platform=row["source_platform"],
            detected_language=row["detected_language"],
            duplicate_status=row["duplicate_status"],
            likes_count=row["likes_count"],
            comments_count=row["comments_count"],
            download_timestamp=row["download_timestamp"],
            # The rest are ignored by scorer
        )

        score = compute_quality_score(
            meme, 
            config.weights, 
            target_platform=None, # Scoring logic handles platform diversity internally
            preferred_languages=config.preferred_languages
        )

        if score >= config.min_quality_score:
            candidates.append(RankedCandidate(
                meme_id=meme_id,
                score=round(score, 4),
                source_platform=row["source_platform"],
                detected_language=row["detected_language"],
                duplicate_status=row["duplicate_status"],
                likes_count=row["likes_count"],
                comments_count=row["comments_count"]
            ))

    # 3. Sort by score descending
    candidates.sort(key=lambda x: x.score, reverse=True)
    
    # 4. Return top N
    return candidates[:config.max_candidates]
