"""
Ranking engine public API.
"""

from __future__ import annotations

from modules.ranking.config import RankingConfig, RankingWeights
from modules.ranking.scorer import compute_quality_score
from modules.ranking.selector import RankedCandidate, select_upload_candidates

__all__ = [
    "RankingConfig",
    "RankingWeights",
    "RankedCandidate",
    "compute_quality_score",
    "select_upload_candidates",
]

"""Ranking engine — upload candidate scoring (Block 10)."""
