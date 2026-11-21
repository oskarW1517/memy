"""Ranking configuration and weight management."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from modules.utils.paths import get_project_root


@dataclass(frozen=True)
class RankingWeights:
    """Weights for different scoring components. Sum should be 1.0."""

    engagement: float = 0.25
    freshness: float = 0.15
    language_match: float = 0.20
    uniqueness: float = 0.20
    ocr_richness: float = 0.10
    platform_diversity: float = 0.10

    def validate(self) -> None:
        """Ensure weights sum to approximately 1.0."""
        total = (
            self.engagement
            + self.freshness
            + self.language_match
            + self.uniqueness
            + self.ocr_richness
            + self.platform_diversity
        )
        if not (0.99 <= total <= 1.01):
            raise ValueError(f"Ranking weights must sum to 1.0, current sum: {total}")


@dataclass(frozen=True)
class RankingRules:
    """Hard constraints and thresholds for candidate selection."""

    max_candidates: int = 10
    exclude_duplicate_status: List[str] = field(
        default_factory=lambda: ["exact_duplicate", "variant"]
    )
    min_quality_score: float = 0.5
    target_platform: Optional[str] = None
    min_likes: int = 0
    min_comments: int = 0


@dataclass(frozen=True)
class LanguageProfile:
    """Preferred languages for one account/persona."""

    preferred_languages: List[str] = field(default_factory=lambda: ["en"])
    account_id: str = "default"


@dataclass(frozen=True)
class RankingConfig:
    """Full ranking configuration: weights + hard rules + language profiles."""

    weights: RankingWeights
    rules: RankingRules
    language_profiles: Dict[str, LanguageProfile]

    def preferred_language_profile(self) -> Optional[LanguageProfile]:
        """The profile used for filtering/scoring when no account is given.

        Prefers an explicit ``default`` profile, else the first one defined.
        """
        if "default" in self.language_profiles:
            return self.language_profiles["default"]
        if self.language_profiles:
            return next(iter(self.language_profiles.values()))
        return None


def load_ranking_config(
    config_path: Optional[Path] = None,
    lang_pref_path: Optional[Path] = None,
) -> RankingConfig:
    """Load ranking rules and language preferences from ``inputs/``.

    Args:
        config_path: Path to ranking_rules.json. Defaults to <root>/inputs/ranking_rules.json.
        lang_pref_path: Path to language_preferences.json. Defaults to <root>/inputs/language_preferences.json.

    Returns:
        A populated RankingConfig object.
    """
    root = get_project_root()
    config_path = config_path or (root / "inputs" / "ranking_rules.json")
    lang_pref_path = lang_pref_path or (root / "inputs" / "language_preferences.json")

    # 1. Load rules — the input file nests them under "upload_selection".
    rules_data: dict = {}
    if config_path.is_file():
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        rules_data = raw.get("upload_selection", raw) or {}
    rules = RankingRules(
        max_candidates=rules_data.get("max_candidates", 10),
        exclude_duplicate_status=rules_data.get(
            "exclude_duplicate_status", ["exact_duplicate", "variant"]
        ),
        min_quality_score=rules_data.get("min_quality_score", 0.5),
        target_platform=rules_data.get("target_platform"),
        min_likes=rules_data.get("min_likes", 0),
        min_comments=rules_data.get("min_comments", 0),
    )

    # 2. Weights are fixed defaults (must sum to 1.0).
    weights = RankingWeights()
    weights.validate()

    # 3. Load language profiles per account/persona.
    profiles: Dict[str, LanguageProfile] = {}
    if lang_pref_path.is_file():
        lang_data = json.loads(lang_pref_path.read_text(encoding="utf-8"))
        for acc_id, data in (lang_data.get("account_profiles") or {}).items():
            profiles[acc_id] = LanguageProfile(
                preferred_languages=data.get("preferred_languages", ["en"]),
                account_id=acc_id,
            )

    return RankingConfig(weights=weights, rules=rules, language_profiles=profiles)
