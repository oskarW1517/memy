"""Duplicate engine (Block 7, PRD Component E)."""

from modules.dedup.engine import (
    EXACT_COSINE_MIN,
    REVIEW_COSINE_MIN,
    VARIANT_COSINE_MIN,
    classify_distance,
    run_duplicate_scan,
)

__all__ = [
    "EXACT_COSINE_MIN",
    "REVIEW_COSINE_MIN",
    "VARIANT_COSINE_MIN",
    "classify_distance",
    "run_duplicate_scan",
]
