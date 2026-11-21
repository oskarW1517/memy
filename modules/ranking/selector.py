"""Selection of upload candidates based on quality scoring."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from modules.ranking.config import RankingConfig
from modules.ranking.scorer import (
    compute_quality_score,
    score_engagement,
    score_freshness,
    score_language,
    score_ocr_richness,
    score_platform_diversity,
    score_uniqueness,
)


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
    """Find the best memes to upload based on ranking criteria.

    Args:
        connection: SQLite connection.
        config: Ranking configuration.
        platform: Filter by source platform if provided.

    Returns:
        A sorted list of candidates with scores (best first), capped at
        ``config.rules.max_candidates``.
    """
    rules = config.rules
    profile = config.preferred_language_profile()

    # 1. Fetch candidates that pass the hard filters:
    #    - upload_status is NOT set (not uploaded yet)
    #    - duplicate_status is NOT in the exclusion list
    sql = """
        SELECT
            meme_id,
            source_platform,
            detected_language,
            duplicate_status,
            likes_count,
            comments_count,
            download_timestamp,
            ocr_text
        FROM memes
        WHERE upload_status IS NULL
        AND duplicate_status NOT IN ({})
    """.format(",".join(["?"] * len(rules.exclude_duplicate_status)))
    params: list = list(rules.exclude_duplicate_status)

    if platform:
        sql += " AND source_platform = ?"
        params.append(platform)

    # Hard language filter when a profile is configured.
    if profile and profile.preferred_languages:
        placeholders = ", ".join(["?"] * len(profile.preferred_languages))
        sql += f" AND detected_language IN ({placeholders})"
        params.extend(profile.preferred_languages)

    rows = connection.execute(sql, params).fetchall()

    # 2. Score each candidate that passed the hard filters.
    candidates: list[RankedCandidate] = []
    for row in rows:
        likes = row["likes_count"] or 0
        comments = row["comments_count"] or 0
        ocr_text = row["ocr_text"] or ""

        engagement = score_engagement(likes, comments)
        freshness = score_freshness(row["download_timestamp"]) if row["download_timestamp"] else 0.0
        language_match = (
            score_language(row["detected_language"], profile) if profile else 0.5
        )
        uniqueness = score_uniqueness(row["duplicate_status"])
        ocr_richness = score_ocr_richness(len(ocr_text.split()))
        diversity = score_platform_diversity(
            row["source_platform"] or "", rules.target_platform
        )

        score = compute_quality_score(
            config.weights,
            engagement=engagement,
            freshness=freshness,
            language_match=language_match,
            uniqueness=uniqueness,
            ocr_richness=ocr_richness,
            platform_diversity=diversity,
        )

        if score >= rules.min_quality_score:
            candidates.append(
                RankedCandidate(
                    meme_id=row["meme_id"],
                    score=score,
                    source_platform=row["source_platform"],
                    detected_language=row["detected_language"],
                    duplicate_status=row["duplicate_status"],
                    likes_count=row["likes_count"],
                    comments_count=row["comments_count"],
                )
            )

    # 3. Sort by score descending and return the top N.
    candidates.sort(key=lambda c: c.score, reverse=True)
    return candidates[: rules.max_candidates]
