"""
Selection of upload candidates based on quality scoring.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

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

    # Platform-diversity scoring is handled inside scorer.py; the SQL above
    # only applies hard filters.
    cursor = connection.execute(sql, params)
    rows = cursor.fetchall()

    # 2. Score each candidate that passed the hard filters.
    from modules.ranking.scorer import compute_quality_score
    from modules.database.models import MemeRecord

    for row in rows:
        meme_id = row["meme_id"]
        # Minimal MemeRecord — only the fields the scorer reads are populated.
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
