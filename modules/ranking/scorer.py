import math
from datetime import datetime, timezone
from typing import Optional
from modules.ranking.config import RankingWeights, LanguageProfile

def score_engagement(likes: int, comments: int) -> float:
    """Scores engagement using log scale to handle high-viral memes."""
    score = (math.log1p(likes) + math.log1p(comments)) / 10.0
    return min(score, 1.0)

def score_freshness(download_timestamp_iso: str) -> float:
    """Scores freshness based on decay over 30 days."""
    try:
        dt = datetime.fromisoformat(download_timestamp_iso.replace('Z', '+00:00'))
        now = datetime.now(timezone.utc).astimezone()
        diff_days = (now - dt).days
        score = max(0.0, 1.0 - (diff_days / 30.0))
        return score
    except Exception:
        return 0.0

def score_language(detected_lang: Optional[str], profile: LanguageProfile) -> float:
    """Scores match to account's preferred languages."""
    if not detected_lang:
        return 0.0
    if detected_lang in profile.preferred_languages:
        return 1.0
    return 0.0

def score_uniqueness(duplicate_status: str) -> float:
    """Scores based on duplicate detection results."""
    mapping = {
        "unique": 1.0,
        "variant": 0.25,
        "exact_duplicate": 0.0,
        "needs_review": 0.5,
    }
    return mapping.get(duplicate_status, 0.0)

def score_ocr_richness(word_count: int) -> float:
    """Scores based on OCR text density."""
    return min(word_count / 20.0, 1.0)

def score_platform_diversity(source_platform: str, target_platform: Optional[str]) -> float:
    """Scores higher if the source is different from our target platform."""
    if not target_platform:
        return 1.0
    return 1.0 if source_platform != target_platform else 0.0

def compute_quality_score(
    weights: RankingWeights,
    engagement: float,
    freshness: float,
    language_match: float,
    uniqueness: float,
    ocr_richness: float,
    platform_diversity: float
) -> float:
    """Computes the final weighted score."""
    score = (
        weights.engagement * engagement +
        weights.freshness * freshness +
        weights.language_match * language_match +
        weights.uniqueness * uniqueness +
        weights.ocr_richness * ocr_richness +
        weights.platform_diversity * platform_diversity
    )
    return round(score, 4)
