"""
Scoring functions for ranking memes.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path

from modules.database.models import MemeRecord


def score_engagement(likes: int | None, comments: int | None) -> float:
    """
    Score based on social engagement.
    Uses log scale to handle heavy-tailed distribution.
    """
    likes = likes or 0
    comments = comments or 0
    # Log scale: log1p(x) is log(1+x)
    # Capped at 20 for normalization (e.g., 100 likes/comments => log1p(100) ~ 4.6)
    # Using a factor of 20.0 to keep it in [0, 1] range for common values.
    engagement_val = (math.log1p(likes) + math.log1p(comments)) / 2.0
    return min(engagement_val / 4.0, 1.0)


def score_freshness(download_timestamp: str | None) -> float:
    """
    Score based on age from download timestamp.
    Linear decay over 30 days.
    """
    if not download_timestamp:
        return 0.0

    try:
        ts = datetime.fromisoformat(download_timestamp.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        diff = now - ts
        days_old = diff.days

        # Decay over 30 days
        return max(0.0, 1.0 - (days_old / 30.0))
    except (ValueError, TypeError):
        return 0.0


def score_language(
    detected_language: str | None, preferred_languages: tuple[str, ...]
) -> float:
    """
    Score based on matching preferred account languages.
    """
    if not detected_language or not preferred_languages:
        return 0.5  # Neutral score if no preference or no data

    # Exact match
    if detected_language in preferred_languages:
        return 1.0
    
    # Partial credit if language is known but not preferred
    return 0.0


def score_uniqueness(duplicate_status: str) -> float:
    """
    Score based on duplicate classification.
    """
    # We want the most unique ones to have the highest score
    mapping = {
        "unique": 1.0,
        "needs_review": 0.5,
        "variant": 0.25,
        "exact_duplicate": 0.0,
    }
    return mapping.get(duplicate_status, 0.0)


def score_ocr_richness(ocr_text: str | None) -> float:
    """
    Score based on amount of text found in meme.
    """
    if not ocr_text:
        return 0.0

    word_count = len(ocr_text.split())
    # Cap at 20 words for normalization
    return min(word_count / 20.0, 1.0)


def score_platform_diversity(
    source_platform: str | None, target_platform: str | None
) -> float:
    """
    Score based on whether source is different from target.
    """
    if not source_platform or not target_platform:
        return 1.0  # Default to high score if we don't care about diversity
    
    if source_platform != target_platform:
        return 1.0
    return 0.0


def compute_quality_score(
    meme: MemeRecord,
    weights: any,  # RankingWeights
    target_platform: str | None = None,
    preferred_languages: tuple[str, ...] = (),
) -> float:
    """
    Computes the final weighted quality score for a meme.
    """
    # 1. Calculate individual component scores
    s_eng = score_engagement(meme.likes_count, meme.comments_count)
    s_fresh = score_freshness(meme.download_timestamp)
    s_lang = score_language(meme.detected_language, preferred_languages)
    s_uniq = score_uniqueness(meme.duplicate_status)
    s_ocr = score_ocr_richness(meme.ocr_text)
    s_div = score_platform_diversity(meme.source_platform, target_platform)

    # 2. Apply weights
    score = (
        s_eng * weights.engagement
        + s_fresh * weights.freshness
        + s_lang * weights.language
        + s_uniq * weights.uniqueness
        + s_ocr * weights.ocr_richness
        + s_div * weights.platform_diversity
    )

    return round(score, 4)
