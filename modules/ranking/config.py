"""
Ranking configuration and weight management.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from modules.utils.paths import get_project_root


@dataclass(frozen=True)
class RankingWeights:
    """Weights for the quality scoring components. Must sum to 1.0."""

    engagement: float = 0.25
    freshness: float = 0.15
    language: float = 0.20
    uniqueness: float = 0.20
    ocr_richness: float = 0.10
    platform_diversity: float = 0.10

    def validate(self) -> None:
        """Ensure weights sum to approximately 1.0."""
        total = (
            self.engagement
            + self.freshness
            + self.language
            + self.uniqueness
            + self.ocr_richness
            + self.platform_diversity
        )
        if not (0.99 <= total <= 1.01):
            raise ValueError(f"Ranking weights must sum to 1.0, current sum: {total}")


@dataclass(frozen=True)
class RankingConfig:
    """Configuration for the ranking engine."""

    max_candidates: int = 3
    exclude_duplicate_status: tuple[str, ...] = ("exact_duplicate", "variant")
    min_quality_score: float = 0.0
    preferred_languages: tuple[str, ...] = ()
    target_platform: str | None = None
    weights: RankingWeights = field(default_factory=RankingWeights)


def load_ranking_config(
    config_path: Path | None = None,
    lang_pref_path: Path | None = None,
) -> RankingConfig:
    """
    Loads ranking rules and language preferences.

    Args:
        config_path: Path to ranking_rules.json. Defaults to project root/inputs/ranking_rules.json
        lang_pref_path: Path to language_preferences.json. Defaults to project root/inputs/language_preferences.json

    Returns:
        A populated RankingConfig object.
    """
    root = get_project_root()
    config_path = config_path or root / "inputs" / "ranking_rules.json"
    lang_pref_path = lang_pref_path or root / "inputs" / "language_preferences.json"

    # 1. Load language preferences
    preferred_languages: tuple[str, ...] = ()
    if lang_pref_path.is_file():
        try:
            data = json.loads(lang_pref_path.read_text(encoding="utf-8"))
            # Assume structure: {"account_profiles": {"default": {"preferred_languages": ["en", "es"]}}}
            profiles = data.get("account_profiles", {})
            default_profile = profiles.get("default", {})
            langs = default_profile.get("preferred_languages", [])
            preferred_languages = tuple(langs)
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            # Fallback or log error if we were in a real app; here we just keep empty
            pass

    # 2. Load ranking rules
    max_candidates = 3
    exclude_duplicate_status = ("exact_duplicate", "variant")
    min_quality_score = 0.0
    target_platform = None

    if config_path.is_file():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
            max_candidates = data.get("max_candidates", 3)
            exclude_duplicate_status = tuple(data.get("exclude_duplicate_status", ["exact_duplicate", "variant"]))
            min_quality_score = float(data.get("min_quality_score", 0.0))
            target_platform = data.get("target_platform")
        except (json.JSONDecodeError, ValueError, TypeError):
            pass

    weights = RankingWeights()  # Uses defaults if JSON is missing or broken

    config = RankingConfig(
        max_candidates=max_candidates,
        exclude_duplicate_status=exclude_duplicate_status,
        min_quality_score=min_quality_score,
        preferred_languages=preferred_languages,
        target_platform=target_platform,
        weights=weights,
    )

    # Validate weights sum
    config.weights.validate()

    return config
